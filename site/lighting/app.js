'use strict';

const repo = 'https://github.com/qinbatista/UnityLightingSystem/blob/' + recordingRevision + '/LightingBench/';
$('source').href = repo + 'Results/measurements.csv';
$('windows').href = repo + 'Results/data.json';
$('samples').href = repo + 'Results/evidence.zip';
$('results').href = repo + 'Findings.md';
$('rig').href = repo + 'Runtime/CarRig.cs';

function tag(name, text, className) {
  const node = document.createElement(name);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function icon(id) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
  const use = document.createElementNS(svg.namespaceURI,'use');
  use.setAttribute('href','#' + id);
  svg.append(use);
  return svg;
}

const two = value => String(value).padStart(2,'0');
const topics = [];
let lesson;
function linkTo(id) {
  const link = tag('a');
  link.href = '#case=' + id;
  link.dataset.lesson = id;
  link.addEventListener('click', () => {
    if ($('library').open) $('library').close();
    window.scrollTo(0,0);
  });
  return link;
}
for (const [name, pictogram, ids] of chapters) {
  const tab = linkTo(ids[0]);
  tab.append(icon(pictogram), name);
  $('topics').append(tab);
  topics.push(tab);
  const section = tag('section');
  const heading = tag('h3',name);
  heading.prepend(icon(pictogram));
  section.append(heading);
  for (const id of ids) {
    const link = linkTo(id);
    link.append(tag('span', two(order.indexOf(id) + 1)), explanations[id][0]);
    section.append(link);
  }
  $('directory').append(section);
}

const duration = r => r.ms.reduce((sum, n) => sum + n, 0);
const cpuTime = r => r.cpu.reduce((sum,n) => sum + n, 0);
const change = (a,b,key) => 100 * (b[key] / a[key] - 1);
const percent = delta => (delta > 0 ? '+' : '') + delta.toFixed(1) + '%';
const metrics = {
  fps: ['帧率', 'FPS', 1, '总帧数 × 1,000 ÷ 三轮总耗时（毫秒）', r =>
    '1,440 × 1,000 ÷ ' + duration(r).toFixed(4),
    '把三轮的时间加起来再计算。这里显示每秒能渲染多少帧，录像本身按 16 FPS 播放。'],
  meanMs: ['平均帧间隔', 'ms', 3, '三轮总耗时 ÷ 1,440 帧', r =>
    duration(r).toFixed(4) + ' ÷ 1,440', '每轮各 480 帧。数值越小，完成同样帧数需要的总时间越短。'],
  gpuMs: ['GPU 时间', 'ms', 3, '有效 GPU 帧耗时之和 ÷ 有效样本数', r =>
    r.gpuTotal.toFixed(5) + ' ms ÷ ' + r.gpuFrames.toLocaleString('en-US'),
    '按非零帧时间戳去重，只取正值。GPU 可能同时处理多帧，GPU 时间与 CPU 时间不能直接相加。'],
  p95: ['慢帧 P95', 'ms', 3, '帧间隔从小到大排列，取第 1,368 个值', () =>
    '1,440 × 95% = 1,368',
    '至少 95% 的帧间隔不超过这个数。用它检查平均帧率提高时，较慢的帧是否也得到改善。'],
  cpuPct: ['CPU 占用', '%', 2, '进程 CPU 总时间 ÷ 三轮总耗时 × 100%', r =>
    cpuTime(r).toFixed(4) + ' ÷ ' + duration(r).toFixed(4) + ' × 100%',
    '一个逻辑核心满载记作 100%。多线程可能超过 100%，不限帧时也可能因为每秒处理更多帧而升高。'],
  gpuPct: ['整机 GPU', '%', 2, '利用率读数之和 ÷ 采样次数', r =>
    r.loadTotal.toLocaleString('en-US') + '% ÷ ' + r.gpuSamples,
    '按三轮起止时间筛选，求出整机 GPU 的平均利用率。它包含其他应用的工作，不能解释为车库独占的负载。'],
  rss: ['常驻内存', 'MiB', 1, '进程常驻内存读数之和 ÷ 有效采样次数', r =>
    r.rssTotal.toFixed(3) + ' MiB ÷ ' + r.rssSamples,
    '每隔 8 帧及每轮结束时读取一次，剔除无效值。常驻内存包含共享页面，与 Unity 分配量有重叠，不能相加或当作显存。']
};
function showCalculation(key) {
  const [, unit, digits, rule, expression, note] = metrics[key];
  for (const btn of $('choices').children) btn.setAttribute('aria-pressed', String(btn.dataset.metric === key));
  $('worked').replaceChildren(tag('h3',rule));
  [lesson.a,lesson.b].forEach((r,i) => {
    const side = tag('div',undefined,'workedRow');
    side.append(tag('b',i ? 'B' : 'A'), tag('span',expression(r)),
      tag('strong',r[key].toFixed(digits) + ' ' + unit));
    $('worked').append(side);
    if (['fps','meanMs'].includes(key)) {
      $('worked').append(tag('p','三轮耗时 ' + r.ms.map(n=>n.toFixed(4)).join(' + ') + ' ms','small'));
    }
  });
  $('worked').append(tag('p',note),tag('p','相对变化 = (B − A) ÷ A × 100% = ' +
    percent(change(lesson.a,lesson.b,key)) + '，按报告原始精度计算。','small'));
}
function openMetrics(key = 'fps') {
  $('pair').textContent = 'A  ' + lesson.a.title + '    /    B  ' + lesson.b.title;
  showCalculation(key);
  const fields = [
    ['渲染比例', 'scale'], ['灯光数','lights'], ['主光设置','key'], ['附加光阴影图集边长','shadowAtlas'], ['渲染路径','path'],
    ['环境遮蔽','ao'], ['光照贴图','maps'], ['光探针数','probes'], ['遮罩贴图','maskMaps'],
    ['反射探针','probe'], ['反射分帧','slicing'], ['盒投影','boxProjection'],
    ['屏幕空间反射','ssr'], ['全局 Volume','global'], ['相机后处理','post'], ['表面缓存','surface']
  ];
  $('states').replaceChildren();
  for (const [label, field] of fields) {
    const row = $('states').insertRow();
    row.append(tag('th',label));
    for (const r of [lesson.a,lesson.b]) {
      let value = r.state[field];
      if (typeof value === 'boolean') value = value ? '开' : '关';
      if (field === 'scale') value = Number(value.toFixed(2)) + '×';
      if (field === 'slicing' && !r.state.probe.startsWith('Realtime')) value = '—';
      row.insertCell().textContent = value;
    }
    if (row.cells[1].textContent !== row.cells[2].textContent) row.className = 'changed';
  }
  $('numbers').showModal();
  $('numbers').scrollTop = 0;
}
for (const [key,[name]] of Object.entries(metrics)) {
  const button = tag('button',name);
  button.dataset.metric = key;
  button.onclick = () => showCalculation(key);
  $('choices').append(button);
}

