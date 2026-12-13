"""Hybrid search: run vector search and keyword search, then merge them with
reciprocal rank fusion (RRF).

The two searches score on different scales (similarity 0 to 1, BM25 can be 5 or 25),
so their scores can't simply be added. RRF uses ranks instead: each chunk gets
1 / (60 + rank) from each list it appears in, and the totals decide the order.
A chunk that ranks well in both lists rises to the top.

Try it:
    python -m pharma_qa.hybrid "What must be documented when a CPP goes out of range?"
"""

import sys

from pharma_qa.keyword import keyword_search
from pharma_qa.search import search

RRF_K = 60  # the usual value; it stops the very top rank from dominating
POOL = 20  # how many results to take from each search before merging


def hybrid_search(question: str, k: int = 5) -> list[dict]:
    vector_hits = search(question, k=POOL)
    keyword_hits = keyword_search(question, k=POOL)

    merged = {}
    for source, hits in (("vector", vector_hits), ("keyword", keyword_hits)):
        for rank, hit in enumerate(hits, start=1):
            entry = merged.setdefault(hit["id"], {**hit, "rrf": 0.0, "vector_rank": None, "keyword_rank": None})
            entry["rrf"] += 1 / (RRF_K + rank)
            entry[f"{source}_rank"] = rank

    best = sorted(merged.values(), key=lambda h: h["rrf"], reverse=True)[:k]
    for hit in best:
        hit["rrf"] = round(hit["rrf"], 4)
    return best


def main() -> None:
    question = " ".join(sys.argv[1:]) or "What must be documented when a CPP goes out of range?"
    print(f"Question: {question}\n")
    for rank, hit in enumerate(hybrid_search(question), start=1):
        page = f"page {hit['page']}" if hit["page"] else "no page"
        ranks = f"vector #{hit['vector_rank'] or '-'}, keyword #{hit['keyword_rank'] or '-'}"
        print(f"{rank}. [{hit['rrf']}] {hit['doc']} | {hit['section']} | {page}  ({ranks})")
        print(f"   {hit['text'][:200]}...\n")


if __name__ == "__main__":
    main()