'use strict';

const $ = id => document.getElementById(id);
const media = document.documentElement.dataset.media || '../../../../unity-performance-skill/assets/CaseLibrary/projects/car/media/';
const recorded = Boolean(document.documentElement.dataset.media);
function poster(id) {
  const img = new Image();
  img.src = media + id + (recorded ? '.jpg' : '.webp');
  img.alt = recordings[id].title;
  return img;
}
if (!recorded) {
  $('playback').hidden = true;
  $('timeline').hidden = true;
  $('time').textContent = '拖动分界线对比';
  $('time').style.marginRight = 'auto';
}
const player = $('player');
const timeline = $('timeline');
const split = $('split');
let pairIds, playback, frame = 0;
let position = 42;

function view(mode) {
  const pct = mode === 'split' ? position : mode === 'a' ? 100 : 0;
  $('stage').style.setProperty('--cut', pct + '%');
  split.value = pct;
  split.setAttribute('aria-valuetext', 'A ' + pct + '%，B ' + (100 - pct) + '%');
  $('line').hidden = pct === 0 || pct === 100;
  $('line').firstElementChild.hidden = pct < 6 || pct > 94;
  $('nameA').parentElement.hidden = pct === 0;
  $('nameB').parentElement.hidden = pct === 100;
  for (const item of document.querySelectorAll('[data-view]')) {
    item.setAttribute('aria-pressed', String(item.dataset.view === mode));
  }
}

split.oninput = () => {
  const value = split.valueAsNumber;
  if (value > 0 && value < 100) position = value;
  view(value === 0 ? 'b' : value === 100 ? 'a' : 'split');
};
for (const button of document.querySelectorAll('[data-view]')) {
  button.onclick = () => view(button.dataset.view);
}

function setFrame(index) {
  frame = Math.max(0, Math.min(47, index));
  timeline.value = frame;
  timeline.style.setProperty('--progress', (frame / 47 * 100) + '%');
  timeline.setAttribute('aria-valuetext', '第 ' + (frame + 1) + ' 帧，共 48 帧');
  if (recorded) $('time').textContent = '0:0' + (frame === 47 ? 3 : Math.floor(frame / 16)) + ' / 0:03';
}

function setPlaying(playing) {
  const title = playing ? '暂停' : '播放同机位录像';
  $('playback').setAttribute('aria-label', title);
  $('playback').title = title;
  $('playback').querySelector('use').setAttribute('href', playing ? '#pause' : '#play');
}

function pause() {
  if (!playback) return;
  cancelAnimationFrame(playback.tick);
  playback.playing = false;
  for (const v of playback.videos) v.pause();
  setPlaying(false);
}

function dispose() {
  if (!playback) return;
  pause();
  const old = playback;
  playback = null;
  clearTimeout(old.timeout);
  for (const v of old.videos) {
    v.remove();
    v.removeAttribute('src');
    v.load();
  }
}

function showFrames(lesson) {
  dispose();
  pairIds = [lesson.reference, lesson.candidate];
  $('message').textContent = '';
  const labels = {current:'原车重建 · 2×', showroom:'新版展厅 · 1×', native:'原灯光 · 1×', balanced:'低档 GTAO · 1×'};
  ['A','B'].forEach((side,i) => {
    const id = pairIds[i];
    const name = labels[id] || recordings[id].title;
    $('name' + side).textContent = name;
    const photoLayer = poster(id);
    photoLayer.alt = side + ' · ' + name;
    photoLayer.draggable = false;
    photoLayer.onerror = () => {
      if (!photoLayer.isConnected) return;
      $('message').textContent = '找不到本机图片，请检查 media 目录';
    };
    $('scene' + side).replaceChildren(photoLayer);
  });
  setFrame(0);
  position = 42;
  view('split');
}

function seek() {
  if (!playback?.ready) return;
  for (const video of playback.videos) video.currentTime = (frame + 0.1) / 16;
}

function playTogether(job) {
  job.playing = true;
  setPlaying(true);
  if (!job.ready) return;
  const [a,b] = job.videos;
  function sync() {
    if (playback !== job || !job.playing) return;
    if (!b.seeking && Math.abs(a.currentTime - b.currentTime) > 1 / 16) b.currentTime = a.currentTime;
    const index = Math.floor(a.currentTime * 16);
    if (index !== frame) setFrame(index);
    job.tick = requestAnimationFrame(sync);
  }
  Promise.all(job.videos.map(v => v.play())).then(() => {
    if (playback !== job || !job.playing) return;
    cancelAnimationFrame(job.tick);
    sync();
  }).catch(() => {
    if (job.playing) job.failed();
  });
}

function prepareClips(playing) {
  const job = {videos: [], playing, ready:false};
  playback = job;
  setPlaying(playing);
  $('message').textContent = '正在载入两段录像…';
  job.failed = () => {
    if (playback !== job) return;
    dispose();
    setFrame(0);
    $('message').textContent = '录像暂时不可用，可继续对比截图或重试';
  };
  job.timeout = setTimeout(job.failed, 20000);
  const waits = pairIds.map((id,i) => new Promise(resolve => {
    const v = document.createElement('video');
    job.videos.push(v);
    v.muted = true;
    v.playsInline = true;
    v.preload = 'auto';
    v.loop = true;
    v.setAttribute('aria-hidden','true');
    v.oncanplay = resolve;
    v.onerror = job.failed;
    $(i ? 'sceneB' : 'sceneA').append(v);
    v.src = media + id + '.mp4';
    v.load();
  }));
  Promise.all(waits).then(() => {
    if (playback !== job) return;
    clearTimeout(job.timeout);
    $('message').textContent = '';
    job.ready = true;
    seek();
    for (const v of job.videos) v.classList.add('ready');
    if (job.playing) playTogether(job);
  });
}

$('playback').onclick = () => {
  if (!playback) prepareClips(true);
  else if (playback.playing) {
    pause();
    seek();
  } else playTogether(playback);
};
timeline.oninput = () => {
  pause();
  setFrame(timeline.valueAsNumber);
  if (!playback) prepareClips(false);
  else seek();
};
document.addEventListener('visibilitychange', () => { if (document.hidden) pause(); });
window.addEventListener('pagehide', () => {
  dispose();
  setFrame(0);
  $('message').textContent = '';
});

function updateExpand() {
  const active = Boolean(document.fullscreenElement) || player.classList.contains('expanded');
  $('expand').title = active ? '退出全屏' : '全屏对比';
  $('expand').setAttribute('aria-label', $('expand').title);
  document.body.classList.toggle('locked', active);
}
document.addEventListener('fullscreenchange', updateExpand);
$('expand').onclick = async () => {
  if (document.fullscreenElement) await document.exitFullscreen();
  else if (player.classList.contains('expanded')) player.classList.remove('expanded');
  else {
    try { await player.requestFullscreen(); }
    catch { player.classList.add('expanded'); }
  }
  updateExpand();
};
window.addEventListener('keydown', event => {
  if (event.key === 'Escape' && player.classList.contains('expanded')) {
    player.classList.remove('expanded');
    updateExpand();
  }
});
