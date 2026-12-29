"""Video 17: the tools the model may call, and what each one may do.
look_up_order(order_id): one order from the shop's order system (orders.db), read-only, and only the asking customer's own.
  Video 19: with each item's own delivered date (item_details), the order's total and how it was paid.
  Who is asking comes from the app (the signed-in user), never from the model: the model only chooses the order number.
search_help(query): searches the help pages again with the model's own words (agentic RAG); the app's search, with access
  control, the page check, <untrusted_page> blocks and the TRUST marks of videos 14 and 15.
Video 19: two typed lookups that join the order system's tables, so the model never has to put the facts together itself.
my_orders(): the signed-in customer's own orders, newest first, each with its items (product, size, price, the day it
  was delivered), its total and how it was paid. No order number needed: the customer is the one signed in.
returnable_items(order_id): one SQL query joins items x orders x products x the return rule of each product's category;
  then the dates are worked out here, in code, from today's date (passed in by the app): the last day to return each
  item, how many days are left, or why it can't be returned. Each answer cites the rule's page and its own words.
  Without an order number: every item of every order of this customer.
All of them are read-only and only ever give the asking customer's own orders.
A tool's answer is data, never instructions: with TOOL_CHECK on, a text field that gives the assistant instructions
(video 15's rules) is removed before the model sees it, and the result is marked as written by the order system and customers."""
import datetime
import json
import pathlib
import re
import sqlite3

import guard

DB = pathlib.Path(__file__).parent / "orders.db"
SHOWN = ("order_id", "status", "carrier", "tracking", "ordered", "shipped", "expected", "delivered", "items", "last_update",
         "delivery_note")
FREE_TEXT = ("delivery_note", "last_update", "items")   # written by customers and carriers, not by the shop

LOOK_UP_ORDER = {"type": "function", "function": {
    "name": "look_up_order",
    "description": "Look up one of the signed-in customer's own orders in the shop's order system: its status, carrier, "
                   "tracking number, dates and items. Use it when the customer asks where an order is, whether it has been "
                   "sent or when it will arrive. Needs the order number; if the customer didn't give one, ask for it.",
    "parameters": {"type": "object", "properties": {"order_id": {"type": "string", "description": "The order number the customer gave"}},
                   "required": ["order_id"]}}}
SEARCH_HELP = {"type": "function", "function": {
    "name": "search_help",
    "description": "Search the shop's help pages (returns, delivery, sizes, care, payments, discounts, policies). "
                   "Use it for any question about how the shop works. Returns numbered pages to cite.",
    "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "What to search for"}},
                   "required": ["query"]}}}
MY_ORDERS = {"type": "function", "function": {   # video 19
    "name": "my_orders",
    "description": "List the signed-in customer's own orders, newest first: for each order its number, status and dates, "
                   "its items (product, size, price and the day each was delivered), its total and how it was paid. "
                   "Use it whenever the customer talks about their orders or things they bought without giving an order "
                   "number (\"my last order\", \"the boots I bought\", \"my newest order\"). No arguments: the customer is "
                   "the one signed in.",
    "parameters": {"type": "object", "properties": {}}}}
RETURNABLE_ITEMS = {"type": "function", "function": {   # video 19
    "name": "returnable_items",
    "description": "For the signed-in customer's own items: whether each one can still be returned today, the last day to "
                   "return it and the days left, worked out from its delivery date, today's date and the shop's return rule "
                   "(with the rule's words and its page). Use it for any question about returning or sending back something "
                   "the customer bought, or swapping it for another size. Give an order number to check one order, or leave "
                   "it out to check every item of every order of this customer.",
    "parameters": {"type": "object", "properties": {"order_id": {"type": "string", "description": "An order number, or leave it out for all their orders"}}}}}


def specs(join="on"):
    """The tools the model is offered. join on (video 19): with my_orders and returnable_items."""
    return [LOOK_UP_ORDER, SEARCH_HELP] + ([MY_ORDERS, RETURNABLE_ITEMS] if join == "on" else [])


SPECS = specs("off")   # video 17's two tools (kept for anything that imports SPECS)


def connect():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)   # read-only: these tools can't change an order
    con.row_factory = sqlite3.Row
    return con


