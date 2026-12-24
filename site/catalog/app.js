'use strict';
const get = id => document.getElementById(id);
const {owners,demos,references,pages,paths} = library;
const uiTitles = {car:'六轮车 · 3D 光照','lighting-2d':'茶屋 · 2D 光照'};
const shortcuts = {showroom:'展厅',native:'渲染比例',grade:'补光',each:'反射',all:'总览',material:'材质',normal:'Normal',mask:'Mask',hdr:'HDR'};
const pageTitles = {'':'屏幕适配','template.html':'适配模板','gold-panner.html':'淘金者 UI','videos/':'UI 动效'};
const labels = new Map();
for (const [id,path,route] of pages) {
  const title = id === 'unity' ? pageTitles[route] : route === 'references/' ? '案例库' : '优化对比';
  if (title) labels.set(owners[id].site + route, title);
}
for (const demo of demos) {
  const title = uiTitles[demo.id] || demo.title;
  labels.set(demo.site, title);
  for (const suffix of Object.values(demo.views).filter(Boolean)) {
    const id = suffix.split('=').pop();
    labels.set(demo.site + suffix, title.split(' · ')[0] + ' · ' + (shortcuts[id] || id));
  }
}
labels.set(owners.optimization.site+'references/#sites','引用网站');
labels.set(owners.optimization.site+'references/#paths','项目目录');
const root = id => 'https://github.com/' + owners[id].repo;
const local = path => path.startsWith('https://') ? path : '../' + path;
const src = (id,path) => root(id) + (path.endsWith('/') ? '/tree/' : '/blob/') + owners[id].ref + '/' + path.replace(/\/$/,'');
const openLink = (title,href,external=false) => {
  const a = make('a',title);
  a.href = href;
  if (external) { a.target='_blank'; a.rel='noopener'; }
  return a;
};
function make(type, text, css) {
  const el = document.createElement(type);
  if (text) el.textContent = text;
  if (css) el.className = css;
  return el;
}
function matches(...items) {
  const full = items.join(' ').toLowerCase();
  return get('search').value.trim().toLowerCase().split(/\s+/).every(word=>full.includes(word));
}
function appendGroup(title,items,cls) {
  if (!items.length) return;
  const group = make('section',null,cls);
  if (title) get('content').append(make('h2',title));
  group.append(...items);
  get('content').append(group);
}
function projectPanel(demo) {
  const {owner,folder,entry,title,id,guide,code} = demo;
  const body = get('body');
  get('name').textContent = title;
  body.replaceChildren(openLink(owners[owner].repo+' ↗',root(owner),true));
  const rows = make('dl');
  for (const [label,path] of [['演示',folder+'/'+entry],['指南',guide],...code.map(dir=>['源码',dir+'/'])]) {
    const dd = make('dd');
    dd.append(openLink(path,src(owner,path),true));
    rows.append(make('dt',label),dd);
  }
  const field = make('textarea');
  field.setAttribute('aria-label','本机预览指令');
  field.readOnly=true;
  field.value='用 $qin-optimization-skill 拉取并在本机打开案例 '+id+'，只预览。';
  const copy = make('button','复制预览指令','q-action');
  copy.onclick=async()=>{
    try { await navigator.clipboard.writeText(field.value); copy.textContent='已复制'; }
    catch { field.select(); copy.textContent='已选中，请复制'; }
  };
  body.append(rows,field,copy,openLink('拉取方法 ↗',src('optimization','references/README.md'),true));
  get('project').showModal();
}
function showDemos() {
  const cards = [];
  for (const demo of demos) {
    const title = uiTitles[demo.id] || demo.title;
    if (!matches(title,demo.title,demo.folder,owners[demo.owner].repo,...Object.keys(demo.views),
        ...demo.links.map(s=>shortcuts[s.split('=').pop()]))) continue;
    const tile = make('article');
    const href = demo.renderer ? local(demo.renderer) : demo.site;
    const picture = openLink('',href);
    picture.className='poster';
    const img=make('img');
    img.src=local(demo.cover);
    img.alt='';
    img.onerror=()=>img.hidden=true;
    picture.append(img,make('strong',title),make('span','↗','arrow'));
    const row=make('div',null,'row');
    for (const suffix of demo.links) {
      const id=suffix.split('=').pop();
      row.append(openLink(shortcuts[id]||id,href+suffix));
    }
    const details=make('button','源码');
    details.setAttribute('aria-label',title+' 源码与本机预览');
    details.onclick=()=>projectPanel(demo);
    row.append(details);
    tile.append(picture,row);
    cards.push(tile);
  }
  appendGroup('',cards,'featured');
  const tiles = [];
  for (const item of cases) {
    if (!matches(item.id,item.title,item.tab,item.source,item.metric,...item.captures)) continue;
    const link = openLink('','../index.html#case='+item.id);
    const image = make('img');
    image.alt='';
    image.loading='lazy';
    image.src=local(item.captures[1]);
    link.append(image,make('span',item.tab));
    tiles.push(link);
  }
  appendGroup('优化对比',tiles,'tiles');
  const ui = [];
  for (const [owner,path,route] of pages) {
    if (owner!=='unity' || !matches('UI',pageTitles[route],path,route)) continue;
    const link=openLink(pageTitles[route]+' ↗',owners[owner].site+route,true);
    ui.push(link);
  }
  appendGroup('Unity UI',ui,'more');
}
function showSites(){
  const groups = new Map();
  const priority = ['qinbatista.github.io','github.com','docs.unity3d.com'];
  for (const ref of references) {
    if (!matches(labels.get(ref.url),ref.title,ref.url,...ref.used)) continue;
    const link=new URL(ref.url);
    const label=link.host==='github.com' ? link.pathname.split('/').slice(1,3).join('/') : link.host;
    if (!groups.has(label)) groups.set(label,[]);
    groups.get(label).push(ref);
  }
  const rank = url => priority.includes(url) ? priority.indexOf(url) : 3;
  const blocks=[];
  for(const [name,refs] of [...groups].sort((a,b)=>rank(a[0])-rank(b[0]))){
    const group=make('details');
    group.open=Boolean(get('search').value.trim());
    const summary=make('summary',name);
    summary.append(make('span',String(refs.length)));
    group.append(summary);
    for(const ref of refs){
      const row=make('div',null,'ref');
      const a=openLink((labels.get(ref.url)||ref.title)+' ↗',ref.url,true);
      a.title=ref.url;
      row.append(a);
      if(ref.url.startsWith('https://discussions.unity.com/'))row.append(make('small','访问受限'));
      const details=make('details');
      details.append(make('summary','出处 '+ref.used.length));
      for (const path of ref.used) details.append(openLink(path,src('optimization',path),true));
      row.append(details);
      group.append(row);
    }
    blocks.push(group);
  }
  appendGroup('',blocks,'groups');
}
function showPaths(){
  const blocks=[];
  for (const id of [...new Set([...demos.map(d=>d.owner),...Object.keys(owners)])]) {
    const {repo,ref}=owners[id];
    const rows=paths.filter(([owner,path,receiver,to])=>owner===id && matches(repo,ref,path,owners[receiver]?.repo,to));
    if (!rows.length) continue;
    const block=make('details');
    block.open=Boolean(get('search').value.trim());
    const label=make('summary',repo);
    label.append(make('span',ref.slice(0,7)));
    block.append(label);
    for(const [,path,receiver,to] of rows){
      const row=make('div',null,'mapping');
      row.append(openLink(path,src(id,path),true),make('b','→'));
      if (to.startsWith('https://')) row.append(openLink(to.replace('https://',''),to,true));
      else if (to.startsWith('index.html#case=')) row.append(openLink(to,local(to)));
      else {
        const prefix=receiver===id ? '' : owners[receiver].repo.split('/')[1]+'/';
        row.append(openLink(prefix+to,src(receiver,to),true));
      }
      block.append(row);
    }
    blocks.push(block);
  }
  appendGroup('',blocks,'groups');
}
function render() {
  const view=location.hash==='#paths'?'paths':location.hash==='#sites'?'sites':'demos';
  document.querySelectorAll('nav a').forEach(a=>a.setAttribute('aria-current',a.hash==='#'+view?'page':'false'));
  get('content').replaceChildren();
  ({paths:showPaths,sites:showSites,demos:showDemos})[view]();
  get('nothing').hidden=Boolean(get('content').childElementCount);
}
get('clear').onclick=()=>{get('search').value='';render();get('search').focus();};
get('search').oninput=render;
window.addEventListener('hashchange',()=>{get('search').value='';render();window.scrollTo(0,0);});
render();
