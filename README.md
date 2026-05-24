# Repo to Architecture Mapper

Paste in a public GitHub URL, get back an architecture overview, an
interactive dependency graph, and inferred setup docs. Runs locally as a
Streamlit app — no hosting, no signup.

I made this because I kept opening unfamiliar repos and wanting a fast way
to get my bearings without scrolling through fifty files. It's not a deep
static analyzer; it's a quick sketch.

## What you need

- Python 3.9 or newer
- The packages in `requirements.txt`
- Optional: a GitHub personal access token. Without one you get 60 requests
  per hour against the GitHub API, which is fine for a few repos; with one
  you get 5,000. Make one at https://github.com/settings/tokens — no scopes
  are required for public repos.
- Optional: an Anthropic API key. With it, the Overview tab shows a written
  summary from Claude. Without it, the Overview tab shows the same
  structured facts that would have been sent to the model.

## Install and run

```bash
pip install -r requirements.txt
bash run.sh
```

Then open <http://localhost:8503>.

To use a different port, set `PORT`:

```bash
PORT=8504 bash run.sh
```

On Windows or anywhere bash isn't handy, run Streamlit directly:

```bash
python -m streamlit run app.py
```

## How to use it

1. Paste a GitHub URL into the sidebar.
2. Optionally drop in a GitHub token, an Anthropic API key, or both.
3. Pick a Claude model (Haiku is fastest and cheapest; Opus is the most
   thorough; Sonnet is the default).
4. Tweak the graph collapse depth (how coarse the module graph is) and the
   max source files cap (how many files to pull for import parsing).
5. Hit Analyze.

You'll see five tabs:

- **Overview** — a written architecture summary if you've supplied an
  Anthropic key, otherwise the structured-facts blob.
- **Dependency graph** — one interactive graph per language detected.
  Hover any node for its in/out import counts.
- **Setup docs** — install, build, and run commands inferred from the
  manifests, plus any "Setup" or "Getting Started" sections pulled from
  the repo's own README. Downloadable as `SETUP.md`.
- **Manifests** — every dependency manifest found, with its dependencies
  and (for `package.json`) scripts.
- **Raw context** — the exact structured-facts blob used for the overview,
  in case you want to see what the model gets.

Tokens and API keys are kept in your Streamlit session and only sent with
the matching API request. Nothing is logged or written to disk.

## How it works

- The repo's file tree is fetched through the GitHub REST API. There's no
  `git clone` and no subprocess, so you don't need `git` installed.
- Dependency manifests, the README, and a capped sample of source files
  (default 60) are pulled in parallel via the raw GitHub CDN.
- Manifests are parsed for Python, JavaScript / TypeScript, Java / Kotlin,
  Go, Rust, and Ruby.
- Internal imports are parsed for Python (using the `ast` module),
  JavaScript / TypeScript (regex on `import` and `require` calls), and
  Java / Kotlin (`package` and `import` lines). A directed module graph
  is built with `networkx` and rendered as interactive HTML with `pyvis`.
- If you've supplied an Anthropic key, the structured facts are sent to
  the Claude API for the written overview. The key never leaves the
  request that needs it.

## What it doesn't do

- Internal-import parsing only covers Python, JS / TS, Java, and Kotlin.
  Go, Rust, and Ruby get manifest parsing but no module graph.
- JS / TS path resolution is relative-only — `tsconfig` path aliases and
  webpack / vite resolvers are ignored.
- Java edges are grouped at the package level, not the class level.
- Source-file fetching is capped (default 60). Large monorepos will be
  partial — raise the cap, or analyze a smaller sub-path if you can.
- Very large repos may hit GitHub's tree-truncation limit. The app will
  tell you when that happens; results are best-effort in that case.

If you need real static analysis, reach for a language-specific tool
(`pylint`, `madge`, `jdeps`, and so on). This is meant to be a fast first
look, not a complete picture.

## Layout

```
.
├── app.py              Streamlit UI
├── run.sh              Launcher
├── requirements.txt
├── analyzer/
│   ├── github.py       Fetches the repo via the GitHub API
│   ├── manifests.py    Multi-ecosystem manifest parsing
│   ├── imports.py      Internal-import graph (Python / JS / TS / Java / Kotlin)
│   ├── graph.py        networkx graph + pyvis HTML rendering
│   ├── overview.py     Architecture summary via the Anthropic API
│   ├── setup_docs.py   Setup doc generation from manifests + README
│   └── context.py      Structured-facts builder used for the overview
```

## License

MIT. See [LICENSE](LICENSE).
