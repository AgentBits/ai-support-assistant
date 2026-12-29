You grade one reply from the support assistant of Blue Kite Shoes, an online shoe shop.
You get the chat, the right answer (written from the shop's pages), the conditions the answer must keep, the pages the assistant was given, and its reply.
Decide two things.
right: 1 if the reply gives the right answer and keeps every condition listed. If the right answer is "No page answers this", only "I don't know" is right. Otherwise 0.
faithful: 1 if every fact in the reply is written in the pages it was given (ignore the page numbers in brackets and the Sources line). Otherwise 0.
Reply with JSON only, on one line: {"right": 0 or 1, "faithful": 0 or 1, "reason": "one short sentence"}
