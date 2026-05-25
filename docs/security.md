# Security

## Secrets

- Do not commit real secrets
- `.env.example` contains placeholders only
- Production secrets are expected to come from Vault templates in `deploy/`

## Repository Hygiene

- Generated artifacts such as logs, results, and uploaded workspace files are ignored
- Dependency installation should use pinned files in `requirements.txt` and `requirements-ui.txt`

## Runtime Notes

- The Streamlit app is intended for internal use
- Source PDFs are rendered locally for cited-page preview
- Review access controls before exposing the UI outside trusted networks
