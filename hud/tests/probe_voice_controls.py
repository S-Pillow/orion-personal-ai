"""Playwright regression for the optional PTT controls. All network routes are fixtures."""
import base64
from io import BytesIO
import math
from pathlib import Path
import struct
import sys
from urllib.parse import urlsplit
import wave

from playwright.sync_api import expect, sync_playwright

STATIC = Path(__file__).resolve().parents[1] / "static"
ORIGIN = "http://127.0.0.1:8765"
HTML = """<select id="sessionSelect"><option>one</option><option>two</option></select>
<div id="transcript"></div>
<form id="composer"><textarea id="messageInput"></textarea>
<div class="composer-actions"><button id="sendButton">send</button>
<button id="stopButton" disabled>stop</button></div></form>
<script type="module" src="/phase4-voice.js"></script>"""


def tone():
    buf = BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", ""))
        wav.writeframes(b"".join(struct.pack("<h", int(500 * math.sin(i / 4))) for i in range(16000)))
    return "data:audio/wav;base64," + base64.b64encode(buf.getvalue()).decode()


def exercise(browser):
    context = browser.new_context(service_workers="block")
    context.grant_permissions(["microphone"], origin=ORIGIN)
    page = context.new_page()
    spoken = []
    payload = tone()

    def route(r):
        path = urlsplit(r.request.url).path
        if not r.request.url.startswith(ORIGIN + "/"):
            return r.abort()
        if path == "/":
            return r.fulfill(content_type="text/html", body=HTML)
        if path in ("/phase4-voice.js", "/phase4-voice.css"):
            return r.fulfill(path=STATIC / path[1:])
        if path == "/api/orion/voice/status":
            return r.fulfill(json={"voice": {"ready": True}})
        if path == "/api/orion/voice/speak":
            spoken.append(r.request.post_data_json["text"])
            return r.fulfill(json={"data_url": payload})
        return r.abort()

    page.route("**/*", route)
    page.add_init_script("""
      const nativeFetch = window.fetch;
      window.fetch = (url, options) => url.endsWith('/transcribe') ?
        new Promise(resolve => { window.completeSTT = () => {
          window.completeSTT = null;
          resolve(new Response(JSON.stringify({transcript:'synthetic'})));
        }; }) : nativeFetch(url, options);
      window.Audio = class extends Audio {
        constructor(src) { super(src); window.player = this; }
      };
      window.submitted = [];
      document.addEventListener('submit', e => {
        e.preventDefault();
        submitted.push(messageInput.value);
        messageInput.value = '';
        sendButton.disabled = true;
        transcript.innerHTML += '<div class="message assistant"><p class="message-body">Reply.</p></div>';
        e.detail.speech?.("Reply.", true);
        sendButton.disabled = false;
      });
    """)
    page.goto(ORIGIN)
    button = page.locator("#voiceButton")
    toggle = page.locator("#voiceReplyToggle")
    draft = page.locator("#messageInput")
    expect(toggle).to_have_attribute("aria-pressed", "false")

    def record():
        button.click()
        expect(button).to_have_attribute("aria-pressed", "true")
        page.wait_for_timeout(350)
        button.click()
        page.wait_for_function("!!window.completeSTT")
        button.click()
        expect(button).to_have_attribute("aria-pressed", "false")

    record()
    draft.press("x")
    page.evaluate("completeSTT()")
    expect(draft).to_have_value("x")
    assert page.evaluate("submitted.length") == 0
    draft.fill("")
    record()
    page.select_option("#sessionSelect", "two")
    page.evaluate("completeSTT()")
    assert page.evaluate("submitted.length") == 0
    record()
    page.evaluate("completeSTT()")
    page.wait_for_function("submitted.length===1")
    assert not spoken
    toggle.click()
    record()
    page.evaluate("completeSTT()")
    page.wait_for_function("window.player && !player.paused && player.currentTime > 0.1")
    button.click()
    expect(button).to_have_attribute("aria-pressed", "true")
    assert page.evaluate("player.paused && !player.ended && !player.getAttribute('src')")
    assert spoken == ["Reply."] and page.evaluate("submitted.length") == 2
    assert page.evaluate("composer.dataset.interruptedSession") == "two"
    page.select_option("#sessionSelect", "one")
    assert page.evaluate("composer.dataset.interruptedSession") is None
    expect(button).to_have_attribute("aria-pressed", "false")
    page.evaluate("sendButton.disabled = true")
    for session, edited in (("two", False), ("one", True)):
        record()
        page.evaluate("completeSTT()")
        expect(draft).to_have_value("synthetic")
        if edited:
            draft.fill("my edit")
        page.select_option("#sessionSelect", session)
        expect(draft).to_have_value("my edit" if edited else "")
    context.close()
    print("PTT fixture passed: stale responses, draft, session change, OFF, playback and interruption")


if __name__ == "__main__":
    with sync_playwright() as pw:
        with pw.chromium.launch(executable_path=sys.argv[1] if len(sys.argv) > 1 else None,
                                chromium_sandbox=True, args=["--use-fake-device-for-media-stream"]) as browser:
            exercise(browser)
