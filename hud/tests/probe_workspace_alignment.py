"""Check that every secondary workspace occupies the same box as Conversation.

Regression for the shell grid opening an implicit second column when a
secondary pane spans both rows over the hero, which pushed System, Memory and
Reminders under the right rail. Fixture only; no live Hermes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))

from probe_reconnect_hydration import ReconnectFixture  # noqa: E402

VIEWPORTS = ((390, 844), (900, 900), (1280, 720), (1366, 768), (1920, 1080))
SECONDARY = ("system", "memory", "reminders")

MEASURE = """() => {
  const box = s => { const e = document.querySelector(s);
    if (!e || e.hidden) return null; const b = e.getBoundingClientRect();
    return [Math.round(b.left), Math.round(b.right)]; };
  const pane = document.querySelector('.workspace-pane:not([hidden])');
  const b = pane.getBoundingClientRect();
  return {
    pane: [Math.round(b.left), Math.round(b.right)],
    columns: getComputedStyle(document.querySelector('.workspace-shell')).gridTemplateColumns,
    rightRail: box('.activity-sidebar'),
    rightRailPositioned: getComputedStyle(document.querySelector('.activity-sidebar')).position,
  };
}"""


def main() -> dict:
    fixture = ReconnectFixture()
    results = {}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for width, height in VIEWPORTS:
                page = browser.new_page(viewport={"width": width, "height": height})
                errors = []
                page.on("pageerror", lambda exc: errors.append(str(exc)))
                page.goto(fixture.origin)
                page.wait_for_timeout(300)
                base = page.evaluate(MEASURE)
                row = {"conversation": base["pane"]}
                for name in SECONDARY:
                    tab = page.locator(f'[data-workspace-target="{name}"]')
                    if tab.count() == 0:
                        continue
                    tab.click()
                    page.wait_for_timeout(150)
                    seen = page.evaluate(MEASURE)
                    assert " " not in seen["columns"].strip(), (width, name, seen)
                    assert seen["pane"] == base["pane"], (width, name, seen, base)
                    if seen["rightRailPositioned"] == "absolute":
                        assert seen["pane"][1] <= seen["rightRail"][0], (width, name, seen)
                    row[name] = seen["pane"]
                assert not errors, errors
                results[f"{width}x{height}"] = row
                page.close()
            browser.close()
    finally:
        fixture.close()
    return results


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
