FROM python:3.11-alpine AS runtime

WORKDIR /app

RUN adduser -D appuser

COPY requirements.txt requirements-ui.txt ./
RUN pip install --no-cache-dir -r requirements-ui.txt

COPY app ./app
COPY pageindex ./pageindex
COPY scripts ./scripts
COPY examples ./examples
COPY .env.example ./

RUN mkdir -p /app/workspace && chown -R appuser:appuser /app

USER appuser

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD wget -qO- http://127.0.0.1:8501/_stcore/health || exit 1

CMD ["streamlit", "run", "app/pageindex_chat_ui.py", "--server.address=0.0.0.0", "--server.port=8501"]
