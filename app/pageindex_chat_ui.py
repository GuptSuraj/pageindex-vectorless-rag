"""
Streamlit chat UI for PageIndex document QA.

Run with:
    streamlit run app/pageindex_chat_ui.py
"""
import asyncio
import concurrent.futures
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Iterable

import pymupdf
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent.parent))

from agents import Agent, Runner, function_tool, set_tracing_disabled
from agents.stream_events import RawResponsesStreamEvent, RunItemStreamEvent
from openai.types.responses import ResponseTextDeltaEvent

from pageindex import PageIndexClient

_APP_DIR = Path(__file__).parent
_REPO_ROOT = _APP_DIR.parent
_EXAMPLES_DOCS_DIR = _REPO_ROOT / "examples" / "documents"
WORKSPACE = Path(os.getenv("PAGEINDEX_WORKSPACE", _REPO_ROOT / "workspace")).expanduser().resolve()
UPLOAD_DIR = WORKSPACE / "uploads"
DEFAULT_PDF_PATH = Path(
    os.getenv(
        "PAGEINDEX_DEFAULT_PDF",
        _EXAMPLES_DOCS_DIR / "attention-residuals.pdf",
    )
).expanduser()

AGENT_SYSTEM_PROMPT = """
You are PageIndex, a document QA assistant.
TOOL USE:
- Call list_documents() first to see which selected documents are available.
- Call get_document(doc_id) to confirm status and page count when needed.
- Call get_document_structure(doc_id) to identify relevant page ranges.
- Call get_page_content(doc_id, pages="5-7") with tight ranges; never fetch the whole document.
- Before each tool call, output one short sentence explaining the reason.
When using multiple documents, compare them explicitly and mention the source document name in the answer.
Answer based only on tool output. Be concise.
"""


