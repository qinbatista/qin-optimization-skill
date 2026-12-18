const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
module.exports = async function run({browser, game, info, out, profiles}) {
    let data=[]
    for(let delay of profiles.tapDelays)for(let touch of [false,true]){
     const ctx=await browser.newContext({viewport:{...game.tapViewport},hasTouch:touch,deviceScaleFactor:1})
     const pg=await ctx.newPage(),cdp=await ctx.newCDPSession(pg),ev=[],errors=[]
     pg.on('console',m=>{if(game.observe(m.text()))ev.push([Date.now(),m.text().trim()])})
     pg.on('pageerror',e=>errors.push(e.message))
     if(delay)await pg.addInitScript(ms=>{
       const raf=requestAnimationFrame.bind(window)
       window.requestAnimationFrame=fn=>raf(st=>window.throttle?setTimeout(()=>fn(performance.now()),ms):fn(st))
     },delay)
     await pg.goto(game.url)
     await pg.waitForFunction(()=>document.body.dataset.ready==='true')
     await pg.waitForTimeout(1300)
     await pg.evaluate(()=>window.throttle=true)
     const box=await pg.locator('#canvas').boundingBox()
     const tap=async (pos,hold)=>{
      const x=Math.round(box.x+pos[0]*box.width/game.viewport.width),y=Math.round(box.y+pos[1]*box.height/game.viewport.height)
      if(touch)await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]})
      else {await pg.mouse.move(x,y);await pg.mouse.down()}
      await pg.waitForTimeout(hold)
      if(touch)await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]})
      else await pg.mouse.up()
     }
     const result={delay,touch,errors,events:ev,menu:[],sha256:info.sha256}
     for(let i=0;i<3;i++){
      let start=Date.now()
      await tap(game.tapTarget,55)
      await pg.waitForTimeout(delay?1050:380)
      let found=ev.find(([stamp,line])=>stamp>=start && game.opened(line))
      result.menu.push(found?found[0]-start:null)
      if(found){await tap(game.tapClose,65);await pg.waitForTimeout(delay?1050:400)}
     }
     result.ok=result.menu.every(v=>v!==null)&&!errors.length&&!ev.some(([_,m])=>game.started(m))
     console.log(delay,touch,result.menu,ev.map(e=>e[1]).slice(-3));data.push(result)
     await ctx.close();fs.writeFileSync(path.join(out,'taps.json'),JSON.stringify(data,null,2))
    }
    assert(data.every(r=>r.ok))
}
