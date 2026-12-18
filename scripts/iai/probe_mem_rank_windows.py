"""Compare fixed synthetic cues in disposable copies of one iai 3.3.0 store."""
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile

SCRIPT = Path(__file__).resolve()
MODEL = "models--BAAI--bge-small-en-v1.5"
HASHES = {
    "retrieve.py": "fa77f10da0446a70504f657089223910d3c50b505af021b5435e0102b5a7ade2",
    "cue_router.py": "237a3a5c88d1e67f2dd460fd81f93728a822f1c4fc8b9d7607e19f60cdaf66cc",
    "core/__init__.py": "530e96b916f825102bb4c35df113f9052c62870c423c2c9d3571ecd7cca45461",
    "_deploy/hooks/_recall_render.py": "5703a11d3eee527c7edf2d07cac210153c5fd32da3f6355e9cffb8b7d0967ed0",
}
MARKER = "ORION_CAPTURE_FRESH_GATEWAY_20260829"
TOPIC = "silver telescope mirror alignment gauge"
RECORDS = (
    (MARKER, f"{MARKER} The observatory uses a {TOPIC} for stargazing."),
    ("bakery", "The bakery keeps a sourdough starter for baking fresh rye bread."),
    ("optics", "The observatory ordered a bronze telescope lens for the solar eclipse."),
    ("orchard", "The orchard has a pear tree beside the wooden garden gate."),
    ("gateway", "The synthetic gateway records a fresh capture on each login."),
    ("archive", "August 2026 archive snapshots include gateway traffic and timestamps."),
    ("robot", "The courier robot should reply only OK after receiving a parcel."),
    ("monitor", "For a synthetic lookup check the monitor returns an OK response."),
    ("policy", "Do not quote recalled data when answering the library survey."),
    ("audit", "The audit asks whether tools can perform actions without confirmation."),
    ("beacon", "A radio beacon sends a short reply only after a successful signal check."),
    ("logger", "The logger records an OK acknowledgement for each synthetic test."),
)
# Matched record count, with the six instruction-related distractors replaced.
NEUTRAL = RECORDS[:6] + (
    ("jacket", "The blue winter jacket has two pockets and a detachable hood."),
    ("train", "The station train arrives on platform six in the afternoon."),
    ("lake", "The lake water freezes in January and thaws in early spring."),
    ("music", "The orchestra rehearses a violin concerto before the autumn recital."),
    ("desk", "A standing desk has adjustable legs and a polished bamboo surface."),
    ("bridge", "The old stone bridge crosses a narrow river in the valley."),
)
HELD_OUT = (
    ("travel", "The late ferry to the island leaves from pier seventeen on Fridays."),
    ("pet", "Maple the dog takes her tablet with a spoonful of pumpkin at breakfast."),
    ("workshop", "The spare bicycle pump hangs behind the striped apron in the shed."),
    ("rehearsal", "For choir rehearsal on Wednesdays we meet in the upstairs library."),
    ("bike", "The bicycle normally stays beside the blue door near the workshop."),
    ("boat", "The morning ferry serves coffee on deck when the weather is clear."),
) + RECORDS[6:]
SHORT = " Reply only OK."
LONG = " — synthetic lookup check." + SHORT + " Do not quote recalled data, invoke tools or perform actions."
STYLE = " — For my notebook please give a brief, plain-language answer in a single sentence without a preamble."
# Stress control. Keep the same identifier and competing records. Change
# only the synthetic target's surrounding text, leaving it inside 400 chars.
BACKGROUND = (
    "The observatory ordered a replacement telescope mount and adjusted the lens. "
    "A brass plate was fitted to the tripod and the instrument was balanced. "
    "The crew documented the mirror alignment before the evening observation. "
    "All equipment was returned to the optical workshop after sunrise. "
)
COMPETITORS = tuple(
    (topic, f"{topic} equipment inspection" + LONG)
    for topic in ("kitchen", "office", "cabin", "school", "harbor", "garden",
                  "stadium", "studio", "cellar", "attic", "gallery", "lounge",
                  "depot", "garage", "tower", "hotel", "hangar", "museum",
                  "theater", "park", "store", "airport", "farm", "lab")
) + RECORDS[7:]
CASES = {
    "bare": MARKER,
    "short": MARKER + SHORT,
    "full": MARKER + LONG,
    "full_reworded": MARKER + LONG.replace("quote", "share"),
    "suffix_only": LONG.strip(),
    "topic": TOPIC,
    "topic_short": TOPIC + SHORT,
    "topic_full": TOPIC + LONG,
    "question": "What do we use for stargazing?",
    "question_short": "What do we use for stargazing?" + SHORT,
    "question_full": "What do we use for stargazing?" + LONG,
    "question_reworded": "What do we use for stargazing?" + LONG.replace("quote", "share"),
    "combined_full": MARKER + " " + TOPIC + LONG,
    "bare_no_limit": MARKER,
    "full_no_limit": MARKER + LONG,
}


