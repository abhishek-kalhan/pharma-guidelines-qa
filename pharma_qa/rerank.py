"""Reranking: a second, more careful scoring step on top of hybrid search.

Hybrid search is fast but rough. It gives a shortlist of 20 chunks where the right
answer is usually somewhere in the list. The reranker then reads the question and
each chunk together, as a pair, and gives each pair one relevance score. We sort by
that score and keep the best k.

The reranker ignores the ranks hybrid search gave. It only looks at how well each
chunk answers the question.

Try it:
    python -m pharma_qa.rerank "What must be documented when a CPP goes out of range?"
"""

import sys
from functools import lru_cache

from sentence_transformers import CrossEncoder

from pharma_qa.hybrid import hybrid_search

# A small, fast reranker trained on search questions. About 90 MB, downloads once.
# A bigger option to try later: "BAAI/bge-reranker-base" (better, about 1 GB, slower).
RERANK_MODEL = "BAAI/bge-reranker-base"
SHORTLIST = 20  # how many hybrid results the reranker reads


@lru_cache(maxsize=1)
def get_reranker() -> CrossEncoder:
    # max_length=512: the model can only read about 512 tokens per pair, so the
    # end of a very long chunk gets cut off. Good to know when a result looks odd.
    return CrossEncoder(RERANK_MODEL, max_length=512)


def rerank(question: str, hits: list[dict], k: int = 5) -> list[dict]:
    if not hits:
        return []
    pairs = [(question, hit["section"] + "\n" + hit["text"]) for hit in hits]
    scores = get_reranker().predict(pairs)  # one number per pair, higher = better match

    for hybrid_rank, (hit, score) in enumerate(zip(hits, scores), start=1):
        hit["hybrid_rank"] = hybrid_rank
        hit["rerank_score"] = round(float(score), 3)

    return sorted(hits, key=lambda h: h["rerank_score"], reverse=True)[:k]


def rerank_search(question: str, k: int = 5) -> list[dict]:
    """Hybrid search for a shortlist of 20, then rerank and keep the top k."""
    shortlist = hybrid_search(question, k=SHORTLIST)
    return rerank(question, shortlist, k=k)


def main() -> None:
    question = " ".join(sys.argv[1:]) or "What must be documented when a CPP goes out of range?"
    print(f"Question: {question}\n")
    for rank, hit in enumerate(rerank_search(question), start=1):
        page = f"page {hit['page']}" if hit["page"] else "no page"
        print(f"{rank}. [{hit['rerank_score']}] {hit['doc']} | {hit['section']} | {page}  (was hybrid #{hit['hybrid_rank']})")
        print(f"   {hit['text'][:200]}...\n")


if __name__ == "__main__":
    main()