"""API tests. Run from the project root:  python -m unittest discover -s tests -v"""
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Use a throwaway DB so tests never touch the real notes.db
_tmp = tempfile.mkdtemp()
os.environ["QUICKNOTE_DB"] = os.path.join(_tmp, "test.db")

import database  # noqa: E402
from app import app  # noqa: E402


class QuickNoteAPITests(unittest.TestCase):
    def setUp(self):
        if os.path.exists(database.DB_PATH):
            os.remove(database.DB_PATH)
        database.init_db()
        self.c = app.test_client()

    def post(self, text):
        return self.c.post("/notes", json={"text": text})

    def test_homepage(self):
        r = self.c.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"What's on your mind today?", r.data)

    def test_create_and_get(self):
        r = self.post("  hello world  ")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["data"]["text"], "hello world")  # trimmed
        notes = self.c.get("/notes").get_json()["data"]
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0]["text"], "hello world")

    def test_newest_first(self):
        for t in ("first", "second", "third"):
            self.post(t)
            time.sleep(0.01)
        texts = [n["text"] for n in self.c.get("/notes").get_json()["data"]]
        self.assertEqual(texts, ["third", "second", "first"])

    def test_rejects_empty_and_whitespace(self):
        for bad in ("", "   ", "\n\t  \n"):
            r = self.post(bad)
            self.assertEqual(r.status_code, 400, repr(bad))
            self.assertFalse(r.get_json()["success"])
        self.assertEqual(self.c.get("/notes").get_json()["count"], 0)

    def test_rejects_bad_payloads(self):
        self.assertEqual(self.c.post("/notes", data="not json", content_type="application/json").status_code, 400)
        self.assertEqual(self.c.post("/notes", data="{bad", content_type="application/json").status_code, 400)
        self.assertEqual(self.c.post("/notes", json={}).status_code, 400)
        self.assertEqual(self.c.post("/notes", json={"text": 123}).status_code, 400)
        self.assertEqual(self.c.post("/notes", json=["x"]).status_code, 400)
        self.assertEqual(self.post("x" * 5001).status_code, 400)

    def test_delete(self):
        nid = self.post("bye").get_json()["data"]["id"]
        self.assertEqual(self.c.delete(f"/notes/{nid}").status_code, 200)
        self.assertEqual(self.c.get("/notes").get_json()["count"], 0)
        self.assertEqual(self.c.delete(f"/notes/{nid}").status_code, 404)
        self.assertEqual(self.c.delete("/notes/abc").status_code, 400)
        self.assertEqual(self.c.delete("/notes/0").status_code, 400)
        self.assertEqual(self.c.delete("/notes/-5").status_code, 400)

    def test_search(self):
        self.post("Buy milk and eggs")
        self.post("Call the dentist")
        self.post("100% done_ok")
        r = self.c.get("/notes?search=MILK").get_json()
        self.assertEqual([n["text"] for n in r["data"]], ["Buy milk and eggs"])
        self.assertEqual(r["total"], 3)
        self.assertEqual(self.c.get("/notes?search=zzz").get_json()["count"], 0)
        # LIKE wildcards are treated literally
        self.assertEqual(self.c.get("/notes?search=%25").get_json()["count"], 1)
        self.assertEqual(self.c.get("/notes?search=_").get_json()["count"], 1)

    def test_pin_persists_and_sorts_first(self):
        a = self.post("older").get_json()["data"]["id"]
        time.sleep(0.01)
        self.post("newer")
        r = self.c.patch(f"/notes/{a}/pin", json={"pinned": True})
        self.assertEqual(r.status_code, 200)
        notes = self.c.get("/notes").get_json()["data"]
        self.assertEqual(notes[0]["text"], "older")
        self.assertTrue(notes[0]["pinned"])
        self.assertEqual(self.c.patch(f"/notes/{a}/pin", json={"pinned": "yes"}).status_code, 400)
        self.assertEqual(self.c.patch("/notes/9999/pin", json={"pinned": True}).status_code, 404)

    def test_sql_injection_is_inert(self):
        evil = "'); DROP TABLE notes; --"
        self.assertEqual(self.post(evil).status_code, 201)
        self.assertEqual(self.c.get("/notes").get_json()["data"][0]["text"], evil)
        self.assertEqual(self.c.get("/notes?search=' OR 1=1 --").get_json()["count"], 0)

    def test_html_stored_verbatim(self):
        # Server stores raw text; the frontend renders with textContent.
        payload = "<script>alert(1)</script>"
        self.post(payload)
        self.assertEqual(self.c.get("/notes").get_json()["data"][0]["text"], payload)

    def test_unknown_route_json(self):
        r = self.c.get("/nope")
        self.assertEqual(r.status_code, 404)
        self.assertFalse(r.get_json()["success"])


if __name__ == "__main__":
    unittest.main()
