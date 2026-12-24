// The same placement index drives the offline page and the private live gallery.
if (data.uiSharing?.schema === "unity-ui-sharing/1") {
  const {groups, pairs, counts} = data.uiSharing;
  const menu = el("review-modes");
  const list = el("sharing-list");
  const info = el("sharing-info");
  const query = el("sharing-query");
  const owner = el("sharing-owner");
  const base = path => path.split("/").at(-1);
  const label = {
    bytes: tr("Identical files", "文件完全相同"),
    rgba: tr("Identical RGBA", "像素一致"),
    slice: tr("Matching slice", "九宫格底板一致"),
    alpha: tr("Same alpha only", "透明通道一致"),
    solid: tr("Solid fills", "纯色填充"),
    similar: tr("Similar appearance", "外观相似")
  };
  const guide = {
    bytes: tr("Check atlas packing, delivery and sampler settings.", "先核对图集、发布分组和采样。合并同图未必缩小图集。"),
    rgba: tr("Compare import, format and atlas settings.", "核对导入、格式和图集设置后再考虑共用。"),
    slice: tr("Both source images reconstruct exactly. Verify corners and compression on the target.", "两张原图均能精确还原。需核对目标平台压缩、边角及缩放效果。"),
    alpha: tr("The color channels differ. Check icons before extracting a common mask.", "颜色通道不同。只考虑共用遮罩，保留各自的图案。"),
    solid: tr("Check tint, blending and batching.", "核对染色、混合和合批。"),
    similar: tr("Check crop, scale, tint and all states before reuse.", "核对裁切、显示比例、染色和各状态。外观近似不能证明可直接替换。")
  };
  const kinds = {direct: tr("Direct", "直接绑定"), state: tr("State", "按钮状态"),
    field: tr("Field", "组件字段"), style: tr("Style", "样式引用")};
  const byPath = new Map();
  for (const group of groups) {
    if (!byPath.has(group.path)) byPath.set(group.path, []);
    byPath.get(group.path).push(group);
  }
  const filesOf = group => group.uses.map(s => s.file);
  const related = path => byPath.get(path) ?? [];
  const shared = groups.filter(g => g.controls > 1);
  const indirect = groups.filter(g => g.uses.some(s => s.kind !== "direct"));
  const modes = [
    [tr("Shared", "已共用"), shared], [tr("Across files", "跨文件"), shared.filter(g => g.owners > 1)],
    [tr("Candidates", "复用候选"), pairs], [tr("Other bindings", "状态与字段"), indirect],
    [tr("All bindings", "全部引用"), groups]
  ];
  const tabs = [];
  let mode = 0;
  let selected;
  function thumb(path, large = false) {
    const asset = assets.get(path);
    const box = node(large ? "button" : "span", "ui-thumb");
    if (asset?.preview) {
      const img = node("img");
      img.alt = "";
      img.src = asset.preview;
      box.append(img);
    } else box.textContent = base(path).split(".").at(-1);
    if (large && asset) {
      box.title = tr("Inspect original", "查看原图") + " · " + path;
      box.setAttribute("aria-label", box.title);
      box.onclick = () => inspect(asset, belongs(asset, "site") ? "site" : "remote");
    }
    return box;
  }
  function source(path) {
    const asset = assets.get(path);
    const block = node("div", "ui-source");
    const text = node("div");
    const detail = [];
    if (asset?.dimensions) detail.push(asset.dimensions.join("×"));
    if (asset) for (const side of ["site", "remote"]) {
      if (belongs(asset, side)) detail.push(sideName(side) + " " + size(amount(asset, side)));
    }
    text.append(node("h2", "", base(path)), node("p", "ui-money", detail.join(" · ")), node("p", "ui-path", path));
    block.append(thumb(path, true), text);
    return block;
  }
  function placements(group, fieldsOnly) {
    const uses = group.uses.filter(u => !fieldsOnly || u.kind !== "direct");
    const table = node("div", "ui-placements");
    const title = node("h3", "", base(group.path));
    if (group.localId) title.append(node("span", "", "fileID " + group.localId));
    table.append(title);
    for (const path of new Set(uses.map(u => u.file))) {
      const sites = uses.filter(u => u.file === path);
      const head = node("div", "ui-owner");
      head.append(node("strong", "", base(path)), node("span", "", path.slice(0, -base(path).length)));
      head.title = path;
      table.append(head);
      for (const u of sites) {
        const row = node("div", "ui-placement");
        const parts = [kinds[u.kind], u.field, u.savedSizeDelta?.join("×")];
        const c = u.component || {};
        if (c.m_Type != null && u.field === "m_Sprite")
          parts.push(["Simple", "Sliced", "Tiled", "Filled"][c.m_Type]);
        if (c.m_PreserveAspect === "1") parts.push(tr("Keep aspect", "保持比例"));
        if (c.m_Color && c.m_Color !== "{r: 1, g: 1, b: 1, a: 1}") parts.push(c.m_Color);
        if (c.m_Material && c.m_Material !== "{fileID: 0}") parts.push(tr("Custom material", "自定义材质"));
        const control = node("div");
        control.append(node("strong", "", u.control || u.gameObject || u.field || base(path)),
          node("p", "", parts.filter(Boolean).join(" · ")));
        row.append(control, node("code", "", "L" + u.line));
        row.title = path + ":" + u.line;
        table.append(row);
      }
    }
    return table;
  }
  function detail(item) {
    selected = item;
    info.replaceChildren();
    info.scrollTop = 0;
    if (!item) return;
    if (item.left) {
      const samples = node("div", "ui-samples");
      samples.append(source(item.left), source(item.right));
      const hint = node("div", "ui-advice");
      hint.append(node("b", "", label[item.match]), node("span", "", guide[item.match]));
      if (item.sample) hint.append(node("p", "", tr("Guarded sample ", "含保护边的样本 ") +
        item.sample.size.join("×") + " · " + tr("Border ", "边框 ") + item.sample.border.join(" / ")));
      if (item.differences.length) hint.append(node("p", "", tr("Differences · ", "设置差异 · ") + item.differences.join(", ")));
      info.append(samples, hint);
      for (const path of [item.left, item.right]) {
        if (!related(path).length) info.append(node("p", "ui-path", base(path) + " · " +
          tr("No direct UI binding found. Check runtime lookup.", "未找到直接 UI 引用，需核对运行时取图。")));
        for (const g of related(path)) info.append(placements(g));
      }
    } else {
      info.append(source(item.path), placements(item, mode === 3));
    }
  }
  function descriptor(item) {
    if (item.left) return label[item.match];
    if (mode === 3 || !item.controls) return item.uses.filter(s => s.kind !== "direct").length +
      tr(" indirect references", " 处状态、组件或样式引用");
    return item.owners + tr(" files", " 个文件") + " · " + item.controls + tr(" controls", " 个控件");
  }
  function render() {
    const term = query.value.trim().toLowerCase();
    for (const [i, tab] of tabs.entries()) tab.setAttribute("aria-pressed", String(i === mode));
    const rows = modes[mode][1].filter(g => {
      const paths = g.left ? [g.left, g.right] : [g.path];
      const uses = (g.left ? paths.flatMap(related) : [g]).flatMap(x => x.uses)
        .filter(s => mode !== 3 || s.kind !== "direct");
      if (owner.value && !uses.some(u => u.file === owner.value)) return false;
      return !term || [...paths, label[g.match], g.localId, ...uses.flatMap(s => [s.file, s.control, s.field])]
        .some(v => v?.toLowerCase().includes(term));
    });
    list.replaceChildren();
    if (!rows.length) list.append(node("p", "ui-empty", tr("No matching entries", "没有匹配项")));
    detail(rows.includes(selected) ? selected : rows[0]);
    for (const item of rows) {
      const button = node("button", "ui-entry");
      const images = node("span", "ui-thumbs");
      const text = node("span");
      for (const path of item.left ? [item.left, item.right] : [item.path]) {
        images.append(thumb(path));
        text.append(node("strong", "", base(path)));
      }
      text.append(node("small", "", descriptor(item)));
      button.append(images, text);
      button.setAttribute("aria-pressed", String(item === selected));
      button.onclick = () => {
        list.querySelector('[aria-pressed="true"]')?.setAttribute("aria-pressed", "false");
        button.setAttribute("aria-pressed", "true");
        detail(item);
        if (window.matchMedia("(max-width: 680px)").matches) info.focus({preventScroll: true});
      };
      list.append(button);
    }
  }
  for (const [i, [title, items]] of modes.entries()) {
    const button = node("button", "", title + " " + items.length);
    button.onclick = () => { mode = i; list.scrollTop = 0; render(); };
    el("sharing-tabs").append(button);
    tabs.push(button);
  }
  const allFiles = tr("All UI files", "全部界面文件");
  owner.setAttribute("aria-label", allFiles);
  owner.add(new Option(allFiles, ""));
  const owners = [...new Set(groups.flatMap(filesOf))].sort((a,b) => base(a).localeCompare(base(b)));
  const names = new Map();
  for (const f of owners) names.set(base(f), (names.get(base(f)) ?? 0) + 1);
  for (const f of owners) owner.add(new Option(names.get(base(f)) > 1 ? f : base(f), f));
  owner.onchange = query.oninput = () => { list.scrollTop = 0; render(); };
  query.placeholder = tr("Search art, controls, files", "搜索素材、控件、文件");
  query.setAttribute("aria-label", query.placeholder);
  const title = tr("Bindings", "已共用");
  el("library-mode").textContent = tr("Packages", "本地 / 远程");
  el("sharing-mode").textContent = title + " " + counts.shared;
  el("sharing-title").textContent = tr("Shared UI artwork", "UI 素材共用");
  el("sharing-note").textContent = tr("Saved bindings only. Sizes are layout values. Check runtime use and savings separately.",
    "按保存的控件绑定统计。尺寸为布局值，动态取图和实际收益需另行验证。");
  for (const [count, text] of [[counts.shared, tr("shared", "共用资源")],
      [counts.controls, tr("placements", "控件位置")], [counts.pairs, tr("candidate pairs", "候选对")]]) {
    const stat = node("span", "", text);
    stat.prepend(node("b", "", count));
    el("sharing-counts").append(stat);
  }
  sharingAction = path => {
    if (location.hash === "#ui") return;
    const group = related(path)[0];
    const pair = pairs.find(p => p.left === path || p.right === path);
    if (!group && !pair) return;
    const label = group?.controls > 1 ? tr("Shared ", "共用 ") + group.controls : tr("UI uses", "UI 引用");
    return tool(label, tr("Locate in UI sharing", "在 UI 共用中定位"), () => {
      dialog.close();
      mode = group?.controls > 1 ? 0 : pair ? 2 : 4;
      selected = mode === 2 ? pair : group;
      owner.value = "";
      query.value = base(path);
      list.scrollTop = 0;
      location.hash = "ui";
    });
  };
  menu.hidden = false;
  info.tabIndex = -1;
  function switchPage() {
    const active = location.hash === "#ui";
    const visual = !!data.visualReview && !active && location.hash !== "#library";
    el("library").hidden = active || visual;
    el("sharing").hidden = !active;
    el("sharing-mode").setAttribute("aria-pressed", String(active));
    el("library-mode").setAttribute("aria-pressed", String(!active && !visual));
    if (active) render();
  }
  el("library-mode").onclick = () => { location.hash = "library"; };
  el("sharing-mode").onclick = () => { location.hash = "ui"; };
  window.addEventListener("hashchange", switchPage);
  switchPage();
}
