"""Search the table without the chat model, to see which chunks a question finds and why.
    python search.py "Is there a fee to post them back?"
    python search.py "Can I return it?" --where "type = 'PDF'"      (a metadata filter, in SQL)
    python search.py "How much is the BK-2230?" --mode keyword       (meaning, keyword or hybrid)
"""
import sys

import lancedb
from lancedb.rerankers import RRFReranker

from index import DB_PATH, TABLE, embed

question = sys.argv[1]
where = sys.argv[sys.argv.index("--where") + 1] if "--where" in sys.argv else None
mode = sys.argv[sys.argv.index("--mode") + 1] if "--mode" in sys.argv else "meaning"
table = lancedb.connect(DB_PATH).open_table(TABLE)
if mode == "keyword":
    search, score = table.search(question, query_type="fts"), "_score"
elif mode == "hybrid":
    search = table.search(query_type="hybrid").vector(embed([question])[0]).text(question).rerank(RRFReranker())
    score = "_relevance_score"
else:
    search, score = table.search(embed([question])[0]).distance_type("cosine"), "_distance"
search = search.limit(5)
if where:
    search = search.where(where)
for rank, row in enumerate(search.to_list(), 1):
    value = 1 - row[score] if score == "_distance" else row[score]
    print(f"{rank}. {value:.3g}  {row['chunk']}  ({row['type']}, updated {row['updated']})")
