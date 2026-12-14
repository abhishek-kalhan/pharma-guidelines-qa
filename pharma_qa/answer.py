"""Answer a question with Claude, using only the retrieved chunks, with citations.

Steps:
1. Hybrid search finds the 5 best chunks for the question.
2. Each chunk is sent to Claude as its own "document" with citations turned on.
3. Claude answers. The API returns the answer in pieces, and each piece lists
   the exact sentences (from which document) it is based on.
4. We print the answer with [1], [2] markers and a list of sources.

If none of the chunks answer the question, Claude must say so instead of guessing.

Try it:
    python -m pharma_qa.answer "What must be documented when a CPP goes out of range?"
    python -m pharma_qa.answer "What is the capital of France?"
"""

import sys
from functools import lru_cache

import anthropic
from dotenv import load_dotenv

from pharma_qa.hybrid import hybrid_search

MODEL = "claude-haiku-5-5"
TOP_K = 5
NOT_FOUND = "I couldn't find this in the documents."

SYSTEM = f"""You answer questions about pharmaceutical manufacturing guidelines and SOPs.
Use only the documents provided with the question. Do not use outside knowledge.
Base every statement on the documents.
If the documents do not contain the answer, reply with exactly: {NOT_FOUND}
Keep answers short and in plain language. Use a short list when the answer is a list."""


@lru_cache(maxsize=1)
def get_client() -> anthropic.Anthropic:
    load_dotenv()  # reads ANTHROPIC_API_KEY from .env
    # Give up after 60 seconds (instead of the default 10 minutes) so a stuck call shows an error.
    return anthropic.Anthropic(timeout=60.0, max_retries=2)


def chunk_to_document(hit: dict) -> dict:
    """Turn one search result into a document block Claude can cite."""
    page = f", page {hit['page']}" if hit["page"] else ""
    return {
        "type": "document",
        "source": {"type": "text", "media_type": "text/plain", "data": hit["text"]},
        "title": f"{hit['doc']} | {hit['section']}{page}"[:150],
        "citations": {"enabled": True},
    }


def add_markers(text: str, numbers: list[int]) -> str:
    """Put [1][2] right after the text, before any trailing space or newline."""
    if not numbers:
        return text
    core = text.rstrip()
    return core + "".join(f" [{n}]" for n in numbers) + text[len(core):]


def answer(question: str, k: int = TOP_K) -> dict:
    hits = hybrid_search(question, k=k)
    content = [chunk_to_document(hit) for hit in hits]
    content.append({"type": "text", "text": question})

    response = get_client().messages.create(
        model=MODEL,
        max_tokens=1024,
        system=SYSTEM,
        messages=[{"role": "user", "content": content}],
    )

    parts = []
    sources = []  # one entry per cited document, numbered in order of first use
    number_of = {}  # document_index -> source number
    for block in response.content:
        if block.type != "text":
            continue
        numbers = []
        for cite in block.citations or []:
            idx = cite.document_index
            if idx not in number_of:
                number_of[idx] = len(sources) + 1
                sources.append({"n": number_of[idx], "title": cite.document_title,
                                "chunk_index": idx, "quotes": []})
            source = sources[number_of[idx] - 1]
            quote = " ".join(cite.cited_text.split())
            if quote not in source["quotes"]:
                source["quotes"].append(quote)
            if number_of[idx] not in numbers:
                numbers.append(number_of[idx])
        parts.append(add_markers(block.text, numbers))

    text = "".join(parts).strip()
    return {
        "question": question,
        "answer": text,
        "sources": sources,
        "found": bool(sources) and NOT_FOUND not in text,
        "chunks": hits,
        "tokens": {"input": response.usage.input_tokens, "output": response.usage.output_tokens},
    }


def main() -> None:
    question = " ".join(sys.argv[1:]) or "What must be documented when a CPP goes out of range?"
    result = answer(question)
    print(f"Question: {question}\n")
    print(result["answer"])
    if result["sources"]:
        print("\nSources:")
        for source in result["sources"]:
            print(f"  [{source['n']}] {source['title']}")
            for quote in source["quotes"]:
                short = quote if len(quote) <= 160 else quote[:157] + "..."
                print(f'      "{short}"')
    print(f"\n(found in documents: {result['found']}, tokens in/out: "
          f"{result['tokens']['input']}/{result['tokens']['output']})")


if __name__ == "__main__":
    main()
