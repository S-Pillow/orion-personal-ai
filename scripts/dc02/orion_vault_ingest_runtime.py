"""DC-02 pinned iai 3.3.0 maintenance runtime and native report acceptance."""
from __future__ import annotations

import importlib.metadata
import inspect
import os
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

from orion_vault_ingest_model import (
    AdapterError,
    DEFAULT_VAULT_ROOT,
    EXPECTED_IAI_VERSION,
    IaiRuntime,
    MetadataPaths,
    NoteSnapshot,
    MAX_SOURCE_FILE_BYTES,
    MAX_VAULT_FILES,
    SESSION_ID,
    SyncPlan,
    canonical_path,
)
from orion_vault_ingest_protect import NoteProtection, iai_pin, iai_records_for_tag


def _report_count(report: Mapping[str, Any], key: str, rel: str) -> int:
    value = report.get(key, 0)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise AdapterError(f"study_report_invalid:{rel}:{key}")
    return value


def validate_study_report(rel: str, report: Mapping[str, Any], *, native: bool) -> None:
    for key in ("skipped", "chars_truncated", "chunks_truncated"):
        if _report_count(report, key, rel):
            raise AdapterError(f"study_partial:{rel}:{key}={report.get(key)}")
    if not native:
        return
    required = ("chunks_total", "inserted", "reinforced", "skipped", "recall_tested", "recall_verified")
    for key in required:
        if key not in report:
            raise AdapterError(f"study_report_missing:{rel}:{key}")
    total = _report_count(report, "chunks_total", rel)
    inserted = _report_count(report, "inserted", rel)
    reinforced = _report_count(report, "reinforced", rel)
    skipped = _report_count(report, "skipped", rel)
    if inserted + reinforced + skipped != total:
        raise AdapterError(f"study_chunk_accounting_mismatch:{rel}")
    tested = _report_count(report, "recall_tested", rel)
    verified = _report_count(report, "recall_verified", rel)
    expected = min(5, inserted + reinforced)
    if tested != expected:
        raise AdapterError(f"study_recall_test_count_mismatch:{rel}:{tested}!={expected}")
    if verified != tested:
        raise AdapterError(f"study_recall_self_test_miss:{rel}:{verified}!={tested}")


def _is_native_study(fn: Any) -> bool:
    return getattr(fn, "__module__", "") == "iai_mcp.study" and getattr(fn, "__name__", "") == "study_document"


def apply_plan(
    store: Any,
    staged: Mapping[str, Path],
    plan: SyncPlan,
    study_document: Callable[..., Mapping[str, Any]],
    protection: NoteProtection | None = None,
) -> dict[str, Any]:
    reports: dict[str, Any] = {"studied": {}, "faded": {}}
    if protection is not None:
        reports["protected"] = {}
    native = _is_native_study(study_document)
    for rel in plan.new + plan.changed:
        path = staged.get(rel)
        if path is None:
            raise AdapterError(f"staged_source_missing:{rel}")
        since = datetime.now(timezone.utc)
        released = protection.release(store, rel) if protection is not None else 0
        try:
            report = study_document(store, path=path, source_name=rel, session_id=SESSION_ID, critic=None)
        except Exception as exc:
            raise AdapterError(f"study_call_failed:{rel}:{type(exc).__name__}") from exc
        if not isinstance(report, Mapping):
            raise AdapterError(f"study_invalid_report:{rel}")
        validate_study_report(rel, report, native=native)
        reports["studied"][rel] = dict(report)
        if protection is not None:
            outcome = protection.protect(store, rel, since, report)
            reports["protected"][rel] = {"released": released, **outcome}
    for rel in plan.deleted:
        # A deleted note's records must be unpinned first, or iai's fade
        # (a supersede of every chunk) skips them and they live forever.
        if protection is not None:
            protection.release(store, rel)
        try:
            report = study_document(store, text="", source_name=rel, session_id=SESSION_ID, critic=None)
        except Exception as exc:
            raise AdapterError(f"fade_call_failed:{rel}:{type(exc).__name__}") from exc
        if not isinstance(report, Mapping):
            raise AdapterError(f"fade_invalid_report:{rel}")
        validate_study_report(rel, report, native=native)
        reports["faded"][rel] = dict(report)
    return reports


