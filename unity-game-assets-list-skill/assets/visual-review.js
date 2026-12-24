// Proposals are intentionally independent of measured bytes and saved control counts.
if (data.visualReview?.schema === "unity-visual-review/1") {
  const {counts, sources, proposals} = data.visualReview;
  const methods = {ui: tr("Shared parts", "拆分共用"), merge: tr("Consolidate", "合并素材"), shader: "Shader", vfx: "VFX"};
  const advice = {
    corners: [
      tr("Matching panel corners", "同款面板边框"),
      tr("Share the corners and rails as a nine-slice border, extending just the rails.", "四角装饰和直边接近，可共用一套九宫格边框。固定角花，边线随窗口延长。"),
      tr("Keep the fill, size, title and actions separate.", "各自保留底纹明暗、窗口宽高、标题和操作区。"),
      tr("Check corner radius, seams and texture stretching in both orientations.", "横竖屏都要检查圆角半径、接缝和底纹拉伸。")],
    panel: [
      tr("Shared border, different centers", "同框不同内容"),
      tr("Compare the matching outer band as a reusable frame.", "外沿图案接近，可单独共用这一圈边框。"),
      tr("Keep the center icon, text and background independent.", "分别保留中央图标、文本与底色。"),
      tr("Check borders for embedded labels and shadows.", "检查边框是否带有局部文字或与内容相连的阴影。")],
    plate: [
      tr("Diamond button bases", "菱形按钮底座"),
      tr("Reuse one diamond silhouette with a separate icon for each action.", "菱形外轮廓一致，可共用一个底座，中央图标按功能替换。"),
      tr("Keep selected and idle fills, gradient direction and icon contrast.", "深底配亮图标，亮底配深图标。保留选中态、渐变和图标对比度。"),
      tr("Compare centers, contrast and small size readability.", "核对中心对齐和小尺寸辨识度，不能整张替换。")],
    banner: [
      tr("Matching strips in atlases", "图集里的同款横框"),
      tr("The unrotated regions match pixel for pixel. Reuse the entire strip.", "横向区域还原到显示方向后，像素完全一致。可以共用整条底图。"),
      tr("Keep titles, digits, ornaments and motion per screen.", "各界面分别保留标题、数字、周围装饰和动画。"),
      tr("Check slot offsets, blending and atlas residency.", "核对插槽偏移、透明混合和跨图集加载成本。")],
    hollow: [
      tr("Open frames", "镂空外框"),
      tr("Use the same detailed rim and size it per screen.", "外沿和镂空区域吻合，可共用一张清晰的外框，小尺寸按比例缩放。"),
      tr("Keep content, highlights and anchors separate.", "数字、中心内容、高亮和锚点分别保留。"),
      tr("Check fine strokes and transparency.", "核对最大尺寸清晰度、小尺寸细线和透明边缘。")],
    switch: [
      tr("Button states", "开关与按钮状态"),
      tr("Share the shell and track. Move the thumb or change the fill.", "可共用外壳与凹槽，切换状态时移动滑块或更换内部填色。"),
      tr("Keep state text, reflections and distinct on/off colors.", "保留位置、文字、反光和开关状态色。"),
      tr("Compare pressed states and extra layers.", "对照按下和禁用状态，检查拆层后是否增加绘制。")],
    rim: [
      tr("Similar round rims", "圆形按钮外圈"),
      tr("Share the rim and shadow only if trim differences are acceptable.", "如果能统一分段和顶饰，可共用一套圆形外圈与阴影。"),
      tr("Keep the center icon, primary button fill and pressed highlights.", "保留中央图标、主按钮独特底色和按下高光。"),
      tr("If the ornaments identify different actions, keep both designs.", "若外圈纹样是功能辨识的一部分，建议继续分开。")],
    glyph: [
      tr("One glyph on different bases", "同一图标搭配不同底座"),
      tr("Separate the first glyph from its plate. Reuse its silhouette on other buttons.", "将首图的中央图案与底座分离，可与后面的独立图标共用轮廓。"),
      tr("Vary the base, tint, shadow, padding and size by screen.", "按界面切换底座、配色、投影与留白。"),
      tr("Compare thin strokes at the smallest size.", "对照小尺寸下的细线、孔洞与背景对比度。")],
    tiles: [
      tr("Repeating tiles within a sheet", "同一张图里的重复底板"),
      tr("Consider reusing one tile with different numbers, symbols or highlights.", "各单元底板相近，可共用一个底板，替换数字、图标或高亮格。"),
      tr("Keep order, spacing, connections and highlighted paths.", "保留原有顺序、位置、连接线和高亮路径。"),
      tr("Regions are inferred from gaps. Compare extra draws against the sheet.", "区域按透明间隔推测。若增加太多控件或绘制，建议保留原图。")],
    region: [
      tr("Same part in different atlases", "图集内相同的局部素材"),
      tr("Only these decoded regions match. Consider sharing this part.", "图集中这块素材的解码像素一致，可考虑只共用该区域。"),
      tr("Keep other sprites, offsets and animation tracks.", "保留其他子图、插槽位置和动画轨道。"),
      tr("Check pivots, padding, alpha and texture lifetime.", "核对中心点、留边、预乘透明与图集加载成本。")],
    exact: [
      tr("Matching pixels", "像素一致的图片"),
      tr("Sizes and decoded pixels match. Consider one source.", "尺寸和解码后的像素一致，可考虑合并为一份源图。"),
      tr("Respect localization, import settings and delivery boundaries.", "多语言、导入设置或加载时机不一致时保留独立资源。"),
      tr("Check sprite IDs, samplers, bundles and runtime lookups.", "核对 Sprite ID、材质采样、动态取图和发布分组。")],
    scale: [
      tr("Similar after scaling", "缩放后相似的图案"),
      tr("Try one detailed source with a separate scale per use.", "缩放后主要图案相近，可用一份清晰的主体图，各处单独设置大小。"),
      tr("Keep crop, padding, aspect and animation.", "保留各处的裁切、留白、比例和动画。"),
      tr("Compare text and small details before reusing.", "放大对照文字和边缘。小图若经过专门修绘，建议保留。")],
    mask: [
      tr("Matching silhouettes", "同轮廓的配色与状态"),
      tr("Share an alpha mask and vary tint, opacity or fill.", "轮廓相近，可共用一张透明遮罩，通过颜色、透明度或独立填充区分状态。"),
      tr("Keep inner detail and contrast between states.", "内部花纹与明暗层次单独保留，保证选中态清晰。"),
      tr("Check transparent edges. Tint alone may not reproduce details.", "核对半透明边缘。存在多色纹理时只共用遮罩。")],
    fill: [
      tr("Solid panel fills", "纯色面板底图"),
      tr("Share a small swatch or use the UI background color.", "底色接近，可共用一张小色块或使用控件底色，各自设置宽高。"),
      tr("Keep rounding, opacity, labels and layout.", "保留圆角、透明度、标题和布局。"),
      tr("Check edge pixels on dark and light backgrounds.", "对照深浅背景下的角点和半透明边缘。")],
    gradient: [
      tr("Mirrored gradients", "相似渐变底"),
      tr("Share a ramp and flip UVs where needed. For dynamic colors use a common shader.", "可共用一条渐变，按需要翻转方向。动态变色可交给同一 Shader 调节。"),
      tr("Keep tint, direction, transparency and size.", "亮端方向、透明度、色深和控件尺寸分别保留。"),
      tr("Compare banding, batching and variants against a small strip.", "与小渐变图对照色带、合批和 Shader 变体成本。")],
    line: [
      tr("Rules and end ornaments", "分隔线与端点装饰"),
      tr("Reuse a fading line, stretched or mirrored, with fixed end caps.", "可共用渐隐线身，分别拉长、翻转或镜像排列，装饰端点保持固定尺寸。"),
      tr("Keep dots, ornaments, gaps for titles and thickness.", "保留方点、菱形等端饰、标题空隙与线宽。"),
      tr("Check pixel alignment in both orientations.", "核对横竖屏像素对齐和细线锐度。")],
    ramp: [
      tr("One-axis gradient", "单轴渐变"),
      tr("Try a tiny ramp first, or interpolate along UVs in an existing shader for animated fades.", "颜色或透明度主要沿一个方向变化。先考虑一行或一列渐变，动态变色再用 Shader 沿 UV 插值。"),
      tr("Preserve the end colors and alpha curve.", "保留两端颜色、透明曲线与边沿装饰。"),
      tr("Compare banding and GPU time. Avoid breaking batches.", "核对色带与 GPU 时间。若新材质打断合批，优先小渐变图。")],
    stroke: [
      tr("Thin fading line", "细线与淡出"),
      tr("Stretch a short strip or drive animated alpha by UV distance.", "线条狭长，可先用短线拉伸。动态淡出可用现有 UI Shader 按 UV 距离控制透明度。"),
      tr("Keep end ornaments and a sharp edge.", "保留端点装饰和细线边缘。"),
      tr("Check at native pixels. Avoid extra passes for static lines.", "按实际像素观察。静态线条避免新增绘制通道。")],
    glow: [
      tr("Centered light falloff", "中心亮斑与光晕"),
      tr("Evaluate radial shader falloff. Animate radius and intensity.", "中心比边缘亮，可用 Shader 按到中心的距离衰减，动态控制半径和亮度。"),
      tr("Keep irregular rays and grain as a mask.", "不规则光芒、星刺和颗粒纹理可保留为小遮罩。"),
      tr("Compare blending, GPU time and overdraw. Keep small static art if cheaper.", "对照混合模式、GPU 耗时和透明叠绘。静态小光斑可保留贴图。")],
    particles: [
      tr("Particle candidate", "粒子效果候选"),
      tr("For moving fragments try a small sprite and vary particle size, rotation, velocity and lifetime.", "若用于动态爆发，可用小贴图配合粒子系统控制大小、旋转、速度与生命周期。"),
      tr("Keep hero details and authored timing. Keep static art as is.", "保留主效果和原有节奏。静态装饰建议继续使用原图。"),
      tr("Check target support, overdraw and particle counts.", "对照动画、透明叠绘和粒子数量。选择 VFX Graph 前需确认平台支持。")],
    sequence: [
      tr("Repeated effect frames", "重复的动画帧"),
      tr("Share matching frames first. For scattered motion evaluate a particle system with one sprite.", "优先共用图集中相同的帧，散射类运动可评估用小贴图配合粒子系统。"),
      tr("Keep playback order, timing, offsets and key poses.", "保留顺序、时间、位移和关键造型。"),
      tr("Only matched frames were compared. Replay full motion and profile CPU and overdraw.", "仅核实了相同帧，仍需回放完整动作，核对透明叠绘与 CPU 耗时。")],
    solid: [
      tr("Flat color", "平涂底色"),
      tr("Try a control fill or tiny shared swatch.", "可考虑使用控件底色或一张共用小色块。"),
      tr("Preserve opacity and edges.", "保留原有透明度与边缘形状。"),
      tr("Check corner pixels against both light and dark backgrounds.", "对照深浅背景下的角点与透明边缘。")]
  };
  const root = el("visual"), results = el("visual-results"), query = el("visual-query");
  const owners = new Map(), links = new Map();
  for (const group of data.uiSharing?.groups || []) {
    const set = owners.get(group.path) || new Set();
    for (const use of group.uses) set.add(use.file + (use.control ? " · " + use.control : ""));
    owners.set(group.path, set);
  }
  for (const [index, row] of proposals.entries()) {
    row.id = index + 1;
    for (const {path} of row.members) {
      if (!links.has(path)) links.set(path, new Set());
      links.get(path).add(row);
    }
  }
  const fileName = path => path.split("/").at(-1);
  const label = part => part.region || fileName(part.path).replace(/\.[^.]*$/, "");
  const channel = part => {
    const a = assets.get(part.path);
    if (!a) return tr("Source only", "仅源文件");
    return ["site", "remote"].filter(x => belongs(a, x)).map(sideName).join(" / ");
  };
  const navigation = {
    plan: tr("Optimization list", "优化清单"),
    clusters: tr("Visual clusters", "UI 集群"),
    images: tr("All images", "全部图片")
  };
  const tabs = {
    all: tr("All", "全部"), ...methods,
    packed: tr("In Player", "已入包"), other: tr("Source only", "仅源文件"),
    found: tr("With suggestions", "有建议"), rest: tr("No match", "暂无建议")
  };
  let mode = "plan", filter = "all";
  const navigate = key => {
    if (location.hash === "#" + key || (key === "plan" && !location.hash)) show();
    else location.hash = key;
  };
  function related(path) {
    query.value = path;
    filter = "all";
    navigate("plan");
  }
  function inspectPart(part) {
    const asset = assets.get(part.path);
    if (asset && !part.region) {
      inspect(asset, belongs(asset, "site") ? "site" : "remote");
      return;
    }
    const line = open(label(part));
    if (part.preview) {
      const img = node("img", "visual-zoom");
      img.src = part.preview;
      img.alt = label(part);
      line(tr("Preview", "预览"), img);
    }
    line(tr("Source", "来源"), part.path);
    line(tr("Scope", "位置"), channel(part));
    if (part.dimensions) line(tr("Size", "尺寸"), part.dimensions.join(" × "));
    if (part.bounds) line(tr("Atlas x, y, w, h, rotation", "图集 x、y、宽、高、旋转"), part.bounds.join(" / "));
    if (asset) line(tr("Atlas", "图集"), tool(fileName(part.path), tr("View original", "查看原图"),
      () => inspect(asset, belongs(asset, "site") ? "site" : "remote")));
  }
  function figure(part, inventory = false) {
    const block = node("div", "visual-part");
    const hint = [part.path, part.region, part.dimensions?.join("×"), channel(part)].filter(Boolean).join(" · ");
    const button = tool("", hint, () => inspectPart(part));
    const preview = part.preview || (!part.region && assets.get(part.path)?.preview);
    if (preview) {
      const image = node("img");
      image.loading = "lazy";
      image.alt = label(part);
      image.src = preview;
      button.append(image);
    } else button.append(tr("Unavailable", "无法预览"));
    const name = node("span", "", part.region ? fileName(part.path).replace(/\.[^.]*$/, "") + " / " + part.region : fileName(part.path));
    name.title = hint;
    const caption = node("small", "", [part.dimensions?.join("×"), channel(part)].filter(Boolean).join(" · "));
    block.append(button, name, caption);
    if (inventory) {
      const n = links.get(part.path)?.size;
      if (n) block.append(tool(tr("Suggestions ", "查看建议 ") + n, tr("Find related suggestions", "定位关联建议") + " · " + part.path,
        () => related(part.path)));
      else block.append(node("small", "", part.unreadable ? tr("Not decoded", "未解析") : tabs.rest));
    }
    return block;
  }
  function evidence(row) {
    const details = node("details", "visual-evidence");
    details.append(node("summary", "", tr("Sources and placements", "素材路径与使用位置")));
    for (const path of new Set(row.members.map(m => m.path))) {
      const source = node("div");
      source.append(node("b", "", path));
      for (const site of owners.get(path) || []) source.append(node("div", "", site));
      details.append(source);
    }
    if (row.frames.length) for (const frame of row.frames) details.append(node("div", "", frame.join(" ↔ ")));
    return details;
  }
  function proposal(row) {
    const card = node("article", "visual-card");
    const [title, use, keep, check] = advice[row.kind];
    const heading = node("div", "visual-heading");
    const code = node("span", "visual-number", String(row.id).padStart(2, "0"));
    const method = node("span", "visual-method " + row.method, methods[row.method]);
    const score = row.score === 100 ? tr("RGBA match", "像素一致") :
      row.score == null ? "" : tr("Part similarity ", "局部相似度 ") + row.score + "%";
    heading.append(code, node("h2", "", title), method);
    if (score) heading.append(node("span", "visual-score", score));
    const group = node("div", "visual-group");
    const gallery = node("div", "visual-gallery");
    if (row.members.length === 1) gallery.classList.add("single");
    for (const part of row.members) gallery.append(figure(part));
    const body = node("div", "visual-body");
    function line(key, text) {
      const p = node("p");
      p.append(node("b", "", key), node("span", "", text));
      body.append(p);
    }
    const prefix = row.frames.length ? row.frames.length + tr(" identical frame pairs. ", " 组相同帧。") : "";
    line(tr("Proposal", "建议"), prefix + use);
    line(tr("Keep", "保留"), keep);
    line(tr("Verify", "核对"), check);
    body.append(evidence(row));
    group.append(gallery, body);
    card.append(heading, group);
    return card;
  }
  function render() {
    const inventory = mode === "images";
    const term = query.value.trim().toLowerCase();
    const match = m => [m.path, m.region, ...(owners.get(m.path) || [])]
      .some(text => text?.toLowerCase().includes(term));
    const records = inventory ? sources.filter(match) : proposals.filter(row =>
      (mode !== "clusters" || row.members.length > 1) && (!term || row.members.some(match)
      || [methods[row.method], ...advice[row.kind]].some(t => t.toLowerCase().includes(term))));
    const select = (row, key) => key === "all" || (inventory ? {
      packed: row.packed, other: !row.packed, found: links.has(row.path), rest: !links.has(row.path)
    }[key] : row.method === key);
    const controls = el("visual-filters");
    controls.replaceChildren();
    const keys = inventory ? ["all", "packed", "other", "found", "rest"] : ["all", ...Object.keys(methods)];
    for (const key of keys) {
      const n = records.filter(row => select(row, key)).length;
      const button = node("button", "", tabs[key] + " " + n);
      button.setAttribute("aria-pressed", String(filter === key));
      button.onclick = () => { filter = key; render(); };
      controls.append(button);
    }
    const rows = records.filter(row => select(row, filter));
    results.classList.toggle("visual-index", inventory);
    results.replaceChildren();
    results.scrollTop = 0;
    if (!rows.length) results.append(node("p", "visual-empty", tr("No matches in this selection.", "当前范围没有匹配项。")));
    let start = 0;
    function append() {
      const end = Math.min(start + (inventory ? 80 : 20), rows.length);
      for (; start < end; start++) results.append(inventory ? figure(rows[start], true) : proposal(rows[start]));
      if (end < rows.length) {
        const more = node("button", "visual-more", tr("Load more", "查看更多") + "  ·  " + end + " / " + rows.length);
        more.onclick = () => { more.remove(); append(); };
        results.append(more);
      }
    }
    append();
  }
  function show() {
    const key = location.hash.slice(1);
    root.hidden = key === "library" || key === "ui";
    mode = Object.hasOwn(navigation, key) ? key : "plan";
    filter = "all";
    for (const k of Object.keys(navigation)) el(k + "-mode").setAttribute("aria-pressed", String(!root.hidden && k === mode));
    if (root.hidden) return;
    el("visual-title").textContent = navigation[mode] + "  ·  " +
      (mode === "plan" ? counts.suggestions : mode === "images" ? counts.images : counts.clusters);
    const scope = zh ? "Assets 图片 " + counts.images + " 张，入包 " + counts.packed + " 张，图集区域 " + counts.regions + " 个。"
      : counts.images + " Assets images, " + counts.packed + " in Player, " + counts.regions + " atlas regions. ";
    const note = mode === "images" ? tr("Source-only items are excluded from package totals.", "仅源文件不计入平台包大小。") :
      tr("Suggestions only. Similarity refers to the compared part, not savings.", "只给建议，不改素材。相似度仅指对比部位，不能用来估算体积收益。");
    el("visual-note").textContent = scope + note + (counts.skipped ? tr(" Not decoded ", " 未解析 ") + counts.skipped : "");
    render();
  }
  for (const [key, name] of Object.entries(navigation)) {
    const button = el(key + "-mode");
    button.textContent = name;
    button.hidden = false;
    button.onclick = () => { query.value = ""; navigate(key); };
  }
  query.placeholder = tr("Search assets, screens, advice", "搜索素材、界面或建议");
  query.setAttribute("aria-label", query.placeholder);
  query.oninput = () => { filter = "all"; render(); };
  window.addEventListener("hashchange", show);
  show();
}