function renderMetrics({a,b}) {
  $('metrics').replaceChildren();
  for (const key of ['fps','meanMs','gpuMs','p95']) {
    const [name,unit] = metrics[key];
    const button = tag('button');
    button.setAttribute('aria-label','查看' + name + '计算明细');
    const heading = tag('span',name);
    heading.append(tag('small',unit));
    const delta = change(a,b,key);
    const favorable = key === 'fps' ? delta > 0 : delta < 0;
    const trend = tag('span', percent(delta),favorable ? 'gain' : 'loss');
    const numbers = tag('span',undefined,'values');
    const digits = key === 'fps' ? 1 : 2;
    numbers.append(tag('span',a[key].toFixed(digits)),icon('arrow'),tag('strong',b[key].toFixed(digits)));
    button.append(heading,numbers,trend);
    button.onclick = () => openMetrics(key);
    $('metrics').append(button);
  }
}

function renderChapter(id) {
  const current = chapters.findIndex(([, , ids]) => ids.includes(id));
  const [name, , ids] = chapters[current];
  topics.forEach((tab,i) => tab.setAttribute('aria-current',i === current ? 'true' : 'false'));
  $('chapterName').textContent = name;
  $('chapterCount').textContent = ids.length + ' 项实验';
  if ($('gallery').dataset.chapter !== name) {
    $('gallery').dataset.chapter = name;
    $('gallery').replaceChildren();
    for (const target of ids) {
      const item = lessonFor(target);
      const link = linkTo(target);
      const image = new Image();
      image.loading = 'lazy';
      image.alt = '';
      image.src = photo(item.candidate);
      image.onerror = () => { image.hidden = true; };
      const label = tag('span',item.title);
      link.append(image,tag('b',two(item.index+1)),label);
      $('gallery').append(link);
    }
  }
  for (const link of document.querySelectorAll('#gallery a, #directory a')) {
    link.setAttribute('aria-current',link.dataset.lesson === id ? 'step' : 'false');
  }
}

function navigate(id) {
  if (location.hash === '#case=' + id) return;
  location.hash = 'case=' + id;
  window.scrollTo(0,0);
}
function showLesson() {
  const target = new URLSearchParams(location.hash.slice(1)).get('case');
  lesson = lessonFor(order.includes(target) ? target : order[0]);
  const {id, index, title, look, calculation, formula, decision, b} = lesson;
  document.querySelectorAll('dialog[open]').forEach(modal => modal.close());
  document.title = title + ' · 光照实验室 | Qin';
  $('number').textContent = '实验 ' + two(index+1) + ' / ' + order.length;
  $('lesson').textContent = title;
  const end = look.indexOf('。') + 1 || look.length;
  $('focus').textContent = look.slice(0,end);
  $('input').textContent = id === 'grade' ? 'A 和 B 都使用 1280 × 720、Forward、14 m 低档 GTAO 和同一张烘焙反射贴图。B 加入两盏补光灯与调色。' : b.input;
  $('mathText').textContent = calculation;
  $('formula').textContent = formula;
  $('tip').textContent = look.slice(end) + decision;
  $('previous').disabled = index === 0;
  $('forward').disabled = index === order.length - 1;
  const nextId = id === 'showroom' ? 'grade' : order[(index+1) % order.length];
  $('follow').querySelector('span').textContent = id === 'showroom' ? '同分辨率对照' :
    (index === order.length-1 ? '回到第一项' : '下一项 · ' + explanations[nextId][0]);
  $('follow').onclick = () => navigate(nextId);
  showFrames(lesson);
  renderChapter(id);
  renderMetrics(lesson);
}
$('details').onclick = () => openMetrics();
$('catalog').onclick = () => {
  $('library').showModal();
  $('library').querySelector('[aria-current="step"]').scrollIntoView({block:'nearest'});
};
for (const dialog of document.querySelectorAll('dialog')) {
  dialog.querySelector('.dialogTitle button').onclick = () => dialog.close();
  dialog.addEventListener('click',event => {
    const box = dialog.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) dialog.close();
  });
}
$('previous').onclick = () => navigate(order[lesson.index-1]);
$('forward').onclick = () => navigate(order[lesson.index+1]);
window.addEventListener('hashchange', showLesson);
showLesson();
