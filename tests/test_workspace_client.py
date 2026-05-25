import json
import tempfile
import unittest
from pathlib import Path

from pageindex.client import META_INDEX, PageIndexClient


class PageIndexClientWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.workspace = Path(self._tmpdir.name)

    def tearDown(self):
        self._tmpdir.cleanup()

    def _client(self) -> PageIndexClient:
        return PageIndexClient(workspace=self.workspace)

    def _seed_pdf_doc(self, client: PageIndexClient, doc_id: str, source_path: Path):
        client.documents[doc_id] = {
            "id": doc_id,
            "type": "pdf",
            "path": str(source_path),
            "doc_name": source_path.name,
            "doc_description": "seed doc",
            "page_count": 2,
            "structure": [
                {
                    "title": "Section A",
                    "node_id": "0001",
                    "start_index": 1,
                    "end_index": 2,
                    "text": "full text",
                    "nodes": [],
                }
            ],
            "pages": [
                {"page": 1, "content": "page one"},
                {"page": 2, "content": "page two"},
            ],
        }
        client._save_doc(doc_id)

    def test_save_and_reload_workspace_document(self):
        source_path = self.workspace / "uploads" / "doc.pdf"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        source_path.write_text("placeholder", encoding="utf-8")

        client = self._client()
        self._seed_pdf_doc(client, "doc-1", source_path)

        reloaded = self._client()
        self.assertIn("doc-1", reloaded.documents)

        meta = json.loads(reloaded.get_document("doc-1"))
        self.assertEqual(meta["doc_name"], "doc.pdf")
        self.assertEqual(meta["page_count"], 2)

        structure = json.loads(reloaded.get_document_structure("doc-1"))
        self.assertEqual(structure[0]["title"], "Section A")
        self.assertNotIn("text", structure[0])

    def test_delete_document_removes_workspace_artifacts_and_managed_upload(self):
        source_path = self.workspace / "uploads" / "doc.pdf"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        source_path.write_text("placeholder", encoding="utf-8")

        client = self._client()
        self._seed_pdf_doc(client, "doc-1", source_path)

        self.assertTrue(client.delete_document("doc-1"))
        self.assertFalse((self.workspace / "doc-1.json").exists())
        self.assertFalse(source_path.exists())

        meta_path = self.workspace / META_INDEX
        with meta_path.open("r", encoding="utf-8") as f:
            meta = json.load(f)
        self.assertNotIn("doc-1", meta)

    def test_delete_document_keeps_external_source_file(self):
        external_dir = self.workspace.parent / "external"
        external_dir.mkdir(parents=True, exist_ok=True)
        source_path = external_dir / "doc.pdf"
        source_path.write_text("placeholder", encoding="utf-8")

        client = self._client()
        self._seed_pdf_doc(client, "doc-1", source_path)

        client.delete_document("doc-1")
        self.assertTrue(source_path.exists())

    def test_delete_document_preserves_shared_managed_upload_until_last_reference(self):
        source_path = self.workspace / "uploads" / "shared.pdf"
        source_path.parent.mkdir(parents=True, exist_ok=True)
        source_path.write_text("placeholder", encoding="utf-8")

        client = self._client()
        self._seed_pdf_doc(client, "doc-1", source_path)
        self._seed_pdf_doc(client, "doc-2", source_path)

        client.delete_document("doc-1")
        self.assertTrue(source_path.exists())

        client.delete_document("doc-2")
        self.assertFalse(source_path.exists())


if __name__ == "__main__":
    unittest.main()