def load_iai_runtime(expected_version: str = EXPECTED_IAI_VERSION) -> IaiRuntime:
    try:
        version = importlib.metadata.version("iai-pme")
    except importlib.metadata.PackageNotFoundError as exc:
        raise AdapterError("iai_pme_not_installed") from exc
    if version != expected_version:
        raise AdapterError(f"iai_version_mismatch:{version}!={expected_version}")
    try:
        from iai_mcp.hippo import AccessMode
        from iai_mcp.store import MemoryStore
        from iai_mcp.study import _doc_tag, study_document
        from iai_mcp.brainview import BrainView
    except Exception as exc:
        raise AdapterError(f"iai_import_failed:{type(exc).__name__}") from exc
    try:
        params = inspect.signature(study_document).parameters
        doc_params = inspect.signature(_doc_tag).parameters
    except (TypeError, ValueError) as exc:
        raise AdapterError("iai_signature_unavailable") from exc
    if "source_name" not in doc_params:
        raise AdapterError("iai_doc_tag_signature_mismatch")
    if not {"store", "path", "text", "source_name", "session_id", "critic"}.issubset(params):
        raise AdapterError("iai_study_signature_mismatch")
    if not callable(getattr(BrainView, "pin_direct", None)):
        raise AdapterError("iai_pin_unavailable")

    def open_store(root: Path):
        # Hippo's lower-level resolver gives IAI_MCP_STORE precedence over an
        # explicit path. Refuse a stale/conflicting env override before native
        # construction so Orion's pinned metadata/lock root cannot diverge from
        # the semantic DB root actually opened by iai.
        pinned = canonical_path(root)
        env_store = os.environ.get("IAI_MCP_STORE")
        if env_store:
            env_root = canonical_path(Path(env_store))
            if os.path.normcase(str(env_root)) != os.path.normcase(str(pinned)):
                raise AdapterError("iai_store_env_mismatch")

        # Mutating DC-02 applies are maintenance operations. Use iai's own
        # EXCLUSIVE Hippo lock so compliant daemon/Hermes/native clients cannot
        # coexist with this semantic write window. As the index-owning EXCLUSIVE
        # handle, persist the native derived recall index on clean close.
        return MemoryStore(pinned, access_mode=AccessMode.EXCLUSIVE, persist_index=True)

    return IaiRuntime(
        version=version,
        doc_tag=_doc_tag,
        study_document=study_document,
        open_store=open_store,
        note_protection=NoteProtection(
            doc_tag=_doc_tag,
            records_for_tag=iai_records_for_tag,
            pin=iai_pin,
        ),
    )


def result_payload(
    runtime: IaiRuntime,
    vault_root: Path,
    store_root: Path,
    paths: MetadataPaths,
    notes: list[NoteSnapshot],
    plan: SyncPlan,
    doc_tags: Mapping[str, str],
    applied: bool,
    pending_status: str,
    reports: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return the stable operator/result envelope without mutating any state."""
    return {
        "status": "applied" if applied else "planned",
        "iai_version": runtime.version,
        "session_id": SESSION_ID,
        "vault_root": str(vault_root.resolve(strict=True)),
        "store_root": str(store_root.expanduser().resolve(strict=False)),
        "state_file": str(paths.state),
        "pending_file": str(paths.pending),
        "file_count": len(notes),
        "pending_status": pending_status,
        "plan": asdict(plan),
        "doc_tags": dict(doc_tags),
        "reports": dict(reports or {}),
        "vault_mutation": False,
        "store_mutation": bool(applied and plan.mutation_count),
    }


def parse_args(argv: list[str] | None = None):
    import argparse
    parser = argparse.ArgumentParser(description="Plan or apply Orion Markdown ingestion through native iai 3.3.0.")
    parser.add_argument("--vault-root", type=Path, default=Path(os.environ.get("ORION_VAULT_ROOT", str(DEFAULT_VAULT_ROOT))))
    parser.add_argument("--store-root", type=Path, default=Path(os.environ.get("IAI_MCP_STORE", str(Path.home() / ".iai-mcp"))))
    parser.add_argument("--max-files", type=int, default=MAX_VAULT_FILES)
    parser.add_argument("--max-file-bytes", type=int, default=MAX_SOURCE_FILE_BYTES)
    parser.add_argument("--expected-files", type=int, default=None)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser.parse_args(argv)
