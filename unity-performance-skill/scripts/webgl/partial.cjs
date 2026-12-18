const fs=require('node:fs'),path=require('node:path')
module.exports = async function run({browser, game, info, out, selected}) {
  const [stem]=selected
   const item={errors:[],events:[],alerts:[],requests:[]}
   try{
    const p=await browser.newPage({viewport:game.viewport})
    p.on('dialog',async d=>{item.alerts.push(d.message().slice(0,105));await d.dismiss()})
    p.on('console',m=>{if(game.observe(m.text()))item.events.push(m.text().trim())})
    p.on('pageerror',e=>item.errors.push(e.message.slice(0,160)))
    p.on('request',r=>{if(r.url().includes('/Build/'))item.requests.push(new URL(r.url()).pathname)})
    await p.goto(info.url,{waitUntil:'domcontentloaded'})
    await p.waitForFunction(()=>document.body.dataset.ready==='true' ||
      document.querySelector('#retry')?.getClientRects().length,null,{timeout:22000})
    const state=()=>p.evaluate(()=>({stage:document.body.dataset.loadState,retry:!!document.querySelector('#retry')?.getClientRects().length,
      message:document.querySelector('#state').innerText,ready:document.body.dataset.ready==='true'}))
    item.initial=await state()
    await p.screenshot({path:path.join(out,stem+'-cut.png')})
    if(item.initial.retry){
     await p.locator('#retry').click({timeout:4000})
     await p.waitForFunction(()=>document.body.dataset.ready==='true',null,{timeout:16000}).catch(()=>{})
     await p.waitForTimeout(900)
    }
    item.final=await state()
    item.ok=item.final.ready&&!item.errors.length&&item.alerts.length===0&&item.events.filter(e=>game.ready(e)).length===1
    await p.screenshot({path:path.join(out,stem+'-end.png')})
   }finally{

    fs.writeFileSync(path.join(out,stem+'.json'),JSON.stringify(item,null,2))
   }
}