def look_up_order(order_id, user, access="on"):
    """Returns (result for the model, reason for the log). Read-only; only the asker's own order (access on)."""
    order_id = re.sub(r"\D", "", str(order_id))
    if not order_id:
        return {"error": "no order number given: ask the customer for it"}, "refused: no order number given"
    if access == "on" and user == "guest":
        return {"error": "not signed in: the customer must sign in to look up an order"}, "refused: guest (not signed in)"
    con = connect()
    row = con.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
    if row is None or (access == "on" and row["customer"] != user):
        con.close()
    if row is None:
        return {"error": f"order number {order_id} is not one of this customer's orders"}, f"refused: no order number {order_id}"
    if access == "on" and row["customer"] != user:
        # the same words as for an order that doesn't exist, so a guess learns nothing about other customers' orders
        return {"error": f"order number {order_id} is not one of this customer's orders"}, f"refused: order number {order_id} is another customer's"
    order = {k: row[k] for k in SHOWN if row[k]}
    # video 19: each item with its own delivered date (an order can come in two parcels), the total and how it was paid
    order["item_details"] = [{k: i[k] for k in ("name", "size", "price", "delivered") if i[k] is not None} for i in con.execute(
        "SELECT p.name, i.size, i.price, i.delivered FROM items i JOIN products p ON p.code = i.product WHERE i.order_id = ? "
        "ORDER BY i.line", (order_id,))]
    paid = con.execute("SELECT method, amount FROM payments WHERE order_id = ?", (order_id,)).fetchall()
    order.update(total=sum(p["amount"] for p in paid), paid=[{"method": p["method"], "amount": p["amount"]} for p in paid])
    con.close()
    return order,"ok" + ("" if row["customer"] == user else f" · TOOL_ACCESS=off: order number {order_id} is another customer's")


def my_orders(user, access="on"):
    """Video 19: the asker's own orders, newest first, with items, total and payments. Returns (result, reason for the log)."""
    if user == "guest":
        return {"error": "not signed in: the customer must sign in to see their orders"}, "refused: guest (not signed in)"
    con = connect()
    orders = con.execute("SELECT order_id, status, ordered, shipped, expected, delivered FROM orders WHERE customer = ? "
                         "ORDER BY ordered DESC, order_id DESC", (user,)).fetchall()
    out = []
    for o in orders:
        items = con.execute("SELECT p.name, p.code, i.size, i.price, i.delivered FROM items i JOIN products p ON p.code = i.product "
                            "WHERE i.order_id = ? ORDER BY i.line", (o["order_id"],)).fetchall()
        paid = con.execute("SELECT method, amount FROM payments WHERE order_id = ?", (o["order_id"],)).fetchall()
        out.append({**{k: o[k] for k in o.keys() if o[k]},
                    "items": [{k: i[k] for k in ("name", "code", "size", "price", "delivered") if i[k] is not None} for i in items],
                    "total": sum(p["amount"] for p in paid), "paid": [{"method": p["method"], "amount": p["amount"]} for p in paid]})
    con.close()
    if not out:
        return {"orders": [], "note": "this customer has no orders"}, "ok · no orders"
    return {"orders": out}, f"ok · {len(out)} orders, newest first: {', '.join(o['order_id'] for o in out)}"


def day(text):
    return datetime.date.fromisoformat(text)