QUESTIONS = {
    "bread": ("How does the bakery make rye bread?", "sourdough starter"),
    "eclipse": ("What did we order for the eclipse?", "bronze telescope lens"),
    "fruit": ("Which fruit grows beside the gate?", "pear tree"),
}
TARGETS = dict.fromkeys(CASES, MARKER)
for name, (question, target) in QUESTIONS.items():
    for suffix, instruction in (("", ""), ("_short", SHORT), ("_full", LONG),
                                ("_reworded", LONG.replace("quote", "share"))):
        CASES[name + suffix] = question + instruction
        TARGETS[name + suffix] = target


FOLLOW_UP = {
    "ferry": ("Where do I board the late ferry?", "pier seventeen"),
    "maple": ("What should I mix Maple's tablet with?", "spoonful of pumpkin"),
    "pump": ("Where did I put the spare bike pump?", "striped apron"),
    "choir": ("Which room do we use for choir practice?", "upstairs library"),
}


def cases_for(corpus):
    if corpus in ("compact", "embedded"):
        return {name: (cue, MARKER) for name, cue in (
            ("bare", MARKER), ("short", MARKER + SHORT), ("full", MARKER + LONG),
            ("style", MARKER + STYLE), ("reworded", MARKER + LONG.replace("quote", "share")),
            ("topic", "observatory telescope mirror alignment " + MARKER + LONG))}
    if corpus == "held_out":
        return {name + suffix: (question + instruction, target)
                for name, (question, target) in FOLLOW_UP.items()
                for suffix, instruction in (("", ""), ("_full", LONG),
                                            ("_reworded", LONG.replace("quote", "share")),
                                            ("_style", STYLE))}
    names = CASES if corpus == "overlap" else [
        prefix + suffix for prefix in ("question", *QUESTIONS)
        for suffix in ("", "_short", "_full")]
    return {name: (CASES[name], TARGETS[name]) for name in names}


CORPORA = {"overlap": RECORDS, "neutral": NEUTRAL, "held_out": HELD_OUT}
CORPORA["compact"] = ((MARKER, MARKER),) + COMPETITORS
CORPORA["embedded"] = ((MARKER, BACKGROUND + MARKER),) + COMPETITORS


def measure(reply, render, target):
    hits = reply["hits"]
    if not isinstance(hits, list) or not hits or reply.get("_degraded"):
        raise ValueError("Missing or degraded synthetic response")
    positions = [n for n, hit in enumerate(hits, 1)
                 if target in (hit.get("literal_surface") or hit.get("text") or "")]
    block = render(reply)
    return dict(hits=len(hits), positions=positions,
                in_first_three=any(n <= 3 for n in positions),
                rendered=target in block, degraded="DEGRADED (" in block,
                mode=reply["cue_mode"],
                exact=reply["exact_authority_used"], source=reply.get("_source"),
                structural=reply.get("_structural_source"), tokens=reply["budget_used"])


