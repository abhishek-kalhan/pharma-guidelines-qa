# Pharma Guidelines Q&A

A question-answering app over FDA and ICH manufacturing guidelines. You ask something like "what has to be documented when a CPP goes out of range?" and it answers from the guidelines, with the section each part of the answer came from.

I picked this because pharma manufacturing is the domain I know best, and finding one rule in a 50-page guideline is slow. It's also my way of learning RAG properly by building it end to end.

Work in progress. Loading and chunking the documents works. Search, answers and the app come next (see the checklist at the bottom).

## Documents

| Document | Covers |
|---|---|
| FDA, *Process Validation: General Principles and Practices* (2011) | The three stages of process validation |
| ICH Q7, *GMP Guide for Active Pharmaceutical Ingredients* | GMP rules for making APIs |
| ICH Q9(R1), *Quality Risk Management* (2023) | Assessing and controlling quality risks |
| ICH Q10, *Pharmaceutical Quality System* | How a quality system is set up, including CAPA |
| SOP-001 to SOP-003 (synthetic) | Deviation investigation, fermentation operating ranges, batch record review |

I wrote the three SOPs myself and they're made up. Guidelines only give principles, so the SOPs add the plant-level detail a real site would have, like time limits and operating ranges. Some questions then need a guideline and an SOP together, which makes for a better test. No real company documents are used anywhere.

## How it works

```
PDFs + SOPs  ->  chunks with source labels  ->  embeddings in Chroma  +  BM25 keyword index
                                                          |
question  ->  hybrid search (both indexes, merged)  ->  top passages  ->  Claude  ->  answer with citations
```

First the documents are split into chunks of up to 600 words (around 800 tokens). A chunk never runs across a section heading, and when a section is long the chunks overlap by one paragraph so an idea doesn't get cut in half. Each chunk keeps its document name, section and page, which is what the citations will use later.

Next I'll embed the chunks and store them in Chroma. Embeddings are good at matching meaning, but they can miss exact terms like "PPQ" or "CAPA", so I'm adding BM25 keyword search too and merging the two result lists with reciprocal rank fusion.

Finally Claude answers using only the passages that came back, and cites them. If the documents don't cover the question, it should say that.

## Running it

You need Python 3.10 or newer.

```bash
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

The guideline PDFs aren't in the repo. Download them into `data/raw/` with these names:

| File name | Source |
|---|---|
| `fda_process_validation_2011.pdf` | [FDA guidance page](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/process-validation-general-principles-and-practices) |
| `ich_q7.pdf`, `ich_q9r1.pdf`, `ich_q10.pdf` | [ICH quality guidelines](https://www.ich.org/page/quality-guidelines) (take the final Step 4 versions) |

Then build the chunks:

```bash
python -m pharma_qa.ingest
```

It writes `data/processed/chunks.jsonl` (one chunk per line) and prints a summary with three random chunks so you can eyeball them. Right now I get 147 chunks, about 294 words each on average.

## Layout

```
pharma_qa/
  ingest.py              loads the PDFs and SOPs and splits them into labelled chunks
data/
  raw/                   guideline PDFs (not in git)
  sops/                  the three synthetic SOPs
  processed/chunks.jsonl the chunks, with doc, section and page
```

## Progress

- [x] Load PDFs and SOPs, chunk them with source info
- [ ] Embed chunks into Chroma
- [ ] BM25 keyword search and hybrid merging
- [ ] Answers with citations, and refusing off-topic questions
- [ ] Streamlit app, deployed
- [ ] Test with 10 questions where I know which section should be cited, then fix what fails

## What I've learned so far

Citations depend completely on the labels. If a chunk knows it came from ICH Q9(R1), section 5.3, page 13, the answer can point there. A bare paragraph can't be cited.

Finding headings in a PDF was harder than I expected. I match heading text with a pattern, which works for most sections, but some sub-headings sit in the same text block as the paragraph under them. Those chunks get the parent section instead (section 3 instead of 3.1). Using font size and bold text would probably fix this, and I may come back to it if the citations feel too broad.

The guidelines and the SOPs answer different kinds of questions. The guidelines say what should happen in principle, and the SOPs say exactly what to do and by when, so the questions that need both are the ones I most want to get right.

## Sources

FDA guidance documents are public U.S. government works. The ICH guidelines are © ICH, downloaded from [ich.org](https://www.ich.org) and credited here; I don't redistribute them. The SOPs are my own synthetic documents.

This is a learning project. It isn't a validated GxP system and the answers aren't regulatory advice.
