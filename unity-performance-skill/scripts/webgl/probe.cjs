// Common headless checks for a Qin WebGL host. The game supplies its own actions and receipts.
const assert = require('node:assert/strict')
const profiles = require('./profiles.json')
const local = raw => {
  const url = new URL(raw)
  assert.equal(url.protocol, 'http:')
  assert.equal(url.hostname, '127.0.0.1')
  assert(!url.username && !url.password && url.port, 'Use a local test server')
}

async function shape(session, mbps, rtt) {
  assert(mbps >= 0 && rtt >= 0)
  await session.send('Network.emulateNetworkConditions', {
    offline:mbps === 0, latency:rtt, downloadThroughput:mbps*125000, uploadThroughput:mbps*62500,
    connectionType:mbps === 0 ? 'none' : mbps < 1 ? 'cellular2g' : mbps < 2 ? 'cellular3g' : mbps >= 12 ? 'wifi' : 'cellular4g'
  })
}

async function emulate(page, spec) {
  const cdp = await page.context().newCDPSession(page)
  await cdp.send('Network.enable')
  if (spec.mbps) await shape(cdp, spec.mbps, spec.rtt)
  if (spec.cpu) await cdp.send('Emulation.setCPUThrottlingRate',{rate:spec.cpu})
  if (spec.cores) await page.addInitScript(cores => Object.defineProperty(navigator,'hardwareConcurrency',{value:cores}),spec.cores)
  if (spec.saveData) await page.addInitScript(()=>Object.defineProperty(navigator,'connection',{value:{saveData:true}}))
}
async function rounds(page, url) {
  local(url)
  const {network, cores} = profiles.rounds
  const {mbps,rtt,cpu} = profiles.stress[network]
  await emulate(page, {mbps,rtt,cpu,cores})
  return {mbps,rttMs:rtt,cores,cpuSlowdown:cpu}
}
async function run(kind, game) {
  const {info,manifest,out,selected=[],launch} = game
  local(info.url)
  assert.equal(manifest.server, 'Mockup')
  local(game.game.url)
  assert.equal(new URL(game.game.url).origin, new URL(info.url).origin, 'Use the same Mockup origin')
  assert.match(info.sha256, /^[\da-f]{64}$/)
  const suites = {stress:Object.keys(profiles.stress),download:profiles.download,link_changes:profiles.links,
                  partial:profiles.partial,taps:[]}
  assert(Object.hasOwn(suites,kind),'Unknown browser check')
  assert(selected.every(x=>suites[kind].includes(x)) && new Set(selected).size===selected.length,'Invalid or repeated case')
  if(kind==='partial')assert.equal(selected.length,1)
  require('node:fs').mkdirSync(out,{recursive:true})
  const browser = await launch()
  try {
    await require('./'+kind+'.cjs')({...game,browser,profiles,shape,emulate,selected:selected.length ? selected : suites[kind]})
  } finally { await browser.close() }
}
module.exports={run,rounds,profiles,emulate,local}
