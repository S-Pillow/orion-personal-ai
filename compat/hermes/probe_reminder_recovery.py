"""Hermes reminder recovery exercise in a fresh, network-denied disposable home.

Run with that Hermes version's Python, -I -B, and its source path. Add
--save-failure for the interrupted job-store write.
"""
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch


def check(condition, label):
    if not condition:
        raise RuntimeError(label)


def worker(step):
    home = Path.cwd()
    check(home.name.startswith("orion-rem-") and Path.home() == home
          and Path(os.environ["HERMES_HOME"]).resolve() == home, "isolation")

    def guard(event, args):
        if event in ("socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto"):
            raise RuntimeError("network forbidden")
    sys.addaudithook(guard)
    from cron import jobs, executions as ledger, delivery_queue as queue
    path = jobs._current_cron_store().jobs_file
    db = ledger.EXECUTIONS_FILE or (ledger.get_hermes_home() / "cron/executions.db")
    check(path.resolve() == home / "cron/jobs.json"
          and queue.queue_path().resolve().is_relative_to(home)
          and db.resolve() == home / "cron/executions.db",
          "unexpected cron location")
    if step in ("save_failure", "restart_after_failure"):
        from cron.occurrences import completed_occurrence
        effects = home / "effects.txt"

        def record_effect(job, content, for_failure):
            with effects.open("a", encoding="ascii") as stream:
                stream.write(job["id"] + "\n")

        if step == "save_failure":
            check(not path.exists(), "fresh store required")
            now = datetime.now(timezone.utc)
            jobs.create_job(prompt="synthetic", name="save failure", deliver="local",
                            schedule=(now + timedelta(minutes=10)).isoformat())
            job, = jobs.load_jobs()
            slot = (now - timedelta(seconds=10)).isoformat()
            job["next_run_at"] = job["schedule"]["run_at"] = slot
            jobs.save_jobs([job])
            due, = jobs.get_due_jobs()
            check(jobs.claim_job_for_fire(due["id"], occurrence=slot), "first claim")
            attempt = ledger.create_execution(job["id"], source="scheduled", scheduled_instant=slot)
            eid = attempt["id"]
            ledger.mark_execution_running(eid)
            queue.enqueue(eid, job, "synthetic")
            ledger.finish_execution(eid, success=True, delivery_outcome="queued")
            check(queue.drain(record_effect) == 1, "synthetic effect")
            before = path.read_bytes()

            def interrupted_replace(src, dst):
                check(Path(dst).resolve() == path.resolve() and Path(src).is_file(), "replace scope")
                raise OSError("synthetic replacement failure")

            with patch.object(jobs, "atomic_replace", interrupted_replace):
                try:
                    jobs.mark_job_run(job["id"], True, execution_id=eid)
                except OSError as exc:
                    check(str(exc) == "synthetic replacement failure", "unexpected failure")
                else:
                    raise RuntimeError("save fault missed")
            check(path.read_bytes() == before, "partial job store")
            print("post-effect replacement fault preserved previous bytes")
        else:
            job, = jobs.load_jobs()
            slot = job["schedule"]["run_at"]
            entry, = ledger.list_executions()
            check(entry["delivery_outcome"] == "delivered" and completed_occurrence(job, slot),
                  "missing durable evidence")
            # Discount the short-lived claim in this disposable retry. The
            # exact occurrence ledger must independently prevent re-dispatch.
            check(not jobs.claim_job_for_fire(job["id"], occurrence=slot, claim_ttl_seconds=0),
                  "second claim")
            check(not jobs.get_due_jobs() and queue.drain(record_effect) == 0, "restart replay")
            check(effects.read_text(encoding="ascii").splitlines() == [job["id"]], "effect count")
            print("restart preserved one delivered occurrence, no second claim or callback")
        return

    if step == "seed":
        check(not path.exists(), "fresh store required")
        check(jobs.parse_schedule("1m")["kind"] == "interval", "duration semantics changed")
        future = (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
        for name in ("missed", "catchup", "paused", "failed", "later", "abandoned"):
            jobs.create_job(prompt="synthetic", name=name, schedule=future, deliver="local",
                            paused=name == "paused", catch_up=name == "catchup")
        rows = jobs.load_jobs()
        past = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
        for row in rows:
            check(row["schedule"]["kind"] == "once", "expected one-time schedules")
            if row["name"] in ("missed", "catchup"):
                row["next_run_at"] = row["schedule"]["run_at"] = past
        jobs.save_jobs(rows)
        return

    if step == "corrupt":
        path.write_bytes(b'{"jobs":[')
        for operation in (jobs.load_jobs, lambda: jobs.save_jobs([])):
            try:
                operation()
            except (RuntimeError, ValueError):
                pass
            else:
                raise RuntimeError("malformed store accepted")
            check(path.read_bytes() == b'{"jobs":[', "corruption overwritten")
        print("malformed store preserved")
        return

    rows = {r["name"]: r for r in jobs.load_jobs()}
    due = jobs.get_due_jobs()
    if step == "run":
        check([r["name"] for r in due] == ["catchup"], "missed/paused policy")
        missed = ledger.latest_execution(rows["missed"]["id"])
        check(missed and missed["status"] == "missed" and missed["scheduled_instant"]
              and not missed["started_at"], "missed history")
        check(not any(r["id"] == rows["missed"]["id"] for r in jobs.load_jobs()),
              "expired one-shot was not retired")
        job = due[0]
        slot = job["next_run_at"]
        check(jobs.claim_job_for_fire(job["id"], occurrence=slot), "first claim")
        check(not jobs.claim_job_for_fire(job["id"], occurrence=slot), "duplicate claim")
        print("stale skip, explicit catch-up, pause and duplicate claim passed")
        for name in ("catchup", "failed", "later", "abandoned"):
            record = rows[name]
            attempt = ledger.create_execution(record["id"], source="scheduled",
                                              scheduled_instant=record["next_run_at"])
            eid = attempt["id"]
            ledger.mark_execution_running(eid)
            queue.enqueue(eid, record, "synthetic")
            queue.enqueue(eid, record, "synthetic")
            if name == "abandoned":
                check(queue.claim_next(execution_id=eid), "in-flight delivery")
                # End this process with committed running and sending records.
                return
            ledger.finish_execution(eid, success=True, delivery_outcome="queued")
            if name == "catchup":
                check(jobs.mark_job_run(record["id"], True, execution_id=eid), "one-shot completion")
    elif step == "recover":
        check(not due, "catch-up replay")
        check(ledger.recover_interrupted_executions() == 1, "orphan recovery")
        check(ledger.recover_interrupted_executions() == 0, "orphan replay")
        calls = []

        def fake_send(job, content, for_failure):
            calls.append(job["name"])
            if job["name"] == "failed":
                raise TimeoutError("synthetic timeout")

        check(queue.drain(fake_send) == 3, "delivery count")
        check(queue.drain(fake_send) == 0, "delivery replay")
        check(sorted(calls) == ["catchup", "failed", "later"], "send set")
        print("independent failed and successful deliveries, no duplicate callback")
    elif step == "verify":
        check(not due and not queue.claim_next(), "restart replay")
        records = ledger.list_executions()
        check(len(records) == 5, "unexpected evidence count")
        states = []
        for r in records:
            if r["status"] == "missed":
                continue
            status = queue.get_status(r["id"])["status"]
            check(r["scheduled_instant"] and r["finished_at"], "missing timestamps")
            states.append((r["status"], status, r["delivery_outcome"]))
            if r["status"] == "unknown":
                check(r["error_class"], "unclassified orphan")
        print("execution / queue / ledger delivery", sorted(states))
        check(sorted(s[1] for s in states) == ["delivered", "delivered", "failed", "unknown"],
              "unexpected queue outcomes")
        check(("unknown", "unknown") in [(s[0], s[1]) for s in states], "ambiguous delivery replay")
        check(sum(s[2] == "delivered" for s in states) == 2
              and ("completed", "failed", "failed") in states, "delivery settlement")
        # Ledger success is distinct from callback success. Also check a
        # failed execution with no handoff to delivery at all.
        paused = rows["paused"]
        attempt = ledger.create_execution(paused["id"], source="synthetic",
                                          scheduled_instant=paused["schedule"]["run_at"])
        eid = attempt["id"]
        ledger.mark_execution_running(eid)
        ledger.finish_execution(eid, success=False, error="synthetic timeout")
        ledger.finish_execution(eid, success=True)
        failed = ledger.get_execution(eid)
        check(failed["status"] == "failed" and failed["error_class"] == "timeout"
              and not queue.get_status(eid), "failed execution overwritten or dispatched")
        print("terminal failure immutable and classified")


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--child":
        sys.path.insert(0, sys.argv[3])
        worker(sys.argv[2])
        return
    args = [a for a in sys.argv[1:] if a != "--save-failure"]
    check(len(args) == 1, "Pass the Hermes source path")
    source = Path(args[0]).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="orion-rem-") as tmp:
        home = Path(tmp).resolve()
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "USERNAME", "PATH")
               if k in os.environ}
        env.update(dict.fromkeys(("HOME", "USERPROFILE", "TEMP", "TMP", "TMPDIR", "APPDATA",
                                  "LOCALAPPDATA", "HERMES_HOME"), str(home)))
        steps = (("save_failure", "restart_after_failure") if "--save-failure" in sys.argv
                 else ("seed", "run", "recover", "verify", "corrupt"))
        for step in steps:
            subprocess.run([sys.executable, "-I", "-B", Path(__file__).resolve(), "--child", step, source],
                           check=True, env=env, cwd=home, timeout=120)


if __name__ == "__main__":
    main()
