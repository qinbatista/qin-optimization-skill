const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
module.exports = async function run({browser, game, info, out, mode, profiles, selected, emulate}) {
  const write=(name,obj)=>fs.writeFileSync(path.join(out,name+'.json'),JSON.stringify(obj,null,2))
  async function measure(browser,name) {
   const t=profiles.stress[name];assert(t)
   const ctx=await browser.newContext({viewport:game.viewport,deviceScaleFactor:1})
   const p=await ctx.newPage()
   const events=[],errors=[],requests=[]
   const stats={mode,name,profile:t,browser:browser.version(),viewport:game.viewport,sha256:info.sha256,events,errors,requests}
   p.on('console',m=>{
    if(game.observe(m.text()))events.push([Date.now(),m.text().trim()])
    if(m.type()==='error'||m.text().includes('Exception:'))errors.push(m.text().slice(0,138))
   })
   p.on('request',r=>requests.push(new URL(r.url()).pathname))
   p.on('pageerror',e=>errors.push(e.message.slice(0,150)))
   try {
    await emulate(p,t)
    await p.addInitScript(spec=>{
     // Record actual WebGL drawing frames separately from browser rAF callbacks.
     const perf=window.__bench={ready:0,draw:[],progress:[],entered:0}
     const native=window.requestAnimationFrame.bind(window)
     let seen=false,seq=0
     for(const key of ['drawElements','drawElementsInstanced','drawArrays','drawArraysInstanced']){
      const gl=WebGL2RenderingContext.prototype,orig=gl[key]
      gl[key]=function(...args){if(!seen){seen=true;perf.draw.push(performance.now())}return orig.apply(this,args)}
     }
     const track=()=>{
      seen=false
      if(document.body?.dataset.ready==='true'&&!perf.ready)perf.ready=performance.now()
      if(perf.ready&&perf.draw.at(-1)>perf.ready&&!perf.entered)perf.entered=performance.now()
      const message=document.querySelector('#state')?.textContent
      if(message&&message!==perf.progress.at(-1)?.[1])perf.progress.push([Math.round(performance.now()),message])
      native(track)
     }
     native(track)
     if(spec.delay||spec.jitter)window.requestAnimationFrame=fn=>native(stamp=>{
      if(!window.__slow)return fn(stamp)
      const wait=spec.delay || (++seq%40===0?450:0)
      if(wait)return setTimeout(()=>fn(performance.now()),wait)
      fn(stamp)
     })
    },t)
    const pageUrl=game.url
    const snap=tag=>p.screenshot({path:path.join(out,name+'-'+tag+'.png'),timeout:10000})
    const boot=async()=>{
     await p.goto(pageUrl,{waitUntil:'domcontentloaded',timeout:45000})
     if(!stats.cold && t.mbps && t.mbps<=4){
      await p.waitForTimeout(5500)
      await snap('loading')
      if(t.reopen&&t.mbps<=1.2){
        await p.waitForTimeout(11500)
        stats.waiting=await p.locator('#estimate').innerText()
        await snap('progress')
      }
     }
     await p.waitForFunction(()=>window.__bench?.entered>0&&document.body.dataset.fxReason!=='initial',null,{timeout:Math.max(65000,100000/(t.mbps||4)+25000)})
     return p.evaluate(()=>{
      const m=window.__bench,d=document.body.dataset
      const resources=performance.getEntriesByType('resource').filter(i=>/\/Build\/|\/fx-/.test(i.name))
      return {readyMs:Math.round(m.ready),visibleMs:Math.round(m.entered),progress:m.progress,
       cores:navigator.hardwareConcurrency,mode:d.fx,reason:d.fxReason,hint:d.fxHint,actualLink:[navigator.connection?.effectiveType,navigator.connection?.downlink,navigator.connection?.rtt],
       files:resources.map(r=>({file:r.name.split('/').at(-1),ms:Math.round(r.duration),bytes:r.encodedBodySize,transfer:r.transferSize}))}
     })
    }
    stats.cold=await boot()
    await p.waitForTimeout(1200)
    if(t.warm){stats.warm=await boot();await p.waitForTimeout(1200)}
    await p.locator('#canvas').focus()
    if(t.disconnect)await ctx.setOffline(true)
    await p.evaluate(()=>{window.__bench.draw.length=0;window.__slow=true})
    await p.waitForTimeout((t.seconds||3)*1000)
    stats.idle=await p.evaluate(()=>{
     const a=window.__bench.draw,d=document.body.dataset
     const intervals=a.slice(1).map((v,i)=>v-a[i]).sort((x,y)=>x-y)
     const q=p=>Math.round(intervals[Math.floor(p*intervals.length)]*10)/10
     return {frames:a.length,fps:Math.round((a.length-1)*10000/(a.at(-1)-a[0]))/10,p50:q(.50),p95:q(.95),over100ms:intervals.filter(v=>v>100).length,mode:d.fx,reason:d.fxReason}
    })
    await snap('idle')
    const [x,y]=game.action
    await p.mouse.move(x,y);await p.waitForTimeout(210)
    await p.evaluate(()=>{window.__bench.draw.length=0})
    stats.beforeAction=requests.filter(x=>x.includes('/StreamingAssets/')).length
    assert.equal(stats.beforeAction,0)
    const first=Date.now()
    await p.mouse.down();await p.waitForTimeout(t.delay>250?520:180);await p.mouse.up()
    for(let i=0;i<150&&!events.some(e=>game.first(e[1]));i++)await p.waitForTimeout(100)
    stats.acceptMs=events.find(e=>game.started(e[1]))?.[0]-first
    stats.settleMs=events.find(e=>game.first(e[1]))?.[0]-first
    stats.rounds=events.filter(e=>game.settled(e[1])).map(e=>e[1])
    stats.spin=await p.evaluate(()=>{
      window.__slow=false
      const frames=window.__bench.draw, deltas=frames.slice(1).map((t,i)=>t-frames[i]).sort((a,b)=>a-b)
      return {frames:frames.length,fps:Math.round(10000*deltas.length/(frames.at(-1)-frames[0]))/10,
        p95:Math.round(deltas[Math.floor(deltas.length*.95)]*10)/10,stalls:deltas.filter(d=>d>100).length}
    })
    stats.transfer=await p.evaluate(()=>{
      const rows=performance.getEntriesByType('resource')
      const total=filter=>rows.filter(r=>filter.test(new URL(r.name).pathname)).reduce((n,r)=>n+r.encodedBodySize,0)
      return {ambient:total(/\/fx-/),local:total(/\/StreamingAssets\//),
       bundleRequests:rows.filter(r=>new URL(r.name).pathname.endsWith('.bundle')).length}
    })
    if(t.disconnect)await ctx.setOffline(false)
    await snap('paid')
    stats.fxRequests=requests.filter(x=>x.includes('/fx-')).length
    stats.localRequests=requests.filter(x=>x.includes('/StreamingAssets/')).length
    if(t.disconnect || stats.idle.mode==='particle')assert.equal(stats.localRequests,0)
    if(t.reopen){
     stats.warm=await boot()
     await p.waitForTimeout(400)
     stats.warm.binaryTransfer=stats.warm.files.filter(f=>/\.(gz|br)$/.test(f.file)).reduce((sum,f)=>sum+f.transfer,0)
    }
    stats.ok=stats.rounds.length===1&&game.matches(stats.rounds[0])&&!errors.length
    stats.ok=stats.ok&&events.filter(e=>game.started(e[1])).length===1&&events.filter(e=>game.settled(e[1])).length===1
   }catch(e){stats.failure=e.message.slice(0,300);stats.ok=false}
   finally {write(name,stats);await ctx.close()}
   console.log(name,stats.cold?.visibleMs,stats.idle,stats.acceptMs,stats.settleMs,stats.ok,stats.failure||errors.slice(0,1))
   return stats
  }

  for (const name of selected) {
    const stats=await measure(browser,name)
    assert(stats.ok, name+' failed: '+(stats.failure||stats.errors.join(', ')))
  }
}
