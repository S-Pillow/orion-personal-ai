"""Render Hermes-shaped completed and paused reminders through the real adapter and bridge.

Checks that a finished one-shot (Hermes 1.0.4 keeps it as enabled=false,
state=completed) offers no pause, resume or cancel control, while a paused
reminder keeps resume and cancel. Fixture only; no live Hermes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

HUD_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HUD_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from probe_reconnect_hydration import ReconnectFixture  # noqa: E402
from reminder_adapter import QUALIFIED_RELEASES, ReminderAdapter  # noqa: E402
from reminder_projection import ORION_REMINDER_PREFIX  # noqa: E402

OUT = Path("reminder-terminal-artifacts")


def hermes_job(job_id, title, **fields):
    job = {
        "job_id": job_id,
        "name": ORION_REMINDER_PREFIX + title,
        "schedule": "once at 2026-12-20 01:00",
        "deliver": "local",
        "next_run_at": None,
        "last_run_at": "2026-12-20T06:00:00+00:00",
        "last_status": "ok",
        "enabled": False,
        "state": "completed",
    }
    job.update(fields)
    return job


class HermesShapedCron:
    def __init__(self):
        self.calls = []
        self.jobs = [
            hermes_job("done1", "Finished one-shot"),
            hermes_job(
                "paused1", "Paused recurring", schedule="every 2h",
                next_run_at="2026-12-20T10:00:00+00:00", last_status=None,
                last_run_at=None, state="paused",
            ),
        ]

    def __call__(self, *, action, **kwargs):
        self.calls.append(action)
        if action != "list":
            raise AssertionError(f"probe sent mutation to Hermes: {action}")
        return json.dumps({"success": True, "gateway_running": True,
                           "count": len(self.jobs), "jobs": self.jobs})


def main() -> dict:
    OUT.mkdir(exist_ok=True)
    cron = HermesShapedCron()
    adapter = ReminderAdapter(
        cronjob_fn=cron, latest_executions_fn=lambda _ids: {},
        list_executions_fn=lambda **_kw: [],
        hermes_head=(head := next(iter(QUALIFIED_RELEASES))), hermes_version=QUALIFIED_RELEASES[head]["version"],
    )
    fixture = ReconnectFixture()
    fixture.orion.state.reminder_adapter = adapter
    results = {}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for width, height in ((1366, 768), (1920, 1080)):
                page = browser.new_page(viewport={"width": width, "height": height})
                errors = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                page.goto(fixture.origin)
                page.locator('[data-workspace-target="reminders"]').click()
                expect(page.locator("#reminderCount")).to_have_text("2")

                done = page.locator('.reminder-entry[data-reminder-state="completed"]')
                paused = page.locator('.reminder-entry[data-reminder-state="paused"]')
                expect(done).to_have_count(1)
                expect(paused).to_have_count(1)
                expect(done.locator(".reminder-state")).to_have_text("COMPLETED")

                done_actions = done.locator("[data-reminder-action]")
                paused_actions = paused.locator("[data-reminder-action]")
                observed = {
                    "completed": [done_actions.nth(i).get_attribute("data-reminder-action")
                                  for i in range(done_actions.count())],
                    "paused": [paused_actions.nth(i).get_attribute("data-reminder-action")
                               for i in range(paused_actions.count())],
                }
                assert observed["completed"] == ["history"], observed
                assert observed["paused"] == ["resume", "history", "cancel"], observed

                # Keyboard: the only control on the finished card is reachable.
                done.locator('[data-reminder-action="history"]').focus()
                expect(done.locator('[data-reminder-action="history"]')).to_be_focused()

                shot = OUT / f"terminal-controls-{width}x{height}.png"
                page.locator('[data-workspace-pane="reminders"]').screenshot(path=str(shot))
                assert not errors, errors
                results[f"{width}x{height}"] = {**observed, "screenshot": str(shot)}
                page.close()
            browser.close()
    finally:
        fixture.close()

    assert set(cron.calls) == {"list"}, cron.calls
    results["hermes_actions"] = sorted(set(cron.calls))
    return results


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
