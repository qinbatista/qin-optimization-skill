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
let previewSize, sharingAction;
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
function pair(parent, packed, source, compact = false) {
  parent.append(node("b", "", size(packed, compact)), node("i", "", "｜"), node("span", "", size(source, compact)));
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
  stats.append(node("span", "", data.target), amountLabel, sourceLabel);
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
  const sharing = sharingAction?.(a.path);
  if (sharing) actions.append(sharing);
  actions.append(info, tool("×", tr("Close", "关闭"), () => dialog.close()));
  bar.append(filename, stats, actions);
  fields.before(picture);
  body.append(bar);
  actions.lastElementChild.focus({preventScroll: true});
}
function showFiles(side) {
  const list = files.filter(f => !side || f.location === side);
  const line = open(side ? sideName(side) : data.target);
  line(tr("Build files", "发布文件"), delivery ? exact(sum(list)) : tr("Unmeasured", "未测量"));
  if (!side) line(tr("Unity sources", "Unity 原文件"), exact(sum(data.assets)));
  for (const f of list.sort((a, b) => b.bytes - a.bytes)) line(size(f.bytes), f.name);
}
function inspect(a, side) {
  const line = open(sourceName(a));
  line(tr("Delivery", "交付位置"), sideName(side));
  line(tr("Source", "素材来源"), route(a));
  line(tr("Packed", "平台包内"), exact(amount(a, side)));
  line(tr("Unity source", "Unity 原文件"), exact(a.bytes));
  if (a.dimensions) line(tr("Dimensions", "原图尺寸"), a.dimensions.join(" × ") + " px");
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
  pair(cost, amount(a, side), a.bytes, true);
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
  const title = [sourceName(a), sideName(side), route(a), tr("Packed", "包内") + " " + size(amount(a, side)),
    tr("Unity source", "Unity 原文件") + " " + size(a.bytes)];
  button.title = title.join(" · ") + "\n" + a.path;
  button.setAttribute("aria-label", title.join(" · "));
  button.onclick = () => inspect(a, side);
  return button;
}

document.documentElement.lang = zh ? "zh-CN" : "en";
document.title = data.title + " · " + data.target;
el("platform").setAttribute("aria-label", tr("Platform", "平台"));
el("platform").add(new Option(data.target, data.target));
pair(el("total"), delivery ? sum(files) : null, sum(data.assets));
el("total").title = tr("Build output ｜ Unity source files", "实际发布大小 ｜ Unity 原文件总大小");
el("total").onclick = () => showFiles();
el("close").setAttribute("aria-label", tr("Close", "关闭"));
el("close").onclick = () => dialog.close();
dialog.onclose = () => {
  if (dialog.open) return;
  previewSize?.disconnect();
  el("body").replaceChildren();
};
dialog.onclick = event => { if (event.target === dialog) dialog.close(); };
for (const side of ["site", "remote"]) {
  const heading = el(side === "site" ? "local-title" : "remote-title");
  const list = files.filter(f => f.location === side);
  heading.append(node("span", "", sideName(side)), node("strong", "", delivery ? size(sum(list)) : "—"));
  heading.onclick = () => showFiles(side);
  const rows = data.assets.filter(a => belongs(a, side) && (!data.initialScene ||
    a.sceneIndices?.includes(scenes.indexOf(data.initialScene))));
  rows.sort((a, b) => (amount(b, side) ?? -1) - (amount(a, side) ?? -1)
    || b.bytes - a.bytes || a.path.localeCompare(b.path));
  const images = [], other = [];
  for (const a of rows) (isImage(a) ? images : other).push(card(a, side));
  if (images.length && other.length) {
    const divider = node("hr", "divider");
    divider.setAttribute("aria-label", tr("Other files", "其他文件"));
    images.push(divider);
  }
  el(side).append(...images, ...other);
}
