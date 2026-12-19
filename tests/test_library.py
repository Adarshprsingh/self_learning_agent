import os
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from docx import Document
from fastapi.testclient import TestClient

from agent import config, library
from agent.memory import get_store
from server import app


class DocumentTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(
            patch.multiple(config, BASE_DIR=root, NOTES_FILE=root / "notes.txt")
        )
        self.enterContext(patch.dict(os.environ, FOXSAN_MEMORY="local"))
        get_store.cache_clear()
        self.addCleanup(get_store.cache_clear)
        self.client = self.enterContext(TestClient(app, headers={"X-Foxsan": "1"}))

    def test_lifecycle(self):
        for expected in (200, 422):
            response = self.client.post(
                "/api/library?name=birds.md", content=b"Hawks are birds of prey."
            )
            self.assertEqual(response.status_code, expected)
        hit = self.client.post("/api/search", json={"text": "hawks"}).json()[0]
        self.assertEqual(hit["name"], "birds.md")
        self.client.post("/api/chat", json={"text": "/docs hawks"})
        state = self.client.get("/api/state").json()
        self.assertIn("[birds.md, §1]", state["turns"][0]["detail"])
        self.client.delete("/api/library/" + str(state["documents"][0]["id"]))
        self.assertEqual(library.search("hawks"), [])

    def test_formats(self):
        buf = BytesIO()
        doc = Document()
        doc.add_paragraph("Spaced repetition")
        doc.save(buf)
        self.assertEqual(
            library.extract("review.docx", buf.getvalue())[0][1], "Spaced repetition"
        )
        self.assertEqual(
            library.extract("test.html", b"<script>hidden</script><p>visible</p>")[0][
                1
            ],
            "visible",
        )
        for name, raw in [
            ("test.pdf", b"bad"),
            ("bad.exe", b"abc"),
            ("big.txt", b"x" * (library.MAX_BYTES + 1)),
            ("zero.txt", b""),
        ]:
            with self.assertRaises(ValueError):
                library.extract(name, raw)

    def test_vector_and_overlap(self):
        library.ingest("intro.txt", ("river " * 165 + "mountaineering").encode())
        self.assertEqual(library.search("mountaineer")[0]["part"], 2)
        self.assertEqual(library.search("zzzzz"), [])
        self.assertEqual(len(library.extract("a.md", b"word " * 166)), 2)

    def test_larger_corpus(self):
        for index in range(12):
            library.ingest(
                f"lesson{index}.md",
                f"Lesson about planet{index} and orbital motion".encode(),
            )
        hits = library.search("planet11")
        self.assertIn("lesson11.md", [hit["name"] for hit in hits])
