"""Pharma Guidelines Q&A: the Streamlit app.

Ask a question, get an answer written only from the guideline documents,
with the exact sentences it came from.

    streamlit run app.py
"""

import html
import os
import re
import time

# Set before the search libraries load: stops the tokenizer from starting its own
# worker threads, which can freeze when Streamlit runs the search in its own thread.
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import anthropic
import streamlit as st

from pharma_qa.answer import answer
from pharma_qa.embeddings import get_collection
from pharma_qa.hybrid import hybrid_search
from pharma_qa.index import main as build_index

st.set_page_config(page_title="Pharma Guidelines Q&A", page_icon="📘", layout="centered")

GITHUB = "https://github.com/abhishek-kalhan/pharma-guidelines-qa"

# Friendly names for the document ids stored with each chunk.
DOC_NAMES = {
    "fda_process_validation_2011": "FDA Process Validation (2011)",
    "ich_q7": "ICH Q7, GMP for APIs",
    "ich_q9r1": "ICH Q9(R1), Quality Risk Management",
    "ich_q10": "ICH Q10, Pharmaceutical Quality System",
    "sop_deviation_investigation": "SOP-001 Deviation Investigation (synthetic)",
    "sop_fermentation_operating_ranges": "SOP-002 Fermentation Operating Ranges (synthetic)",
    "sop_batch_record_review": "SOP-003 Batch Record Review (synthetic)",
}

EXAMPLES = [
    "What must be documented when a CPP goes out of range?",
    "What are the stages of process validation?",
    "What does the CAPA system need to include?",
    "What is the capital of France?",
]

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Serif:ital,wght@0,400;0,600;1,400&display=swap');

.block-container { padding-top: 2.5rem; max-width: 760px; }

