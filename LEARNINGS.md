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

## Dec 5: keyword search (BM25) and hybrid search

- BM25 doesn't use embeddings or a vector database. It's a word index, like the one at the back of a book: which chunks contain which words, how often, and how rare each word is. For 147 chunks I just build it in memory from chunks.jsonl when the app starts.
- Rare words count much more than common ones, so a code like "PPQ" is a strong signal and "process" barely matters. That's the part embeddings are weak at.
- Exact word matching needs some help. I drop filler words like "what" and "must", and stem the rest so "documented" and "documentation" both become "document". The question and the chunks have to go through the same steps or they never match.
- I can't add the two scores together because they're on different scales. Reciprocal rank fusion uses ranks instead: each chunk gets 1/(60 + rank) from each list, and chunks found by both searches end up on top.
- "What is PPQ?": vector already had the right section first, but its 5th result was noise (a table row from the Q10 annex). In the hybrid list all 5 results were about PPQ, because the noise was only found by one search.
- The CPP question from yesterday was the real test. Neither search had "6. Documentation Required" in its top 5, but both had it in their top 20, and hybrid put it at #4. Two methods agreeing counted for more than one method ranking a chunk high.
- #4 is better than missing, but not great. A reranker, which reads the question and each chunk together and re-sorts the top results, is the usual next step.

### To come back to
- Try a reranker on the top 20 hybrid results.

## Dec 6: tried a reranker

- A reranker (cross-encoder) reads the question and one chunk together and gives one score. It's slower than vector or BM25 search, so it only re-scores the top 20 hybrid results, and I keep the best 5.
- I tried two models: cross-encoder/ms-marco-MiniLM-L-6-v2 (small) and BAAI/bge-reranker-base (bigger).
- I measured where the right section landed for 4 questions. Hybrid alone: #4, #1, #2, #1. Big reranker: below #5, #1, #4, #2. It never beat hybrid.
- Stage 2 was the clearest miss. The reranker pulled "Stage 3" up from #18 to #2, because the two sections use almost the same words.
- Likely reasons: hybrid was already close to right, the reranker only reads 512 tokens so long chunks get cut off, and both models were trained on general web search, not pharma documents.
- Decision: keep hybrid search for the answers. A reranker is not automatically better, so measure first.

### To come back to
- Try the reranker again if I make chunks smaller (under 512 tokens).

## Dec 6: answers with citations

- Claude's Citations feature: I send each of the 5 chunks as its own "document" with citations turned on. Claude's reply comes back in pieces, and each piece lists the exact sentence and document it came from. I don't ask Claude to write citations itself, the API tracks them, so the quotes are always real text from my chunks.
- The document title (doc | section | page) is what comes back with each citation, so that's what I show as the source.
- System prompt rules: answer only from the documents, and if the answer isn't there, reply with one exact sentence. Keeping that sentence in one constant means the prompt and my check use the same words.
- I only trust an answer as "found" if it has at least one citation and isn't the refusal sentence.
- The CPP question got all 10 items from SOP-001 "6. Documentation Required", nothing added. Both off-topic questions (capital of France, sourdough) got the refusal, 14 output tokens each.
- Citations split plain text into sentences. My SOP list is one long sentence separated by semicolons, so every item cites the same quote.
- Tokens: about 2,600 in and 570 out for a real answer. Most of the input is the 5 chunks.
