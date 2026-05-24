"""Streamlit UI for the repo-to-architecture mapper.

Run with:
    bash run.sh
or:
    python -m streamlit run app.py
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from analyzer.context import build_context
from analyzer.github import fetch_repo
from analyzer.graph import build_graph, render_graph_html
from analyzer.imports import collect_edges, edge_summary
from analyzer.manifests import discover_manifests
from analyzer.overview import architecture_overview
from analyzer.setup_docs import build_setup_docs

st.set_page_config(page_title="Repo to Architecture Mapper", layout="wide")
st.title("Repo to Architecture Mapper")
st.caption(
    "Paste a public GitHub URL. The app pulls the repo through the GitHub API, "
    "parses dependency manifests and internal imports, and produces an architecture "
    "overview, an interactive dependency graph, and inferred setup docs."
)


@st.cache_data(show_spinner=False)
def _cached_fetch(url: str, token: str | None, max_files: int):
    return fetch_repo(url, token=token, max_source_files=max_files)


with st.sidebar:
    st.header("Inputs")
    url = st.text_input(
        "GitHub repo URL",
        placeholder="https://github.com/owner/repo",
    )
    github_token = st.text_input(
        "GitHub token (optional)",
        type="password",
        help="Bumps the GitHub API rate limit from 60/hour to 5000/hour. "
             "Create one at https://github.com/settings/tokens — no scopes needed for public repos.",
    )
    anthropic_key = st.text_input(
        "Anthropic API key (optional)",
        type="password",
        help="If provided, the Overview tab shows a written summary from Claude. "
             "Without it, you'll see the raw structured facts instead.",
    )
    model = st.selectbox(
        "Claude model",
        ("claude-haiku-4-5-20251001", "claude-sonnet-4-6", "claude-opus-4-7"),
        index=1,
        help="Haiku is fastest and cheapest; Opus is the most thorough.",
    )
    max_files = st.number_input(
        "Max source files to fetch",
        min_value=10,
        max_value=300,
        value=60,
        step=10,
        help="Caps how many source files are pulled for import parsing. "
             "Lower = faster; higher = more complete graph on large repos.",
    )
    depth = st.slider(
        "Graph collapse depth",
        min_value=1,
        max_value=5,
        value=2,
        help="How many path segments to keep when collapsing module names. "
             "1 = very coarse; 5 = granular.",
    )
    run_btn = st.button("Analyze", type="primary", use_container_width=True)
    st.caption("Tokens and keys are kept in your browser session and only sent "
               "with the matching API request. Nothing is logged or stored.")


def _analyze(url: str):
    progress = st.progress(0.0, text="Fetching repo via GitHub API...")
    try:
        fetched = _cached_fetch(url, github_token or None, int(max_files))
    except ValueError as e:
        st.error(str(e))
        return None
    except Exception as e:  # noqa: BLE001
        st.error(f"Could not fetch repo: {type(e).__name__}: {e}")
        return None

    progress.progress(0.4, text="Parsing manifests...")
    manifests = discover_manifests(fetched.files)

    progress.progress(0.55, text="Parsing internal imports...")
    edges_by_lang = collect_edges(fetched.files)
    summary = edge_summary(edges_by_lang)

    progress.progress(0.7, text="Building dependency graphs...")
    graphs: dict[str, Path] = {}
    graph_objs: dict[str, "object"] = {}
    for lang, edges in edges_by_lang.items():
        if not edges:
            continue
        g = build_graph(edges, depth=int(depth))
        if g.number_of_nodes() == 0:
            continue
        tmp = Path(tempfile.NamedTemporaryFile(suffix=".html", delete=False).name)
        render_graph_html(g, tmp)
        graphs[lang] = tmp
        graph_objs[lang] = g

    progress.progress(0.85, text="Building setup docs and context...")
    setup_md = build_setup_docs(fetched.repo, fetched.files, manifests)
    context = build_context(fetched, manifests, summary)

    overview_md = None
    if anthropic_key:
        progress.progress(0.92, text="Asking Claude for the architecture overview...")
        try:
            overview_md = architecture_overview(
                context, api_key=anthropic_key, model=model
            )
        except Exception as e:  # noqa: BLE001
            st.warning(f"Overview generation failed: {e}")

    progress.progress(1.0, text="Done")
    return {
        "fetched": fetched,
        "manifests": manifests,
        "summary": summary,
        "graphs": graphs,
        "graph_objs": graph_objs,
        "setup_md": setup_md,
        "context": context,
        "overview_md": overview_md,
    }


if run_btn and url:
    state = _analyze(url)
    if state:
        st.session_state["last_state"] = state

state = st.session_state.get("last_state")

if not state:
    st.info("Enter a GitHub URL on the left and click **Analyze** to begin.")
    st.stop()

fetched = state["fetched"]
header_bits = [
    f"**{fetched.owner}/{fetched.repo}** (branch: `{fetched.branch}`)",
    f"{len(fetched.files)} files fetched",
]
if fetched.skipped_source_files:
    header_bits.append(f"{fetched.skipped_source_files} source files skipped (raise the cap to include them)")
if fetched.truncated:
    header_bits.append("GitHub truncated the tree — the repo is very large")
st.success(" — ".join(header_bits))

tab_overview, tab_graph, tab_setup, tab_manifests, tab_raw = st.tabs(
    ["Overview", "Dependency graph", "Setup docs", "Manifests", "Raw context"]
)

with tab_overview:
    if state["overview_md"]:
        st.markdown(state["overview_md"])
    else:
        st.info(
            "Add an Anthropic API key in the sidebar to get a written summary. "
            "Showing the structured facts that would be sent to the model:"
        )
        st.code(state["context"], language="markdown")

with tab_graph:
    if not state["graphs"]:
        st.warning(
            "No internal module edges detected. The repo may be small, "
            "single-file, or in a language this app doesn't parse "
            "(it covers Python, JS, TS, Java, and Kotlin)."
        )
    for lang, html_path in state["graphs"].items():
        g = state["graph_objs"][lang]
        st.subheader(f"{lang.title()} module graph")
        c1, c2, c3 = st.columns(3)
        c1.metric("Nodes", g.number_of_nodes())
        c2.metric("Edges", g.number_of_edges())
        c3.metric(
            "Avg out-degree",
            round(sum(d for _, d in g.out_degree()) / max(1, g.number_of_nodes()), 2),
        )
        components.html(html_path.read_text(), height=680, scrolling=True)
        with st.expander(f"Top imported modules ({lang})"):
            for name, count in state["summary"][lang]["top_imported"]:
                st.write(f"- `{name}` — imported {count}x")

with tab_setup:
    st.markdown(state["setup_md"])
    st.download_button(
        "Download SETUP.md",
        data=state["setup_md"],
        file_name=f"{fetched.repo}_SETUP.md",
        mime="text/markdown",
    )

with tab_manifests:
    if not state["manifests"]:
        st.info("No dependency manifests detected.")
    for m in state["manifests"]:
        st.subheader(f"`{m.file}` — {m.ecosystem}")
        c1, c2 = st.columns(2)
        with c1:
            st.write(f"**Dependencies ({len(m.deps)})**")
            if m.deps:
                st.code("\n".join(m.deps), language="text")
        with c2:
            if m.dev_deps:
                st.write(f"**Dev dependencies ({len(m.dev_deps)})**")
                st.code("\n".join(m.dev_deps), language="text")
            if m.scripts:
                st.write("**Scripts**")
                for k, v in m.scripts.items():
                    st.write(f"- `{k}`: `{v}`")

with tab_raw:
    st.caption("The structured facts assembled for the overview. Useful for debugging.")
    st.code(state["context"], language="markdown")