/* Document control header, like the top of a controlled SOP */
.doc-control { border: 1px solid #1B2430; margin-bottom: 1.75rem; }
.doc-control .title-row { padding: 1rem 1.1rem 0.9rem; border-bottom: 1px solid #1B2430; }
.doc-control h1 { font-size: 1.85rem; font-weight: 600; margin: 0; padding: 0; letter-spacing: -0.01em; line-height: 1.2; }
.doc-control .scope { margin: 0.35rem 0 0; color: #4A5563; font-size: 0.95rem; }
.doc-control .grid { display: grid; grid-template-columns: 1fr 1fr; }
.doc-control .cell { padding: 0.7rem 1.1rem; font-size: 0.88rem; line-height: 1.5; }
.doc-control .cell + .cell { border-left: 1px solid #D6DBE1; }
.doc-control .label { color: #6B7684; display: block; font-size: 0.78rem; margin-bottom: 0.15rem; }
.doc-control .status { color: #8A4B14; }
@media (max-width: 600px) {
  .doc-control .grid { grid-template-columns: 1fr; }
  .doc-control .cell + .cell { border-left: none; border-top: 1px solid #D6DBE1; }
}

/* Section headings with a ruled line */
.section-head { font-size: 1.05rem; font-weight: 600; border-bottom: 1px solid #D6DBE1;
                padding-bottom: 0.35rem; margin: 1.8rem 0 0.9rem; }
.try-label { color: #6B7684; font-size: 0.85rem; margin: 0 0 0.4rem; }

/* Example question buttons: quiet, left-aligned */
.st-key-examples button { justify-content: flex-start; min-height: 2.6rem; height: 100%;
                          background: transparent; padding: 0.45rem 0.8rem; }
.st-key-examples button * { white-space: normal !important; text-align: left !important;
                            justify-content: flex-start !important; overflow: visible !important;
                            text-overflow: clip !important; }
.st-key-examples button p { font-size: 0.86rem; line-height: 1.4; }

/* The answer reads like manual text */
.st-key-answer p, .st-key-answer li { font-family: 'IBM Plex Serif', Georgia, serif;
                                     font-size: 1.04rem; line-height: 1.65; }
.st-key-answer ul { margin-top: 0.2rem; }
.cite { display: inline-block; min-width: 1.25em; padding: 0 0.3em; margin-left: 0.15em;
        font-family: 'IBM Plex Sans', sans-serif; font-size: 0.72em; font-weight: 600;
        line-height: 1.5; text-align: center; vertical-align: 0.35em;
        color: #234A7A; background: #E6EDF6; border-radius: 3px; }

/* Quoted sentences and full passages inside a source */
.quote { border-left: 3px solid #234A7A; margin: 0.2rem 0 0.9rem; padding: 0.15rem 0 0.15rem 0.85rem;
         font-family: 'IBM Plex Serif', Georgia, serif; font-size: 0.97rem; line-height: 1.6; }
.passage-label { color: #6B7684; font-size: 0.8rem; margin: 0.4rem 0 0.3rem; }
.passage { white-space: pre-wrap; font-size: 0.88rem; line-height: 1.6; color: #39434F;
           background: #F3F5F7; padding: 0.75rem 0.9rem; border-radius: 3px; }

/* Nothing found */
.not-found { border: 1px solid #D6DBE1; border-left: 3px solid #8A4B14; padding: 0.85rem 1rem;
             background: #FFFFFF; margin-bottom: 1rem; }
.not-found b { display: block; margin-bottom: 0.2rem; }
.not-found span { color: #4A5563; font-size: 0.92rem; }

/* Search record table */
.search-table { width: 100%; border-collapse: collapse; font-size: 0.85rem; margin-top: 0.4rem; }
.search-table th { text-align: left; font-weight: 500; color: #6B7684; font-size: 0.78rem;
                   border-bottom: 1px solid #1B2430; padding: 0.35rem 0.5rem; }
.search-table td { border-bottom: 1px solid #E3E7EB; padding: 0.5rem; vertical-align: top; }
.search-table td.num { text-align: center; width: 4.2rem; }
.search-table td span { color: #6B7684; display: block; }
.search-table tr.cited td:first-child { box-shadow: inset 3px 0 0 #234A7A; }

.footer { color: #6B7684; font-size: 0.8rem; margin-top: 2.2rem; padding-top: 0.7rem;
          border-top: 1px solid #D6DBE1; display: flex; flex-wrap: wrap; gap: 0.4rem 1.4rem; }
.footer a { color: #234A7A; }
</style>
"""


def doc_name(doc: str) -> str:
    return DOC_NAMES.get(doc, doc)


def location(hit: dict) -> str:
    return f"{hit['section']}, page {hit['page']}" if hit["page"] else hit["section"]


def answer_html(text: str) -> str:
    """Escape the answer, then turn [1] markers into small styled labels."""
    safe = html.escape(text, quote=False)
    return re.sub(r"\[(\d+)\]", r'<span class="cite">\1</span>', safe)


def clean_passage(text: str) -> str:
    return html.escape(text.replace("**", ""), quote=False)


def use_example(question: str) -> None:
    st.session_state.question = question
    st.session_state.pending = True


def ask(question: str) -> None:
    start = time.perf_counter()
    try:
        result = answer(question)
    except anthropic.AuthenticationError:
        st.session_state.error = "The API key was rejected. Check ANTHROPIC_API_KEY."
        return
    except anthropic.APIError as err:
        st.session_state.error = f"Claude could not answer right now ({err.__class__.__name__}). Try again in a moment."
        return
    except anthropic.AnthropicError:
        st.session_state.error = "ANTHROPIC_API_KEY is not set. Add it to .env (or to Streamlit secrets when deployed)."
        return
    result["seconds"] = time.perf_counter() - start
    st.session_state.result = result


# ---------- Header ----------
st.markdown(CSS, unsafe_allow_html=True)
st.markdown(
    """
<div class="doc-control">
  <div class="title-row">
    <h1>Pharma Guidelines Q&amp;A</h1>
    <p class="scope">Ask a question about process validation and pharmaceutical quality.
    Answers come only from the documents below, with the exact sentences they are based on.</p>
  </div>
  <div class="grid">
    <div class="cell"><span class="label">Source documents</span>
      FDA Process Validation (2011), ICH Q7, ICH Q9(R1), ICH Q10,
      and three synthetic SOPs written for this demo</div>
    <div class="cell"><span class="label">Status</span>
      <span class="status">Demo project. Not for real GMP decisions.</span></div>
  </div>
</div>
""",
    unsafe_allow_html=True,
)

# Load the embedding model, Chroma and the BM25 index once, before anyone asks.
# st.cache_resource runs this a single time and makes other sessions wait for it,
# so two clicks can't load the models twice at the same time.
@st.cache_resource(show_spinner="Loading the search models (first time only)...")
def warm_up() -> bool:
    # On Streamlit Cloud the Chroma folder is not in git, so the first start builds it
    # from data/processed/chunks.jsonl (147 chunks, well under a minute).
    if get_collection().count() == 0:
        build_index()
    hybrid_search("process validation", k=1)
    return True


warm_up()

# ---------- Question ----------
st.session_state.setdefault("question", "")

st.markdown('<p class="try-label">Try a question</p>', unsafe_allow_html=True)
with st.container(key="examples"):
    cols = st.columns(2)
    for i, example in enumerate(EXAMPLES):
        cols[i % 2].button(example, key=f"ex{i}", on_click=use_example, args=(example,),
                           use_container_width=True)

with st.form("ask", border=False):
    q_col, b_col = st.columns([5, 1], vertical_alignment="bottom")
    q_col.text_input("Your question", key="question",
                     placeholder="For example: what is PPQ?")
    submitted = b_col.form_submit_button("Ask", type="primary", use_container_width=True)

if submitted or st.session_state.pop("pending", False):
    st.session_state.pop("error", None)
    st.session_state.pop("result", None)
    question = st.session_state.question.strip()
    if question:
        with st.spinner("Searching the documents and asking Claude..."):
            ask(question)

if "error" in st.session_state:
    st.error(st.session_state.error)

# ---------- Answer ----------
result = st.session_state.get("result")
if result:
    st.markdown('<div class="section-head">Answer</div>', unsafe_allow_html=True)
    if result["found"]:
        with st.container(key="answer"):
            st.markdown(answer_html(result["answer"]), unsafe_allow_html=True)

        st.markdown('<div class="section-head">Sources</div>', unsafe_allow_html=True)
        for source in result["sources"]:
            hit = result["chunks"][source["chunk_index"]]
            with st.expander(f"[{source['n']}]  {doc_name(hit['doc'])}  |  {location(hit)}"):
                for quote in source["quotes"]:
                    st.markdown(f'<div class="quote">{html.escape(quote)}</div>', unsafe_allow_html=True)
                st.markdown('<p class="passage-label">Full passage</p>', unsafe_allow_html=True)
                st.markdown(f'<div class="passage">{clean_passage(hit["text"])}</div>',
                            unsafe_allow_html=True)
    else:
        st.markdown(
            '<div class="not-found"><b>Not in the documents</b>'
            "<span>None of the passages the search found answer this question, so no answer was "
            "given. Try rephrasing, or ask about process validation, quality risk management, "
            "CAPA, deviations or batch record review.</span></div>",
            unsafe_allow_html=True,
        )

    with st.expander("What the search found"):
        st.caption("The 5 passages Claude was given, in hybrid search order "
                   "(vector search and keyword search, merged with reciprocal rank fusion).")
        cited = {s["chunk_index"] for s in result["sources"]}
        rows = ""
        for i, hit in enumerate(result["chunks"]):
            row_class = ' class="cited"' if i in cited else ""
            rows += (
                f'<tr{row_class}><td class="num">{i + 1}</td>'
                f'<td>{html.escape(doc_name(hit["doc"]))}<span>{html.escape(location(hit))}</span></td>'
                f'<td class="num">{hit.get("vector_rank") or "-"}</td>'
                f'<td class="num">{hit.get("keyword_rank") or "-"}</td>'
                f'<td class="num">{"Yes" if i in cited else ""}</td></tr>'
            )
        st.markdown(
            '<table class="search-table"><thead><tr><th>Rank</th><th>Passage</th>'
            "<th>Vector rank</th><th>Keyword rank</th><th>Cited</th></tr></thead>"
            f"<tbody>{rows}</tbody></table>",
            unsafe_allow_html=True,
        )

    tokens = result["tokens"]["input"] + result["tokens"]["output"]
    st.markdown(
        f'<div class="footer"><span>{tokens:,} tokens</span>'
        f'<span>{result["seconds"]:.1f} seconds</span>'
        f'<span>Built by Abhishek Kalhan</span>'
        f'<a href="{GITHUB}" target="_blank">Code on GitHub</a></div>',
        unsafe_allow_html=True,
    )
