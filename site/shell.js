'use strict';
(() => {
  const el = document.getElementById('qin');
  const current = el.dataset.page;
  const standalone = current === 'lighting-2d';
  const origin = standalone ? 'https://qinbatista.github.io/qin-optimization-skill/' :
    new URL('../', document.currentScript.src).href;
  const paths = [
    ['catalog',origin+'references/index.html','案例库'],
    ['car',origin+'examples/car-lighting/index.html','3D<span>光照</span>'],
    ['lighting-2d',standalone ? 'index.html' : 'https://qinbatista.github.io/Unity2DLightingLab/','2D<span>光照</span>'],
    ['compare',origin+'index.html','优化<span>对比</span>']
  ];
  const project = standalone ? 'Unity2DLightingLab' : current === 'car' ? 'UnityLightingSystem' : 'qin-optimization-skill';
  el.innerHTML = '<a class="q-brand" aria-label="Qin 案例库"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="m16 2 15 8-15 8L1 10Z"/><path opacity=".77" d="m1 16 4-2 11 6 11-6 4 2-15 8z"/><path opacity=".55" d="m1 22 4-2 11 6 11-6 4 2-15 8z"/></svg><span>Qin</span></a>' +
    '<div class="q-links"></div><a class="q-source" href="https://github.com/qinbatista/' + project + '" target="_blank" rel="noopener" aria-label="GitHub 源码" title="GitHub 源码"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16"/></svg></a>';
  el.firstElementChild.href = paths[0][1];
  for (const [id,url,title] of paths) {
    const link = document.createElement('a');
    link.href = url;
    link.innerHTML = title;
    link.setAttribute('aria-label',link.textContent);
    if (current === id) link.setAttribute('aria-current','page');
    el.querySelector('.q-links').append(link);
  }
})();
