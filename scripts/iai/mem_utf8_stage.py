"""Stage the exact observed iai 3.3.0 Windows recall hook correction.

Never installs or executes a hook. The operator supplies both original artifacts
and a new output path outside the installed environment.
"""

import argparse
import hashlib
from pathlib import Path

ORIGINAL_SHA256 = "b5f5542374d2bfcd7f07dcc108a83ab3bc81626ff54c633349aeb577c04115b6"
OLD = b'print(json.dumps({"context": text}, ensure_ascii=False))'
NEW = b'print(json.dumps({"context": text}, ensure_ascii=True))'


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def corrected_bytes(active: bytes, template: bytes) -> bytes:
    if active != template or digest(active) != ORIGINAL_SHA256:
        raise ValueError("Both original hooks must match the qualified SHA256")
    if active.count(OLD) != 1 or NEW in active:
        raise ValueError("Expected exactly one unmodified serialization statement")
    corrected = active.replace(OLD, NEW, 1)
    if corrected.replace(NEW, OLD, 1) != active:
        raise ValueError("Correction is not reversible byte-for-byte")
    return corrected


def stage(active_path: Path, template_path: Path, output: Path) -> str:
    if active_path.samefile(template_path):
        raise ValueError("Two distinct original artifacts are required")
    corrected = corrected_bytes(active_path.read_bytes(), template_path.read_bytes())
    # Exclusive creation prevents overwriting originals, existing output or symlinks.
    with output.open("xb") as stream:
        stream.write(corrected)
    return digest(corrected)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--active", type=Path, required=True)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        sha = stage(args.active, args.template, args.output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"MEM-UTF8 staging refused/failed: {exc}\n")
    print(f"MEM-UTF8 staged SHA256: {sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
