// The only automatic retries are the immutable loader and the two binary GETs before startup.
// Never replay a platform request, restart a live instance or reload a page automatically.
function bootPlayer(version, entered) {
 const canvas=$('canvas'), bar=$('progress'), label=$('state'), detail=$('estimate')
 const status=document.body.dataset, origin=performance.now()
 const records=new Map(), nativeFetch=window.fetch
 const total=version.core+version.loader
 let stage='loading', last=origin, percent=0, fraction=0, loaderTries=0, lastDisplay=''
 const retry=document.createElement('button')
 retry.id='retry';retry.type='button';retry.className='gold';retry.hidden=true
 retry.textContent='重新加载'
 const waiting=[]
 let sampleAt=0, sampleBytes=0, rate=0
 function received(part,read){
  const marks=part.offsets
  if(!marks)return Math.min(.99,read/(part.decodedBytes||Infinity))
  if(!read)return 0
  let low=0,high=marks.length-1
  while(high-low>1){
   const mid=(low+high)>>1
   if(marks[mid]<=read)low=mid
   else high=mid
  }
  const share=(read-marks[low])/Math.max(1,marks[high]-marks[low])
  return Math.min(.999,(low+share)/(marks.length-1))
 }
 function remaining(now,loaded,weight){
  if(loaded<sampleBytes||now-last>3000){rate=sampleAt=0;sampleBytes=loaded;return ''}
  if(!sampleAt&&loaded>0){sampleAt=now;sampleBytes=loaded}
  if(sampleAt&&now-sampleAt>=3000&&loaded>sampleBytes){
   const speed=(loaded-sampleBytes)*1000/(now-sampleAt)
   rate=rate ? .7*rate+.3*speed : speed
   sampleAt=now;sampleBytes=loaded
  }
  if(now-origin<8000||!rate||loaded<weight*.12||loaded>=weight*.94)return ''
  const seconds=(weight-loaded)/rate
  if(seconds>180||seconds<4)return ''
  return '　·　预计还需约 '+(5*Math.ceil(seconds/5))+' 秒'
 }
 retry.onclick=()=>{
  if(retry.hidden||stage==='playing')return
  if(waiting.length&&active()){
   if(navigator.onLine===false){paint();return}
   rate=sampleAt=0;last=performance.now();stage='loading'
   for(const resume of waiting.splice(0))resume()
   paint()
  }else{retry.disabled=true;location.reload()}
 }
 $('load').append(retry)
 detail.hidden=false
 label.setAttribute('role','status')
 for(const part of version.files){
  const file=new URL(version.urls[part.role],location.href)
  if (file.origin===location.origin && ['data.gz','wasm.gz'].includes(part.role))
   records.set(file.href,{part,read:0,complete:false,attempts:0})
 }
 const active=()=>stage==='loading'||stage==='retrying'
 function show(state,message,note,button=false) {
  status.loadState=state
  retry.textContent=waiting.length&&active()?'继续下载':'重新加载'
  if(message!==lastDisplay){label.textContent=message;lastDisplay=message}
  if(detail.textContent!==note)detail.textContent=note
  retry.hidden=!button
 }
 function paint() {
  if(!active())return
  const now=performance.now(),elapsed=Math.floor((now-origin)/1000)
  if(navigator.onLine===false){
   rate=sampleAt=0
   show('offline','网络已断开','连接恢复后可重试。',true)
   return
  }
  if(waiting.length){
   show('interrupted','游戏文件下载中断','检查网络后重试，已下载的其他文件会保留。',true)
   return
  }
  if(now-last>=12000){
   show('stalled','暂时没有收到新数据','可以继续等待，或检查网络后重新加载。',true)
   return
  }
  if(stage==='retrying'){
   show('retrying','下载中断，正在重试','只重试未完成的游戏文件。')
   return
  }
  let weight=0,loaded=0,finished=0
  for(const {part,read,complete} of records.values()){
   weight+=part.final
   loaded+=part.final*(complete?1:received(part,read))
   if(complete)finished++
  }
  // Weight decoded progress by the compressed sizes. Keep 100% for the first render.
  const candidate=loaded&&weight?Math.floor(96*loaded/weight):Math.floor(Math.min(.9,fraction)*100)
  percent=Math.max(percent,candidate)
  bar.value=percent/100
  const eta=remaining(now,loaded,weight)
  const note=eta?'已等待 '+elapsed+' 秒'+eta:'游戏文件约 '+(total/1e6).toFixed(2)+' MB　·　已等待 '+elapsed+' 秒'
  if(finished===2 || fraction>=1)show('starting','正在启动游戏',note)
  else show('downloading',(elapsed>=8?'正在下载游戏　':'正在加载　')+percent+'%',note)
 }
 function cleanup(){
  clearInterval(timer)
  window.removeEventListener('online',paint)
  window.removeEventListener('offline',paint)
  if(window.fetch===observe)window.fetch=nativeFetch
 }
 function failed(){
  if(!active())return
  stage='failed'
  cleanup()
  bar.hidden=true
  const reconnect=()=>{
   if(stage!=='failed')return
   if(location.protocol==='file:')show('failed','需要通过网页服务启动','请使用随包提供的启动脚本。')
   else if(!navigator.onLine)show('offline','网络已断开','请在网络恢复后重新加载。',true)
   else show('failed','游戏文件加载失败','请检查网络后重试。如果仍然失败，请联系平台。',true)
  }
  reconnect()
  window.addEventListener('online',reconnect,{once:true})
 }
 const timer=setInterval(paint,250)
 window.addEventListener('offline',paint)
 window.addEventListener('online',paint)
 canvas.addEventListener('webglcontextlost',()=>{
  stage='lost';cleanup();retry.remove();graphicsNotice('context-lost')
 },{once:true})

 // Unity streams Wasm independently of its data progress callback. Count each chunk in the
 // existing stream and pass it on immediately, without cloning the body or buffering a second copy.
 async function observe(input,init){
  let item
  try{
   const address=new URL(input instanceof Request?input.url:input,location.href)
   if((init?.method||input?.method||'GET')==='GET')item=records.get(address.href)
  }catch{}
  if(!item||!active())return nativeFetch.call(window,input,init)
  let response
  for(;;){
   response=undefined
   item.attempts++
   try{
    response=await nativeFetch.call(window,input,init)
    // A conditional UnityCache request reuses its own previously decoded bytes.
    if(response.status===304){
     item.complete=true;last=performance.now();stage='loading'
     return response
    }
    if(!response.ok)throw Error('HTTP '+response.status)
    break
   }catch(error){
    if(!active()||error.name==='AbortError'){failed();throw error}
    if(item.attempts>=2||!navigator.onLine||(response&&response.status<500)){
     // Hold this read until the player chooses to resume. Never pass an empty binary to Unity.
     await new Promise(resolve=>{waiting.push(resolve);paint()})
     item.attempts=0
     continue
    }
    stage='retrying';paint()
    await new Promise(resolve=>setTimeout(resolve,550))
    if(!active())throw error
    stage='loading';last=performance.now()
   }
  }
  last=performance.now()
  if(!response.body||typeof TransformStream!=='function'||!item.part.decodedBytes)return response
  item.read=0;item.complete=false
  const body=response.body.pipeThrough(new TransformStream({
   transform(chunk,out){
    last=performance.now()
    item.read+=chunk.byteLength
    out.enqueue(chunk)
   },
   flush(){
    last=performance.now()
    if(item.read!==item.part.decodedBytes){
     failed()
     throw Error('Incomplete Unity payload')
    }
    item.complete=true
   }
  }))
  return new Response(body,{headers:response.headers,status:response.status,statusText:response.statusText})
 }
 window.fetch=observe
 function load(){
  if(!active())return
  stage='loading';last=performance.now();loaderTries++
  const loader=document.createElement('script')
  loader.src=version.urls['loader.js']
  loader.onerror=()=>{
   if(!active())return
   if(loaderTries>=2||!navigator.onLine){failed();return}
   loader.remove();stage='retrying';paint()
   setTimeout(load,550)
  }
  loader.onload=async()=>{
   if(!active())return
   last=performance.now()
   try{
    const instance=await createUnityInstance(canvas,{
     streamingAssetsUrl:version.addressables?.root || 'StreamingAssets',
     dataUrl:version.urls['data.gz'],frameworkUrl:version.urls['framework.js.gz'],codeUrl:version.urls['wasm.gz'],
     companyName:'Local',productName:meta.title,productVersion:'1',devicePixelRatio:1,matchWebGLToCanvasSize:false,
     // Only the content-addressed Unity data file can skip cache revalidation.
     cacheControl:url=>{
      const data=version.urls['data.gz']
      if(url!==data)return 'no-store'
      return /^Build\/[a-f0-9]{18}\.data\.gz$/.test(data)?'immutable':'must-revalidate'
     },
     showBanner:(s,t)=>{if(t==='error')failed();else console.warn(s)}
    },value=>{
     if(!active())return
     if(value>fraction)last=performance.now()
     fraction=value
    })
    if(!active())return
    stage='playing';cleanup()
    bar.value=1;retry.hidden=true;status.loadState='playing'
    entered(instance);$('load').hidden=true;status.ready='true'
   }catch{failed()}
  }
  document.body.append(loader)
 }
 paint()
 requestAnimationFrame(()=>requestAnimationFrame(load))
}
