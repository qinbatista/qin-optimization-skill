"use strict";
const el = id => document.getElementById(id);
const data = JSON.parse(el("data").textContent);
const zh = data.locale === "zh";
const tr = (en, cn) => zh ? cn : en;
const delivery = data.webgl;
const files = delivery?.files ?? [];
const scenes = [...data.scenes, ...(data.addressableScenes ?? [])];
const assets = new Map(data.assets.map(a => [a.path, a]));
const dialog = el("details");
const hasVisual = data.visualReview?.schema === "unity-visual-review/1";
let previewSize, suggestionAction, showVisual, searchImages;
const sourceName = a => a.path.split("/").at(-1);
const sum = rows => rows.reduce((n, a) => n + a.bytes, 0);
const size = (n, compact = false) => {
  if (n == null) return "—";
  const gap = compact ? "" : " ";
  if (n >= 1000000) return (n / 1000000).toFixed(2) + gap + "MB";
  if (n >= 1000) return (n / 1000).toFixed(n >= 100000 ? 0 : 1) + gap + "KB";
  return n + gap + "B";
};
const exact = n => n == null ? "—" : size(n) + " (" + n.toLocaleString() + " B)";
const sideName = side => side === "remote" ? tr("Remote", "远程包") : tr("Local", "本地包");
const amount = (a, side) => delivery?.byLocation?.[side]?.[a.path];
const isImage = a => !!a.preview || a.type === "Texture2D" || a.type === "Sprite"
  || /\.(bmp|gif|jpe?g|png|psd|tga|tiff?|webp)$/i.test(a.path);
const route = a => {
  const labels = [];
  if (a.sceneIndices?.length || a.includedBy.includes("scene")) labels.push(tr("Scene", "场景"));
  if (a.includedBy.includes("resources")) labels.push("Resources");
  if (a.includedBy.some(s => s.endsWith("-addressables"))) labels.push("Addressables");
  if (a.includedBy.includes("streaming-assets")) labels.push("StreamingAssets");
  if (a.includedBy.includes("player-settings")) labels.push(tr("Player settings", "构建设置"));
  return labels.join(" · ") || "BuildReport";
};

