"""Protect what Steven approved about Orion's living face.

See docs/design/living-orion/README.md. How he looks and moves may be tuned;
what he may claim, load or control may not.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "static"
FILES = ("living-face.js", "living-face-motion.js", "living-face-shader.js", "observatory-sky.js")
CODE = {name: (STATIC / name).read_text(encoding="utf-8") for name in FILES}
BRIDGE = (ROOT / "orion_hud_bridge.py").read_text(encoding="utf-8")
INDEX = (STATIC / "index.html").read_text(encoding="utf-8")
APP = (STATIC / "app.js").read_text(encoding="utf-8")
LAYOUT = (STATIC / "target-layout.css").read_text(encoding="utf-8")


class LivingFaceTests(unittest.TestCase):
    def test_every_file_is_served_and_every_import_resolves(self):
        for name in FILES:
            self.assertIn(f'"/{name}": ("{name}", "text/javascript; charset=utf-8")', BRIDGE)
        for name, code in {**CODE, "app.js": APP}.items():
            for target in re.findall(r'from "\./([^"]+)"', code):
                with self.subTest(file=name, imports=target):
                    self.assertTrue((STATIC / target).is_file())
                    self.assertIn(f'"/{target}"', BRIDGE)

    def test_face_only_presents(self):
        for name, code in CODE.items():
            for token in (
                "fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon",
                "localStorage", "sessionStorage", "getUserMedia", "mediaDevices",
                "innerHTML", "/api/", "http:", "https:", "eval(", "new Function",
            ):
                with self.subTest(file=name, token=token):
                    self.assertNotIn(token, code)

    def test_face_follows_real_state_and_cannot_set_it(self):
        face = CODE["living-face.js"]
        self.assertIn("faceModeFor(root.dataset.coreState)", face)
        self.assertNotRegex(face, r"dataset\.coreState\s*=[^=]")
        self.assertNotRegex(face, r"dataset\.attentionTarget\s*=[^=]")
        # His mouth moves only where real answer text arrives.
        self.assertEqual(APP.count("livingFace.speak()"), 1)
        delta = APP[APP.index('case "assistant.delta"'):APP.index('case "tool.progress"')]
        self.assertIn("livingFace.speak();", delta)

    def test_orb_stays_as_the_fallback(self):
        self.assertIn('class="core-orb"', INDEX)
        self.assertNotIn("data-face=", INDEX)
        self.assertIn('.core-stage[data-face="living"] .core-orb { visibility: hidden; }', LAYOUT)
        hides = [line for line in LAYOUT.splitlines() if ".core-orb" in line and "hidden" in line]
        self.assertEqual(len(hides), 1)
        for token in ("webglcontextlost", "webglcontextrestored", "SOFTWARE_3D", 'get("face") === "orb"'):
            self.assertIn(token, CODE["living-face.js"])

    def test_eyes_keep_the_orbs_outline(self):
        # The same curve control points as coreEyeLeftShape: 148 141 142 154 / 148 165 166 154.
        self.assertIn("M86 148 C101 141 123 142 143 154 C125 166 102 165 86 148Z", INDEX)
        self.assertIn("148.*i*i*i+423.*t*i*i+426.*t*t*i+154.*t*t*t", CODE["living-face-shader.js"])
        self.assertIn("148.*i*i*i+495.*t*i*i+498.*t*t*i+154.*t*t*t", CODE["living-face-shader.js"])

    def test_stops_when_it_should(self):
        face = CODE["living-face.js"]
        self.assertIn("prefers-reduced-motion: reduce", face)
        self.assertIn('document.visibilityState !== "hidden"', face)
        self.assertIn('workspace.dataset.workspace === "conversation"', face)


if __name__ == "__main__":
    unittest.main()
