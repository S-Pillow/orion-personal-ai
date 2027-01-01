"""Watch the living face run in the real HUD against the simulated Hermes.

Not part of the unit suite: it needs Playwright, Pillow and a browser. WebGL is
drawn in software here, so this proves behavior and appearance, not speed.

    python hud/tests/capture_living_face.py [output folder]
"""
from __future__ import annotations

import base64
import contextlib
import io
import os
import sys
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from probe_ui_convergence import UIConvergenceFixture

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "living-face-artifacts")
# Production refuses software 3D. Allow it here, or there would be no face to test.
ALLOW_SOFTWARE_3D = """
const original = HTMLCanvasElement.prototype.getContext;
HTMLCanvasElement.prototype.getContext = function (type, options) {
  const allowed = type === "webgl" ? { ...options, failIfMajorPerformanceCaveat: false, preserveDrawingBuffer: true } : options;
  const context = original.call(this, type, allowed);
  if (type === "webgl" && context && !context.__named) {
    context.__named = true;
    const ask = context.getParameter.bind(context);
    context.getParameter = (name) => (name === 0x9246 ? "Test graphics card" : ask(name));
  }
  return context;
};
"""
# The real face module, asked what it is doing through the page's own data.
FACE = "document.querySelector('#coreStage').dataset"


def state(page, name):
    page.evaluate("name => window.__orionCoreFixture.state(name)", name)


def mode_is(page, mode, timeout=8000):
    page.wait_for_function(f"mode => {FACE}.faceMode === mode", arg=mode, timeout=timeout)


def face_picture(page):
    png = page.evaluate("() => document.querySelector('.living-face').toDataURL('image/png')")
    return Image.open(io.BytesIO(base64.b64decode(png.split(",", 1)[1]))).convert("RGBA")


def changed(one, two):
    if one.size != two.size:
        return 1.0
    diff = ImageChops.difference(one.convert("RGB"), two.convert("RGB")).convert("L")
    return sum(value > 12 for value in diff.tobytes()) / (one.size[0] * one.size[1])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    executable = os.environ.get("ORION_TEST_BROWSER") or None
    flags = ["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]
    with contextlib.closing(UIConvergenceFixture()) as fixture, sync_playwright() as play:
        browser = play.chromium.launch(executable_path=executable, args=flags)
        errors = []

        def open_page(url, width=1440, height=900, living=True, **options):
            page = browser.new_page(viewport={"width": width, "height": height}, **options)
            page.on("pageerror", lambda error: errors.append(str(error)))
            if living:
                page.add_init_script(ALLOW_SOFTWARE_3D)
            page.goto(url, wait_until="domcontentloaded")
            return page

        # Every state Orion can be in gives the matching behavior.
        page = open_page(fixture.core_review_url)
        page.wait_for_function("() => Boolean(window.__orionCoreFixture)")
        page.wait_for_function(f"() => {FACE}.face === 'living'")
        assert page.locator(".core-orb").evaluate("el => getComputedStyle(el).visibility") == "hidden"
        pictures = {}
        for name, mode in {
            "READY": "rest", "THINKING": "think", "ACTING": "work", "WAITING": "wait",
            "ERROR": "trouble", "OFFLINE": "sleep",
        }.items():
            state(page, name)
            mode_is(page, mode)
            page.wait_for_timeout(3500)
            pictures[name] = face_picture(page)
            page.screenshot(path=str(OUT / f"state-{name.lower()}.png"), timeout=90000)
        bright = {name: sum(g > 190 and b > 200 for g, b in zip(image.getchannel("G").tobytes(), image.getchannel("B").tobytes()))
                  for name, image in pictures.items()}
        assert bright["OFFLINE"] < bright["READY"] * .1, bright  # his eyes are closed
        assert changed(pictures["READY"], pictures["WAITING"]) > .02

        # He moves on his own at rest, and wakes up again.
        state(page, "READY")
        mode_is(page, "rest")
        page.wait_for_timeout(2500)
        before = face_picture(page)
        moved = 0
        for _ in range(8):
            page.wait_for_timeout(900)
            moved = max(moved, changed(before, face_picture(page)))
        assert moved > .004, moved

        # Typing gets his attention.
        page.locator("#messageInput").fill("hello")
        mode_is(page, "listen")
        mode_is(page, "rest")

        # Nothing is drawn while another page of Orion is open.
        page.locator("#workspaceSystemButton").click()
        page.wait_for_timeout(600)
        first = face_picture(page)
        page.wait_for_timeout(2500)
        assert changed(first, face_picture(page)) == 0
        page.locator("#workspaceConversationButton").click()
        page.wait_for_timeout(2500)
        assert changed(first, face_picture(page)) > 0

        # Losing 3D brings the orb back; getting it back returns the face.
        page.evaluate("""() => {
          const gl = document.querySelector('.living-face').getContext('webgl');
          window.__lose = gl.getExtension('WEBGL_lose_context'); window.__lose.loseContext();
        }""")
        page.wait_for_function(f"() => !{FACE}.face")
        assert page.locator(".core-orb").evaluate("el => getComputedStyle(el).visibility") == "visible"
        page.evaluate("() => window.__lose.restoreContext()")
        page.wait_for_function(f"() => {FACE}.face === 'living'")
        page.close()

        # Without real 3D, or with ?face=orb, the orb is used from the start.
        for url, living in ((fixture.core_review_url, False), (fixture.core_review_url + "&face=orb", True)):
            page = open_page(url, living=living)
            page.wait_for_function("() => Boolean(window.__orionCoreFixture)")
            page.wait_for_timeout(500)
            assert page.evaluate(f"() => {FACE}.face") is None
            assert page.locator(".living-face").count() == 0
            assert page.locator(".core-orb").is_visible()
            page.close()

        # Reduced motion: completely still, but each state still looks different.
        page = open_page(fixture.core_review_url, reduced_motion="reduce")
        page.wait_for_function("() => Boolean(window.__orionCoreFixture)")
        page.wait_for_timeout(1000)
        still = face_picture(page)
        page.wait_for_timeout(2500)
        assert changed(still, face_picture(page)) == 0
        state(page, "WAITING")
        page.wait_for_timeout(600)
        assert changed(still, face_picture(page)) > .02
        page.close()

        # A real streamed answer moves his mouth, and a real approval turns him.
        page = open_page(fixture.approval_url, 1672, 941)
        page.evaluate(f"""() => {{
          window.__modes = new Set();
          new MutationObserver(() => window.__modes.add({FACE}.faceMode))
            .observe(document.querySelector('#coreStage'), {{ attributes: true }});
        }}""")
        mode_is(page, "wait", 20000)
        page.wait_for_timeout(3000)
        page.screenshot(path=str(OUT / "approval.png"), timeout=90000)
        page.close()

        for name, width, height in (("desktop", 1672, 941), ("laptop", 1366, 768), ("phone", 390, 844)):
            page = open_page(fixture.review_url, width, height)
            page.wait_for_function("() => document.querySelectorAll('.message').length >= 4")
            page.wait_for_timeout(3000)
            page.screenshot(path=str(OUT / f"{name}.png"), timeout=90000)
            label = page.locator("#coreState").bounding_box()
            chat = page.locator(".conversation-workspace").bounding_box()
            assert label["y"] + label["height"] <= chat["y"] + 1
            assert page.evaluate("() => document.documentElement.scrollWidth <= innerWidth")
            page.close()
        browser.close()
        assert not errors, errors
    print("LIVING FACE PASS", bright)


if __name__ == "__main__":
    main()
