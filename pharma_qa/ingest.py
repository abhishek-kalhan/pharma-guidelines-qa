"""Load the guideline PDFs and SOPs, cut them into chunks, and save them with their source.

Run from the project folder:
    python -m pharma_qa.ingest
"""

import json
import random
import re
from pathlib import Path

import pymupdf

RAW = Path("data/raw")
SOPS = Path("data/sops")
OUT = Path("data/processed/chunks.jsonl")

MAX_WORDS = 600  # about 800 tokens (1 token is roughly 0.75 words)

# A heading looks like "IV. RECOMMENDATIONS", "A. Stage 1 Process Design" or "2.3 Quality Risk Management"
HEADING = re.compile(r"^((?:[IVX]+|[A-Z]|\d+(?:\.\d+)*)\.?)\s+([A-Z].{2,80})$")


def paragraphs_from_pdf(path: Path):
    """Yield (page, section, text) for each block of text in a PDF."""
    section = "Front matter"
    for page_no, page in enumerate(pymupdf.open(path), start=1):
        for block in page.get_text("blocks"):
            text = " ".join(block[4].split())  # block[4] is the text; this also joins broken lines
            if not text or "....." in text:  # skip empty blocks and table-of-contents lines
                continue
            if HEADING.match(text) and len(text.split()) <= 12:
                section = text
                continue
            yield page_no, section, text


def paragraphs_from_markdown(path: Path):
    """Yield (page, section, text) for each paragraph of an SOP. SOPs have no pages."""
    section = "Overview"
    for para in path.read_text(encoding="utf-8").split("\n\n"):
        text = " ".join(para.split())
        if not text:
            continue
        if text.startswith("#"):
            section = text.lstrip("# ")
            continue
        yield None, section, text


def chunk(paragraphs, doc: str) -> list[dict]:
    """Group paragraphs into chunks of up to MAX_WORDS words.

    A chunk never crosses a section heading, and the last paragraph of a full chunk is
    repeated at the start of the next one (the overlap), so an idea split across two
    chunks is not lost.
    """
    chunks, current, words = [], [], 0

    def save():
        if current:
            chunks.append({
                "id": f"{doc}-{len(chunks):03d}",
                "doc": doc,
                "page": current[0][0],
                "section": current[0][1],
                "text": "\n".join(p[2] for p in current),
            })

    for page, section, text in paragraphs:
        n = len(text.split())
        new_section = bool(current) and section != current[-1][1]
        if current and (new_section or words + n > MAX_WORDS):
            save()
            current = [] if new_section else [current[-1]]
            words = sum(len(p[2].split()) for p in current)
        current.append((page, section, text))
        words += n
    save()
    return chunks


def main() -> None:
    all_chunks = []
    for path in sorted(RAW.glob("*.pdf")):
        all_chunks += chunk(paragraphs_from_pdf(path), path.stem)
    for path in sorted(SOPS.glob("*.md")):
        all_chunks += chunk(paragraphs_from_markdown(path), path.stem)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for c in all_chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    sizes = [len(c["text"].split()) for c in all_chunks]
    print(f"{len(all_chunks)} chunks saved to {OUT}")
    print(f"words per chunk: min {min(sizes)}, average {sum(sizes) // len(sizes)}, max {max(sizes)}")
    for c in random.sample(all_chunks, k=min(3, len(all_chunks))):
        print(f"\n--- {c['id']} | page {c['page']} | {c['section']}\n{c['text'][:400]}")


if __name__ == "__main__":
    main()