// Inject before the Unity loader in an isolated page. One WebGL 2 context, 2D images only.
(() => {
  const live = new Map(), bound = new Map(), frames = [];
  const now = () => performance.now();
  const errors = [], unknown = new Set();
  let gpu, unit = 0, draws = 0, free = false;
  const get = HTMLCanvasElement.prototype.getContext;
  const blocks = [[4,4],[5,4],[5,5],[6,5],[6,6],[8,5],[8,6],[8,8],[10,5],[10,6],[10,8],[10,10],[12,10],[12,12]];
  function bytes(f, w, h) {
    const block = blocks[f - (f >= 0x93d0 ? 0x93d0 : 0x93b0)];
    if (block) return Math.ceil(w/block[0]) * Math.ceil(h/block[1]) * 16;
    const bpp = {0x1906:1,0x822a:2,0x1908:4,0x1907:3,0x8058:4,0x8c43:4,0x8051:3,0x8229:1,
      0x822b:2,0x881a:8,0x8814:16,0x8c3a:4,0x81a5:2,0x81a6:4,0x8cac:4,0x88f0:4,0x822e:4,0x822d:2}[f];
    if (!bpp) unknown.add(f);
    return bpp ? w*h*bpp : 0;
  }
  HTMLCanvasElement.prototype.getContext = function(type, options) {
    const gl = get.call(this, type, {...options, preserveDrawingBuffer:true});
    if (!gl || type !== 'webgl2' || this !== document.querySelector('canvas') || gpu) return gl;
    gpu = gl;
    function watch(name, fn) {
      const native = gl[name];
      gl[name] = function(...a) { const result = native.apply(gl,a); fn(...a); return result; };
    }
    function store(target, level, count) {
      const texture = bound.get(unit);
      if (target !== gl.TEXTURE_2D || !texture) return;
      if (!live.has(texture)) live.set(texture, []);
      live.get(texture)[level] = count;
    }
    watch('activeTexture', n => unit = n - gl.TEXTURE0);
    watch('bindTexture', (target,t) => { if (target === gl.TEXTURE_2D) bound.set(unit,t); });
    watch('deleteTexture', t => live.delete(t));
    watch('texStorage2D', (target, mips, f, w, h) => {
      for (let i=0; i<mips; ++i) store(target,i,bytes(f, Math.max(1,w>>i), Math.max(1,h>>i)));
    });
    watch('compressedTexImage2D', (target,level,f,w,h) => store(target,level,bytes(f,w,h)));
    watch('texImage2D', (...a) => {
      const [target,level,f,w,h] = a;
      if (a.length >= 9) store(target,level,bytes(f,w,h));
      else store(target,level,bytes(f,a[5].width,a[5].height));
    });
    for (const op of ['drawElements','drawArrays','drawElementsInstanced','drawArraysInstanced'])
      watch(op, () => draws++);
    return gl;
  };

  // MessageChannel keeps off-screen WebKit from reducing requestAnimationFrame to 1 Hz.
  const channel = new MessageChannel(), pending = new Map(), pixel = new Uint8Array(4);
  let id=1000000, posted=false;
  function send() {
    if (!posted) { posted=true; channel.port2.postMessage(0); }
  }
  channel.port1.onmessage = () => {
    posted=false;
    const time=now();
    for (const [key,job] of [...pending]) {
      if (job.due > time || !pending.delete(key)) continue;
      draws=0;
      job.run(time);
      if (draws) {
        if (free) gpu.readPixels(0,0,1,1,gpu.RGBA,gpu.UNSIGNED_BYTE,pixel);
        frames.push({draws,time:now()});
      }
    }
    if (pending.size) send();
  };
  function later(run, ms) { pending.set(++id, {run, due:now()+ms}); send(); return id; }
  const timeout = window.setTimeout.bind(window), clear = window.clearTimeout.bind(window);
  window.requestAnimationFrame = cb => later(cb,free ? 0 : 1000/60);
  window.cancelAnimationFrame = k => pending.delete(k);
  window.setTimeout = (cb,ms=0,...args) => typeof cb === 'function' && ms <= 100
    ? later(() => cb(...args),ms) : timeout(cb,ms,...args);
  window.clearTimeout = k => pending.delete(k) || clear(k);
  window.addEventListener('error', e => errors.push(e.message));
  window.addEventListener('unhandledrejection', e => errors.push(String(e.reason)));
  const wait = ms => new Promise(resolve => later(resolve,ms));
  const images = {};
  async function click(x,y) {
    for (const type of ['mousemove','mousedown','mouseup']) {
      gpu.canvas.dispatchEvent(new MouseEvent(type, {clientX:x,clientY:y,screenX:x,screenY:y,
        button:0,buttons:type==='mousedown'?1:0,bubbles:true,cancelable:true,view:window}));
      await wait(120);
    }
  }
  async function measure(key, instance, timed=true) {
    frames.length=0;
    await wait(750);
    if (frames.length<5 || !gpu) throw Error('No stable WebGL frames');
    const sorted=frames.map(f=>f.draws).sort((a,b)=>a-b);
    const result = {key, histogram:sorted.reduce((a,n)=>{a[n]=(a[n]||0)+1;return a;},{}), draws:sorted[sorted.length>>1], range:[sorted[0],sorted.at(-1)],
      textures:live.size, textureBytes:[...live.values()].flat().reduce((a,b)=>a+b,0),
      heap:instance.Module.HEAPU8?.length, unknown:[...unknown], width:gpu.drawingBufferWidth, height:gpu.drawingBufferHeight};
    if (instance.GetMetricsInfo) result.memory=instance.GetMetricsInfo();
    images[key] = gpu.canvas.toDataURL('image/png').split(',')[1];
    if (timed) {
      free=true;
      await wait(500);
      frames.length=0;
      await wait(2200);
      free=false;
      const elapsed=frames.at(-1).time-frames[0].time;
      result.fps=1000*(frames.length-1)/elapsed;
      result.frameMs=elapsed/(frames.length-1);
      result.samples=frames.length;
    }
    return result;
  }
  window.probe = {measure,click,wait,images,errors,finish:results=>{
    window.done=JSON.stringify({results,images,errors});
  }};
  timeout(()=>{if(!window.done)window.done=JSON.stringify({failure:'timeout',errors,frames:frames.length});},90000);
})();