function belongs(a, side) {
  if (delivery?.byLocation && ["site", "remote"].some(s => amount(a, s) != null)) return amount(a, side) != null;
  if (side === "remote") return a.includedBy.includes("remote-addressables");
  return a.includedBy.some(s => s !== "remote-addressables");
}
function node(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}
function open(title) {
  previewSize?.disconnect();
  dialog.className = "";
  dialog.setAttribute("aria-label", title);
  dialog.querySelector("h2").textContent = title;
  const fields = node("dl");
  el("body").replaceChildren(fields);
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
  return (name, value) => {
    const dd = node("dd");
    dd.append(value);
    fields.append(node("dt", "", name), dd);
  };
}
function tool(text, title, action) {
  const button = node("button", "", text);
  button.title = title;
  button.setAttribute("aria-label", title);
  button.onclick = action;
  return button;
}
function assetView(a, side) {
  const body = el("body");
  const fields = body.querySelector("dl");
  const picture = node("div", "picture");
  const bar = node("div", "asset-bar");
  const stats = node("div", "stats");
  const actions = node("div", "asset-actions");
  const name = sourceName(a);
  const packed = amount(a, side);
  const [w, h] = a.dimensions ?? [];
  dialog.className = "asset";
  dialog.style.setProperty("--width", (w || 0) + "px");
  dialog.style.setProperty("--height", (h || 0) + "px");
  fields.hidden = true;
  const filename = node("span", "filename", name);
  filename.title = a.path;
  const amountLabel = node("b");
  amountLabel.append(node("span", "prefix", tr("Packed ", "包内 ")), size(packed));
  amountLabel.title = sideName(side) + " · " + exact(packed);
  const sourceLabel = node("span");
  sourceLabel.append(node("span", "prefix", tr("Source ", "原文件 ")), size(a.bytes));
  sourceLabel.title = exact(a.bytes);
  stats.append(sourceLabel, node("span", "", "→"), node("span", "", data.target), amountLabel);
  if (w && h) stats.append(node("span", "", w + "×" + h + " px"));

  if (a.fullImage || a.preview) {
    const img = node("img");
    img.alt = name;
    img.draggable = false;
    // Never stretch a card thumbnail to the source dimensions.
    if (a.fullImage && w && h) {
      img.width = w;
      img.height = h;
    }
    const fit = tool(tr("Fit", "适应"), tr("Fit to window", "适应窗口"), () => {
      const fitted = picture.classList.toggle("fit");
      fit.textContent = fitted ? "1:1" : tr("Fit", "适应");
      fit.title = fitted ? tr("Actual pixels", "原始像素") : tr("Fit to window", "适应窗口");
      fit.setAttribute("aria-label", fit.title);
    });
    fit.className = "fit-button";
    fit.hidden = true;
    img.onload = () => {
      if (!dialog.open || !picture.isConnected) return;
      previewSize = new ResizeObserver(() => {
        fit.hidden = img.naturalWidth <= picture.clientWidth && img.naturalHeight <= picture.clientHeight;
      });
      previewSize.observe(picture);
    };
    img.onerror = () => picture.replaceChildren(node("span", "file", tr("Preview unavailable", "无法预览")));
    picture.append(img);
    actions.append(fit);
    img.src = a.fullImage || a.preview;
  } else {
    picture.append(node("span", "file", name));
  }
  const info = tool("ⓘ", tr("Details", "素材信息"), () => {
    fields.hidden = !fields.hidden;
    picture.hidden = !fields.hidden;
    info.setAttribute("aria-expanded", String(!fields.hidden));
  });
  info.setAttribute("aria-expanded", "false");
  const suggestions = suggestionAction?.(a.path);
  if (suggestions) actions.append(suggestions);
  actions.append(info, tool("×", tr("Close", "关闭"), () => dialog.close()));
  bar.append(filename, stats, actions);
  fields.before(picture);
  body.append(bar);
  actions.lastElementChild.focus({preventScroll: true});
}
function showFiles(side) {
  const list = files.filter(f => !side || f.location === side);
  const line = open(side ? sideName(side) : data.target);
  if (!side) line(tr("Unity source assets", "工程源素材"), exact(sourceBytes));
  line(side ? tr("Build files", "发布文件") : tr("Build files (local + remote)", "平台发布文件（本地 + 远程）"),
    delivery ? exact(sum(list)) : tr("Unmeasured", "未测量"));
  for (const f of list.sort((a, b) => b.bytes - a.bytes)) line(size(f.bytes), f.name);
}
function inspect(a, side) {
  const line = open(sourceName(a));
  line(tr("Delivery", "交付位置"), sideName(side));
  line(tr("Source", "素材来源"), route(a));
  line(tr("Unity source", "Unity 原文件"), exact(a.bytes));
  line(tr("Packed", "平台包内"), exact(amount(a, side)));
  if (a.dimensions) line(tr("Dimensions", "原图尺寸"), a.dimensions.join(" × ") + " px");
  const image = data.visualReview?.sources?.find(m => m.path === a.path);
  if (image?.imported) line(tr("Platform import", "平台导入"), image.imported.join(" × ") + " px");
  if (image?.layoutSize) line(tr("Prefab box", "预制体预览"), image.layoutSize.join(" × ") + " px");
  if (image?.playSize) line(tr("Play sample", "游戏内采样"), image.playSize.join(" × ") + " px"
    + (image.playViews?.length ? " @ " + image.playViews.join(" / ") : ""));
  if (image?.layoutSize || image?.playSize)
    line(tr("Coverage", "采样范围"), tr("Largest sampled bounds per axis. Other states can be larger.",
      "横、纵各取采样最大值。未覆盖的状态和放大动画可能更大。"));
  line(tr("Path", "文件路径"), a.path);
  if (a.sceneIndices?.length) line(tr("Scenes", "场景"), a.sceneIndices.map(i => scenes[i]).join("\n"));
  const groups = delivery?.groups?.[a.path] ?? [];
  const relevant = groups.filter(g => !g.endsWith(".bundle") || files.some(f => f.name === g && f.location === side));
  if (relevant.length) line(tr("Records", "所在文件或分组"), relevant.join("\n"));
  const links = node("div");
  for (const path of delivery?.related?.[a.path] ?? []) {
    const peer = assets.get(path);
    if (!peer) continue;
    const button = node("button", "", sourceName(peer));
    button.onclick = () => inspect(peer, belongs(peer, side) ? side : side === "site" ? "remote" : "site");
    links.append(button);
  }
  if (links.childElementCount) line(tr("Related", "关联素材"), links);
  line(tr("Measurement", "计量方式"), tr(
    "Green shows the direct Unity record before archive compression. Shared textures are counted under their atlas. Download totals use the final files.",
    "绿色为 Unity 直接记录的包内字节，共用贴图单独记在图集里。整包压缩后的下载量按最终文件统计。"));
  assetView(a, side);
}
function card(a, side) {
  const button = node("button", "card");
  const cost = node("span", "pair");
  cost.append(node("span", "", size(a.bytes, true)), node("i", "", "→"), node("b", "", size(amount(a, side), true)));
  const art = node("span", "art");
  if (a.preview) {
    const img = node("img");
    img.alt = "";
    img.loading = "lazy";
    img.decoding = "async";
    img.src = a.preview;
    art.append(img);
  } else {
    art.append(node("span", "file", (sourceName(a).split(".").at(-1) || a.type).slice(0, 10).toUpperCase()));
  }
  button.append(cost, art, node("span", "name", sourceName(a)));
  const title = [sourceName(a), sideName(side), route(a), tr("Unity source", "Unity 原文件") + " " + size(a.bytes),
    tr("Packed", "包内") + " " + size(amount(a, side))];
  button.title = title.join(" · ") + "\n" + a.path;
  button.setAttribute("aria-label", title.join(" · "));
  button.onclick = () => inspect(a, side);
  return button;
}

