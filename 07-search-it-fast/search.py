"""Search the table without the chat model, to see which chunks a question finds and why.
    python search.py "Is there a fee to post them back?"
    python search.py "Can I return it?" --where "type = 'PDF'"      (a metadata filter, in SQL)
"""
import sys

import lancedb

from index import DB_PATH, TABLE, embed

question = sys.argv[1]
where = sys.argv[sys.argv.index("--where") + 1] if "--where" in sys.argv else None
table = lancedb.connect(DB_PATH).open_table(TABLE)
search = table.search(embed([question])[0]).distance_type("cosine").limit(5)
if where:
    search = search.where(where)
for rank, row in enumerate(search.to_list(), 1):
    print(f"{rank}. {1 - row['_distance']:.2f}  {row['chunk']}  ({row['type']}, updated {row['updated']})")
