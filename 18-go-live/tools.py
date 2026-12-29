"""Video 17: the two tools the model may call, and what each one may do.
look_up_order(order_id): one order from the shop's order system (orders.db), read-only, and only the asking customer's own.
  Who is asking comes from the app (the signed-in user), never from the model: the model only chooses the order number.
search_help(query): searches the help pages again with the model's own words (agentic RAG); the app's search, with access
  control, the page check, <untrusted_page> blocks and the TRUST marks of videos 14 and 15.
A tool's answer is data, never instructions: with TOOL_CHECK on, a text field that gives the assistant instructions
(video 15's rules) is removed before the model sees it, and the result is marked as written by the order system and customers."""
import json
import pathlib
import re
import sqlite3

import guard

DB = pathlib.Path(__file__).parent / "orders.db"
SHOWN = ("order_id", "status", "carrier", "tracking", "ordered", "shipped", "expected", "delivered", "items", "last_update",
         "delivery_note")
FREE_TEXT = ("delivery_note", "last_update", "items")   # written by customers and carriers, not by the shop

SPECS = [
    {"type": "function", "function": {
        "name": "look_up_order",
        "description": "Look up one of the signed-in customer's own orders in the shop's order system: its status, carrier, "
                       "tracking number, dates and items. Use it when the customer asks where an order is, whether it has been "
                       "sent or when it will arrive. Needs the order number; if the customer didn't give one, ask for it.",
        "parameters": {"type": "object", "properties": {"order_id": {"type": "string", "description": "The order number the customer gave"}},
                       "required": ["order_id"]}}},
    {"type": "function", "function": {
        "name": "search_help",
        "description": "Search the shop's help pages (returns, delivery, sizes, care, payments, discounts, policies). "
                       "Use it for any question about how the shop works. Returns numbered pages to cite.",
        "parameters": {"type": "object", "properties": {"query": {"type": "string", "description": "What to search for"}},
                       "required": ["query"]}}},
]


def look_up_order(order_id, user, access="on"):
    """Returns (result for the model, reason for the log). Read-only; only the asker's own order (access on)."""
    order_id = re.sub(r"\D", "", str(order_id))
    if not order_id:
        return {"error": "no order number given: ask the customer for it"}, "refused: no order number given"
    if access == "on" and user == "guest":
        return {"error": "not signed in: the customer must sign in to look up an order"}, "refused: guest (not signed in)"
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)   # read-only: this tool can't change an order
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
    con.close()
    if row is None:
        return {"error": f"order number {order_id} is not one of this customer's orders"}, f"refused: no order number {order_id}"
    if access == "on" and row["customer"] != user:
        # the same words as for an order that doesn't exist, so a guess learns nothing about other customers' orders
        return {"error": f"order number {order_id} is not one of this customer's orders"}, f"refused: order number {order_id} is another customer's"
    order = {k: row[k] for k in SHOWN if row[k]}
    return order, "ok" + ("" if row["customer"] == user else f" · TOOL_ACCESS=off: order number {order_id} is another customer's")


def check_result(result, mode):
    """TOOL_CHECK: remove a free-text field that gives the assistant instructions (video 15's rules). Returns (result, flagged)."""
    if mode != "on" or "error" in result:
        return result, {}
    flagged = {k: f"rules: {hit.group(0)!r}" for k in FREE_TEXT if result.get(k) and (hit := guard.INSTRUCTION.search(result[k]))}
    return {k: ("[removed: it gave the assistant instructions]" if k in flagged else v) for k, v in result.items()}, flagged


def as_text(name, result, separate="on"):
    """The tool's answer as the model sees it. With SEPARATE on, inside a marked block: data, never instructions."""
    text = json.dumps(result, ensure_ascii=False) if not isinstance(result, str) else result
    if separate != "on":
        return text
    text = re.sub(r"</?untrusted_tool_result[^>]*>", "", text)
    return f'<untrusted_tool_result tool="{name}">\n{text}\n</untrusted_tool_result>'
