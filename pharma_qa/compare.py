"""Show vector, keyword and hybrid results side by side for one question.

    python -m pharma_qa.compare "What is PPQ?"
"""

import sys

from pharma_qa.hybrid import hybrid_search
from pharma_qa.keyword import keyword_search
from pharma_qa.search import search


def label(hit: dict) -> str:
    return f"{hit['doc']} | {hit['section']}"[:70]


def main() -> None:
    question = " ".join(sys.argv[1:]) or "What is PPQ?"
    print(f"Question: {question}\n")
    for name, hits in (
        ("VECTOR (meaning)", search(question)),
        ("KEYWORD (BM25, exact words)", keyword_search(question)),
        ("HYBRID (both, merged with RRF)", hybrid_search(question)),
    ):
        print(name)
        for rank, hit in enumerate(hits, start=1):
            print(f"  {rank}. {label(hit)}")
        if not hits:
            print("  (no results)")
        print()


if __name__ == "__main__":
    main()