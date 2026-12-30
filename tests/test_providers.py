"""Exercise provider switching and the existing Maya code approval loop."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from PySide2 import QtWidgets
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from maya_codex import controller, panel, reasoning, sidebar, gateways, providers, api_effort


def fake_response(provider, name=None, args=None):
    args = args or {}
    if provider == "openai":
        item = (dict(type="function_call", call_id="call-1", name=name, arguments=json.dumps(args))
                if name else dict(type="message", content=[dict(type="output_text", text="完成")]))
        return dict(status="completed", output=[item])
    if provider == "gemini":
        part = (dict(functionCall=dict(id="call-1", name=name, args=args), thoughtSignature="sig")
                if name else dict(text="完成"))
        return dict(candidates=[dict(content=dict(role="model", parts=[part]), finishReason="STOP")])
    if provider == "claude":
        block = (dict(type="tool_use", id="call-1", name=name, input=args)
                 if name else dict(type="text", text="完成"))
        return dict(content=[block], stop_reason="tool_use" if name else "end_turn")
    msg = dict(role="assistant", content=None if name else "完成")
    if name:
        msg["tool_calls"] = [dict(id="call-1", type="function",
                                  function=dict(name=name, arguments=json.dumps(args)))]
    return dict(choices=[dict(message=msg, finish_reason="tool_calls" if name else "stop")])


MODELS = dict(openai="gpt-5", gemini="gemini-3-flash", claude="claude-sonnet-test", deepseek="deepseek-flash")


class ProviderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root = Path(self.directory.name)
        self.requests = []
        self.reject = False
        self.timeout_after_tools = False
        pref = patch.object(gateways, "PREF", root / "gateways.json")
        pref.start()
        self.addCleanup(pref.stop)

        def http(conn, path, body, done, error):
            if body is None:
                if self.reject:
                    error("HTTP 401")
                elif conn.provider == "gemini":
                    done({"models": [dict(name="models/" + MODELS["gemini"],
                                          supportedGenerationMethods=["generateContent"])]})
                else:
                    done({"data": [dict(id=MODELS[conn.provider])]})
                return
            protocol = "deepseek" if conn.provider == "chat" else conn.provider
            self.requests.append((path, json.loads(json.dumps(body))))
            count = len(self.requests)
            if count == 1:
                done(fake_response(protocol, "maya_scene"))
            elif count == 2:
                done(fake_response(protocol, "maya_python",
                                   {"summary": "建立方体", "code": "cmds.polyCube(name='providerCheck')"}))
            elif self.timeout_after_tools:
                error("HTTP 524，网关已连接上游，但等待响应超时。")
            else:
                done(fake_response(protocol))

        with patch.object(sidebar, "PREF", root / "sidebar.json"), \
                patch.object(reasoning, "PREF", root / "reasoning.json"), \
                patch.object(controller.Controller, "connect_server"):
            self.ui = panel.Panel()
            self.c = controller.Controller(self.ui, controller.History(root / "history"))
        mock = patch.object(controller.ApiTransport, "_http", http)
        mock.start()
        self.addCleanup(mock.stop)
        self.ui.mode = "ask"

    def tearDown(self):
        self.c.close()
        self.ui.deleteLater()
        self.app.processEvents()

    def drain(self):
        for _ in range(16):
            self.app.processEvents()

    def select(self, provider):
        with patch.object(self.ui, "prompt_api_key", return_value="test-key"):
            self.ui.providerChanged.emit(provider, True)
        self.drain()

    def test_all_provider_formats_with_maya_approval(self):
        for provider, model in MODELS.items():
            with self.subTest(provider=provider):
                self.requests.clear()
                self.select(provider)
                self.assertEqual(self.c.model, model)
                self.assertTrue(self.c.ready)
                self.assertEqual(self.c.provider, provider)
                with patch.object(controller.scene, "summary", return_value="Empty scene") as summary, \
                        patch.object(controller.scene, "stamp", return_value=(1,)), \
                        patch.object(controller.scene, "execute", return_value="providerCheck") as execute:
                    self.c.submit("建一个方体")
                    self.drain()
                    summary.assert_called_once()
                    self.assertTrue(self.c.approvals)
                    execute.assert_not_called()
                    self.ui._decide(True)
                    self.drain()
                    execute.assert_called_once()
                    self.assertFalse(self.c.busy)
                    result_data = json.dumps(self.requests[-1][1])
                    self.assertIn("providerCheck", result_data)
                    if provider == "gemini":
                        self.assertIn("thoughtSignature", result_data)
                    label = providers.PROVIDERS[provider].label
                    self.assertIn(label, self.ui.editor.placeholderText())
                    self.assertIn(label, self.ui.privacy.text())
                    self.assertIn(label, self.ui.chat.toPlainText())
                    self.assertNotIn("Codex", self.ui.chat.toPlainText())
                    saved = self.c.history.load(self.c.chat_id)
                    self.assertEqual(saved["messages"][-1]["source"], label)
        with patch.object(controller.Controller, "connect_server") as reconnect:
            self.c.change_provider("codex")
            reconnect.assert_called_once()
            self.assertEqual(self.c.provider, "codex")


    def test_custom_gateway_tool_round_trip_and_secret_scope(self):
        config = gateways.Gateway.parse("测试中转", "chat", "https://relay.example/v1/", "relay-model")
        self.ui.gatewayChanged.emit("", config, "relay-test-key")
        self.drain()
        identifier = self.c.provider
        self.assertTrue(identifier.startswith("gateway-"))
        self.assertEqual(self.c.conn.root, "https://relay.example/v1")
        self.assertEqual(self.c.conn.provider, "chat")
        self.assertEqual(self.c.model, "relay-model")
        self.assertEqual(gateways.load()[identifier], config)
        self.assertNotIn("relay-test-key", gateways.PREF.read_text(encoding="utf8"))
        with patch.object(controller.scene, "summary", return_value="Empty"), \
                patch.object(controller.scene, "stamp", return_value=(1,)), \
                patch.object(controller.scene, "execute", return_value="providerCheck") as execute:
            self.c.submit("建方体")
            self.drain()
            self.ui._decide(True)
            self.drain()
            execute.assert_called_once()
        self.assertEqual(self.requests[-1][0], "/chat/completions")
        self.assertEqual(self.requests[-1][1]["model"], "relay-model")
        self.assertNotIn("thinking", self.requests[-1][1])
        self.assertIn("providerCheck", json.dumps(self.requests[-1][1]))
        changed = gateways.Gateway.parse("测试中转", "chat", "https://other.example/v1", "relay-model")
        with patch.object(self.ui, "prompt_api_key", return_value=None) as ask:
            self.ui.gatewayChanged.emit(identifier, changed, "")
            ask.assert_called_once()
        self.assertEqual(self.c.conn.root, config.root)
        self.assertEqual(self.c.api_keys[identifier], "relay-test-key")

    def test_custom_validation_and_catalogue(self):
        for root in ("http://relay.example/v1", "https://user@relay.example/v1", "https://relay.example/v1?a=b",
                     "https://relay.example/v1/chat/completions"):
            with self.subTest(root=root), self.assertRaises(ValueError):
                gateways.Gateway.parse("Relay", "chat", root, "")
        catalogue = list(providers.models("openai", {"data": [{"id":"vendor/model"}]}, custom=True))
        self.assertEqual([row["model"] for row in catalogue], ["vendor/model"])
        self.assertEqual(list(reasoning.choices(catalogue[0])), ["default","low","medium","high"])
        self.assertIn(("chat-model", False), [(entry["model"], False) for entry in
                      providers.models("chat", {"data":[{"id":"chat-model"}]}, custom=True)])

    def test_native_effort_request_fields(self):
        cases = [
            ("chat", "vendor/model", ("reasoning_effort",), "high", True),
            ("openai", "gpt-5", ("reasoning","effort"), "high", False),
            ("gemini", "gemini-3.1-pro-preview", ("generationConfig","thinkingConfig","thinkingLevel"), "HIGH", False),
            ("gemini", "gemini-2.5-pro", ("generationConfig","thinkingConfig","thinkingBudget"), 8192, False),
            ("claude", "claude-sonnet-4-6", ("output_config","effort"), "high", False),
            ("deepseek", "deepseek-flash", ("reasoning_effort",), "high", False),
        ]
        for provider, model, path, expected, custom in cases:
            with self.subTest(provider=provider, model=model):
                inputs = [{"type":"text","text":"test"}]
                turn = providers.Turn(provider, model, inputs, custom=custom, effort="high")
                _, body = turn.request()
                value = body
                for k in path:
                    value = value[k]
                self.assertEqual(value, expected)
                if provider == "deepseek":
                    self.assertEqual(body["thinking"]["type"], "enabled")
                    turn.parse({"choices":[{"finish_reason":"stop","message":{
                        "role":"assistant","content":"ok","reasoning_content":"test fixture"}}]})
                    self.assertEqual(turn.request()[1]["messages"][-1]["reasoning_content"], "test fixture")
                default = providers.Turn(provider, model, inputs, custom=custom, effort="default")
                self.assertNotIn(path[0], default.request()[1])
        spec = api_effort.model_spec("openai", "gpt-4o")
        self.assertFalse(reasoning.choices(spec))

    def test_gateway_effort_menu_and_tool_followup(self):
        config = gateways.Gateway.parse("Relay", "chat", "https://relay.example/v1", "vendor/model")
        self.ui.gatewayChanged.emit("", config, "test-key")
        self.drain()
        self.assertTrue(self.c.signed)
        menu = self.ui._effort_menu()
        self.assertEqual([action.text() for action in menu.actions()], ["默认","低","中","高"])
        self.ui.effortChanged.emit("high")
        self.assertEqual(reasoning.load()[self.c.effort_pref_key()], "high")
        with patch.object(controller.scene, "summary", return_value="Empty"), \
                patch.object(controller.scene, "stamp", return_value=(1,)), \
                patch.object(controller.scene, "execute", return_value="providerCheck"):
            self.c.submit("建方体")
            self.drain()
            self.ui._decide(True)
            self.drain()
        self.assertEqual([body["reasoning_effort"] for _, body in self.requests], ["high"] * 3)
        self.ui.effortChanged.emit("default")
        self.assertEqual(self.c.effort,"default")

    def test_history_keeps_sources_when_connection_changes(self):
        old_chat = [
            {"role": "user", "text": "test one"},
            {"role": "assistant", "text": "old message"},
            {"role": "user", "text": "test two"},
            {"role": "assistant", "text": "relay message", "source": "Earlier Relay"},
        ]
        chat_id = self.c.history.save(None, old_chat, "relay-model")
        self.select("claude")
        self.c.open_chat(chat_id)
        displayed = self.ui.chat.toPlainText().splitlines()
        self.assertIn("助手", displayed)
        self.assertIn("Earlier Relay", displayed)
        self.assertNotIn("Claude API", displayed)
        self.assertIn("Claude API", self.ui.editor.placeholderText())
        self.assertEqual(self.c.history.load(chat_id)["messages"], old_chat)

    def test_timeout_after_tool_preserves_undo_and_does_not_retry(self):
        self.timeout_after_tools = True
        self.select("openai")
        queue = []

        class Commands:
            def undoInfo(self, *, query, **flags):
                if flags.get("state"):
                    return True
                if flags.get("undoQueueEmpty"):
                    return not queue
                return queue[-1] if queue else ""

        self.c.undo_batch.cmds = Commands()
        def create(code, *, chunk_name):
            queue.append(chunk_name)
            return "providerCheck"

        with patch.object(controller.scene, "summary", return_value="Empty"), \
                patch.object(controller.scene, "stamp", return_value=(1,)), \
                patch.object(controller.scene, "execute", side_effect=create) as execute:
            self.c.submit("建方体")
            self.drain()
            self.ui._decide(True)
            self.drain()
            execute.assert_called_once()
        shown = self.ui.chat.toPlainText()
        self.assertIn("HTTP 524", shown)
        self.assertIn("先查看场景再重试", shown)
        self.assertIn("点「撤销本次」", shown)
        self.assertTrue(self.ui.undo_btn.isEnabled())
        self.assertFalse(self.c.busy)
        self.assertEqual(len(self.requests), 3)

    def test_catalogue_failure_and_denied_tool(self):
        self.reject = True
        self.select("claude")
        self.assertFalse(self.c.signed)
        self.assertIn("401", self.ui.notice.text())
        self.reject = False
        self.select("claude")
        with patch.object(controller.scene, "summary", return_value="Empty"), \
                patch.object(controller.scene, "stamp", return_value=(1,)), \
                patch.object(controller.scene, "execute") as execute:
            self.c.submit("建方体")
            self.drain()
            self.ui._decide(False)
            self.drain()
            execute.assert_not_called()
            self.assertEqual(len(self.requests), 2)
            self.assertFalse(self.c.busy)
