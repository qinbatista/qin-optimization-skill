// Proposals are intentionally independent of measured bytes and saved control counts.
if (hasVisual) {
  const {sources, proposals} = data.visualReview;
  const methods = {
    whole: tr("Whole images", "整图重复"), part: tr("Matching regions", "局部重复"),
    similar: tr("Similar designs", "外观相似"), shader: "Shader", vfx: "VFX"
  };
  const advice = {
    corners: [
      tr("Share the border, keep each fill", "共用九宫格边框，底纹分开"),
      tr("Share the corners and rails as a nine-slice border, extending just the rails.", "四角装饰和直边接近，可共用一套九宫格边框。固定角花，边线随窗口延长。"),
      tr("Keep the fill, size, title and actions separate.", "各自保留底纹明暗、窗口宽高、标题和操作区。"),
      tr("Check corner radius, seams and texture stretching in both orientations.", "横竖屏都要检查圆角半径、接缝和底纹拉伸。")],
    panel: [
      tr("One frame, different centers", "共用外框，替换内容"),
      tr("Compare the matching outer band as a reusable frame.", "外沿图案接近，可单独共用这一圈边框。"),
      tr("Keep the center icon, text and background independent.", "分别保留中央图标、文本与底色。"),
      tr("Check borders for embedded labels and shadows.", "检查边框是否带有局部文字或与内容相连的阴影。")],
    plate: [
      tr("One base, swap icons", "共用菱形底座，替换图标"),
      tr("Reuse one diamond silhouette with a separate icon for each action.", "菱形外轮廓一致，可共用一个底座，中央图标按功能替换。"),
      tr("Keep selected and idle fills, gradient direction and icon contrast.", "深底配亮图标，亮底配深图标。保留选中态、渐变和图标对比度。"),
      tr("Compare centers, contrast and small size readability.", "核对中心对齐和小尺寸辨识度，不能整张替换。")],
    banner: [
      tr("Reuse the whole strip", "共用整条横框"),
      tr("Reference one shared strip from each screen.", "可以让这些界面引用同一张横框底图。"),
      tr("Keep titles, digits, ornaments and motion per screen.", "各界面分别保留标题、数字、周围装饰和动画。"),
      tr("Check slot offsets, blending and atlas residency.", "核对插槽偏移、透明混合和跨图集加载成本。")],
    hollow: [
      tr("Scale one open frame", "共用镂空外框"),
      tr("Use the same detailed rim and size it per screen.", "外沿和镂空区域吻合，可共用一张清晰的外框，小尺寸按比例缩放。"),
      tr("Keep content, highlights and anchors separate.", "数字、中心内容、高亮和锚点分别保留。"),
      tr("Check fine strokes and transparency.", "核对最大尺寸清晰度、小尺寸细线和透明边缘。")],
    switch: [
      tr("Share the shell, keep state colors", "共用外壳，保留开关状态"),
      tr("Share the shell and track. Move the thumb or change the fill.", "可共用外壳与凹槽，切换状态时移动滑块或更换内部填色。"),
      tr("Keep state text, reflections and distinct on/off colors.", "保留位置、文字、反光和开关状态色。"),
      tr("Compare pressed states and extra layers.", "对照按下和禁用状态，检查拆层后是否增加绘制。")],
    rim: [
      tr("Share the rim, keep each icon", "共用圆形外圈，替换图标"),
      tr("Share the rim and shadow only if trim differences are acceptable.", "如果能统一分段和顶饰，可共用一套圆形外圈与阴影。"),
      tr("Keep the center icon, primary button fill and pressed highlights.", "保留中央图标、主按钮独特底色和按下高光。"),
      tr("If the ornaments identify different actions, keep both designs.", "若外圈纹样是功能辨识的一部分，建议继续分开。")],
    glyph: [
      tr("One icon, swap bases", "共用图标，替换底座"),
      tr("Separate the first glyph from its plate. Reuse its silhouette on other buttons.", "将首图的中央图案与底座分离，可与后面的独立图标共用轮廓。"),
      tr("Vary the base, tint, shadow, padding and size by screen.", "按界面切换底座、配色、投影与留白。"),
      tr("Compare thin strokes at the smallest size.", "对照小尺寸下的细线、孔洞与背景对比度。")],
    tiles: [
      tr("Share the base, keep each marking", "共用底板，保留各格内容"),
      tr("Consider reusing one tile with different numbers, symbols or highlights.", "各单元底板相近，可共用一个底板，替换数字、图标或高亮格。"),
      tr("Keep order, spacing, connections and highlighted paths.", "保留原有顺序、位置、连接线和高亮路径。"),
      tr("Regions are inferred from gaps. Compare extra draws against the sheet.", "区域按透明间隔推测。若增加太多控件或绘制，建议保留原图。")],
    region: [
      tr("Reuse the matching region", "共用图集内的局部素材"),
      tr("Only these decoded regions match. Consider sharing this part.", "图集中这块素材的解码像素一致，可考虑只共用该区域。"),
      tr("Keep other sprites, offsets and animation tracks.", "保留其他子图、插槽位置和动画轨道。"),
      tr("Check pivots, padding, alpha and texture lifetime.", "核对中心点、留边、预乘透明与图集加载成本。")],
    exact: [
      tr("Point uses to one source", "可让多处引用同一张图"),
      tr("Check each use first. Compatible controls can reference one image without combining the pictures.", "先核对各处引用。用途兼容时，可让它们指向同一张源图，无需拼成大图。"),
      tr("Respect localization, import settings and delivery boundaries.", "多语言、导入设置或加载时机不一致时保留独立资源。"),
      tr("Check sprite IDs, samplers, bundles and runtime lookups.", "核对 Sprite ID、材质采样、动态取图和发布分组。")],
    scale: [
      tr("Try scaling one source", "可尝试用一张大图分别缩放"),
      tr("Try one detailed source with a separate scale per use.", "缩放后主要图案相近，可用一份清晰的主体图，各处单独设置大小。"),
      tr("Keep crop, padding, aspect and animation.", "保留各处的裁切、留白、比例和动画。"),
      tr("Compare text and small details before reusing.", "放大对照文字和边缘。小图若经过专门修绘，建议保留。")],
    mask: [
      tr("Tint one mask", "共用遮罩，分别调色"),
      tr("Share an alpha mask and vary tint, opacity or fill.", "轮廓相近，可共用一张透明遮罩，通过颜色、透明度或独立填充区分状态。"),
      tr("Keep inner detail and contrast between states.", "内部花纹与明暗层次单独保留，保证选中态清晰。"),
      tr("Check transparent edges. Tint alone may not reproduce details.", "核对半透明边缘。存在多色纹理时只共用遮罩。")],
    fill: [
      tr("Share a color swatch", "共用纯色底图"),
      tr("Share a small swatch or use the UI background color.", "底色接近，可共用一张小色块或使用控件底色，各自设置宽高。"),
      tr("Keep rounding, opacity, labels and layout.", "保留圆角、透明度、标题和布局。"),
      tr("Check edge pixels on dark and light backgrounds.", "对照深浅背景下的角点和半透明边缘。")],
    gradient: [
      tr("Mirror one gradient", "共用渐变，翻转方向"),
      tr("Share a ramp and flip UVs where needed. For dynamic colors use a common shader.", "可共用一条渐变，按需要翻转方向。动态变色可交给同一 Shader 调节。"),
      tr("Keep tint, direction, transparency and size.", "亮端方向、透明度、色深和控件尺寸分别保留。"),
      tr("Compare banding, batching and variants against a small strip.", "与小渐变图对照色带、合批和 Shader 变体成本。")],
    line: [
      tr("Resize the line only", "共用线身，保留端饰"),
      tr("Reuse a fading line, stretched or mirrored, with fixed end caps.", "可共用渐隐线身，分别拉长、翻转或镜像排列，装饰端点保持固定尺寸。"),
      tr("Keep dots, ornaments, gaps for titles and thickness.", "保留方点、菱形等端饰、标题空隙与线宽。"),
      tr("Check pixel alignment in both orientations.", "核对横竖屏像素对齐和细线锐度。")],
    ramp: [
      tr("Interpolate the gradient", "用插值实现渐变"),
      tr("Try a tiny ramp first, or interpolate along UVs in an existing shader for animated fades.", "颜色或透明度主要沿一个方向变化。先考虑一行或一列渐变，动态变色再用 Shader 沿 UV 插值。"),
      tr("Preserve the end colors and alpha curve.", "保留两端颜色、透明曲线与边沿装饰。"),
      tr("Compare banding and GPU time. Avoid breaking batches.", "核对色带与 GPU 时间。若新材质打断合批，优先小渐变图。")],
    stroke: [
      tr("Fade along a line", "控制线条渐隐"),
      tr("Stretch a short strip or drive animated alpha by UV distance.", "线条狭长，可先用短线拉伸。动态淡出可用现有 UI Shader 按 UV 距离控制透明度。"),
      tr("Keep end ornaments and a sharp edge.", "保留端点装饰和细线边缘。"),
      tr("Check at native pixels. Avoid extra passes for static lines.", "按实际像素观察。静态线条避免新增绘制通道。")],
    glow: [
      tr("Use radial falloff", "用径向衰减做光晕"),
      tr("Evaluate radial shader falloff. Animate radius and intensity.", "中心比边缘亮，可用 Shader 按到中心的距离衰减，动态控制半径和亮度。"),
      tr("Keep irregular rays and grain as a mask.", "不规则光芒、星刺和颗粒纹理可保留为小遮罩。"),
      tr("Compare blending, GPU time and overdraw. Keep small static art if cheaper.", "对照混合模式、GPU 耗时和透明叠绘。静态小光斑可保留贴图。")],
    particles: [
      tr("Try sprite particles", "用粒子模拟碎片"),
      tr("For moving fragments try a small sprite and vary particle size, rotation, velocity and lifetime.", "若用于动态爆发，可用小贴图配合粒子系统控制大小、旋转、速度与生命周期。"),
      tr("Keep hero details and authored timing. Keep static art as is.", "保留主效果和原有节奏。静态装饰建议继续使用原图。"),
      tr("Check target support, overdraw and particle counts.", "对照动画、透明叠绘和粒子数量。选择 VFX Graph 前需确认平台支持。")],
    sequence: [
      tr("Share effect frames", "共用重复特效帧"),
      tr("Reuse only the matching frames. For scattered motion evaluate sprite particles.", "只共用匹配的帧，保留各自动画。散射类运动再考虑用小贴图配合粒子系统。"),
      tr("Keep playback order, timing, offsets and key poses.", "保留顺序、时间、位移和关键造型。"),
      tr("Only matched frames were compared. Replay full motion and profile CPU and overdraw.", "仅核实了相同帧，仍需回放完整动作，核对透明叠绘与 CPU 耗时。")],
    solid: [
      tr("Use a color fill", "改用控件填色"),
      tr("Try a control fill or tiny shared swatch.", "可考虑使用控件底色或一张共用小色块。"),
      tr("Preserve opacity and edges.", "保留原有透明度与边缘形状。"),
      tr("Check corner pixels against both light and dark backgrounds.", "对照深浅背景下的角点与透明边缘。")]
  };
  const query = el("visual-query"), comparison = el("comparison");
  const owners = new Map(), links = new Map();
  for (const group of data.uiSharing?.groups || []) {
    const set = owners.get(group.path) || new Set();
    for (const use of group.uses) set.add(use.file + (use.control ? " · " + use.control : ""));
    owners.set(group.path, set);
  }
  for (const row of proposals) {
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
  const tabs = {
    all: tr("All", "全部"), clusters: tr("UI clusters", "UI 集群"), ...methods,
    packed: tr("In Player", "已入包"), other: tr("Source only", "仅源文件"),
    found: tr("With suggestions", "有建议"), rest: tr("No match", "暂无建议")
  };
  const images = {query: previewQuery, results: el("images"), controls: el("image-filters"),
    keys: ["all", "packed", "other", "found", "rest"], filter: "all"};
  const plan = {query, results: el("visual-results"), controls: el("visual-filters"),
    keys: ["all", "clusters", ...Object.keys(methods)], filter: "all"};
  function related(path) {
    query.value = path;
    plan.filter = "all";
    plan.fresh = false;
    navigate("plan");
  }
  suggestionAction = path => {
    if (!links.has(path) || comparison.open || !el("plan-panel").hidden) return;
    return tool(tr("Tips ", "建议 ") + links.get(path).size, tr("Related suggestions", "查看相关建议"), () => {
      dialog.close();
      related(path);
    });
  };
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
  function thumbnail(part, caption) {
    const stage = node("span", "visual-stage");
    const preview = part.preview || (!part.region && assets.get(part.path)?.preview);
    if (preview) {
      const image = node("img");
      image.loading = "lazy";
      image.decoding = "async";
      image.alt = label(part);
      image.src = preview;
      stage.append(image);
    } else stage.append(node("span", "file", tr("Unavailable", "未解析")));
    if (caption) stage.append(node("span", "member-name", caption));
    stage.title = [part.path, part.region, part.dimensions?.join("×"), channel(part)].filter(Boolean).join(" · ");
    return stage;
  }
  function figure(part, inventory = false) {
    const block = node("div", "visual-part");
    const stage = thumbnail(part);
    const button = tool("", stage.title, () => inspectPart(part));
    const name = node("span", "name", part.region ? fileName(part.path).replace(/\.[^.]*$/, "") + " / " + part.region : fileName(part.path));
    if (!inventory && part.dimensions) name.append(" · " + part.dimensions.join("×"));
    button.append(stage, name);
    block.append(button);
    if (inventory && links.has(part.path)) {
      const link = tool(tr("Tips ", "建议 ") + links.get(part.path).size, tr("Related suggestions", "查看相关建议") + " · " + part.path,
        () => related(part.path));
      link.className = "visual-link";
      block.append(link);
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
  // Classify from the compared unit, never from a percentage or the suggested technique.
  function describe(row) {
    const {kind, members, frames, method} = row;
    const n = members.length;
    const sources = new Set(members.map(m => m.path)).size;
    const count = tr(n + " images", n + " 张图");
    const action = advice[kind][0];
    if (kind === "exact") {
      const bytes = row.sameBytes;
      return {
        group: "whole", badge: bytes ? tr("Identical files", "文件相同") : tr("Same pixels", "整图像素相同"),
        summary: tr(n + " images can use one source", n + " 张图可共用 1 份源图"),
        fact: bytes ? tr("The entire files and all pixels match.", "文件内容和整张图的像素都相同。")
          : bytes === false ? tr("Same size and pixels, different files.", "尺寸和全部像素相同，文件内容有差异。")
          : tr("The full images match. File bytes are unverified.", "尺寸和全部像素相同，未核实原始文件是否完全一致。")
      };
    }
    if (kind === "banner" || kind === "region" || kind === "sequence") {
      const atlases = members.every(m => m.region);
      const scope = atlases ? tr(sources + " atlases", sources + " 张图集") : tr(sources + " sources", sources + " 份素材");
      const label = members[0].region;
      const common = label && label.length <= 22 && members.every(m => m.region === label) ? label + " " : "";
      const area = common + (kind === "banner" ? tr("strip", "横框") : tr("region", "子图"));
      const groups = frames.length;
      return {
        group: "part", badge: groups ? tr("Matching frames", "部分帧相同") : tr("Same region", "局部相同"),
        summary: scope + " · " + (groups ? tr("Reuse " + groups + " matched frames", "只共用 " + groups + " 帧")
          : tr("Reuse only the " + area, "只共用" + (common ? " " : "这块") + area)),
        fact: groups ? tr("Only the listed frames match. Keep each atlas.", "只确认了列出的帧像素相同，各张图集仍需保留。")
          : tr("Only the pictured region matches. Keep each atlas.", "仅图中这块区域的像素相同，其余内容和整张图集都要保留。")
      };
    }
    if (kind === "tiles") return {
      group: "similar", badge: tr("Similar cells", "同图内相似"),
      summary: tr(n + " cells", "1 张图内 " + n + " 格") + " · " + action,
      fact: tr("These cells belong to one image.", "这是同一张图里的多个格子，只有一个源文件。")
    };
    if (n > 1) {
      const badge = kind === "scale" ? tr("Similar design", "图案相似") : tr("Similar parts", "部件相似");
      return {
        group: "similar", badge, summary: count + " · " + action,
        fact: tr("Visual match only. Do not replace entire images.", "仅外观相似，不能直接用一张替换其余整图。")
      };
    }
    return {
      group: method, badge: methods[method] || tr("UI fill", "控件填色"), summary: action,
      fact: tr("Single-image technique, no duplicate detected here.", "这是单张图的实现建议，不涉及多张图合并。")
    };
  }
  const descriptions = new Map(proposals.map(row => [row, describe(row)]));
  function methodTag(row) {
    const {group, badge} = descriptions.get(row);
    return node("span", "visual-method " + group, badge);
  }
  function similarity(row) {
    if (row.score == null || descriptions.get(row).group !== "similar") return "";
    return tr("Part similarity ", "对比部位相似度 ") + row.score + "%";
  }
  function proposal(row, index) {
    const card = node("button", "visual-card");
    card.setAttribute("aria-haspopup", "dialog");
    card.onclick = () => inspectGroup(index);
    const strip = node("span", "visual-strip");
    const shown = row.members.slice(0, 6);
    if (shown.length > 4) strip.classList.add("many");
    else if (shown.length > 2 && shown.every(m => m.dimensions?.[0] > 2 * m.dimensions?.[1]))
      strip.classList.add("wide");
    for (const part of shown) {
      const name = row.kind === "tiles" ? part.region : fileName(part.path).replace(/\.[^.]*$/, "");
      strip.append(thumbnail(part, name));
    }
    if (shown.length < row.members.length)
      strip.append(node("span", "visual-extra", "+" + (row.members.length - shown.length)));
    const caption = node("span", "visual-caption");
    const {summary, fact} = descriptions.get(row);
    caption.append(methodTag(row), node("strong", "", summary));
    caption.title = [fact, similarity(row)].filter(Boolean).join(" ");
    card.append(strip, caption);
    return card;
  }
  let current = 0;
  function inspectGroup(index) {
    current = index;
    const row = plan.rows[index];
    const [title, use, keep, check] = advice[row.kind];
    el("comparison-title").textContent = title;
    el("group-index").textContent = (index + 1) + " / " + plan.rows.length;
    el("previous-group").disabled = index === 0;
    el("next-group").disabled = index + 1 === plan.rows.length;
    const gallery = node("div", "visual-gallery");
    if (row.members.every(m => m.dimensions?.[0] > 2 * m.dimensions?.[1])) gallery.classList.add("wide");
    for (const part of row.members) gallery.append(figure(part));
    const body = node("div", "visual-body");
    const caption = node("div", "visual-caption");
    caption.append(methodTag(row), node("span", "visual-score", similarity(row)));
    body.append(caption);
    function line(key, text) {
      const p = node("p");
      p.append(node("b", "", key), node("span", "", text));
      body.append(p);
    }
    line(tr("Match", "判断"), descriptions.get(row).fact);
    line(tr("Proposal", "建议"), use);
    line(tr("Keep", "保留"), keep);
    line(tr("Verify", "核对"), check);
    body.append(evidence(row));
    el("comparison-body").replaceChildren(gallery, body);
    if (!comparison.open) comparison.showModal();
    comparison.scrollTop = 0;
  }
  for (const [id, label, step] of [
    ["previous-group", tr("Previous group", "上一组"), -1],
    ["next-group", tr("Next group", "下一组"), 1]
  ]) {
    const control = el(id);
    control.setAttribute("aria-label", label);
    control.onclick = () => inspectGroup(current + step);
  }
  comparison.onkeydown = event => {
    const step = event.key === "ArrowLeft" ? -1 : event.key === "ArrowRight" ? 1 : 0;
    if (!step || event.altKey || event.metaKey || event.ctrlKey) return;
    event.preventDefault();
    if (plan.rows[current + step]) inspectGroup(current + step);
  };
  el("dismiss").setAttribute("aria-label", tr("Close", "关闭"));
  el("dismiss").onclick = () => comparison.close();
  comparison.onclick = event => { if (event.target === comparison) comparison.close(); };
  comparison.onclose = () => { if (!comparison.open) el("comparison-body").replaceChildren(); };

  function choose(view, key) {
    if (view.filter === key) return;
    view.filter = key;
    view.fresh = false;
    if (view === plan && (key === "clusters" || location.hash === "#clusters"))
      navigate(key === "clusters" ? "clusters" : "plan");
    else render(view);
  }
  function render(view) {
    if (view.fresh) return;
    const inventory = view === images;
    const {results, controls, filter} = view;
    const term = view.query.value.trim().toLowerCase();
    const match = m => [m.path, m.region, ...(owners.get(m.path) || [])]
      .some(text => text?.toLowerCase().includes(term));
    const records = inventory ? sources.filter(match) : proposals.filter(row =>
      !term || row.members.some(match) || [tabs[descriptions.get(row).group], descriptions.get(row).summary, descriptions.get(row).badge,
          methods[row.method], ...advice[row.kind]].some(t => t?.toLowerCase().includes(term)));
    function select(row, key) {
      if (key === "all") return true;
      if (inventory) return {
        packed: row.packed, other: !row.packed, found: links.has(row.path), rest: !links.has(row.path)
      }[key];
      if (key === "clusters") return row.members.length > 1;
      if (key === "shader" || key === "vfx") return row.method === key;
      return descriptions.get(row).group === key;
    }
    if (!view.buttons) {
      view.buttons = new Map();
      for (const key of view.keys) {
        const button = node("button");
        button.onclick = () => choose(view, key);
        controls.append(button);
        view.buttons.set(key, button);
      }
    }
    for (const [key, button] of view.buttons) {
      const n = records.filter(row => select(row, key)).length;
      button.replaceChildren(tabs[key], node("span", "", n));
      button.setAttribute("aria-pressed", String(filter === key));
    }
    const rows = records.filter(row => select(row, filter));
    view.rows = rows;
    results.replaceChildren();
    results.scrollTop = 0;
    if (!rows.length) results.append(node("p", "visual-empty", tr("No matches", "没有匹配的素材")));
    let start = 0;
    function append() {
      const end = Math.min(start + (inventory ? 100 : 36), rows.length);
      for (; start < end; start++) results.append(inventory ? figure(rows[start], true) : proposal(rows[start], start));
      if (end < rows.length) {
        const more = node("button", "visual-more", tr("Load more", "查看更多") + "  ·  " + end + " / " + rows.length);
        more.onclick = () => { more.remove(); append(); };
        results.append(more);
      }
    }
    append();
    view.fresh = true;
  }
  query.placeholder = tr("Search assets or suggestions", "搜索素材或建议");
  query.setAttribute("aria-label", query.placeholder);
  query.oninput = () => { plan.fresh = false; render(plan); };
  searchImages = () => { images.fresh = false; render(images); };
  showVisual = key => {
    if (key === "images") return render(images);
    if ((key === "clusters") !== (plan.filter === "clusters")) {
      plan.filter = key === "clusters" ? "clusters" : "all";
      plan.fresh = false;
    }
    render(plan);
  };
}
// Both optional readers have now registered. Missing or invalid data falls back to the package pane.
showPage();
