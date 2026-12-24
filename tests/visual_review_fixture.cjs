// Exercise the actual offline renderer in both languages without a browser dependency.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

function exercise(input, directory, initialHash = "") {
  const fields = {}, listeners = [];
  function make(tag) {
    return {tag, children: [], value: "", classList: {add() {}, toggle() {}},
      style: {setProperty() {}}, add(option) { this.children.push(option); }, attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, focus() {},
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
  const scripts = ["platform-review", "visual-review"]
    .map(name => fs.readFileSync(path.join(directory, name + ".js"), "utf8")).join("\n");
  doc.getElementById("data").textContent = JSON.stringify(input);
  vm.runInNewContext(scripts, {document: doc, Option: class { constructor(text, value) { this.value = value; } }, window, location});
  const change = action => {
    action();
    location.hash = "#" + location.hash.replace(/^#/, "");
    for (const fn of listeners) fn();
  };
  const go = mode => change(fields[mode + "-mode"].onclick);
  const cards = () => fields["visual-results"].children;
  const filter = index => fields["visual-filters"].children[index];
  const press = index => change(filter(index).onclick);
  const type = (field, text) => { field.value = text; field.oninput(); };
  const selected = mode => fields[mode + "-mode"].attrs["aria-selected"] === "true";
  assert.equal(fields["preview-scope"], undefined);
  assert.equal(fields["image-filters"], undefined);
  assert.equal(fields.images, undefined);
  assert.equal(fields.sharing, undefined);
  assert.match(fields.total.attrs["aria-label"], / → /);
  if (!input.webgl) assert.equal(fields["build-size"].textContent, "—");
  if (!input.visualReview) {
    assert.ok(selected("library"));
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
  assert.ok(selected("library"));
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
  if (input.visualReview.ranking) {
    const groups = input.visualReview.proposals.filter(row =>
      row.kind !== "cleanup" && row.members.every(m => m.packed && input.assets.some(a => a.path === m.path)));
    assert.equal(fields["visual-filters"].children.length, 9);
    const count = () => cards().filter(c => c.className === "visual-card").length;
    for (const [index, include] of [
      [0, r => r.priority], [1, r => r.kind !== "cleanup" && r.members.length > 1],
      [2, r => r.kind === "resize"], [8, r => !r.priority]
    ]) {
      const rows = groups.filter(include);
      press(index);
      const expected = rows.length;
      assert.equal(parseInt(filter(index).children[1].textContent, 10), expected);
      assert.equal(count(), Math.min(36, rows.length));
      if (!rows.length) continue;
      const caption = cards()[0].children[1];
      assert.match(caption.children[2].children[0].textContent, / → /);
      if (index === 2) assert.match(caption.children[1].textContent, /×/);
      cards()[0].onclick();
      const details = fields["comparison-body"].children;
      assert.equal(details[0].children.length, rows[0].members.length);
      assert.match(details[1].children[1].children[1].textContent, / → /);
      fields.dismiss.onclick();
    }
    press(2);
    const where = groups.find(r => r.kind === "resize" && r.locations?.length);
    if (where) {
      type(fields["visual-query"], where.locations[0]);
      assert.ok(count() > 0);
    }
    return fields;
  }
  assert.equal(cards().filter(c => c.className === "visual-card").length, Math.min(36, input.visualReview.proposals.length));
  const first = input.visualReview.proposals[0];
  assert.equal(cards()[0].children.length, 2);
  assert.equal(cards()[0].children[0].children[0].className, "visual-stage");
  assert.equal(fields["comparison-body"].children.length, 0);
  cards()[0].onclick();
  assert.equal(fields.comparison.open, true);
  const details = () => fields["comparison-body"].children;
  assert.equal(details()[0].children.length, first.members.length);
  assert.equal(details()[1].children.filter(c => c.tag === "p").length, 4);
  assert.ok(details()[1].children[1].children[1].textContent);
  assert.equal(cards()[0].children[0].children[0].children.at(-1).className, "member-name");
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
  const zh = input.locale === "zh";
  const labels = () => cards().filter(c => c.className === "visual-card").map(c => c.children[1].children[0].textContent);
  const summary = () => cards()[0].children[1].children[1].textContent;
  press(3);
  assert.deepEqual(new Set(labels()), new Set(zh ? ["文件相同", "整图像素相同"] : ["Identical files", "Same pixels"]));
  assert.match(summary(), zh ? /2 张图，核对能否共用 1 份/ : /2 images · check shared source/);
  press(4);
  assert.match(summary(), zh ? /张图集 · 只共用 .*横框/ : /atlases · Reuse only the .*strip/);
  assert.ok(labels().every(t => (zh ? ["局部相同", "部分帧相同"] : ["Same region", "Matching frames"]).includes(t)));
  press(5);
  assert.ok(labels().every(t => (zh ? /相似/ : /Similar/).test(t)));
  const search = fields["visual-query"];
  type(search, zh ? "底座" : "base");
  assert.ok(cards().some(c => c.className === "visual-card"));
  type(search, "");
  for (const [idx, method] of [[6, "Shader"], [7, "VFX"]]) {
    press(idx);
    assert.ok(labels().includes(method));
  }
  go("library");
  assert.equal(fields.site.scrollTop, 42);
  change(() => { location.hash = "#images"; });
  assert.ok(selected("library"));
  assert.equal(previewQuery.hidden, false);
  type(previewQuery, first.members[0].path);
  go("plan");
  assert.equal(filter(7).attrs["aria-pressed"], "true");
  press(1);
  assert.equal(location.hash, "#clusters");
  type(search, first.members[0].path);
  assert.ok(cards().some(c => c.className === "visual-card"));
  type(search, "_absent_");
  assert.equal(cards()[0].className, "visual-empty");
  go("library");
  assert.ok(selected("library"));
  assert.equal(previewQuery.value, first.members[0].path);
  const card = [...fields.site.children, ...fields.remote.children].find(c => c.className === "card" && !c.hidden);
  card.onclick();
  const actions = fields.body.children.find(c => c.className === "asset-bar").children.at(-1);
  change(actions.children.find(c => c.title === (zh ? "查看相关建议" : "Related suggestions")).onclick);
  assert.equal(location.hash, "#plan");
  assert.equal(search.value, first.members[0].path);
  go("library");
  change(() => { location.hash = "#ui"; });
  assert.ok(selected("library"));
  assert.equal(previewQuery.value, first.members[0].path);
  fields.total.onclick();
  assert.equal(fields.details.open, true);
  fields.details.close();
  return fields;
}

if (require.main === module) {
  const parts = ["a.png", "b.png", "c.png", "d.png"].map(path => ({path: "Assets/" + path, packed: true}));
  const assets = parts.map((part, i) => ({...part, bytes: 100, dimensions: [56, 56], preview: "stub",
    type: "Texture2D", includedBy: i % 2 ? ["resources"] : ["remote-addressables"]}));
  for (const locale of ["en", "zh"]) {
    const input = {
      title: "Fixture", locale, target: "WebGL", assets, scenes: [],
      uiSharing: {schema: "unity-ui-sharing/1", groups: [], pairs: [], counts: {}},
      visualReview: {schema: "unity-visual-review/1", counts: {images: 4, packed: 4, clusters: 4, suggestions: 6},
        sources: parts, proposals: [
          {kind: "plate", method: "ui", members: parts.slice(0, 2), score: 98, frames: []},
          {kind: "exact", method: "merge", members: parts.slice(0, 2), score: 100, sameBytes: true, frames: []},
          {kind: "exact", method: "merge", members: parts.slice(2), score: 100, sameBytes: false, frames: []},
          {kind: "banner", method: "merge", members: parts.map(p => ({...p, region: "border"})), score: 100, frames: []},
          {kind: "ramp", method: "shader", members: [parts[2]], frames: []},
          {kind: "particles", method: "vfx", members: [parts[3]], frames: []}
        ]}
    };
    const webgl = {byLocation: {site: {"Assets/b.png": 10, "Assets/d.png": 0},
      remote: {"Assets/a.png": 20, "Assets/c.png": 30}}, files: [
      {name: "app", location: "site", bytes: 41}, {name: "bundle", location: "remote", bytes: 32}
    ]};
    input.webgl = webgl;
    const draft = {...assets[0], path: "Assets/draft.png", bytes: 1800000};
    const rendered = exercise({...input, assets: [...assets, draft]}, process.argv[2]);
    for (const side of ["site", "remote"]) {
      assert.equal(rendered[side].children.filter(c => c.className === "card").length, 2);
    }
    assert.equal(rendered["source-size"].textContent, "400 B");
    assert.equal(rendered["build-size"].textContent, "73 B");
    const summary = rendered.body.children[0].children;
    assert.match(summary[1].children[0], /^400 B/);
    assert.match(summary[3].children[0], /^73 B/);
    const cost = {sourceBytes: 500000, packedBytes: 200000, files: 1};
    const large = {...parts[0], dimensions: [1200, 800], imported: [1000, 700], bytes: 500000, packedBytes: 200000};
    const ranked = [
      {kind: "resize", method: "resize", members: [large], frames: [], locations: ["View.prefab / Pause"],
        priority: true, reason: "layout", peak: [210, 140], preview: true, cost},
      {kind: "cleanup", method: "cleanup", members: parts.slice(1, 3).map(m => ({...m, packed: false})),
        frames: [], priority: true, reason: "unused", cost: {...cost, files: 2, packedBytes: null}},
      {...input.visualReview.proposals[0], priority: false, reason: "small", cost},
      {...input.visualReview.proposals[0], members: [large, draft], priority: true, reason: "commonPart", cost},
    ];
    exercise({...input, visualReview: {...input.visualReview, ranking: 3, proposals: ranked}}, process.argv[2]);
    exercise(input, process.argv[2], "#ui");
    exercise({...input, uiSharing: null}, process.argv[2], "#clusters");
    exercise({...input, visualReview: null}, process.argv[2], "#plan");
    exercise({...input, target: "Android", webgl: null, visualReview: null}, process.argv[2]);
  }
}
module.exports = exercise;
