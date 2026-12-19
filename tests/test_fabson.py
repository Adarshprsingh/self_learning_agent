import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Obj
from unittest.mock import patch

from fastapi.testclient import TestClient

from agent import config, workspace
from agent.core import new_conversation, run_agent
from agent.memory import get_store
from agent.tools import calculate, run_tool
from server import app


def response(text=None, arguments=None):
    calls = []
    if arguments is not None:
        calls.append(
            Obj(id="tool-1", function=Obj(name="calculate", arguments=arguments))
        )
    return Obj(choices=[Obj(message=Obj(content=text, tool_calls=calls))])


class FabsonTest(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        root = Path(folder)
        self.enterContext(
            patch.multiple(
                config, BASE_DIR=root, NOTES_FILE=root / "notes.txt", API_KEY=None
            )
        )
        self.enterContext(patch.dict(os.environ, FABSON_MEMORY="local"))
        get_store.cache_clear()
        self.addCleanup(get_store.cache_clear)
        self.client = self.enterContext(TestClient(app, headers={"X-Fabson": "1"}))

    def state(self):
        return self.client.get("/api/state").json()

    def test_landing_and_workspace(self):
        root = self.client.get("/")
        self.assertIn('href="/workspace"', root.text)
        self.assertIn("frame-ancestors 'none'", root.headers["content-security-policy"])
        self.assertIn('id="brand"', self.client.get("/workspace").text)
        scene = self.client.get("/landing-pages/kibori.html")
        self.assertIn("sandbox allow-scripts", scene.headers["content-security-policy"])
        self.assertIn('"/three.module.min.js"', scene.text)
        self.assertNotIn("https://unpkg.com", scene.text)
        self.assertNotIn("allow-forms", scene.headers["content-security-policy"])
        self.assertIn('src="/kibori-form.js"', scene.text)
        self.assertIn('class="launch-name">FABSON</div>', scene.text)
        self.assertIn("<span>Loading</span>", scene.text)
        self.assertNotIn("kindling", scene.text.lower())
        self.assertIn("vec3 launchFire(", scene.text)
        self.assertIn("srgb(aces(col+fire))", scene.text)
        self.assertEqual(self.client.get("/kibori-form.js").status_code, 200)
        for path in ("/three.module.min.js", "/landing-pages/kibori-assets/art-0.svg"):
            asset = self.client.get(path)
            self.assertEqual(asset.status_code, 200)
            self.assertEqual(asset.headers["access-control-allow-origin"], "*")
        self.assertNotIn(
            "access-control-allow-origin", self.client.get("/api/state").headers
        )

    def test_previous_brand_database(self):
        workspace.add("tasks", "Saved task")
        (config.BASE_DIR / "fabson.sqlite3").rename(config.BASE_DIR / "foxsan.sqlite3")
        self.assertEqual(self.state()["tasks"][0]["text"], "Saved task")
        self.assertFalse((config.BASE_DIR / "fabson.sqlite3").exists())

    def test_existing_database(self):
        workspace.add("tasks", "Keep this task")
        (config.BASE_DIR / "fabson.sqlite3").rename(config.BASE_DIR / "nova.sqlite3")
        self.assertEqual(self.state()["tasks"][0]["text"], "Keep this task")
        self.assertFalse((config.BASE_DIR / "fabson.sqlite3").exists())

    def test_migration(self):
        config.NOTES_FILE.write_text("one\ntwo\n", encoding="utf8")
        for _ in range(2):
            self.assertEqual(len(self.state()["notes"]), 2)

    def test_calculator(self):
        self.assertEqual(calculate("4*(5-2)"), "12")
        for expr in ["1/0", "True", "open('x')", "8**2", "5" * 257]:
            self.assertTrue(calculate(expr).startswith("Error:"))

    def test_validation(self):
        self.assertEqual(
            self.client.post("/api/items/cards", json={"text": "question"}).status_code,
            422,
        )
        self.assertEqual(
            self.client.post("/api/items/tasks", json={"text": " "}).status_code, 422
        )
        self.assertEqual(
            self.client.post(
                "/api/items/tasks", headers={"X-Fabson": "0"}, json={"text": "x"}
            ).status_code,
            403,
        )
        self.assertTrue(run_tool("unknown", {}).startswith("Error"))
        self.assertTrue(run_tool("save_note", {"text": []}).startswith("Error"))

    def test_commands(self):
        for cmd in [
            "/task finish",
            "/tasks",
            "/note biology",
            "/find bio",
            "/card Capital of France? | Paris",
            "/remember I study biology",
            "/calc 2+3",
        ]:
            result = self.client.post("/api/chat", json={"text": cmd})
            self.assertIn("done", result.json()["trace"][0])
        state = self.state()
        self.assertEqual(state["turns"][0]["detail"], "5")
        self.assertEqual(state["turns"][3]["detail"], "biology")
        self.assertEqual(state["cards"][0]["detail"], "Paris")
        self.assertEqual(len(state["facts"]), 1)
        self.client.delete("/api/chat")
        self.assertFalse(self.state()["turns"])
        self.assertEqual(len(self.state()["tasks"]), 1)

    def test_schedule(self):
        card = workspace.add("cards", "A", "B")
        self.assertFalse(workspace.update("tasks", card, "delete"))
        workspace.update("cards", card, "known")
        state = self.state()
        self.assertGreater(state["cards"][0]["due"], state["today"])
        workspace.update("cards", card, "again")
        self.assertEqual(self.state()["cards"][0]["due"], state["today"])

    def test_missing_key(self):
        self.assertEqual(
            self.client.post("/api/chat", json={"text": "Hi"}).status_code, 503
        )
        self.assertFalse(self.state()["turns"])

    @patch("agent.core.get_client")
    def test_tool_recovery(self, client):
        client.return_value.chat.completions.create.side_effect = [
            response(arguments="{"),
            response(arguments='{"expression":"2*4"}'),
            response("Eight"),
        ]
        messages = new_conversation() + [{"role": "user", "content": "Double four"}]
        answer, trace = run_agent(messages, "Double four")
        self.assertEqual(answer, "Eight")
        self.assertEqual(trace, ["calculate · failed", "calculate · done"])
        self.assertEqual(messages[-2]["content"], "8")

    @patch("agent.core.get_client")
    def test_rollback(self, client):
        for result in [response(arguments="{}"), RuntimeError("timeout"), response("")]:
            create = client.return_value.chat.completions.create
            create.side_effect = [result] * config.MAX_STEPS
            messages = new_conversation() + [{"role": "user", "content": "test"}]
            run_agent(messages, "test")
            self.assertEqual(len(messages), 1)

    @patch("agent.reflection.get_client")
    @patch("agent.core.get_client")
    def test_reflection(self, client, review):
        with patch.object(config, "API_KEY", True):
            client.return_value.chat.completions.create.return_value = response("Four")
            self.client.post("/api/chat", json={"text": "Double two"})
            key = self.state()["turns"][0]["id"]
            review.return_value.chat.completions.create.return_value = response(
                '{"mistake":"too short","better_approach":"show steps"}'
            )
            result = self.client.post(f"/api/feedback/{key}", json={"text": "explain"})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(
                get_store().relevant_lessons("Double")[0]["better_approach"],
                "show steps",
            )
