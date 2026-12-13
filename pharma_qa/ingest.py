"""Load the guideline PDFs and SOPs, cut them into chunks, and save them with their source.

Run from the project folder:
    python -m pharma_qa.ingest
"""

import json
import random
import re
import unicodedata
from pathlib import Path

import pymupdf

RAW = Path("data/raw")
SOPS = Path("data/sops")
OUT = Path("data/processed/chunks.jsonl")

MAX_WORDS = 600  # about 800 tokens (1 token is roughly 0.75 words)

# A heading looks like "IV. RECOMMENDATIONS", "A. Stage 1 Process Design", "3. PERSONNEL" or
# "2.3 Quality Risk Management". A single number or letter must have a dot after it ("3."), so a
# date like "18 January 2023" is not a heading, and numbers have at most 2 digits per level, so an
# address like "7519 Standish Place" is not one either.
HEADING = re.compile(r"^(?:(?:[IVX]{1,5}|[A-Z]|\d{1,2})\.|\d{1,2}(?:\.\d{1,2})+\.?)\s+[A-Z].{2,80}$")


def clean(text: str) -> str:
    """Tidy PDF text: turn joined letters like 'ﬁ' back into 'fi', fix the broken dash, join broken lines."""
    text = unicodedata.normalize("NFKC", text).replace("ʊ", "-")
    return " ".join(text.split())


def span_text(spans: list[dict]) -> str:
    """Join pieces of text, adding a space where the PDF leaves a visible gap instead of a space."""
    out, prev_x1 = "", None
    for span in spans:
        if prev_x1 is not None and span["bbox"][0] - prev_x1 > 1.0:
            out += " "
        out += span["text"]
        prev_x1 = span["bbox"][2]
    return clean(out)


def is_bold(spans: list[dict]) -> bool:
    """True if most of the letters are printed in a bold font."""
    bold = total = 0
    for span in spans:
        n = len(span["text"].strip())
        total += n
        if span["flags"] & 16 or "bold" in span["font"].lower():
            bold += n
    return total > 0 and bold / total >= 0.8


def visual_lines(block: dict) -> list[dict]:
    """The lines of a block as they look on the page.

    A PDF can store "IV." and "RECOMMENDATIONS" as two separate lines that sit side by
    side at the same height. Pieces at the same height are joined back into one line,
    left to right, so "IV. RECOMMENDATIONS" can be recognised as a heading.
    """
    rows = []
    for line in block.get("lines", []):  # image blocks have no lines
        if not span_text(line["spans"]):
            continue
        x0, y0, x1, y1 = line["bbox"]
        row = next((r for r in rows if abs(r["y0"] - y0) < 2 and abs(r["y1"] - y1) < 2), None)
        if row is None:
            row = {"y0": y0, "y1": y1, "x0": x0, "x1": x1, "spans": []}
            rows.append(row)
        row["x0"], row["x1"] = min(row["x0"], x0), max(row["x1"], x1)
        row["spans"] += line["spans"]
    for row in rows:
        row["spans"].sort(key=lambda s: s["bbox"][0])
        row["text"] = span_text(row["spans"])
        row["bold"] = is_bold(row["spans"])
        row["width"] = row["x1"] - row["x0"]
    return rows


def starts_with_heading(rows: list[dict]) -> bool:
    """Is the first line of this block a heading?

    It must look like one (HEADING), be short, and not end like a sentence (". :").
    Then any one of these is enough:
      - it is the only line in the block;
      - it is bold;
      - it is clearly shorter than the widest line in the block. A paragraph's first
        line runs the full width, but a heading like "IV. RECOMMENDATIONS" stops early.
    The last two stop numbered paragraphs like "3.10 There should be ..." in ICH Q7
    from being taken as headings: they are not bold and their first line is full width.
    """
    first = rows[0]["text"]
    if not HEADING.match(first) or len(first.split()) > 12 or first[-1] in ".:;,":
        return False
    if len(rows) == 1 or rows[0]["bold"]:
        return True
    return rows[0]["width"] < 0.75 * max(r["width"] for r in rows)


def paragraphs_from_pdf(path: Path):
    """Yield (page, section, text) for each block of text in a PDF.

    A heading is often the first line of the same block as the paragraph under it
    ("IV. RECOMMENDATIONS In the following sections ..."), so the first line of every
    block is checked with starts_with_heading.
    """
    section = "Front matter"
    for page_no, page in enumerate(pymupdf.open(path), start=1):
        for block in page.get_text("dict")["blocks"]:
            rows = visual_lines(block)
            if not rows or "....." in rows[0]["text"]:  # skip empty blocks and table-of-contents lines
                continue
            if starts_with_heading(rows):
                section = rows[0]["text"]
                rows = rows[1:]
            text = clean(" ".join(r["text"] for r in rows))
            if text and "....." not in text:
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