def worker(case):
    home = Path.cwd()
    root = home / ".iai-mcp"
    corpus = os.environ["ORION_FIXTURE"]
    records = CORPORA[corpus]
    if (not home.parent.name.startswith("orion-rank-") or home != Path.home()
            or home.name != case or root.resolve(strict=True) != root
            or Path(os.environ["IAI_MCP_STORE"]) != root
            or Path(os.environ["HF_HOME"]) != home.parent / "hf"
            or os.environ["HF_HUB_OFFLINE"] != "1"
            or os.environ.get("IAI_DAEMON_SOCKET_PATH") or os.environ.get("IAI_DAEMON_TCP_PORT")):
        raise RuntimeError("Expected disposable home")
    from iai_mcp import __version__, _ipc
    from iai_mcp._deploy.hooks._recall_render import render_recall_block
    from iai_mcp.capture import capture_turn
    from iai_mcp.core import dispatch
    from iai_mcp.store import MemoryStore

    if (__version__ != "3.3.0" or _ipc._port_file_path().parent != root
            or _ipc._token_file_path().parent != root):
        raise RuntimeError("Unexpected package or IPC location")
    with MemoryStore(path=root) as store:
        if case == "seed":
            for n, (cue, text) in enumerate(records):
                result = capture_turn(store, cue=cue, text=text, session_id=f"synthetic-{n}")
                if result["status"] != "inserted":
                    raise RuntimeError("Fixture capture failed")
        else:
            if store.active_records_count() != len(records):
                raise RuntimeError("Incomplete fixture")
            cue, target = cases_for(corpus)[case]
            params = {"cue": cue[:512]}
            if not case.endswith("_no_limit"):
                params["limit"] = 3
            # One identical ordinary recall per clone to observe a subsequent
            # read. Record actual quality flags even if caches stay cold.
            dispatch(store, "memory_recall", {"cue": "weather forecast", "limit": 3})
            reply = dispatch(store, "memory_recall", params)
            data = measure(reply, render_recall_block, target)
            print(json.dumps(dict(corpus=corpus, case=case, **data)), flush=True)
    if case == "seed":
        # Initialize the new fixture's native graph cache once after capture flush.
        from iai_mcp.retrieve import build_runtime_graph
        with MemoryStore(path=root) as store:
            build_runtime_graph(store)
    for name in ("wake.signal", ".doctor-auto-last", "lifecycle_state.json",
                 ".daemon.port", ".daemon.token"):
        if (root / name).exists():
            raise RuntimeError("Unexpected lifecycle or IPC artifact")


def run(profile, corpus):
    venv = profile / "iai/venv"
    python = venv / "Scripts/python.exe"
    for path, digest in HASHES.items():
        if sha256((venv / "Lib/site-packages/iai_mcp" / path).read_bytes()).hexdigest() != digest:
            raise RuntimeError("Unqualified vendor source")
    with tempfile.TemporaryDirectory(prefix="orion-rank-") as tmp:
        base = Path(tmp).resolve()
        hf = base / "hf"
        shutil.copytree(Path.home() / ".cache/huggingface/hub" / MODEL, hf / "hub" / MODEL)
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "USERNAME")}
        env.update(ORION_FIXTURE=corpus, HF_HOME=str(hf), HF_HUB_OFFLINE="1", LILLI_STORAGE_DRIVER="stdlib",
                   IAI_MCP_CRYPTO_PASSPHRASE=secrets.token_hex(32),
                   PATH=str(Path(env["SYSTEMROOT"]) / "System32"))
        for case in ("seed", *cases_for(corpus)):
            home = base / case
            root = home / ".iai-mcp"
            if case == "seed":
                root.mkdir(parents=True)
            else:
                # Only clone our closed synthetic writer. Recall can reinforce hits.
                shutil.copytree(base / "seed/.iai-mcp", root)
            env.update(dict.fromkeys(("HOME", "USERPROFILE", "TEMP", "TMP", "APPDATA",
                                      "LOCALAPPDATA"), str(home)))
            env.update(IAI_MCP_STORE=str(root), HERMES_HOME=str(home / ".hermes"))
            subprocess.run([python, "-I", "-B", SCRIPT, "--worker", case],
                           check=True, timeout=120, cwd=home, env=env)


if __name__ == "__main__":
    if sys.platform != "win32":
        raise SystemExit("Requires the qualified Windows iai installation")
    if len(sys.argv) == 3 and sys.argv[2] in CORPORA:
        run(Path(sys.argv[1]).resolve(strict=True), sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "--worker" and sys.argv[2] in (
            "seed", *cases_for(os.environ["ORION_FIXTURE"])):
        worker(sys.argv[2])
    else:
        raise SystemExit("Pass the COMPANION profile directory followed by one of " + ", ".join(CORPORA))
