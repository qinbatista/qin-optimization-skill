const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
module.exports = async function run({browser, game, info, out, manifest, selected, shape}) {
  const summary={},sleep=ms=>new Promise(r=>setTimeout(r,ms))
  for(const scenario of selected){
     const p=await browser.newPage({viewport:game.viewport})
     const session=await p.context().newCDPSession(p)
     await session.send('Network.enable')
     const began=Date.now(),ms=()=>Date.now()-began
     const link=[],events=[],errors=[],transfers=[]
     const d=summary[scenario]={link,events,errors,transfers,hash:info.sha256}
     const change=async(rate,latency)=>{
      link.push([ms(),rate,latency])
      await shape(session,rate,latency)
     }
     p.on('console',m=>{if(game.observe(m.text()))events.push([ms(),m.text().trim()])})
     p.on('pageerror',e=>errors.push([ms(),e.message.slice(0,120)]))
     p.on('request',r=>{if(r.url().includes('/Build/'))transfers.push([ms(),r.url().split('/').at(-1)])})
     await change(scenario==='shared'?4:1.2,250)
     await p.goto(game.url,{waitUntil:'domcontentloaded'})
     if(scenario==='shared'){
      await p.evaluate(url=>{
       window.background=Promise.all([1,2].map(async i=>{
        const response=await fetch(url+'?background='+i,{cache:'no-store'})
        const reader=response.body.getReader()
        let n=0
        for(;;){const {value,done}=await reader.read();if(done)break;n+=value.length}
        return n
       }))
      },manifest.versions[0].urls['data.gz'])
     }
     const snap=tag=>p.screenshot({path:path.join(out,scenario+'-'+tag+'.png')})
     const state=()=>p.evaluate(()=>({state:document.querySelector('#state')?.textContent,stage:document.body.dataset.loadState,
        percent:+document.querySelector('progress').value,retry:!!document.querySelector('#retry')?.getClientRects().length}))
     await sleep(4300)
     d.mid=await state()
     await snap('mid')
     if(scenario==='drop'){
      await change(0,0);await sleep(2400);d.disconnected=await state();await snap('offline')
      await change(12,65)
      await sleep(600)
      if(await p.locator('#retry').isVisible()){
       d.manual=true
       await p.locator('#retry').click()
      }
     }
     if(scenario==='handoff')await change(12,65)
     try{
      await p.waitForFunction(()=>document.body.dataset.ready==='true',null,{timeout:40000})
      d.readyMs=ms()
      await sleep(1700)
      await snap('ready')
      if(scenario==='shared'){
       d.backgroundBytes=await p.evaluate(async()=>{
        await window.background
        return performance.getEntriesByType('resource').filter(r=>r.name.includes('?background=')).reduce((s,r)=>s+r.encodedBodySize,0)
       })
       assert.equal(d.backgroundBytes,manifest.versions[0].files.find(f=>f.role==='data.gz').final*2)
      }
      await p.mouse.move(...game.action);await sleep(200);await p.mouse.down();await sleep(210);await p.mouse.up()
      await sleep(3300)
      const played=events.filter(x=>game.settled(x[1]))
      assert.equal(played.length,1)
      assert(game.matches(played[0][1]))
      assert.deepEqual(errors,[])
      d.ok=true
     }catch(e){d.failure=e.message.slice(0,250);d.end=await state();d.ok=false}
     console.log(scenario,d.readyMs,d.mid,d.disconnected,d.ok)
     fs.writeFileSync(path.join(out,'result.json'),JSON.stringify(summary,null,2))
     await p.close()
    }
  assert(Object.values(summary).every(x=>x.ok))
}
