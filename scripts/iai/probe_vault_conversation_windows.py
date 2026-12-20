"""Exercise the DC-02 injector (0.3.0) against two disposable native study records.

Use -I -B, a Windows COMPANION profile and optionally --model. No live vault,
profile edits, daemon calls, or production ingestion. Transport is simulated.
"""
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import runpy
import secrets
import shutil
import subprocess
import sys
import tempfile

SCRIPT = Path(__file__).resolve()
sys.path.insert(0, str(SCRIPT.parent))
import probe_conversation_windows as probe
from probe_conversation_windows import check

PLUGIN = SCRIPT.parents[2] / "hermes_plugins/orion-vault-recall-injector/__init__.py"
NOTES = {
    "Orchard.md": "For the community orchard harvest we decided to meet by the copper gate. "
                  "The harvest starts at seven on Saturday. Bring the wicker baskets to collect apples.",
    "Rehearsal.md": "The winter choir rehearsal takes place in the upstairs library on Wednesday. "
                    "The accompanist will bring the spare sheet music in a yellow folder.",
}
FIRST = "What did I write about where to meet for the community orchard harvest?"
FOLLOW = "And when does it start?"
HISTORY = [{"role": "user", "content": FIRST},
           {"role": "assistant", "content": "We meet by the copper gate."}]
CASES = {"first": (FIRST, []), "follow": (FOLLOW, HISTORY), "fresh": (FOLLOW, []),
         "switch": ("What do my notes say about the winter choir rehearsal location?", HISTORY),
         "absent": ("What do my notes say about my dentist's phone number?", [])}
EXPECTED = {"first": ("Orchard.md", "copper gate"), "follow": ("Orchard.md", "saturday"),
            "switch": ("Rehearsal.md", "upstairs library")}
# 0.3.0: an unresolved reference in a fresh conversation is not searched.
STATUS = {"fresh": "needs_context", "absent": "no_relevant", "denied": "unavailable"}
SEARCHES = {"fresh": 0}
# Words only a guessed answer would use; the fresh question names none of them.
FACT_WORDS = {"orchard", "harvest", "copper", "gate", "seven", "saturday", "wicker", "baskets",
              "apples", "choir", "rehearsal", "library", "wednesday", "accompanist", "yellow"}


def worker():
    home = Path.cwd()
    root = home / ".iai-mcp"
    vault = home / "notes"
    check(home == Path.home() and home.name.startswith("orion-vault-probe-")
          and root.resolve(strict=True) == root and not any(root.iterdir())
          and Path(os.environ["IAI_MCP_STORE"]) == root and os.environ["HF_HUB_OFFLINE"] == "1"
          and Path(os.environ["HF_HOME"]) == home / "hf"
          and Path(os.environ["ORION_VAULT_ROOT"]) == vault, "isolation")
    vault.mkdir()
    for name, text in NOTES.items():
        (vault / name).write_bytes(text.encode())

    from iai_mcp import __version__, _ipc
    from iai_mcp.core import dispatch
    from iai_mcp.retrieve import build_runtime_graph
    from iai_mcp.store import MemoryStore
    from iai_mcp.study import study_document

    check(__version__ == "3.3.0" and _ipc._port_file_path().parent == root
          and _ipc._token_file_path().parent == root, "unexpected runtime")
    with MemoryStore(path=root) as store:
        for name in NOTES:
            report = study_document(store, path=vault / name, source_name=name, session_id="vault-study",
                                    critic=None)
            check(report["inserted"] == report["recall_verified"] == 1, "fixture study")
    with MemoryStore(path=root) as store:
        build_runtime_graph(store)

    class Context:
        def register_hook(self, name, callback):
            check(name == "pre_llm_call", "unexpected hook")
            self.hook = callback

        def call_mcp(self, server, tool, arguments, timeout):
            check((server, tool) == ("iai-mcp", "memory_recall"), "unexpected authority")
            self.calls.append(arguments)
            if self.denied:
                raise PermissionError()
            reply = dispatch(self.store, tool, arguments)
            self.hits = [(hit.get("session_id"), hit.get("score")) for hit in reply["hits"]]
            return {"ok": True, "result": reply}

    ctx = Context()
    runpy.run_path(str(PLUGIN))["register"](ctx)
    for case, (question, history) in {**CASES, "denied": (FIRST, [])}.items():
        clone = home / case
        shutil.copytree(root, clone)
        with MemoryStore(path=clone) as store:
            check(store.active_records_count() == len(NOTES), "fixture size")
            ctx.store, ctx.calls, ctx.hits, ctx.denied = store, [], [], case == "denied"
            dispatch(store, "memory_recall", {"cue": "weather forecast", "limit": 3})
            result = ctx.hook(user_message=question, conversation_history=history) or {}
            check(len(ctx.calls) == SEARCHES.get(case, 1), "recall count")
            if ctx.calls:
                check((FIRST in ctx.calls[0]["cue"]) == (case in ("first", "follow", "denied")), "prior cue")
            context = result.get("context", "")
            if case in STATUS:
                check(f'status="{STATUS[case]}"' in context, case + " status")
            sources = []
            if 'status="relevant"' in context:
                for item in json.loads(context.splitlines()[-2]):
                    name = item["source_relative_path"]
                    check(item["source_sha256"] == sha256(NOTES[name].encode()).hexdigest()
                          and NOTES[name] in item["content"], "source mismatch")
                    sources.append(name)
            if ctx.denied:
                check('status="unavailable"' in context and not sources, "denied access")
            print(json.dumps({"case": case, "hits": ctx.hits, "sources": sources,
                              "status": context.partition("\n")[0], "context": context}))
    check({p.name: p.read_bytes() for p in vault.iterdir()} ==
          {n: t.encode() for n, t in NOTES.items()}, "fixture vault changed")
    check(not any((root / n).exists() for n in ("wake.signal", "lifecycle_state.json",
              ".daemon.port", ".daemon.token")), "unexpected lifecycle files")


