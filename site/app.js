'use strict';

const tools = [
  ['全游戏素材优化', '先看全库，再逐图检查八种方法。验证画面、动画和交付体积，保留有效改动。', '用 Qin Unity 做全游戏素材极限优化。先看完所有缩略图，再逐图检查 Repeat、压缩、九宫格、复用、拆分、Shader、帧动画和实际交付。按目标平台验证画面与开销，回退失败尝试，继续复审新增和修改的素材，直到当前框架内没有可验证的收益。不要修改代码框架。', 'unity-procedural-art-skill/references/image-review.md#work-through-the-whole-game',
    'M3 4h18v16H3ZM3 10h18M9 10v10m4-5 2 2 4-5'],
  ['纹理尺寸优化', '按游戏中最大的显示尺寸核对导入分辨率，识别可以安全缩小的贴图。', cases[0].prompt, 'unity-game-assets-list-skill/references/texture-optimization.md',
    'M6 3h12M21 6v12M18 21H6M3 18V6M1 1h4v4H1ZM19 1h4v4h-4ZM19 19h4v4h-4ZM1 19h4v4H1Z'],
  ['UI 九宫格优化', '查找同类按钮、边框和图标，检查复用后的边角、拼接和实际包体。', cases[1].prompt, 'unity-ui-art-optimization-skill/references/game-audit.md',
    'M2 2h8v8H2ZM14 2h8v8h-8ZM2 14h8v8H2ZM14 14h8v8h-8Z'],
  ['动画图集优化', '检查序列帧、程序化特效和可复用的视角，保留运动节奏与循环效果。', cases[3].prompt, 'unity-procedural-art-skill/references/frame-animation.md',
    'm12 2 10 5-10 5L2 7Zm-10 10 10 5 10-5M2 17l10 5 10-5'],
  ['全游戏资源审查', '在本机打开游戏资源网站，查看图片用途、场景引用、重复项和优化建议。', '用 Qin Unity 在本机打开当前项目的资源审查模式，显示每张图片的用途、峰值尺寸、重复项和优化建议。报告只保留在当前游戏的 Cache，先不改资源。', 'unity-game-assets-list-skill/GUIDE.md#open-asset-review-mode',
    'M2 3h20v18H2ZM2 9h20M8 9v12M5 6h.1M8 6h.1'],
  ['WebGL 与移动包体', '区分首包、远程资源和压缩产物，检查 Data Saver 的画质与包体取舍。', '用 Qin Unity 审查当前游戏的 Data Saver、WebGL 首包和移动包体。先按可比构建分开统计首包、远端资源、压缩字节和画质风险，不要直接构建或修改项目。', 'unity-performance-skill/references/game-saver.md',
    'm12 2 10 5v10l-10 5-10-5V7ZM2 7l10 5 10-5M12 12v10M7 4.5l10 5'],
  ['运行时性能', '沿玩家操作排查 CPU、GC、资源生命周期、渲染和真机帧率。', '用 Qin Unity 检查当前游戏的运行时性能，按玩家操作追踪 CPU、GC、资源释放、渲染和帧率，先列出可复现场景、同负载基准和验证方法。', 'unity-performance-skill/references/performance-cases.md',
    'M1 13h5l3-9 5 16 3-10 2 3h4']
];

const $ = id => document.getElementById(id);
const source = path => 'https://github.com/qinbatista/qin-optimization-skill/blob/main/' + path;
const page = $('compare');
const dialog = document.querySelector('dialog');
let current, zoom, resetTimer;

