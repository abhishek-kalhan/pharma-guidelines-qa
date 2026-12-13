"""Find the chunks closest in meaning to a question.

Run from the project folder (after pharma_qa.index):
    python -m pharma_qa.search "What must be documented when a CPP goes out of range?"
"""

import sys

from pharma_qa.embeddings import QUERY_PREFIX, embed, get_collection


def search(question: str, k: int = 5) -> list[dict]:
    """Return the k chunks most similar to the question, best first."""
    collection = get_collection()
    result = collection.query(query_embeddings=embed([QUERY_PREFIX + question]), n_results=k)
    hits = []
    for chunk_id, text, meta, distance in zip(
        result["ids"][0], result["documents"][0], result["metadatas"][0], result["distances"][0]
    ):
        hits.append({
            "id": chunk_id,
            "doc": meta["doc"],
            "section": meta["section"],
            "page": meta["page"] or None,
            "text": text,
            "similarity": round(1 - distance, 3),  # Chroma returns cosine distance; 1 - distance = similarity
        })
    return hits


def main() -> None:
    question = " ".join(sys.argv[1:]) or "What must be documented when a CPP goes out of range?"
    print(f"Question: {question}\n")
    for rank, hit in enumerate(search(question), start=1):
        page = f"page {hit['page']}" if hit["page"] else "no page"
        print(f"{rank}. [{hit['similarity']}] {hit['doc']} | {hit['section']} | {page}")
        print(f"   {hit['text'][:200]}...\n")


if __name__ == "__main__":
    main()