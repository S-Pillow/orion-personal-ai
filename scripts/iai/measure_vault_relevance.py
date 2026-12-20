"""Measure DC-02 note selection against native iai recall on disposable fixture vaults.

Run with the Python that has iai-pme 3.3.0 installed, offline model caches in
HF_HOME and TIKTOKEN_CACHE_DIR, and -I:

    python -I scripts/iai/measure_vault_relevance.py [--set design|held_out] [--injector PATH]

Each fixture note is studied into a temporary store under the vault-study
session; nothing outside the temporary directory is read or written. A case
passes when the injector supplies exactly the expected note, nothing for
unsupported or unresolved questions, and nothing or only the named on-topic
note for near misses (case names starting "n_").
"""
import argparse
import json
import os
import runpy
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INJECTOR = ROOT / "hermes_plugins/orion-vault-recall-injector/__init__.py"
FIXTURES = Path(__file__).with_name("vault_relevance_fixtures.json")


def verdict(case, expect, sources, topic=None):
    if case.startswith("n_"):
        # Topic present, fact absent: nothing, or only the on-topic note.
        return "ok" if sources in ([], [topic]) else ("noise" if topic in sources else "wrong")
    if expect:
        return "ok" if sources == [expect] else ("noise" if sources[:1] == [expect] else "miss")
    return "ok" if not sources else "wrong"


def measure(fixture, injector):
    home = Path(tempfile.mkdtemp(prefix="orion-vault-relevance-"))
    try:
        root, vault = home / ".iai-mcp", home / "notes"
        root.mkdir()
        vault.mkdir()
        os.environ.update(HOME=str(home), USERPROFILE=str(home), IAI_MCP_STORE=str(root),
                          ORION_VAULT_ROOT=str(vault), HF_HUB_OFFLINE="1",
                          LILLI_STORAGE_DRIVER="stdlib",
                          IAI_MCP_CRYPTO_PASSPHRASE=os.urandom(32).hex())
        for name, text in fixture["notes"].items():
            (vault / name).write_text(text, encoding="utf-8")

        from iai_mcp import __version__
        from iai_mcp.core import dispatch
        from iai_mcp.retrieve import build_runtime_graph
        from iai_mcp.store import MemoryStore
        from iai_mcp.study import study_document

        if __version__ != "3.3.0":
            raise SystemExit(f"iai {__version__} is not the measured 3.3.0")
        with MemoryStore(path=root) as store:
            for name in fixture["notes"]:
                report = study_document(store, path=vault / name, source_name=name,
                                        session_id="vault-study", critic=None)
                if report["inserted"] < 1:
                    raise SystemExit(f"study failed for {name}")
        with MemoryStore(path=root) as store:
            build_runtime_graph(store)

        class Context:
            def register_hook(self, name, callback):
                self.hook = callback

            def call_mcp(self, server, tool, arguments, timeout):
                reply = dispatch(self.store, tool, arguments)
                self.scores = [round(float(h["score"]), 3) for h in reply["hits"]
                               if h.get("session_id") == "vault-study"]
                return {"ok": True, "result": reply}

        ctx = Context()
        runpy.run_path(str(injector))["register"](ctx)
        rows = []
        for case, spec in fixture["cases"].items():
            clone = home / f"case-{case}"
            shutil.copytree(root, clone)
            with MemoryStore(path=clone) as store:
                ctx.store, ctx.scores = store, []
                dispatch(store, "memory_recall", {"cue": "weather forecast", "limit": 3})
                result = ctx.hook(user_message=spec["question"],
                                  conversation_history=spec["history"]) or {}
            text = result.get("context", "")
            sources = ([item["source_relative_path"] for item in json.loads(text.splitlines()[-2])]
                       if 'status="relevant"' in text else [])
            status = text.split('status="', 1)[1].split('"', 1)[0] if 'status="' in text else "none"
            rows.append({"case": case, "verdict": verdict(case, spec["expect"], sources, spec.get("topic")),
                         "status": status, "sources": sources, "scores": ctx.scores[:3]})
        return rows
    finally:
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--set", choices=("design", "held_out"), default="held_out")
    parser.add_argument("--injector", type=Path, default=INJECTOR)
    args = parser.parse_args()
    fixture = json.loads(FIXTURES.read_text(encoding="utf-8"))[args.set]
    rows = measure(fixture, args.injector.resolve(strict=True))
    for row in rows:
        print(json.dumps(row))
    totals = {}
    for row in rows:
        totals[row["verdict"]] = totals.get(row["verdict"], 0) + 1
    print(json.dumps({"set": args.set, "injector": str(args.injector), "totals": totals}))
    sys.exit(0 if totals.get("ok", 0) == len(rows) else 1)
