"""Full HUD, local fixture, synthetic browser capture and intercepted network only."""
from pathlib import Path
import sys

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from probe_ui_convergence import UIConvergenceFixture, bridge
from probe_voice_controls import tone
import orion_phase4_voice_bridge as voice


def exercise(browser, fixture):
    page = browser.new_page(service_workers="block")
    page.context.grant_permissions(["microphone"], origin=fixture.origin)
    page.set_default_timeout(7000)
    errors, stops, spoken = [], [], []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def route(r):
        url = r.request.url
        if not url.startswith(fixture.origin + "/"):
            return r.abort()
        if url.endswith("/voice/status"):
            return r.fulfill(json={"voice": {"ready": True}})
        if url.endswith("/voice/transcribe"):
            return r.fulfill(json={"transcript": "synthetic"})
        if url.endswith("/voice/speak"):
            spoken.append(r.request.post_data_json["text"])
            return r.fulfill(json={"data_url": tone()})
        if url.endswith("/reminders"):
            return r.fulfill(json={"count": 0, "reminders": [], "authority": "hermes",
                                   "create_available": False})
        if url.endswith("/stop"):
            stops.append(url.split("/")[-2])
            return r.fulfill(json={})
        if r.request.method == "GET":
            return r.continue_()
        return r.abort()

    page.route("**/*", route)
    page.add_init_script(r"""
      const native = window.fetch;
      window.inputs = [];
      window.fetch = (url, opts) => {
        if (!String(url).endsWith('/chat/stream')) return native(url, opts);
        inputs.push(JSON.parse(opts.body).input);
        return new Promise(resolve => {
          window.reply = (id, deltas, end) => {
            const frame = (event, delta) => 'event: ' + event + '\ndata: ' +
              JSON.stringify({run_id:id, delta}) + '\n\n';
            resolve(id ? new Response(frame("run.started") +
              deltas.map(d => frame("assistant.delta", d)).join("") + frame(end))
              : new Response("offline", {status:503}));
          };
        });
      };
      window.Audio = class extends EventTarget {
        async play() { this.dispatchEvent(new Event("ended")); }
        pause() {}
      };
    """)
    ptt, toggle = page.locator("#voiceButton"), page.locator("#voiceReplyToggle")
    draft, send = page.locator("#messageInput"), page.locator("#sendButton")
    for width, height in ((1366, 768), (1600, 960), (1920, 1080)):
        page.set_viewport_size({"width": width, "height": height})
        page.goto(fixture.review_url, wait_until="networkidle")
        expect(page.locator("#sessionSelect")).to_have_value("session_1")
        for element in (ptt, toggle, page.locator("#phase4VoiceStatus"), draft):
            expect(element).to_be_visible()
            assert element.evaluate("""e => {
              const b = e.getBoundingClientRect();
              return b.top >= 0 && b.left >= 0 && b.right <= innerWidth && b.bottom <= innerHeight &&
                e.contains(document.elementFromPoint(b.x + b.width/2, b.y + b.height/2));
            }"""), (width, element.bounding_box())
        expect(toggle).to_have_attribute("aria-pressed", "false")
        ptt.focus()
        page.keyboard.press("Tab")
        expect(toggle).to_be_focused()

    def record():
        ptt.click()
        expect(ptt).to_have_attribute("aria-pressed", "true")
        page.wait_for_timeout(350)
        ptt.click()
        expect(ptt).to_have_attribute("aria-pressed", "false")

    for index, run in enumerate(("first", None)):
        draft.fill("typed")
        send.click()
        page.wait_for_function("n => inputs.length === n", arg=index * 2 + 1)
        record()
        expect(draft).to_have_value("synthetic")
        assert not spoken
        page.evaluate("id => reply(id, [], 'run.cancelled')", run)
        expect(send).to_be_enabled()
        send.click()
        page.wait_for_function("n => inputs.length === n", arg=index * 2 + 2)
        page.evaluate("reply('next', ['Typed.'], 'run.completed')")
        expect(send).to_be_enabled()
    assert stops == ["first"] and not spoken
    assert [x.count("Reply interrupted") for x in page.evaluate("inputs")] == [0, 1, 0, 0]
    toggle.press("Space")
    record()
    page.wait_for_function("inputs.length === 5")
    page.evaluate("""reply('last', ['Use v1.', '2.0 today. ', 'x'.repeat(4001), ' tail'], 'run.completed')""")
    expect(send).to_be_enabled()
    for _ in range(50):
        if spoken and spoken[-1].endswith("tail"):
            break
        page.wait_for_timeout(100)
    assert spoken[0] == "Use v1.2.0 today." and max(map(len, spoken)) <= 1000, list(map(len, spoken))
    assert "".join(spoken[1:]).replace(" ", "") == "x" * 4001 + "tail"
    assert not errors and stops == ["first"], (errors, stops)
    print("Passed three desktop layouts, keyboard, delayed STOP, failure, draft, note, speech chunks and tail")


if __name__ == "__main__":
    bridge.STATIC_FILES["/phase4-voice.js"] = ("phase4-voice.js", "text/javascript; charset=utf-8")
    bridge.STATIC_FILES["/phase4-voice.css"] = ("phase4-voice.css", "text/css; charset=utf-8")
    bridge.OrionHandler = voice.Phase4VoiceHandler
    fixture = UIConvergenceFixture()
    try:
        with sync_playwright() as pw, pw.chromium.launch(
                executable_path=sys.argv[1], chromium_sandbox=True,
                args=["--use-fake-device-for-media-stream"]) as browser:
            exercise(browser, fixture)
    finally:
        fixture.close()
