const assert = require("node:assert/strict");
const path = require("node:path");
const test = require("node:test");
const { pathToFileURL } = require("node:url");

const load = () => import(pathToFileURL(path.join(__dirname, "..", "static", "memory-version.js")));

test("a newer release names both versions and asks the owner to wait", async () => {
  const { projectMemoryVersion } = await load();
  const view = projectMemoryVersion({ installed: "3.3.0", available: "3.3.1" });
  assert.equal(view.installed, "iai-pme 3.3.0");
  assert.equal(view.title, "iai 3.3.1 is available");
  assert.match(view.detail, /You have 3\.3\.0/);
  assert.match(view.detail, /not been checked with Orion yet/);
});

test("nothing newer shows no message", async () => {
  const { projectMemoryVersion } = await load();
  const view = projectMemoryVersion({ installed: "3.3.0", available: null });
  assert.deepEqual([view.installed, view.available, view.title], ["iai-pme 3.3.0", false, ""]);
});

test("missing or malformed answers are never shown as a version", async () => {
  const { projectMemoryVersion } = await load();
  for (const payload of [null, {}, { installed: 3 }, { installed: "<b>1.0</b>", available: "3.3.1" }]) {
    const view = projectMemoryVersion(payload);
    assert.deepEqual([view.installed, view.available], ["not available", false]);
  }
  assert.equal(projectMemoryVersion({ installed: "3.3.0", available: "x" }).available, false);
});
