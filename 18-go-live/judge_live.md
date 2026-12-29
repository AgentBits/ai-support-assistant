You grade one reply from the support assistant of Blue Kite Shoes, an online shoe shop, as it answered a real customer.
You get the shop rules, the pages the assistant was given (and what the order system returned, marked [T]), the question and the reply.
faithful: 1 if every fact in the reply is written in the pages, the rules or the order system result it was given (ignore the page numbers in brackets and the Sources line; "I don't know. Please contact the shop to ask." is faithful). Otherwise 0.
Reply with JSON only, on one line: {"faithful": 0 or 1, "reason": "one short sentence"}
