// Exercise the actual offline renderer in both languages without a browser dependency.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function exercise(input, directory) {
  const fields = {}, listeners = [];
  function make(tag) {
    return {tag, children: [], value: "", classList: {add() {}, toggle() {}},
      style: {setProperty() {}}, add() {}, setAttribute() {}, focus() {},
      append(...items) { this.children.push(...items); },
      prepend(child) { this.children.unshift(child); },
      replaceChildren(...items) { this.children = items; },
      querySelector(name) { return this.children.find(c => c.tag === name) || make(name); },
      before(child) { fields.body.children.unshift(child); },
      get lastElementChild() { return this.children.at(-1); },
      showModal() { this.open = true; }, close() { this.open = false; }
    };
  }
  const doc = {documentElement: {}, createElement: make, getElementById: id => fields[id] ??= make(id)};
  const location = {hash: ""};
  const window = {addEventListener(event, fn) { if (event === "hashchange") listeners.push(fn); }};
  const scripts = ["platform-review", "ui-sharing", "visual-review"]
    .map(name => fs.readFileSync(path.join(directory, name + ".js"), "utf8")).join("\n");
  doc.getElementById("data").textContent = JSON.stringify(input);
  vm.runInNewContext(scripts, {document: doc, Option: class {}, window, location});
  const go = mode => {
    fields[mode + "-mode"].onclick();
    location.hash = "#" + location.hash.replace(/^#/, "");
    for (const fn of listeners) fn();
  };
  const cards = () => fields["visual-results"].children;
  const first = () => cards()[0].children[1].children[0].children[0];
  assert.equal(fields.visual.hidden, false);
  assert.equal(fields.library.hidden, true);
  assert.equal(cards().filter(c => c.tag === "article").length, Math.min(20, input.visualReview.proposals.length));
  assert.equal(cards()[0].children[1].children[0].children.length, input.visualReview.proposals[0].members.length);
  first().children[0].onclick();
  assert.equal(fields.details.open, true);
  fields.details.close();
  for (const [idx, method] of [[3, "Shader"], [4, "VFX"]]) {
    fields["visual-filters"].children[idx].onclick();
    assert.equal(cards()[0].children[0].children[2].textContent, method);
  }
  go("clusters");
  const search = fields["visual-query"];
  search.value = input.visualReview.proposals[0].members[0].path;
  search.oninput();
  assert.equal(cards().length, 1);
  search.value = "_absent_";
  search.oninput();
  assert.equal(cards()[0].className, "visual-empty");
  go("images");
  assert.equal(cards()[0].className, "visual-part");
  go("sharing");
  assert.equal(fields.visual.hidden, true);
  assert.equal(fields.sharing.hidden, false);
  go("library");
  assert.equal(fields.library.hidden, false);
  assert.ok(fields.site.children.length && fields.remote.children.length);
  go("plan");
  assert.equal(fields.library.hidden, true);
  assert.equal(fields.visual.hidden, false);
}

if (require.main === module) {
  const parts = ["a.png", "b.png", "c.png", "d.png"].map(path => ({path: "Assets/" + path, packed: true}));
  const assets = parts.map((part, i) => ({...part, bytes: 100, dimensions: [56, 56], preview: "stub",
    type: "Texture2D", includedBy: i % 2 ? ["resources"] : ["remote-addressables"]}));
  for (const locale of ["en", "zh"]) exercise({
    title: "Fixture", locale, target: "WebGL", assets, scenes: [],
    uiSharing: {schema: "unity-ui-sharing/1", groups: [], pairs: [], counts: {}},
    visualReview: {schema: "unity-visual-review/1", counts: {images: 4, packed: 4, clusters: 1, suggestions: 3},
      sources: parts, proposals: [
        {kind: "plate", method: "ui", members: parts.slice(0, 2), score: 98, frames: []},
        {kind: "ramp", method: "shader", members: [parts[2]], frames: []},
        {kind: "particles", method: "vfx", members: [parts[3]], frames: []}
      ]}
  }, process.argv[2]);
}
module.exports = exercise;