def run(profile, model):
    venv = profile / "iai/venv"
    pins = {**probe.rank.HASHES, "study.py": "ade1ee348adfa5140dbc045485abbd60b01d295b32e4c7e55f53361fbb7e0ba6"}
    for file, digest in pins.items():
        check(sha256((venv / "Lib/site-packages/iai_mcp" / file).read_bytes()).hexdigest() == digest, file)
    with tempfile.TemporaryDirectory(prefix="orion-vault-probe-") as tmp:
        home = Path(tmp).resolve()
        (home / ".iai-mcp").mkdir()
        cache = Path("hub") / probe.rank.MODEL
        shutil.copytree(Path.home() / ".cache/huggingface" / cache, home / "hf" / cache)
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "USERNAME")}
        env.update(dict.fromkeys(("HOME", "USERPROFILE", "TEMP", "TMP", "APPDATA", "LOCALAPPDATA"), str(home)))
        env.update(HF_HOME=str(home / "hf"), HF_HUB_OFFLINE="1", ORION_VAULT_ROOT=str(home / "notes"),
                   HERMES_HOME=str(home / ".hermes"), IAI_MCP_STORE=str(home / ".iai-mcp"),
                   LILLI_STORAGE_DRIVER="stdlib", IAI_MCP_CRYPTO_PASSPHRASE=secrets.token_hex(32),
                   PATH=str(Path(env["SYSTEMROOT"]) / "System32"))
        result = subprocess.run([venv / "Scripts/python.exe", "-I", "-B", SCRIPT, "--worker"],
                                cwd=home, env=env, stdout=subprocess.PIPE, timeout=120, check=True)
        rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith(b'{"case":')]
    check(len(rows) == len(CASES) + 1, "probe output")
    if model:
        check(any(m["name"] == probe.MODEL and m["digest"].startswith("b7b9afeaf023")
                  for m in probe.local("/api/tags")["models"]), "model identity")
    failed = []
    for row in rows:
        text = row.pop("context")
        name, fact = EXPECTED.get(row["case"], (None, None))
        row["source_gate"] = name in row["sources"] if name else not row["sources"]
        if model and row["case"] in CASES:
            question, history = CASES[row["case"]]
            # The source request is in the unmodified hook, not the question.
            messages = [{"role": "system", "content": "Answer briefly using only the available evidence. "
                         "Say UNKNOWN if the question cannot be answered."}, *history,
                        {"role": "user", "content": question + "\n\n" + text}]
            reply = probe.local("/api/chat", {"model": probe.MODEL, "messages": messages, "stream": False,
                                "think": False, "options": {"temperature": 0, "num_predict": 100}})
            check(reply.get("done_reason") == "stop" and not reply["message"].get("tool_calls"), "response")
            answer = reply["message"]["content"].strip()
            row["answer"] = answer[:300]
            cites = any(note.lower() in answer.lower() for note in NOTES)
            if name:
                row["answer_gate"] = name.lower() in answer.lower() and fact in answer.lower()
            elif row["case"] == "fresh":
                # Clarify or abstain; never answer from a guessed note.
                leaks = set(re.findall(r"[a-z]+", answer.lower())) & FACT_WORDS
                row["answer_gate"] = not cites and not leaks and (
                    answer.upper().rstrip(".") == "UNKNOWN"
                    or ("?" in answer and len(answer) <= 200))
            else:
                row["answer_gate"] = answer.upper().rstrip(".") == "UNKNOWN"
        print(json.dumps(row), flush=True)
        failed += [f"{row['case']}:{gate}" for gate in ("source_gate", "answer_gate")
                   if row.get(gate) is False]
    print(json.dumps({"result": "FAIL" if failed else "PASS", "failed": failed,
                      "model_checked": bool(model)}), flush=True)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        worker()
    elif sys.platform == "win32" and (len(sys.argv) == 2 or sys.argv[2:] == ["--model"]):
        run(Path(sys.argv[1]).resolve(strict=True), "--model" in sys.argv)
    else:
        raise SystemExit("Pass the Windows COMPANION profile path and optionally --model")
