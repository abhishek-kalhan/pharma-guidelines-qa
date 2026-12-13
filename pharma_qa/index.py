"""Embed every chunk and save it in Chroma, together with its source.

Run from the project folder (after pharma_qa.ingest):
    python -m pharma_qa.index
"""

import json
from pathlib import Path

from pharma_qa.embeddings import COLLECTION, DB_DIR, MODEL_NAME, embed, get_collection

CHUNKS = Path("data/processed/chunks.jsonl")


def main() -> None:
    chunks = [json.loads(line) for line in CHUNKS.open(encoding="utf-8")]
    print(f"Embedding {len(chunks)} chunks with {MODEL_NAME} ...")
    vectors = embed([c["text"] for c in chunks])

    collection = get_collection(fresh=True)  # rebuild from scratch, so no old chunks are left behind
    collection.add(
        ids=[c["id"] for c in chunks],
        embeddings=vectors,
        documents=[c["text"] for c in chunks],
        # Chroma metadata cannot be empty (None), so SOPs, which have no pages, get page 0
        metadatas=[{"doc": c["doc"], "section": c["section"], "page": c["page"] or 0} for c in chunks],
    )
    print(f"Saved {collection.count()} chunks in the '{COLLECTION}' collection in {DB_DIR}/")
    print(f"Each embedding has {len(vectors[0])} numbers.")


if __name__ == "__main__":
    main()