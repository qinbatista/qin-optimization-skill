'use strict';
(() => {
  const el = document.getElementById('qin');
  const current = el.dataset.page;
  const standalone = current === 'lighting-2d';
  const hub = el.dataset.home;
  const origin = new URL('../', document.currentScript.src || location.href);
  const bundled = hub ? new URL(hub,location.href) : null;
  const paths = bundled ? [
    ['catalog',bundled.href,'案例库'],
    ['car',new URL('projects/car/index.html',bundled).href,'3D<span>光照</span>'],
    ['lighting-2d',new URL('../../../unity-shader-skill/assets/LightingLab/preview/index.html',bundled).href,'2D<span>光照</span>'],
    ['compare',bundled.href+'#deploy','部署']
  ] : standalone ? [['lighting-2d','index.html','2D 光照']] : [
    ['catalog',new URL('references/index.html',origin).href,'案例库'],
    ['car',new URL('examples/car-lighting/index.html',origin).href,'3D<span>光照</span>'],
    ['compare',new URL('index.html',origin).href,'优化<span>对比</span>']
  ];
  const project = standalone ? 'Unity2DLightingLab' : current === 'car' ? 'UnityLightingSystem' : 'qin-optimization-skill';
  el.innerHTML = '<a class="q-brand" aria-label="Qin 案例库"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="m16 2 15 8-15 8L1 10Z"/><path opacity=".77" d="m1 16 4-2 11 6 11-6 4 2-15 8z"/><path opacity=".55" d="m1 22 4-2 11 6 11-6 4 2-15 8z"/></svg><span>Qin</span></a>' +
    '<div class="q-links"></div><a class="q-source" href="https://github.com/qinbatista/' + project + '" target="_blank" rel="noopener" aria-label="GitHub 源码" title="GitHub 源码"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16"/></svg></a>';
  el.firstElementChild.href = paths[0][1];
  if (bundled || standalone) {
    const source = el.querySelector('.q-source');
    source.href = standalone ? 'CommonShader.zip' : 'data.json';
    source.setAttribute('download','');
    source.title = standalone ? '着色器源码' : '采样数据';
    source.setAttribute('aria-label',source.title);
  }
  for (const [id,url,title] of paths) {
    const link = document.createElement('a');
    link.href = url;
    link.innerHTML = title;
    link.setAttribute('aria-label',link.textContent);
    if (current === id) link.setAttribute('aria-current','page');
    el.querySelector('.q-links').append(link);
  }
})();
