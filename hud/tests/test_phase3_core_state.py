from __future__ import annotations

import unittest
from pathlib import Path


HUD_ROOT = Path(__file__).resolve().parents[1]

BRIDGE = (HUD_ROOT / "orion_hud_bridge.py").read_text(
    encoding="utf-8"
)
INDEX = (HUD_ROOT / "static" / "index.html").read_text(
    encoding="utf-8"
)
APP = (HUD_ROOT / "static" / "app.js").read_text(
    encoding="utf-8"
)
CORE = (HUD_ROOT / "static" / "core-state.js").read_text(
    encoding="utf-8"
)
STYLES = (HUD_ROOT / "static" / "styles.css").read_text(
    encoding="utf-8"
)
TARGET = (HUD_ROOT / "static" / "target-layout.css").read_text(
    encoding="utf-8"
)


class Phase3CoreStateContractTests(unittest.TestCase):
    def test_core_module_is_explicitly_allowlisted_and_loaded(self):
        self.assertIn(
            '"/core-state.js": '
            '("core-state.js", "text/javascript; charset=utf-8")',
            BRIDGE,
        )
        self.assertIn(
            '<script type="module" src="/app.js"></script>',
            INDEX,
        )
        self.assertIn(
            'import { installCorePresence } '
            'from "./core-state.js";',
            APP,
        )

    def test_app_feeds_observed_state_into_core_presentation(self):
        self.assertIn(
            "const corePresence = installCorePresence(",
            APP,
        )
        self.assertIn(
            "corePresence.update(name);",
            APP,
        )

        for state in (
            "ACTING",
            "WAITING",
            "DEGRADED",
            "OFFLINE",
            "ERROR",
            "STOPPING",
            "THINKING",
        ):
            with self.subTest(state=state):
                self.assertIn(
                    f'setCore("{state}"',
                    APP,
                )

    def test_operational_state_does_not_force_attention_direction(self):
        self.assertIn('return "forward";', CORE)
        self.assertNotIn('WAITING: "right"', CORE)
        self.assertNotIn('ERROR: "left"', CORE)
        self.assertIn("function setGaze(value, duration = 0)", CORE)
        self.assertIn("function glance(value, duration = 520)", CORE)

    def test_core_state_and_gaze_are_testable_dom_data(self):
        self.assertIn("root.dataset.coreState = state;", CORE)
        self.assertIn('root.dataset.gaze = "forward";', CORE)
        self.assertIn('data-core-state="READY"', INDEX)
        self.assertIn('data-gaze="forward"', INDEX)
        self.assertIn("root.dataset.blinkPhase", CORE)

    def test_presence_motion_uses_independent_lids_and_attention(self):
        for token in (
            "blink-closing",
            "blink-closed",
            "blink-opening",
            "BLINK_TIMING",
            "closing: 80",
            "closed: 30",
            "opening: 140",
            "randomDelay(3600, 4000)",
        ):
            with self.subTest(token=token):
                self.assertIn(token, CORE)

        self.assertIn('class="core-eye-aperture"', INDEX)
        self.assertIn('class="core-eye-content core-eye-content-left"', INDEX)
        self.assertIn('class="core-eye-lid core-eye-lid-top"', INDEX)
        self.assertIn(".core-stage.blink-closing .core-eye-lid-top", TARGET)
        self.assertNotIn("scaleY(.08)", TARGET)
        self.assertNotIn("scheduleSaccade", CORE)

    def test_reduced_motion_disables_generated_motion(self):
        self.assertIn(
            'matchMedia("(prefers-reduced-motion: reduce)")',
            CORE,
        )
        self.assertIn(
            'root.dataset.motion = "reduced";',
            CORE,
        )
        self.assertIn(
            "@media (prefers-reduced-motion: reduce)",
            TARGET,
        )

    def test_core_module_has_no_runtime_or_data_authority(self):
        forbidden = (
            "fetch(",
            "XMLHttpRequest",
            "WebSocket",
            "EventSource",
            "localStorage",
            "sessionStorage",
            "navigator.mediaDevices",
            "getUserMedia",
            "RTCPeerConnection",
            "Worker(",
            "SharedWorker(",
        )

        for token in forbidden:
            with self.subTest(token=token):
                self.assertNotIn(token, CORE)

    def test_memory_handoff_is_explicit_vendor_surface(self):
        self.assertIn(
            "OPEN NATIVE IAI BRAIN",
            INDEX,
        )
        self.assertIn(
            "OPEN NATIVE IAI BRAIN",
            INDEX,
        )
        self.assertIn(
            'href="http://127.0.0.1:4477/"',
            INDEX,
        )
        self.assertIn(
            "Link only // the HUD does not start or supervise iai Brain.",
            INDEX,
        )
        self.assertNotIn(
            "127.0.0.1:4477",
            APP + CORE,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
