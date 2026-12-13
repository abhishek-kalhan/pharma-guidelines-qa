# Learnings

Short notes at the end of each day: what I built, what broke, and what I'd do differently.

## Dec 3: loading and chunking the documents

- RAG starts long before the LLM. The model only sees a few chunks per question, so how I cut the documents decides what it can answer.
- I split into chunks of up to 600 words (about 800 tokens), never across a section heading, with one paragraph of overlap when a long section is split. 147 chunks, about 294 words on average.
- Every chunk keeps its document, section and page. Without that there's nothing to cite later.
- Guidelines only give principles, so I wrote three synthetic SOPs with concrete rules (24 hours to report, 30 days to close, pH limits). Questions that need a guideline and an SOP together are the real test.

## Dec 4: embeddings, Chroma and search

- No LLM yet. The embedding model (bge-small-en-v1.5) turns each chunk and each question into 384 numbers, and Chroma returns the chunks whose numbers are closest. It measures similarity in meaning, nothing more.
- Chroma runs inside my Python script and saves to a folder, so the index survives a restart. I rebuild it from scratch each time so no old chunks are left behind.
- The model only reads about 512 tokens of each chunk. My biggest chunks are around 800, so the end of a long chunk doesn't affect its embedding. Fine for now, but smaller chunks might be better.
- Most of the day went into PDF headings, and that was the real lesson:
  - My heading pattern took the FDA's postal address ("7519 Standish Place") as a heading, so the whole FDA guideline was labelled with an address.
  - In the FDA and ICH Q7 PDFs a heading isn't one line of text. "IV." and "RECOMMENDATIONS" are stored as two separate pieces side by side, inside the same block as the paragraph below.
  - Bold only helped for some files. What worked was joining pieces that sit at the same height, then calling a line a heading if it's bold, alone in its block, or clearly shorter than the lines under it.
  - Printing every section name per document is what showed me each problem. I wouldn't have found them from search results alone.
- Test with 5 questions I knew the answers to: 4 of 5 found the right section first.
- The miss: "what must be documented when a CPP goes out of range?" returned the Definitions section, because it literally spells out "critical process parameter". Embedding search finds text on the same topic, which isn't always the text that answers the question. Keyword search (tomorrow) should help.
- Tiny chunks are noise. One-line "Related Documents" sections showed up for the pH question just because they mention fermentation.
- Each step saves to a file, so after changing how documents are read I have to rerun both `ingest` and `index`. Changing only the search code needs neither.

### To come back to
- Merge or drop chunks under about 20 words.
- ICH Q9's annex headings (like "I.7 Preliminary Hazard Analysis") aren't recognised.
- Some wrapped table-of-contents lines still get picked up as headings.
