# PageIndex

Vectorless, reasoning-based retrieval for long documents.

PageIndex builds a hierarchical structure from PDFs or Markdown files and lets an
LLM reason over that structure before reading only the most relevant pages. The
project includes a Python library, a CLI, an agentic terminal demo, and a
Streamlit chat UI for local document QA.

## Why PageIndex?

Traditional RAG pipelines often split documents into chunks, embed those chunks,
and retrieve by vector similarity. That works for many cases, but long technical,
financial, legal, and operational documents often need structure-aware reasoning:
the answer may depend on sections, page ranges, document hierarchy, and source
traceability.

PageIndex is designed around that workflow:

- No vector database required.
- No artificial chunking step.
- Hierarchical tree index for each document.
- Agent-guided retrieval over selected documents.
- Page-level citations with source PDF preview in the local UI.
- PDF and Markdown indexing support.

## Repository Layout

```text
pageindex/      Core indexing and retrieval library
app/            Streamlit document chat application
scripts/        CLI entrypoints
examples/       Demo scripts and sample documents
cookbook/       Notebook examples
docs/           Architecture, runbook, and security notes
deploy/         Deployment assets
ci/             CI pipeline definition
tests/          Regression tests
workspace/      Local runtime index store
```

## Requirements

- Python 3.11 or newer recommended
- An OpenAI-compatible API key supported by LiteLLM
- Optional: Docker, if you want to run the app in a container

## Quick Start

Create an environment and install the UI dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install --upgrade -r requirements-ui.txt
```

Create your local environment file:

```bash
cp .env.example .env
```

Edit `.env` and set your key:

```bash
OPENAI_API_KEY=your_openai_key_here
```

Run the local chat UI:

```bash
streamlit run app/pageindex_chat_ui.py
```

Open the app at:

```text
http://localhost:8501
```

## Chat UI

The Streamlit app lets you:

- Upload one or more PDFs.
- Index local PDF paths.
- Select one or more indexed documents from `workspace/`.
- Ask follow-up questions across the selected documents.
- Inspect cited source pages in the side PDF viewer.
- Delete indexed documents from the workspace.

Run it with:

```bash
streamlit run app/pageindex_chat_ui.py
```

## CLI Usage

Install the core dependencies:

```bash
pip install --upgrade -r requirements.txt
```

Generate a tree structure from a PDF:

```bash
python3 scripts/run_pageindex.py --pdf_path /path/to/document.pdf
```

Generate a tree structure from Markdown:

```bash
python3 scripts/run_pageindex.py --md_path /path/to/document.md
```

Output files are written to `results/`.

Useful CLI options:

```text
--model                  LLM model override
--toc-check-pages        Pages to scan for table of contents
--max-pages-per-node     Maximum pages in each tree node
--max-tokens-per-node    Maximum tokens in each tree node
--if-add-node-id         Add stable node IDs
--if-add-node-summary    Add node summaries
--if-add-doc-description Add document description
--if-add-node-text       Include node text in the output
```

## Agentic Demo

The terminal demo indexes a sample PDF, prints the generated tree, and asks a
question using the OpenAI Agents SDK.

```bash
pip install --upgrade -r requirements-ui.txt
python3 examples/agentic_demo.py
```

You can override the demo inputs with environment variables:

```bash
PAGEINDEX_DEMO_PDF=/path/to/document.pdf
PAGEINDEX_WORKSPACE=./workspace
```

## Docker

Run the chat UI with Docker Compose:

```bash
cp .env.example .env
# Edit .env and set OPENAI_API_KEY
docker compose up --build
```

The app will be available at:

```text
http://localhost:8501
```

## Configuration

Default indexing settings live in `pageindex/config.yaml`.

Common settings:

```yaml
model: "gpt-5-mini"
retrieve_model: "gpt-5-mini"
toc_check_page_num: 20
max_page_num_each_node: 10
max_token_num_each_node: 20000
if_add_node_id: "yes"
if_add_node_summary: "yes"
if_add_doc_description: "no"
if_add_node_text: "no"
```

Environment variables:

```text
OPENAI_API_KEY          LLM provider API key
PAGEINDEX_WORKSPACE    Runtime workspace directory
PAGEINDEX_DEFAULT_PDF  Default PDF path shown in the UI
PAGEINDEX_DEMO_PDF     Default PDF used by the terminal demo
```

The project uses LiteLLM, so you can configure other supported providers by
using their provider-specific environment variables and model names.

## Tests

Run the regression suite:

```bash
python3 -m unittest discover -s tests
```

## Security Notes

- Do not commit `.env` or real API keys.
- `.env.example` contains placeholders only.
- Runtime indexes and uploads live under `workspace/`.
- The Streamlit app is intended for local or trusted-network use.
- Review authentication, authorization, and file-access rules before exposing
  the UI publicly.

More details are available in:

- `docs/architecture.md`
- `docs/runbook.md`
- `docs/security.md`

## Troubleshooting

If the UI starts but no documents appear, index a PDF from the sidebar or set
`PAGEINDEX_WORKSPACE` to the workspace you want to use.

If a document fails to index, confirm that the PDF path exists and that your LLM
API key is available in `.env`.

If citations open without highlights, PageIndex still shows the cited page; the
exact text span may not have matched the PDF renderer output.

## License

See `LICENSE`.
