"""Video 19 (GRAPH=on, to compare): a small knowledge graph of the shop, searched alongside the chunks (GraphRAG, local search).
Entities (the things): customers, orders, items, products, categories, return rules and the pages the rules come from.
Relations (how they are linked): customer -placed-> order -contains-> item -is-> product -in category-> category
-returned under-> rule -written in-> page, and order -paid with-> payment.
It is built from the same tables as the tools (orders.db), when the app starts. For a question it finds the entities the
question names (an order number, a product's name, "gift card"...), starts from the signed-in customer (never anyone else:
a guest gets only products and rules), walks the relations out from there, and puts the facts it found in the prompt
as "subject -relation-> object" lines. It does no date maths: it gives the dates, and the model works out the rest.
Run  python graph.py a-patel "Which shoes in my last order can I still return?"  to see what it would add."""
import pathlib
import re
import sqlite3
import sys

import tools

nodes, edges = {}, {}   # id -> its label; id -> [(relation, other id)]
built = {"db": None, "mark": None}   # which orders.db the graph was built from, and its modified time then


def add(a, relation, b):
    if (relation, b) not in edges.setdefault(a, []):
        edges[a].append((relation, b))


def build(db=None):
    """Read orders.db into entities and relations. Returns (number of entities, number of relations)."""
    nodes.clear(); edges.clear()
    db = db or tools.DB
    built.update(db=db, mark=pathlib.Path(db).stat().st_mtime_ns)
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    for r in con.execute("SELECT * FROM rules"):
        rule, page = f"rule:{r['category']}", f"page:{r['source']}"
        nodes[rule] = (f"return rule for {r['category']}: " + (f"returnable within {r['days']} days of delivery, only if {r['condition']}"
                                                                 if r["returnable"] else "cannot be returned"))
        nodes[page] = f"page {r['source']}: \"{r['words']}\""
        add(rule, "written in", page)
    for p in con.execute("SELECT * FROM products"):
        prod, cat = f"product:{p['code']}", f"category:{p['category']}"
        nodes[prod] = f"product {p['name']} ({p['code']})" + (f", price {p['price']}" if p["price"] is not None else "")
        nodes.setdefault(cat, f"category {p['category']}")
        add(prod, "in category", cat)
        if f"rule:{p['category']}" in nodes:
            add(cat, "returned under", f"rule:{p['category']}")
        else:
            nodes.setdefault(f"norule:{p['category']}", f"no return rule for {p['category']} in the shop's pages")
            add(cat, "returned under", f"norule:{p['category']}")
    for o in con.execute("SELECT * FROM orders"):
        cust, order = f"customer:{o['customer']}", f"order:{o['order_id']}"
        nodes[cust] = f"customer {o['customer']}"
        nodes[order] = (f"order {o['order_id']} ({o['status']}, ordered {o['ordered']}"
                        + (f", delivered {o['delivered']}" if o["delivered"] else f", expected {o['expected']}" if o["expected"] else "") + ")")
        add(cust, "placed", order)
    for i in con.execute("SELECT i.*, p.name FROM items i JOIN products p ON p.code = i.product"):
        item = f"item:{i['order_id']}/{i['line']}"
        nodes[item] = (f"item {i['order_id']}/{i['line']}: {i['name']}" + (f", size {i['size']}" if i["size"] else "")
                       + f", price {i['price']}, " + (f"delivered {i['delivered']}" if i["delivered"] else "not delivered yet"))
        add(f"order:{i['order_id']}", "contains", item)
        add(item, "is", f"product:{i['product']}")
    for n, p in enumerate(con.execute("SELECT * FROM payments")):
        pay = f"payment:{p['order_id']}/{n}"
        nodes[pay] = f"payment of {p['amount']} by {p['method']}"
        add(f"order:{p['order_id']}", "paid with", pay)
    con.close()
    return len(nodes), sum(len(v) for v in edges.values())


def linked(question):
    """The entities a question names: order numbers, products (by their full name), categories."""
    q, found = question.lower(), set()
    for k, label in nodes.items():
        if k.startswith("order:") and re.search(rf"\b{k[6:]}\b", q):
            found.add(k)
        if k.startswith("product:"):
            name = label.split(" (")[0][8:].lower()
            if re.search(rf"\b{re.escape(name)}s?\b", q):
                found.add(k)
        if k.startswith("category:") and re.search(rf"\b{k[9:]}", q):
            found.add(k)
    return found


def facts(question, user, limit=40):
    """The facts for this question: (lines for the prompt, what was linked, how many facts there were before the limit).
    Starts only from the signed-in customer and the entities the question names; never from another customer."""
    if built["db"] and pathlib.Path(built["db"]).stat().st_mtime_ns != built["mark"]:
        build(built["db"])   # orders.db changed since the graph was built (a new order, a delivery): build it again
    seeds = linked(question)
    mine = edges.get(f"customer:{user}", []) if user != "guest" else []
    seeds = {s for s in seeds if not s.startswith("order:") or ("placed", s) in mine}   # another customer's order number is not a start
    start = ([f"customer:{user}"] if user != "guest" and f"customer:{user}" in nodes else []) + sorted(seeds)
    seen, lines, todo = set(start), [], [(s, 0) for s in start]
    while todo:
        node, depth = todo.pop(0)
        for relation, other in edges.get(node, []):
            line = f"{nodes[node]} -{relation}-> {nodes[other]}"
            near = node in seeds or other in seeds
            lines.append((0 if near else depth + 1, len(lines), line))
            if other not in seen and depth < 5:
                seen.add(other)
                todo.append((other, depth + 1))
    lines.sort()
    return [l for _, _, l in lines[:limit]], sorted(seeds), len(lines)


def as_text(lines, today):
    return (f"Today's date: {today}\n" + "\n".join(lines)) if lines else "No facts found."


if __name__ == "__main__":
    print("graph: %d entities, %d relations" % build())
    shown, seeds, total = facts(sys.argv[2], sys.argv[1])
    print(f"linked: {seeds} · {total} facts, {len(shown)} shown")
    print("\n".join(shown))
