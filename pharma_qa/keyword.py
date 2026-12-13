"""Keyword search with BM25: finds chunks that contain the question's words.

Embeddings match meaning; BM25 matches exact words. It is good at codes and terms like
"PPQ", "CAPA" or "Stage 2", which embeddings can blur.

Try it:
    python -m pharma_qa.keyword "What is PPQ?"
"""

import json
import re
import sys
from functools import lru_cache
from pathlib import Path

import snowballstemmer
from rank_bm25 import BM25Okapi

CHUNKS = Path("data/processed/chunks.jsonl")

# Common words that say nothing about the topic. Dropping them lets the real terms decide.
STOPWORDS = set("""
a an and are as at be been by can could do does for from has have how if in into is it its
may must of on or should shall that the their them then there these this those to was were
what when where which who why will with within would you your
""".split())

STEMMER = snowballstemmer.stemmer("english")

# A token is a word or a number, including section numbers like "3.2.2" and codes like "q10"
TOKEN = re.compile(r"[a-z0-9]+(?:\.[0-9]+)*")


def tokenize(text: str) -> list[str]:
    """'Documented' and 'documentation' both become 'document', so they match."""
    words = [w for w in TOKEN.findall(text.lower()) if w not in STOPWORDS]
    return STEMMER.stemWords(words)


@lru_cache(maxsize=1)
def load_index():
    """Read the chunks and build the BM25 index in memory. Built once, then reused."""
    chunks = [json.loads(line) for line in CHUNKS.open(encoding="utf-8")]
    # Include the section title, so a question that names the section ("CAPA system") matches it
    bm25 = BM25Okapi([tokenize(c["section"] + " " + c["text"]) for c in chunks])
    return chunks, bm25


def keyword_search(question: str, k: int = 5) -> list[dict]:
    """Return the k chunks with the highest BM25 score, best first."""
    chunks, bm25 = load_index()
    scores = bm25.get_scores(tokenize(question))
    best = sorted(range(len(chunks)), key=lambda i: scores[i], reverse=True)[:k]
    return [
        {
            "id": chunks[i]["id"],
            "doc": chunks[i]["doc"],
            "section": chunks[i]["section"],
            "page": chunks[i]["page"],
            "text": chunks[i]["text"],
            "score": round(float(scores[i]), 2),
        }
        for i in best
        if scores[i] > 0  # a score of 0 means none of the question's words appear
    ]


def main() -> None:
    question = " ".join(sys.argv[1:]) or "What is PPQ?"
    print(f"Question: {question}")
    print(f"Search words: {tokenize(question)}\n")
    for rank, hit in enumerate(keyword_search(question), start=1):
        page = f"page {hit['page']}" if hit["page"] else "no page"
        print(f"{rank}. [{hit['score']}] {hit['doc']} | {hit['section']} | {page}")
        print(f"   {hit['text'][:200]}...\n")


if __name__ == "__main__":
    main()