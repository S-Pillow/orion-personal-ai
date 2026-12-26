// How Orion's answers are shown: lists, dividers and inline formatting.
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const source = fs.readFileSync(path.join(__dirname, "../static/app.js"), "utf8");
const start = source.indexOf("function appendInlineFormatting(");
const end = source.indexOf("function appendMessage(");
assert.ok(start > 0 && end > start);

class Node {
  constructor(tag, text = "") { this.tagName = tag.toUpperCase(); this.children = []; this.text = text; this.attributes = {}; }
  append(...nodes) { this.children.push(...nodes); }
  replaceChildren(...nodes) { this.children = nodes; }
  setAttribute(name, value) { this.attributes[name] = value; }
  set textContent(value) { this.children = []; this.text = value; }
  toString() {
    if (this.tagName === "#TEXT") return this.text;
    const tag = this.tagName.toLowerCase();
    const attributes = Object.entries(this.attributes).map(([k, v]) => ` ${k}=${v}`).join("");
    return `<${tag}${attributes}>${this.text}${this.children.join("")}</${tag}>`;
  }
}
const context = { document: { createElement: (tag) => new Node(tag), createTextNode: (text) => new Node("#text", text) } };
vm.runInNewContext(source.slice(start, end), context);
function render(markdown) {
  const box = new Node("div");
  context.renderMessageContent(box, markdown);
  return box.children.join("");
}

test("a blank line between items keeps one numbered list", () => {
  assert.equal(render("1. one\n\n2. two\n\n1. three"), "<ol><li>one</li><li>two</li><li>three</li></ol>");
});

test("a list split by sub-points or text keeps its own numbers", () => {
  assert.equal(render("1. one\n   - a\n   - b\n2. two"),
    "<ol><li>one</li></ol><ul><li>a</li><li>b</li></ul><ol start=2><li>two</li></ol>");
  assert.equal(render("1. one\n\ntext\n\n2. two"), "<ol><li>one</li></ol><p>text</p><ol start=2><li>two</li></ol>");
});

test("dividers become lines and are not bullets", () => {
  for (const line of ["---", "***", "* * *", "___"]) assert.equal(render(`a\n${line}\nb`), "<p>a</p><hr></hr><p>b</p>");
  assert.equal(render("--"), "<p>--</p>");
});

test("inline bold, italic and code", () => {
  assert.equal(render("**b** *i* `c`"), "<p><strong>b</strong> <em>i</em> <code>c</code></p>");
  assert.equal(render("- *whole item*"), "<ul><li><em>whole item</em></li></ul>");
  for (const text of ["2 * 3 * 4", "a*b*c", "*open", "file*.txt and *.md"]) assert.equal(render(text), `<p>${text}</p>`);
});

test("markup in an answer stays text", () => {
  assert.equal(render("*<img>*"), "<p><em><img></em></p>");
  assert.ok(!/innerHTML/.test(source.slice(start, end)));
});