document.documentElement.lang = zh ? "zh-CN" : "en";
document.title = data.title + " · " + data.target;
el("platform").setAttribute("aria-label", tr("Platform", "平台"));
el("platform").add(new Option(data.target, data.target));
const sourceBytes = sum(data.assets);
const buildBytes = delivery ? sum(files) : null;
const total = el("total");
el("source-label").textContent = tr("Project", "工程素材");
el("build-label").textContent = tr("Build", "平台包");
el("source-size").textContent = size(sourceBytes);
el("build-size").textContent = size(buildBytes);
total.title = tr("Unity sources in this build", "参与构建的工程源素材") + " " + exact(sourceBytes)
  + " → " + data.target + tr(" build files (local + remote)", " 发布文件（本地 + 远程）") + " "
  + (delivery ? exact(buildBytes) : tr("Unmeasured", "未测量"));
total.setAttribute("aria-label", total.title);
total.onclick = () => showFiles();
el("close").setAttribute("aria-label", tr("Close", "关闭"));
el("close").onclick = () => dialog.close();
dialog.onclose = () => {
  if (dialog.open) return;
  previewSize?.disconnect();
  el("body").replaceChildren();
};
dialog.onclick = event => { if (event.target === dialog) dialog.close(); };
const searchPackages = [];
for (const side of ["site", "remote"]) {
  const heading = el(side === "site" ? "local-title" : "remote-title");
  const list = files.filter(f => f.location === side);
  heading.append(node("span", "", sideName(side)), node("strong", "", delivery ? size(sum(list)) : "—"));
  heading.onclick = () => showFiles(side);
  const rows = data.assets.filter(a => belongs(a, side) && (!data.initialScene ||
    a.sceneIndices?.includes(scenes.indexOf(data.initialScene))));
  rows.sort((a, b) => (amount(b, side) ?? -1) - (amount(a, side) ?? -1)
    || b.bytes - a.bytes || a.path.localeCompare(b.path));
  const grid = el(side);
  const images = [], other = [];
  for (const asset of rows) {
    const entry = {button: card(asset, side), key: asset.path.toLowerCase()};
    (isImage(asset) ? images : other).push(entry);
  }
  const divider = node("hr", "divider");
  divider.setAttribute("aria-label", tr("Other files", "其他文件"));
  const empty = node("p", "visual-empty", tr("No matches", "没有匹配的素材"));
  grid.append(...images.map(i => i.button), divider, ...other.map(i => i.button), empty);
  function search(term) {
    const visible = entries => {
      let found = false;
      for (const entry of entries) {
        entry.button.hidden = !entry.key.includes(term);
        if (!entry.button.hidden) found = true;
      }
      return found;
    };
    const art = visible(images), files = visible(other);
    divider.hidden = !art || !files;
    empty.hidden = art || files;
    grid.scrollTop = 0;
  }
  search("");
  searchPackages.push(search);
}