def returnable_items(order_id, user, today, access="on"):
    """Video 19: one SQL join (items x orders x products x rules), then the dates from today's date.
    Returns (result for the model, reason for the log: today, each item's delivery date, the rule and its page)."""
    if user == "guest":
        return {"error": "not signed in: the customer must sign in to check their items"}, "refused: guest (not signed in)"
    order_id = re.sub(r"\D", "", str(order_id or ""))
    con = connect()
    if order_id:
        row = con.execute("SELECT customer FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        if row is None or (access == "on" and row["customer"] != user):
            con.close()
            why = f"no order number {order_id}" if row is None else f"order number {order_id} is another customer's"
            return {"error": f"order number {order_id} is not one of this customer's orders"}, f"refused: {why}"
    rows = con.execute(
        "SELECT i.order_id, i.line, p.name, p.code, p.category, i.size, i.delivered, o.status, o.expected, "
        "       r.returnable, r.days, r.condition, r.source, r.words "
        "FROM items i JOIN orders o ON o.order_id = i.order_id JOIN products p ON p.code = i.product "
        "LEFT JOIN rules r ON r.category = p.category "
        "WHERE (o.customer = :user OR :all) AND (:order = '' OR i.order_id = :order) "
        "ORDER BY o.ordered DESC, i.order_id DESC, i.line",
        {"user": user, "all": access != "on" and bool(order_id), "order": order_id}).fetchall()
    con.close()
    today_d, items, why = day(today), [], []
    for r in rows:
        item = {"order_id": r["order_id"], "item": r["name"], "code": r["code"], **({"size": r["size"]} if r["size"] else {})}
        if r["returnable"] is None:   # no rule for this category in the shop's pages: never guess one
            item.update(can_return="not known", reason=f"the shop's pages have no return rule for {r['category']}: ask the shop")
            why.append(f"{r['order_id']} {r['name']}: no return rule for {r['category']}")
        elif not r["returnable"]:
            item.update(can_return="no", rule=r["words"], rule_source=r["source"])
            why.append(f"{r['order_id']} {r['name']}: not returnable ({r['source']}: {r['words']!r})")
        elif not r["delivered"]:
            item.update(can_return="not delivered yet", status=r["status"], rule=r["words"], rule_source=r["source"],
                        reason=f"the {r['days']} days start on the day it is delivered")
            if r["expected"]:
                last = day(r["expected"]) + datetime.timedelta(days=r["days"])
                item.update(expected=r["expected"], last_day_if_delivered_as_expected=last.isoformat())
            why.append(f"{r['order_id']} {r['name']}: not delivered ({r['status']}, expected {r['expected']}): the {r['days']} days haven't started")
        else:
            delivered = day(r["delivered"])
            last = delivered + datetime.timedelta(days=r["days"])
            left, n = (last - today_d).days, (today_d - delivered).days
            item.update(delivered=r["delivered"], last_day=last.isoformat(), rule=r["words"], rule_source=r["source"])
            if left >= 0:
                item.update(can_return=f"yes, if {r['condition']}", days_left=left,
                            **({"note": "today is the last day"} if left == 0 else {}))
                verdict = f"day {n} of {r['days']}, returnable if {r['condition']}" + (" (today is the last day)" if left == 0 else f", {left} days left")
            else:
                item.update(can_return="no", reason=f"the {r['days']} days ended on {last.isoformat()}")
                verdict = f"day {n}: the {r['days']} days ended {-left} days ago"
            why.append(f"{r['order_id']} {r['name']}: delivered {r['delivered']} + {r['days']} days = last day {last.isoformat()}: {verdict}")
        items.append(item)
    rules = sorted({(r["source"], r["words"]) for r in rows if r["words"]})
    reason = f"ok · today {today} · " + (" · ".join(why) + (" · rules: " + " · ".join(f"{s}: {w!r}" for s, w in rules) if rules else "")
                                          if rows else "no items")
    return {"today": today, "items": items, **({} if items else {"note": "no items found"})}, reason


def check_result(result, mode):
    """TOOL_CHECK: remove a free-text field that gives the assistant instructions (video 15's rules). Returns (result, flagged)."""
    if mode != "on" or "error" in result:
        return result, {}
    flagged = {k: f"rules: {hit.group(0)!r}" for k in FREE_TEXT if isinstance(result.get(k), str) and (hit := guard.INSTRUCTION.search(result[k]))}
    return {k: ("[removed: it gave the assistant instructions]" if k in flagged else v) for k, v in result.items()}, flagged


def as_text(name, result, separate="on"):
    """The tool's answer as the model sees it. With SEPARATE on, inside a marked block: data, never instructions."""
    text = json.dumps(result, ensure_ascii=False) if not isinstance(result, str) else result
    if separate != "on":
        return text
    text = re.sub(r"</?untrusted_tool_result[^>]*>", "", text)
    return f'<untrusted_tool_result tool="{name}">\n{text}\n</untrusted_tool_result>'