function updateSplit() {
  page.style.setProperty('--split', $('split').value + '%');
}
function scale(step) {
  zoom = Math.min(3, Math.max(.5, zoom + step));
  page.style.setProperty('--scale', zoom);
  $('out').disabled = zoom === .5;
  $('in').disabled = zoom === 3;
}
function showCase(index) {
  current = cases[index];
  [...$('tabs').children].forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
  page.dataset.id = current.id;
  ['before', 'after'].forEach((id, i) => {
    $(id).src = current.captures[i];
    $(id).alt = current.tab + (i ? '优化后' : '优化前') + '的 Unity 实测截图';
  });
  $('split').value = 50;
  updateSplit();
  zoom = 1;
  scale(0);
  $('caseName').textContent = current.title;
  $('intro').textContent = current.text;
  $('lab').hidden = current.id !== 'lighting';
  $('metric').textContent = current.metric;
  const [before, after] = current.values;
  const percent = after * 100 / before;
  $('delta').textContent = '−' + (100 - percent).toFixed(1) + '%';
  $('ratio').style.width = percent + '%';
  const label = document.createElement(percent < 24 ? 'em' : 'span');
  label.textContent = (percent < 1 ? percent.toFixed(1) : Math.round(percent)) + '%';
  $('ratio').replaceChildren(percent < 24 ? label : label.firstChild);
  $('ratio').style.textAlign = 'center';
  const unit = current.unit ?? ' B';
  $('oldValue').textContent = before.toLocaleString('en-US') + unit;
  $('newValue').textContent = after.toLocaleString('en-US') + unit;
  $('details').replaceChildren();
  for (const [key, value] of current.rows) {
    const row = $('details').insertRow();
    const header = document.createElement('th');
    header.scope = 'row';
    header.textContent = key;
    row.append(header);
    row.insertCell().textContent = value;
  }
  $('proof').href = source(current.source);
}
function openTool(title, prompt, guide) {
  $('dialogTitle').textContent = title;
  $('request').value = prompt;
  $('guide').href = source(guide);
  $('manual').textContent = '';
  dialog.showModal();
}
async function copy(prompt) {
  try {
    await navigator.clipboard.writeText(prompt);
    if (dialog.open) dialog.close();
    $('status').textContent = '已复制，粘贴到游戏的 Codex 或 Claude 会话即可';
    clearTimeout(resetTimer);
    resetTimer = setTimeout(() => $('status').textContent = '', 3000);
  } catch {
    if (!dialog.open) openTool(current.title, prompt, current.source);
    $('request').select();
    $('manual').textContent = '浏览器未允许自动复制，请复制已选中的指令。';
  }
}
cases.forEach((c, i) => {
  const button = document.createElement('button');
  button.setAttribute('aria-label', c.tab);
  if (c.tab.startsWith('UI ')) {
    const prefix = document.createElement('span');
    prefix.textContent = 'UI ';
    button.append(prefix, c.tab.slice(3));
  } else button.textContent = c.tab;
  button.addEventListener('click', () => {
    showCase(i);
    const hash = '#case=' + c.id;
    if (location.protocol === 'file:') location.hash = hash;
    else history.replaceState(null, '', hash);
  });
  $('tabs').append(button);
});
for (const [name, description, prompt, guide, path] of tools) {
  const button = document.createElement('button');
  button.setAttribute('aria-haspopup', 'dialog');
  button.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + path + '"/></svg><strong></strong><b aria-hidden="true">↗</b><span></span>';
  button.querySelector('strong').textContent = name;
  button.querySelector('span').textContent = description;
  button.addEventListener('click', () => openTool(name, prompt, guide));
  $('cards').append(button);
}
$('split').addEventListener('input', updateSplit);
$('out').addEventListener('click', () => scale(-.5));
$('in').addEventListener('click', () => scale(.5));
$('copy').addEventListener('click', () => copy(current.prompt));
$('copyTool').addEventListener('click', () => copy($('request').value));
function showLinkedCase() {
  if (location.hash === '#tools') $('tools').open = true;
  const target = new URLSearchParams(location.hash.slice(1)).get('case');
  showCase(Math.max(0,cases.findIndex(item=>item.id===target)));
}
window.addEventListener('hashchange',showLinkedCase);
showLinkedCase();
