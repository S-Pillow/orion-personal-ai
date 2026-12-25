"""Stage a COMPANION recall hook that keeps other chats out of a new chat.

On a chat's first turn the installed hook adds ``iai-mcp session-start`` text.
iai 3.3.0 fills three of its sections with cut-off snippets (40 to 120
characters) of past messages and note fragments, chosen without looking at the
question: "Most recent work", "Topic communities" and "Key memories". A small
local model can answer one of those instead of the new question.

The staged hook drops those three unless the message itself looks back ("where
did we leave off", "continue"). Standing orders, session continuity, identity,
critical facts and later turns are unchanged. Output goes outside COMPANION; deployment is a separate owner step.
"""
import argparse
from hashlib import sha256
from pathlib import Path

HOOK = "iai-mcp-hermes-recall.py"
INSTALLED_HASH = "1f29187b1860d1d9e49559ada4cd9ad06c9a5319962c3a8c70abc38592f664a2"
STAGED_HASH = "1f533130bc0856fdfbd6850da7db1edb498c7dab44b97ea9751fb610df2f1e07"

ANCHOR = b"def main() -> int:"
CALL = b"    text = _session_start(session_id) if first else _per_turn(session_id)"

FOCUS = r'''_LOOKS_BACK = re.compile(
    r"(?i)^\s*(?:please\s+|let'?s\s+)?(?:continue|resume|keep\s+going|carry\s+on)\b"
    r"|\b(?:left|leave|leaving)\s+off\b|\bpick(?:ing)?\s+(?:\w+\s+){0,2}up\s+where\b"
    r"|\b(?:last|previous|prior|other|earlier)\s+(?:time|chat|conversation|session)\b"
    r"|\bwhat\s+(?:did|have|were|had)\s+we\b"
    r"|\bwhat\s+(?:did|have)\s+i\s+(?:just\s+)?(?:ask|asked|tell|told)\b"
    r"|\b(?:we|i|you)(?:'ve|\s+have|\s+were|\s+was)(?:\s+been)?(?:\s+just)?"
    r"\s+(?:working|talking|discussing|chatting|asking)\b"
    r"|\b(?:have\s+i|have\s+we|was\s+i|were\s+we)(?:\s+been)?(?:\s+just)?"
    r"\s+(?:working|talking|discussing|chatting|asking)\b"
)


_OTHER_CHATS = ("## Most recent work", "## Topic communities", "## Key memories")


def _new_chat(payload: dict, text: str) -> str:
    # iai lists snippets of messages from every chat here. In a new chat they
    # read as open questions, so keep them only when the user looks back.
    prompt = _field(payload, "user_message")
    if isinstance(prompt, str) and _LOOKS_BACK.search(prompt):
        return text
    # iai joins sections with a blank line and flattens each entry to one line.
    return "\n\n".join(
        part for part in text.replace("\r\n", "\n").split("\n\n")
        if not part.startswith(_OTHER_CHATS)
    )


'''


def candidate(source: bytes) -> bytes:
    if sha256(source).hexdigest() != INSTALLED_HASH:
        raise ValueError("Unqualified hook")
    if source.count(ANCHOR) != 1 or source.count(CALL) != 1:
        raise ValueError("Hook anchors drifted")
    sep = b"\r\n" if b"\r\n" in source else b"\n"
    updated = source.replace(ANCHOR, FOCUS.encode().replace(b"\n", sep) + ANCHOR).replace(
        CALL, CALL + sep + b"    if first:" + sep + b"        text = _new_chat(payload, text)")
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
