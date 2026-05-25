# Runbook

## Local Development

1. Create and activate a virtual environment
2. Install dependencies with `pip install -r requirements-ui.txt`
3. Copy `.env.example` to `.env` and set `OPENAI_API_KEY`
4. Run `streamlit run app/pageindex_chat_ui.py`

## Local Docker

1. Ensure Docker is running
2. Populate `.env`
3. Run `docker compose up --build`

## Common Operations

- Index documents from the UI sidebar
- Delete indexed documents from the sidebar `×` action
- Generate standalone structure JSON with `python3 scripts/run_pageindex.py --pdf_path <file>`

## Recovery

- If workspace metadata becomes inconsistent, remove stale files from `workspace/`
- Re-index affected PDFs from the UI