// Keep package membership and all source images under one preview tab.
const menu = el("review-modes"), scope = el("preview-scope");
const previewQuery = el("preview-query");
const previews = new Map([["library", tr("Local / Remote", "本地 / 远程")]]);
if (hasVisual) previews.set("images", tr("All images", "全部图片") + "  " + data.visualReview.counts.images);
for (const [value, name] of previews) scope.add(new Option(name, value));
scope.hidden = previews.size === 1;
scope.setAttribute("aria-label", tr("Preview scope", "预览范围"));
menu.hidden = !hasVisual;
menu.setAttribute("aria-label", tr("Asset library", "素材库"));
el("library-label").textContent = tr("Assets", "素材预览");
el("plan-label").textContent = tr("Suggestions", "优化建议");
const previewTerms = {library: "", images: ""};
let previewMode = "library", suggestionMode = "plan";
function navigate(key) {
  if (location.hash === "#" + key) showPage();
  else location.hash = key;
}
function showPage() {
  const hash = location.hash.slice(1);
  const advice = hasVisual && (hash === "plan" || hash === "clusters");
  if (advice) suggestionMode = hash;
  else previewMode = previews.has(hash) ? hash : "library";
  if (dialog.open) dialog.close();
  if (el("comparison").open) el("comparison").close();
  for (const [key, active] of [["library", !advice], ["plan", advice]]) {
    const tab = el(key + "-mode");
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
  }
  el("preview-panel").hidden = advice;
  el("plan-panel").hidden = !advice;
  if (advice) {
    showVisual(hash);
    return;
  }
  scope.value = previewMode;
  el("library").hidden = previewMode !== "library";
  el("images").hidden = el("image-filters").hidden = previewMode !== "images";
  previewQuery.value = previewTerms[previewMode] || "";
  if (previewMode === "images") showVisual(previewMode);
}
el("library-mode").onclick = () => navigate(previewMode);
el("plan-mode").onclick = () => navigate(suggestionMode);
menu.onkeydown = event => {
  const keys = ["ArrowRight", "ArrowLeft", "Home", "End"];
  if (!keys.includes(event.key)) return;
  event.preventDefault();
  const plan = event.key === "End" || (event.key !== "Home" && event.target === el("library-mode"));
  const tab = el(plan ? "plan-mode" : "library-mode");
  tab.focus();
  tab.onclick();
};
scope.onchange = () => navigate(scope.value);
previewQuery.placeholder = tr("Search assets", "搜索素材");
previewQuery.setAttribute("aria-label", previewQuery.placeholder);
previewQuery.oninput = () => {
  previewTerms[previewMode] = previewQuery.value;
  if (previewMode === "images") searchImages();
  else for (const search of searchPackages) search(previewQuery.value.trim().toLowerCase());
};
window.addEventListener("hashchange", showPage);
