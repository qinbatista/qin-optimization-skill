const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
module.exports = async function run({browser, game, info, out, mode, manifest, selected}) {
  async function fault(browser,name){
   const ctx=await browser.newContext({viewport:game.viewport})
   const p=await ctx.newPage(),messages=[],events=[],errors=[],reports=[]
   let count=0,allow=false,drain,affected
   const hold=new Promise(resolve=>{drain=resolve})
   const profile={loader:'loader.js',data:'data.gz',framework:'framework.js.gz'}[name]||'wasm.gz'
   const suffix=manifest.versions[0].urls[profile]
   const stat={name,mode,sha256:info.sha256,profile,messages,events,errors,reports}
   const snap=tag=>p.screenshot({path:path.join(out,name+'-'+tag+'.png'),timeout:6000})
   const state=()=>p.evaluate(()=>({ready:document.body.dataset.ready==='true',stage:document.body.dataset.loadState,
      hidden:document.querySelector('#load').hidden,message:document.querySelector('#state').innerText,
      help:document.querySelector('#estimate').innerText,retry:!!document.querySelector('#retry')?.getClientRects().length}))
   p.on('console',m=>{if(game.observe(m.text()))events.push(m.text().trim())
    if(m.type()==='error')reports.push(m.text().slice(0,156))})
   p.on('pageerror',e=>errors.push(e.message.slice(0,150)))
   p.on('dialog',async d=>{messages.push(d.message().slice(0,105));await d.dismiss()})
   await p.route('**/'+suffix,async route=>{
    count++
    if(allow)return route.continue()
    affected=Date.now()
    if(name==='offline'){await ctx.setOffline(true);return route.abort('internetdisconnected')}
    if(name==='stalled'){await hold;return route.abort().catch(()=>{})}
    if(name==='truncated')return route.fulfill({contentType:'application/wasm',body:Buffer.from([0,97,115,109,1,0,0,0,1])})
    if(name==='transient'&&count>1)return route.continue()
    return route.abort('connectionreset')
   })
   try{
    await p.goto(info.url,{waitUntil:'domcontentloaded',timeout:16000})
    for(let i=0;!affected&&i<60;i++)await p.waitForTimeout(100)
    assert(affected)
    await p.waitForTimeout(name==='stalled'?13300:3600)
    stat.initial=await state();stat.attempts=count
    await snap('before')
    allow=true
    if(name==='offline')await ctx.setOffline(false)
    if(stat.initial.retry){
      if(name==='stalled')drain()
      await p.waitForTimeout(240)
      if(await p.locator('#retry').isVisible())await p.locator('#retry').click({timeout:4000})
      await p.waitForFunction(()=>document.body.dataset.ready==='true',null,{timeout:15000}).catch(()=>{})
      await p.waitForTimeout(500)
    }
    stat.final=await state();stat.totalAttempts=count
    stat.ok=!errors.length&&stat.final.ready&&stat.final.hidden&&!messages.length&&!events.some(x=>game.started(x))&&events.filter(x=>game.ready(x)).length===1
    if(stat.ok)await snap('after')
   }catch(e){stat.failure=e.message.slice(0,144);stat.ok=false}
   finally{drain();await ctx.close()}
   fs.writeFileSync(path.join(out,name+'.json'),JSON.stringify(stat,null,2))
   console.log(name,stat.initial?.message,'retry',stat.initial?.retry,'auto',stat.attempts,'recovered',stat.ok,'dialogs',messages.length)
   return stat
  }
  for (const name of selected) assert((await fault(browser,name)).ok,name+' failed')
}
