"""Synthetic, offline checks of the self-contained hook insertion."""
import importlib.util
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import Mock, patch

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/iai/stage_query_330.py"
spec = importlib.util.spec_from_file_location("stage_query_330", SCRIPT)
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)


class QueryStageTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.root = home / ".iai-mcp"
        self.root.mkdir()
        for name in (".daemon.token", ".daemon.port"):
            (self.root / name).touch()
        self.payload = {"session_id": "test", "profile": "companion",
                        "hook_event_name": "pre_llm_call",
                        "extra": {"user_message": "cue", "is_first_turn": False}}
        self.cache = "original cache"
        self.result = {"hits": [{"literal_surface": "sample"}], "anti_hits": [{"valid_to": "2020"}]}
        self.rpc = Mock(return_value={"jsonrpc": "2.0", "id": 1, "result": self.result})
        self.render = Mock(return_value="<iai-mcp-recall>\n- sample\ncorrection\n</iai-mcp-recall>")
        cli = ModuleType("iai_mcp.cli")
        cli._send_jsonrpc_request = self.rpc
        renderer = ModuleType("iai_mcp._deploy.hooks._recall_render")
        renderer.render_recall_block = self.render
        for ctx in (patch.dict(sys.modules, {cli.__name__: cli, renderer.__name__: renderer}),
                    patch.dict(os.environ, {}, clear=True), patch.object(Path, "home", return_value=home)):
            ctx.start()
            self.addCleanup(ctx.stop)
        scope = {"os": os, "Path": Path, "_root": lambda: self.root,
                 "_extra": lambda obj: obj.get("extra", {})}
        exec(stage.ACCELERATOR, scope)
        self.query = scope["_with_query"]

    def test_preserves_vendor_payload_and_cache(self):
        self.payload["extra"]["user_message"] = "x" * 513
        out = self.query(self.payload, self.cache)
        self.rpc.assert_called_once_with("memory_recall", {"cue": "x" * 512, "limit": 3},
                                         connect_timeout=0.8, read_timeout=0.8)
        self.render.assert_called_once_with(self.result)
        self.assertTrue(out.startswith(self.cache + "\n\n<memory-context>\n"))
        self.assertTrue(out.endswith(self.render.return_value + "\n</memory-context>"))

    def test_size_boundary_never_splits_correction(self):
        cost = len(self.query(self.payload, "x")) - 1
        cached = "c" * (10000 - cost)
        self.assertEqual(len(self.query(self.payload, cached)), 10000)
        self.assertEqual(self.query(self.payload, cached + "x"), cached + "x")
        self.render.return_value = "- " + "&lt;" * 1200
        self.assertEqual(self.query(self.payload, "a" * 9189), "a" * 9189)

    def test_no_query_outside_positive_later_turn(self):
        for fields in ({"profile": "default"}, {"parent_session_id": "other"}, {"session_id": ""},
                       {"hook_event_name": "on_session_end"}, {"extra": {}},
                       {"extra": dict(self.payload["extra"], kanban_task_id="other")},
                       {"extra": dict(self.payload["extra"], is_first_turn=True)},
                       {"extra": dict(self.payload["extra"], user_message="   ")}):
            self.assertEqual(self.query({**self.payload, **fields}, self.cache), self.cache)
        for env in ({"IAI_DAEMON_SOCKET_PATH": "other"}, {"IAI_DAEMON_TCP_PORT": "1"},
                    {"IAI_MCP_PER_TURN_SOCKET_ACCEL": "0"}):
            with patch.dict(os.environ, env):
                self.assertEqual(self.query(self.payload, self.cache), self.cache)
        self.rpc.assert_not_called()

    def test_parked_or_partial_ipc_never_queries(self):
        for name in (".daemon.token", ".daemon.port"):
            (self.root / name).unlink()
            self.assertEqual(self.query(self.payload, self.cache), self.cache)
        self.rpc.assert_not_called()

    def test_no_retry_or_downgrade_on_failure(self):
        for bad in (None, {}, {"error": {"code": -32011}}, {"id": 2}, {"result": {"hits": []}},
                    {"result": dict(self.result, _degraded=True)}, TimeoutError()):
            with self.subTest(case=type(bad).__name__):
                reply = {**self.rpc.return_value, **bad} if isinstance(bad, dict) and bad else bad
                self.rpc.side_effect = [reply]
                self.rpc.reset_mock()
                self.assertEqual(self.query(self.payload, self.cache), self.cache)
                self.rpc.assert_called_once()
        self.render.assert_not_called()

    def test_no_staging_over_an_unknown_hook(self):
        with self.assertRaises(ValueError):
            stage.candidate(stage.ANCHOR)

    def test_installed_copy_is_exact_and_exclusive(self):
        with TemporaryDirectory() as tmp:
            profile = Path(tmp) / "profile"
            active = profile / "agent-hooks" / stage.HOOK
            template = profile / "iai/venv/Lib/site-packages/iai_mcp/_deploy/hooks" / stage.HOOK
            output = Path(tmp) / "candidate.py"
            data = b"already installed"
            for path in (active, template):
                path.parent.mkdir(parents=True)
                path.write_bytes(data)
            with patch.object(stage, "DEPENDENCIES", {}), patch.object(
                    stage, "INSTALLED_HASH", stage.sha256(data).hexdigest()):
                self.assertEqual(stage.stage(profile, output), stage.INSTALLED_HASH)
                self.assertEqual(output.read_bytes(), data)
                with self.assertRaises(FileExistsError):
                    stage.stage(profile, output)
                template.write_bytes(b"changed")
                with self.assertRaises(ValueError):
                    stage.stage(profile, Path(tmp) / "another.py")


if __name__ == "__main__":
    unittest.main()