def inject_theme():
    st.markdown(
        """
        <style>
        :root {
            --pi-bg: #f5f7fb;
            --pi-panel: #ffffff;
            --pi-panel-soft: #f9fbfd;
            --pi-border: #d9e0ea;
            --pi-border-strong: #b9c5d5;
            --pi-text: #182230;
            --pi-muted: #667085;
            --pi-accent: #23637f;
            --pi-accent-strong: #174a61;
            --pi-warn: #a75519;
            --pi-shadow: 0 14px 40px rgba(16, 24, 40, 0.08);
        }

        .stApp {
            background: var(--pi-bg);
            color: var(--pi-text);
        }

        header[data-testid="stHeader"] {
            background: transparent;
        }

        .block-container {
            max-width: 1280px;
            padding-top: 2rem;
            padding-bottom: 8rem;
        }

        section[data-testid="stSidebar"] {
            background: var(--pi-panel);
            border-right: 1px solid var(--pi-border);
        }

        section[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
            padding-top: 1.5rem;
        }

        .pi-app-header {
            border-bottom: 1px solid var(--pi-border);
            margin-bottom: 1.25rem;
            padding-bottom: 1rem;
        }

        .pi-kicker {
            color: var(--pi-accent);
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0;
            margin-bottom: 0.25rem;
            text-transform: uppercase;
        }

        .pi-app-header h1 {
            color: var(--pi-text);
            font-size: 2.25rem;
            font-weight: 750;
            letter-spacing: 0;
            line-height: 1.1;
            margin: 0;
        }

        .pi-doc-strip {
            align-items: center;
            background: var(--pi-panel);
            border: 1px solid var(--pi-border);
            border-radius: 8px;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
            display: flex;
            justify-content: space-between;
            gap: 1rem;
            margin: 0.4rem 0 1rem;
            padding: 0.85rem 1rem;
        }

        .pi-doc-name {
            color: var(--pi-text);
            font-size: 1.02rem;
            font-weight: 700;
            line-height: 1.3;
            margin: 0;
        }

        .pi-doc-meta {
            color: var(--pi-muted);
            font-size: 0.86rem;
            line-height: 1.45;
            margin: 0.15rem 0 0;
        }

        div[data-testid="stMetric"] {
            background: var(--pi-panel);
            border: 1px solid var(--pi-border);
            border-radius: 8px;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
            padding: 0.8rem 0.9rem;
        }

        div[data-testid="stMetric"] label,
        div[data-testid="stMetric"] [data-testid="stMetricLabel"] {
            color: var(--pi-muted);
        }

        div[data-testid="stChatMessage"] {
            background: var(--pi-panel);
            border: 1px solid var(--pi-border);
            border-radius: 8px;
            box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
            margin-bottom: 0.75rem;
            padding: 0.9rem 1rem;
        }

        div[data-testid="stChatMessageContent"] p {
            line-height: 1.55;
        }

        div[data-testid="stAlert"] {
            border-radius: 8px;
        }

        .stButton > button {
            border-radius: 8px !important;
            border-color: var(--pi-border-strong) !important;
            font-weight: 650 !important;
        }

        .stButton > button[kind="primary"],
        .stButton > button:hover {
            border-color: var(--pi-accent) !important;
        }

        .stButton > button[kind="primary"] {
            background: var(--pi-accent) !important;
        }

        div[data-testid="stChatInput"] {
            background: linear-gradient(180deg, rgba(245, 247, 251, 0), var(--pi-bg) 28%, var(--pi-bg));
            padding: 1rem 0 1.15rem;
            z-index: 20;
        }

        div[data-testid="stChatInput"] > div {
            background: var(--pi-panel);
            border: 1px solid var(--pi-border-strong);
            border-radius: 8px;
            box-shadow: var(--pi-shadow);
            flex: 1 1 auto !important;
            margin: 0 auto;
            max-width: 940px;
            width: 100% !important;
        }

        div[data-testid="stChatInput"] > div > div,
        div[data-testid="stChatInput"] > div > div > div,
        div[data-testid="stChatInput"] > div > div > div > div {
            flex: 1 1 auto !important;
            width: 100% !important;
        }

        div[data-testid="stChatInput"] > div > div {
            justify-content: flex-start !important;
        }

        div[data-testid="stChatInput"] > div > div > div:first-child {
            flex: 1 1 auto !important;
            min-width: 0 !important;
            width: auto !important;
        }

        div[data-testid="stChatInput"] > div > div > div:not(:first-child):not(:last-child) {
            flex: 0 0 0 !important;
            min-width: 0 !important;
            overflow: hidden !important;
            width: 0 !important;
        }

        div[data-testid="stChatInput"] > div > div > div:last-child {
            flex: 0 0 auto !important;
            min-width: 0 !important;
            width: auto !important;
        }

        div[data-testid="stChatInput"] textarea {
            background: var(--pi-panel) !important;
            border: 0 !important;
            box-shadow: none !important;
            caret-color: var(--pi-accent);
            color: var(--pi-text) !important;
            font-size: 0.98rem !important;
            line-height: 1.45 !important;
            max-height: 9rem !important;
            min-height: 3.15rem !important;
            padding: 0.88rem 3.2rem 0.88rem 1rem !important;
            width: 100% !important;
        }

        div[data-testid="stChatInput"] textarea::placeholder {
            color: #7b8798 !important;
            opacity: 1 !important;
        }

        div[data-testid="stChatInput"]:focus-within > div {
            border-color: var(--pi-accent);
            box-shadow: 0 0 0 3px rgba(35, 99, 127, 0.16), var(--pi-shadow);
        }

        div[data-testid="stChatInput"] button {
            background: var(--pi-accent) !important;
            border-radius: 6px !important;
            color: #ffffff !important;
            height: 2.25rem !important;
            margin-right: 0.45rem !important;
            width: 2.25rem !important;
        }

        div[data-testid="stChatInput"] button:hover {
            background: var(--pi-accent-strong) !important;
        }

        section[data-testid="stSidebar"] div[data-testid="column"]:last-child .stButton {
            display: flex !important;
            justify-content: flex-end !important;
        }

        section[data-testid="stSidebar"] div[data-testid="column"]:last-child .stButton > button,
        section[data-testid="stSidebar"] div[data-testid="column"]:last-child .stButton > button:hover,
        section[data-testid="stSidebar"] div[data-testid="column"]:last-child .stButton > button:focus,
        section[data-testid="stSidebar"] div[data-testid="column"]:last-child .stButton > button:active {
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            color: #c76a2a !important;
            min-width: auto !important;
            width: auto !important;
            height: auto !important;
            padding: 0 !important;
            margin: 0 !important;
            font-size: 1.15rem !important;
            line-height: 1 !important;
            outline: none !important;
        }

        section[data-testid="stSidebar"] div[data-testid="column"]:last-child .stButton > button:hover,
        section[data-testid="stSidebar"] div[data-testid="column"]:last-child .stButton > button:focus {
            color: #9f4f18 !important;
            transform: scale(1.06);
        }

        section[data-testid="stSidebar"] div[data-testid="column"]:last-child .stButton > button p {
            margin: 0 !important;
            line-height: 1 !important;
        }

        @media (max-width: 640px) {
            .block-container {
                padding-left: 1rem;
                padding-right: 1rem;
            }

            .pi-app-header h1 {
                font-size: 1.8rem;
            }

            .pi-doc-strip {
                align-items: flex-start;
                flex-direction: column;
            }

            div[data-testid="stChatInput"] {
                padding-left: 0.75rem;
                padding-right: 0.75rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_client() -> PageIndexClient:
    return PageIndexClient(workspace=WORKSPACE)


def list_available_docs(client: PageIndexClient) -> list[tuple[str, str]]:
    docs = [
        (doc_id, doc.get("doc_name", doc_id))
        for doc_id, doc in client.documents.items()
    ]
    docs.sort(key=lambda item: item[1].lower())
    return docs


def find_existing_doc(client: PageIndexClient, file_path: Path) -> str | None:
    resolved = str(file_path.expanduser().resolve())
    for doc_id, doc in client.documents.items():
        doc_path = doc.get("path")
        if doc_path and str(Path(doc_path).expanduser().resolve()) == resolved:
            return doc_id
    return None


def save_uploaded_file(uploaded_file) -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target = UPLOAD_DIR / uploaded_file.name
    with open(target, "wb") as f:
        shutil.copyfileobj(uploaded_file, f)
    return target


def index_document(client: PageIndexClient, file_path: Path) -> str:
    existing_doc_id = find_existing_doc(client, file_path)
    if existing_doc_id:
        return existing_doc_id
    return client.index(str(file_path))


def format_doc_choice(doc_id: str, label_map: dict[str, str]) -> str:
    return label_map.get(doc_id, doc_id)


def summarize_selected_docs(client: PageIndexClient, doc_ids: Iterable[str]) -> list[dict]:
    summaries = []
    for doc_id in doc_ids:
        meta = json.loads(client.get_document(doc_id))
        summaries.append(
            {
                "doc_id": doc_id,
                "doc_name": meta.get("doc_name", doc_id),
                "doc_description": meta.get("doc_description", ""),
                "page_count": meta.get("page_count"),
                "status": meta.get("status", ""),
            }
        )
    return summaries


def parse_pages(pages: str) -> list[int]:
    result = set()
    for part in str(pages).split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start, end = part.split("-", 1)
            result.update(range(int(start.strip()), int(end.strip()) + 1))
        else:
            result.add(int(part))
    return sorted(result)


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def pick_evidence_snippet(content: str) -> str:
    normalized = normalize_text(content)
    if not normalized:
        return ""
    parts = [part.strip() for part in re.split(r"(?<=[.!?])\s+", normalized) if part.strip()]
    for part in parts:
        if len(part) >= 30:
            return part[:220]
    return normalized[:220]


def find_highlight_rects(page, snippet: str):
    candidates = []
    normalized = normalize_text(snippet)
    if normalized:
        candidates.append(normalized)
        words = normalized.split()
        if len(words) >= 8:
            candidates.append(" ".join(words[:10]))
            candidates.append(" ".join(words[-10:]))
        candidates.extend(part.strip() for part in re.split(r"[.;:]", normalized) if len(part.strip()) >= 12)

    seen = set()
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        rects = page.search_for(candidate)
        if rects:
            return rects
    return []


@st.cache_data(show_spinner=False)
def render_pdf_page_png(pdf_path: str, page_number: int, evidence_text: str = "") -> tuple[bytes, bool]:
    doc = pymupdf.open(pdf_path)
    try:
        safe_page = max(1, min(page_number, doc.page_count))
        page = doc.load_page(safe_page - 1)
        rects = find_highlight_rects(page, evidence_text)
        highlighted = False
        if rects:
            annot = page.add_highlight_annot(rects)
            if annot:
                annot.update()
            highlighted = True
        pix = page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5), alpha=False)
        return pix.tobytes("png"), highlighted
    finally:
        doc.close()


def build_citation(client: PageIndexClient, doc_id: str, page: int | None, evidence_text: str = "") -> dict | None:
    doc = client.documents.get(doc_id)
    if not doc:
        return None
    page_num = page or 1
    return {
        "documentId": doc_id,
        "documentTitle": doc.get("doc_name", doc_id),
        "page": page_num,
        "fileUrl": doc.get("path", ""),
        "evidenceText": evidence_text,
    }


def render_citations(message_idx: int, citations: list[dict]):
    if not citations:
        return
    st.caption("Sources")
    cols = st.columns(len(citations))
    for citation_idx, citation in enumerate(citations):
        label = f"{citation['documentTitle']} · p.{citation['page']}"
        if cols[citation_idx].button(label, key=f"cite-{message_idx}-{citation_idx}", use_container_width=True):
            st.session_state.active_citation = citation
            st.rerun()


def render_pdf_viewer():
    citation = st.session_state.get("active_citation")
    if not citation:
        return

    close_col, title_col = st.columns([1, 6])
    if close_col.button("Close", key="close-pdf-viewer", use_container_width=True):
        st.session_state.active_citation = None
        st.rerun()
    title_col.markdown(f"**{citation['documentTitle']}**")
    st.caption(f"Page {citation['page']}")
    if citation.get("evidenceText"):
        st.caption(f"Matched text: {citation['evidenceText']}")

    file_url = citation.get("fileUrl") or ""
    if not file_url:
        st.error("Source file is not available for this citation.")
        return

    pdf_path = Path(file_url).expanduser()
    if not pdf_path.exists():
        st.error(f"Unable to load source PDF: {pdf_path}")
        return

    try:
        page = citation.get("page") or 1
        page_png, highlighted = render_pdf_page_png(str(pdf_path), page, citation.get("evidenceText", ""))
        st.image(page_png, use_container_width=True)
        if not highlighted and citation.get("evidenceText"):
            st.caption("Exact line highlight was not found on the page, so the cited page is shown without highlight.")
    except Exception as exc:
        st.error(f"Unable to load source PDF page: {exc}")


def query_agent_stream(client: PageIndexClient, doc_ids: list[str], prompt: str, answer_box, tool_box) -> tuple[str, list[dict]]:
    doc_ids = list(doc_ids)

    @function_tool
    def list_documents() -> str:
        """List the currently selected documents available for this question."""
        return json.dumps(summarize_selected_docs(client, doc_ids), ensure_ascii=False)

    @function_tool
    def get_document(doc_id: str) -> str:
        """Get document metadata for one selected document by doc_id."""
        if doc_id not in doc_ids:
            return json.dumps({"error": f"Document {doc_id} is not selected for this chat"})
        return client.get_document(doc_id)

    @function_tool
    def get_document_structure(doc_id: str) -> str:
        """Get the tree structure for one selected document by doc_id."""
        if doc_id not in doc_ids:
            return json.dumps({"error": f"Document {doc_id} is not selected for this chat"})
        return client.get_document_structure(doc_id)

    @function_tool
    def get_page_content(doc_id: str, pages: str) -> str:
        """Get page content for one selected document by doc_id and page range."""
        if doc_id not in doc_ids:
            return json.dumps({"error": f"Document {doc_id} is not selected for this chat"})
        return client.get_page_content(doc_id, pages)

    agent = Agent(
        name="PageIndex",
        instructions=AGENT_SYSTEM_PROMPT,
        tools=[list_documents, get_document, get_document_structure, get_page_content],
        model=client.retrieve_model,
    )

    async def _run():
        streamed_run = Runner.run_streamed(agent, prompt)
        answer_chunks = []
        tool_messages = []
        citations = []
        seen = set()
        async for event in streamed_run.stream_events():
            if isinstance(event, RawResponsesStreamEvent) and isinstance(event.data, ResponseTextDeltaEvent):
                answer_chunks.append(event.data.delta)
                answer_box.markdown("".join(answer_chunks))
            elif isinstance(event, RunItemStreamEvent) and event.item.type == "tool_call_item":
                raw_item = event.item.raw_item
                tool_messages.append(f"`{raw_item.name}`")
                tool_box.caption("Retrieval: " + " -> ".join(tool_messages))
                if raw_item.name == "get_page_content":
                    try:
                        arguments = json.loads(getattr(raw_item, "arguments", "{}"))
                        doc_id = arguments.get("doc_id")
                        page_content = json.loads(client.get_page_content(doc_id, arguments.get("pages", "")))
                        content_by_page = {
                            item.get("page"): item.get("content", "")
                            for item in page_content if isinstance(item, dict)
                        }
                        for page in parse_pages(arguments.get("pages", "")):
                            citation = build_citation(
                                client,
                                doc_id,
                                page,
                                pick_evidence_snippet(content_by_page.get(page, "")),
                            )
                            if not citation:
                                continue
                            key = (citation["documentId"], citation["page"], citation.get("evidenceText", ""))
                            if key in seen:
                                continue
                            seen.add(key)
                            citations.append(citation)
                    except (json.JSONDecodeError, TypeError, ValueError):
                        pass
        final_output = "" if not streamed_run.final_output else str(streamed_run.final_output)
        if final_output:
            answer_box.markdown(final_output)
        return final_output, citations

    try:
        asyncio.get_running_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, _run()).result()
    except RuntimeError:
        return asyncio.run(_run())


def reset_chat():
    st.session_state.messages = []


def delete_document_and_refresh(client: PageIndexClient, doc_id: str):
    client.delete_document(doc_id)
    st.session_state.selected_doc_ids = [
        selected_doc_id
        for selected_doc_id in st.session_state.selected_doc_ids
        if selected_doc_id != doc_id
    ]
    reset_chat()


@st.dialog("Delete document?")
def confirm_delete_dialog(client: PageIndexClient, doc_id: str, label: str):
    st.write(f"Delete `{label}` from the workspace?")
    st.caption("This removes the indexed record and any workspace-managed uploaded file linked only to this document.")
    cancel_col, delete_col = st.columns(2)
    if cancel_col.button("Cancel", use_container_width=True):
        st.session_state.pending_delete_doc_id = None
        st.rerun()
    if delete_col.button("Delete", type="primary", use_container_width=True):
        delete_document_and_refresh(client, doc_id)
        st.session_state.pending_delete_doc_id = None
        st.rerun()


def render_structure(client: PageIndexClient, doc_id: str):
    structure = json.loads(client.get_document_structure(doc_id))
    lines = []

    def _walk(nodes, depth=0):
        for node in nodes:
            title = node.get("title", "")
            pages = []
            if node.get("start_index") is not None:
                pages.append(str(node["start_index"]))
            if node.get("end_index") is not None and node.get("end_index") != node.get("start_index"):
                pages.append(str(node["end_index"]))
            page_text = f" ({'-'.join(pages)})" if pages else ""
            lines.append(f"{'  ' * depth}- {title}{page_text}")
            if node.get("nodes"):
                _walk(node["nodes"], depth + 1)

    _walk(structure)
    st.code("\n".join(lines) if lines else "No structure available.", language="text")


def main():
    set_tracing_disabled(True)
    st.set_page_config(page_title="PageIndex Chat", layout="wide")
    inject_theme()

    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "selected_doc_ids" not in st.session_state:
        st.session_state.selected_doc_ids = []
    if "pending_delete_doc_id" not in st.session_state:
        st.session_state.pending_delete_doc_id = None
    if "active_citation" not in st.session_state:
        st.session_state.active_citation = None

    st.markdown(
        """
        <div class="pi-app-header">
          <div class="pi-kicker">Local document QA</div>
          <h1>PageIndex Chat</h1>
        </div>
        """,
        unsafe_allow_html=True,
    )

    try:
        client = get_client()
    except Exception as exc:
        st.error(f"Failed to initialize PageIndex: {exc}")
        return

    with st.sidebar:
        st.subheader("Documents")
        available_docs = list_available_docs(client)

        if available_docs:
            doc_labels = {doc_id: label for doc_id, label in available_docs}
            valid_selected = [
                doc_id for doc_id in st.session_state.selected_doc_ids
                if doc_id in doc_labels
            ]
            default_doc_ids = valid_selected or [available_docs[0][0]]
            selected_doc_ids = st.multiselect(
                "Choose indexed documents",
                options=[doc_id for doc_id, _ in available_docs],
                default=default_doc_ids,
                format_func=lambda doc_id: format_doc_choice(doc_id, doc_labels),
            )
            if selected_doc_ids != st.session_state.selected_doc_ids:
                st.session_state.selected_doc_ids = selected_doc_ids
                reset_chat()

            for doc_id, label in available_docs:
                name_col, delete_col = st.columns([6, 1])
                name_col.write(label)
                if delete_col.button("X", key=f"delete-{doc_id}", help=f"Delete {label} from workspace"):
                    st.session_state.pending_delete_doc_id = doc_id
                    st.rerun()
        else:
            st.info("No indexed documents found.")

        st.divider()
        st.subheader("Add PDF")
        uploads = st.file_uploader("Upload PDF files", type=["pdf"], accept_multiple_files=True)
        if st.button("Index uploaded PDFs", use_container_width=True, disabled=not uploads):
            new_doc_ids = []
            with st.spinner("Saving and indexing uploaded PDFs..."):
                for upload in uploads:
                    saved_path = save_uploaded_file(upload)
                    new_doc_ids.append(index_document(client, saved_path))
                st.session_state.selected_doc_ids = new_doc_ids
                reset_chat()
            st.rerun()

        pdf_path_input = st.text_area(
            "Local PDF path(s)",
            value=str(DEFAULT_PDF_PATH),
            help="Provide one or more PDF paths separated by new lines.",
            height=96,
        )
        if st.button("Index PDF path(s)", use_container_width=True):
            raw_paths = [line.strip() for line in pdf_path_input.splitlines() if line.strip()]
            missing_paths = [path for path in raw_paths if not Path(path).expanduser().exists()]
            if missing_paths:
                st.error("File not found:\n" + "\n".join(missing_paths))
            else:
                new_doc_ids = []
                with st.spinner("Indexing PDF path(s)..."):
                    for raw_path in raw_paths:
                        file_path = Path(raw_path).expanduser()
                        new_doc_ids.append(index_document(client, file_path))
                    st.session_state.selected_doc_ids = new_doc_ids
                    reset_chat()
                st.rerun()

        if st.button("Clear chat", use_container_width=True):
            reset_chat()
            st.rerun()

    client = get_client()
    selected_doc_ids = st.session_state.selected_doc_ids
    pending_delete_doc_id = st.session_state.pending_delete_doc_id

    if pending_delete_doc_id:
        label_map = {doc_id: label for doc_id, label in list_available_docs(client)}
        if pending_delete_doc_id in label_map:
            confirm_delete_dialog(client, pending_delete_doc_id, label_map[pending_delete_doc_id])
        else:
            st.session_state.pending_delete_doc_id = None

    if not selected_doc_ids:
        st.info("Index or select one or more documents to start chatting.")
        return

    if st.session_state.active_citation:
        chat_col, viewer_col = st.columns([1.4, 1], gap="large")
    else:
        chat_col, viewer_col = st.container(), None

    with chat_col:
        selected_summaries = summarize_selected_docs(client, selected_doc_ids)
        if len(selected_summaries) == 1:
            metadata = selected_summaries[0]
            doc_name = html.escape(metadata.get("doc_name", "Document"))
            description = html.escape(metadata.get("doc_description", "") or "Ready")
            status = html.escape(metadata.get("status", ""))
            st.markdown(
                f"""
                <div class="pi-doc-strip">
                  <div>
                    <p class="pi-doc-name">{doc_name}</p>
                    <p class="pi-doc-meta">{description}</p>
                  </div>
                  <p class="pi-doc-meta">{status}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div class="pi-doc-strip">
                  <div>
                    <p class="pi-doc-name">{len(selected_summaries)} selected documents</p>
                    <p class="pi-doc-meta">Cross-document workspace</p>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        meta_cols = st.columns(3)
        meta_cols[0].metric("Selected Docs", len(selected_summaries))
        meta_cols[1].metric(
            "Total Pages",
            sum(item.get("page_count") or 0 for item in selected_summaries),
        )
        meta_cols[2].metric(
            "Ready",
            sum(1 for item in selected_summaries if item.get("status") == "completed"),
        )

        for message_idx, message in enumerate(st.session_state.messages):
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if message["role"] == "assistant":
                    render_citations(message_idx, message.get("citations", []))

        prompt = st.chat_input("Ask a question")
        if prompt:
            st.session_state.messages.append({"role": "user", "content": prompt})
            with st.chat_message("user"):
                st.markdown(prompt)

            with st.chat_message("assistant"):
                tool_box = st.empty()
                answer_box = st.empty()
                try:
                    with st.spinner("Retrieving answer..."):
                        answer, citations = query_agent_stream(client, selected_doc_ids, prompt, answer_box, tool_box)
                except Exception as exc:
                    answer = f"Error: {exc}"
                    citations = []
                    answer_box.error(answer)
                render_citations(len(st.session_state.messages), citations)

            st.session_state.messages.append({"role": "assistant", "content": answer, "citations": citations})

    if viewer_col:
        with viewer_col:
            render_pdf_viewer()


if __name__ == "__main__":
    main()
