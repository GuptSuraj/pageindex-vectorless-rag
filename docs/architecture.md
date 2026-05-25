# Architecture

## Components

- `pageindex/`: core indexing and retrieval library
- `app/pageindex_chat_ui.py`: Streamlit UI for document QA
- `scripts/run_pageindex.py`: CLI entrypoint for PDF/Markdown structure generation
- `examples/agentic_demo.py`: terminal demo using the OpenAI Agents SDK
- `workspace/`: runtime document index store used by the app/demo

## Runtime Model

- Documents are indexed locally through `PageIndexClient`
- Indexed metadata and page content are persisted under `workspace/`
- The UI performs agent-guided retrieval over selected documents
- Source citations open the cited PDF page in the side viewer

## Deployment Shape

- Local development uses `docker-compose.yml`
- Container image is built from `app/Dockerfile`
- Production deployment uses `deploy/compose.app.yml`
- Runtime secrets are expected from Vault-rendered env files
