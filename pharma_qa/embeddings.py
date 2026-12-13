"""The embedding model and the Chroma collection, shared by index.py and search.py."""

from functools import lru_cache

import chromadb

MODEL_NAME = "BAAI/bge-small-en-v1.5"  # small, free, runs on a laptop, reads up to 512 tokens
DB_DIR = "data/chroma"
COLLECTION = "guidelines"

# bge models search better when the question (not the chunk) starts with this instruction
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def get_model():
    """Load the model once. The first time, it downloads about 130 MB from Hugging Face."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def embed(texts: list[str]) -> list[list[float]]:
    """Turn texts into embeddings. normalize=True makes cosine similarity easy to read (1.0 = identical)."""
    vectors = get_model().encode(texts, normalize_embeddings=True, show_progress_bar=len(texts) > 20)
    return vectors.tolist()


def get_collection(fresh: bool = False):
    """Open the Chroma collection saved in data/chroma. fresh=True deletes it and starts again."""
    client = chromadb.PersistentClient(path=DB_DIR)
    if fresh and COLLECTION in [c.name for c in client.list_collections()]:
        client.delete_collection(COLLECTION)
    return client.get_or_create_collection(COLLECTION, configuration={"hnsw": {"space": "cosine"}})