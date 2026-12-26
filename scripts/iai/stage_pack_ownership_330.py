"""Stage strict next-turn pack ownership for the COMPANION iai recall hook.

The installed hook (INSTALLED_HASH, the query-accelerated 3.3.0 hook) admits
the global ``.next-turn-pack.cached.md`` unless its state file parses and names
a *different* session. Missing, malformed, non-object or id-less state let a
prior session's pack through. iai 3.3.0 ``foresight`` writes the global pair
only for id-less writers; a session with an id owns exactly its per-session
pair. This replacement applies that rule in the hook:

* a turn with a session id reads only its own per-session pack, and only when
  that pack's state parses to an object whose ``session_id`` equals the turn's
  exact id;
* a turn without a usable id (absent, empty or ``-``) keeps the global pack;
* the working tier is unchanged.

Only ``_per_turn`` is replaced. Output goes outside COMPANION; deployment is a
separate owner decision.
"""
import argparse
from hashlib import sha256
from pathlib import Path

HOOK = "iai-mcp-hermes-recall.py"
INSTALLED_HASH = "1f29187b1860d1d9e49559ada4cd9ad06c9a5319962c3a8c70abc38592f664a2"
STAGED_HASH = "0dffe27d9befed25bf09ea4b8777b691c4342261fe9ea7cf8cc8c182d47542bc"

START = b"def _per_turn(session_id: str) -> str:"
END = b"def _with_query(payload: dict, cached: str) -> str:"

PER_TURN = r'''def _owned_state(path: Path, session_id: str) -> bool:
    # The per-session state must prove ownership. Anything else excludes the pack.
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return False
    return isinstance(state, dict) and state.get("session_id") == session_id


def _per_turn(session_id: str) -> str:
    root = _root()
    sid = _safe_session(session_id)
    session_bound = bool(sid) and sid != "-"
    parts: list[str] = []

    if session_bound:
        pack = root / f".next-turn-pack.{sid}.cached.md"
        pack_text = _read_fresh(pack, 2700, 6144)
        if pack_text and not _owned_state(
                root / f".next-turn-pack.{sid}.state.json", session_id):
            pack_text = ""
    else:
        # Only id-less writers publish the global pair.
        pack_text = _read_fresh(root / ".next-turn-pack.cached.md", 2700, 6144)

    if pack_text:
        parts.append(
            "<iai-mcp-foresight>\n"
            + pack_text
            + "\n</iai-mcp-foresight>"
        )

    if sid:
        working = root / f".working-tier.{sid}.cached.md"
        working_text = _read_fresh(working, 7200, 4096)

        if working_text:
            parts.append(
                "<iai-mcp-working-tier>\n"
                + working_text
                + "\n</iai-mcp-working-tier>"
            )

    return "\n".join(parts)


'''


def candidate(source: bytes) -> bytes:
    if sha256(source).hexdigest() != INSTALLED_HASH:
        raise ValueError("Unqualified hook")
    if source.count(START) != 1 or source.count(END) != 1:
        raise ValueError("Hook anchors drifted")
    sep = b"\r\n" if b"\r\n" in source else b"\n"
    start, end = source.index(START), source.index(END)
    if end < start:
        raise ValueError("Hook anchors out of order")
    updated = source[:start] + PER_TURN.encode().replace(b"\n", sep) + source[end:]
    compile(updated, HOOK, "exec")
    return updated


def stage(profile: Path, output: Path) -> str:
    if output.resolve().is_relative_to(profile.resolve()):
        raise ValueError("Output must be outside COMPANION")
    source = (profile / "agent-hooks" / HOOK).read_bytes()
    # Re-staging over an already-deployed hook returns it unchanged.
    data = source if sha256(source).hexdigest() == STAGED_HASH else candidate(source)
    if sha256(data).hexdigest() != STAGED_HASH:
        raise ValueError("Unexpected staged hook output")
    with output.open("xb") as f:
        f.write(data)
    return sha256(data).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("profile", type=Path, help="COMPANION profile directory")
    parser.add_argument("output", type=Path, help="new file outside COMPANION")
    args = parser.parse_args()
    print(stage(args.profile, args.output))
