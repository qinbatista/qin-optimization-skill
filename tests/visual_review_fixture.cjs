// Exercise the actual offline renderer in both languages without a browser dependency.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function exercise(input, directory, initialHash = "") {
  const fields = {}, listeners = [];
  function make(tag) {
    return {tag, children: [], value: "", classList: {add() {}, toggle() {}},
      style: {setProperty() {}}, add() {}, attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, focus() {},
      append(...items) { this.children.push(...items); },
      prepend(child) { this.children.unshift(child); },
      replaceChildren(...items) { this.children = items; },
      querySelector(name) { return this.children.find(c => c.tag === name) || make(name); },
      before(child) { fields.body.children.unshift(child); },
      get lastElementChild() { return this.children.at(-1); },
      showModal() { this.open = true; }, close() { this.open = false; }
    };
  }
  const html = fs.readFileSync(path.join(directory, "platform-review.html"), "utf8");
  for (const [, tag, id] of html.matchAll(/<(\w+) [^>]*?id="([^"]+)"/g)) fields[id] = make(tag);
  const doc = {documentElement: {}, createElement: make, getElementById: id => fields[id]};
  const location = {hash: initialHash};
  const window = {addEventListener(event, fn) { if (event === "hashchange") listeners.push(fn); }};
  const scripts = ["platform-review", "ui-sharing", "visual-review"]
    .map(name => fs.readFileSync(path.join(directory, name + ".js"), "utf8")).join("\n");
  doc.getElementById("data").textContent = JSON.stringify(input);
  vm.runInNewContext(scripts, {document: doc, Option: class {}, window, location});
  const change = action => {
    action();
    location.hash = "#" + location.hash.replace(/^#/, "");
    for (const fn of listeners) fn();
  };
  const go = mode => change(fields[mode + "-mode"].onclick);
  const preview = key => change(() => {
    fields["preview-scope"].value = key;
    fields["preview-scope"].onchange();
  });
  const cards = () => fields["visual-results"].children;
  const filter = index => fields["visual-filters"].children[index];
  const press = index => change(filter(index).onclick);
  const type = (field, text) => { field.value = text; field.oninput(); };
  const selected = mode => fields[mode + "-mode"].attrs["aria-selected"] === "true";
  const active = key => fields["preview-scope"].value === key && selected("library");
  if (!input.visualReview) {
    assert.ok(active("library"));
    assert.equal(fields["review-modes"].hidden, true);
    return;
  }
  if (initialHash === "#clusters") {
    assert.ok(selected("plan"));
    assert.equal(filter(1).attrs["aria-pressed"], "true");
    assert.ok(cards().length);
    press(0);
    assert.equal(location.hash, "#plan");
    return;
  }
  assert.ok(active("library"));
  assert.equal(fields["preview-panel"].hidden, false);
  assert.equal(fields["plan-panel"].hidden, true);
  assert.equal(fields["plan-label"].textContent, input.locale === "zh" ? "优化建议" : "Suggestions");
  assert.ok(fields.site.children.some(c => c.className === "card"));
  assert.ok(fields.remote.children.some(c => c.className === "card"));
  const previewQuery = fields["preview-query"];
  type(previewQuery, "_absent_");
  assert.equal(fields.site.children[0].hidden, true);
  type(previewQuery, "");
  fields.site.scrollTop = 42;
  go("plan");
  assert.ok(selected("plan"));
  assert.equal(fields["preview-panel"].hidden, true);
  assert.equal(fields["plan-panel"].hidden, false);
  assert.equal(cards().filter(c => c.className === "visual-card").length, Math.min(36, input.visualReview.proposals.length));
  const first = input.visualReview.proposals[0];
  assert.equal(cards()[0].children.length, 2);
  assert.equal(cards()[0].children[0].children[0].className, "visual-stage");
  assert.equal(fields["comparison-body"].children.length, 0);
  cards()[0].onclick();
  assert.equal(fields.comparison.open, true);
  const details = () => fields["comparison-body"].children;
  assert.equal(details()[0].children.length, first.members.length);
  assert.equal(details()[1].children.filter(c => c.tag === "p").length, 3);
  details()[0].children[0].children[0].onclick();
  assert.equal(fields.details.open, true);
  fields.details.close();
  assert.equal(fields.comparison.open, true);
  fields["next-group"].onclick();
  assert.match(fields["group-index"].textContent, /^2 /);
  fields.comparison.onkeydown({key: "ArrowLeft", preventDefault() {}});
  assert.match(fields["group-index"].textContent, /^1 /);
  fields.dismiss.onclick();
  assert.equal(fields.comparison.open, false);
  for (const [idx, method] of [[4, "Shader"], [5, "VFX"]]) {
    press(idx);
    assert.equal(cards()[0].children[1].children[0].textContent, method);
  }
  go("library");
  assert.equal(fields.site.scrollTop, 42);
  preview("images");
  assert.ok(active("images"));
  assert.equal(fields.images.children[0].className, "visual-part");
  type(previewQuery, first.members[0].path);
  assert.equal(fields.images.children[0].children[1].className, "visual-link");
  go("plan");
  assert.equal(filter(5).attrs["aria-pressed"], "true");
  press(1);
  assert.equal(location.hash, "#clusters");
  const search = fields["visual-query"];
  type(search, first.members[0].path);
  assert.ok(cards().some(c => c.className === "visual-card"));
  type(search, "_absent_");
  assert.equal(cards()[0].className, "visual-empty");
  go("library");
  assert.ok(active("images"));
  assert.equal(previewQuery.value, first.members[0].path);
  change(fields.images.children[0].children[1].onclick);
  assert.equal(location.hash, "#plan");
  assert.equal(search.value, first.members[0].path);
  go("library");
  if (input.uiSharing) {
    preview("ui");
    assert.equal(fields.sharing.hidden, false);
    assert.ok(active("ui"));
  }
  preview("library");
  assert.equal(fields.library.hidden, false);
  assert.equal(previewQuery.value, "");
}

if (require.main === module) {
  const parts = ["a.png", "b.png", "c.png", "d.png"].map(path => ({path: "Assets/" + path, packed: true}));
  const assets = parts.map((part, i) => ({...part, bytes: 100, dimensions: [56, 56], preview: "stub",
    type: "Texture2D", includedBy: i % 2 ? ["resources"] : ["remote-addressables"]}));
  for (const locale of ["en", "zh"]) {
    const input = {
      title: "Fixture", locale, target: "WebGL", assets, scenes: [],
      uiSharing: {schema: "unity-ui-sharing/1", groups: [], pairs: [], counts: {}},
      visualReview: {schema: "unity-visual-review/1", counts: {images: 4, packed: 4, clusters: 1, suggestions: 3},
        sources: parts, proposals: [
          {kind: "plate", method: "ui", members: parts.slice(0, 2), score: 98, frames: []},
          {kind: "ramp", method: "shader", members: [parts[2]], frames: []},
          {kind: "particles", method: "vfx", members: [parts[3]], frames: []}
        ]}
    };
    exercise(input, process.argv[2]);
    exercise({...input, uiSharing: null}, process.argv[2], "#clusters");
    exercise({...input, visualReview: null}, process.argv[2], "#plan");
  }
}
module.exports = exercise;
