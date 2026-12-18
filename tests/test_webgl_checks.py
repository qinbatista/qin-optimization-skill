"""Exercise platform isolation, matched conditions, payload identity and real-frame gates."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

DOMAIN = Path(__file__).resolve().parents[1] / "unity-performance-skill"
sys.path.insert(0, str(DOMAIN / "scripts"))
import webgl_checks as checks


class WebGLChecks(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.path = self.root / 'trial.zip'
        self.page = b'WebGL'
        self.entries = {'index.html': self.page}
        rows, urls = [], {}
        for role in checks.PROFILE['roles']:
            loader = role == 'loader.js'
            raw = b'\0asm' if role == 'wasm.gz' else role.encode()
            wire = raw if loader else gzip.compress(raw, mtime=0)
            urls[role] = 'Build/case.' + role
            self.entries[urls[role]] = wire
            rows.append(dict(role=role, encoding='identity' if loader else 'gzip', final=len(wire),
                             sha=checks.digest(wire), decodedSha=checks.digest(raw),
                             decodedBytes=len(raw), gzipBytes=None if loader else len(wire)))
        cold = sum(map(len, self.entries.values()))
        loader = len(self.entries[urls['loader.js']])
        self.tier = dict(id='lite', files=rows, urls=urls, cold=cold, loader=loader,
                         core=cold-len(self.page)-loader)
        self.manifest = dict(unity='6', profile='WebGL Release', defaultTier='lite',
                             versions=[self.tier], server='Mockup', lighting='Light',
                             playerEvidence=dict(sizeFlags=True))

    def write(self):
        with zipfile.ZipFile(self.path, 'w') as out:
            out.writestr('trial/release.json', json.dumps(self.manifest))
            for name, data in self.entries.items():
                out.writestr('trial/Site/'+name, data)
        return checks.inventory(self.path)

    def test_profile_mirrors_webgl_builder_only(self):
        conf = checks.PROFILE['build']
        cs = checks.read(DOMAIN / conf['builder'])
        for flag in ('dataCaching', 'decompressionFallback', 'stripEngineCode'):
            self.assertIn(flag + ' = ' + str(conf[flag]).lower(), cs)
        for key, prefix in (('compressionFormat','WebGLCompressionFormat'), ('il2cpp','Il2CppCodeGeneration'),
                            ('managedStripping','ManagedStrippingLevel'), ('report','BuildOptions')):
            self.assertIn(prefix+'.'+conf[key], cs)
        self.assertIn(checks.PROFILE['target']+'.asset', cs)
        self.assertIn('BuildTarget.WebGL', cs)
        self.assertIn('isolated-web-build', cs)
        self.manifest['profile'] = 'Standalone'
        with self.assertRaises(ValueError):
            self.write()

    def test_exact_zip_initial_and_deferred_are_different(self):
        body = b'{"schema":1}'
        sha = checks.digest(body)
        name = 'fx-'+sha[:18]+'.json'
        self.entries[name] = body
        self.manifest['effects'] = dict(url=name, bytes=len(body), sha256=sha)
        data = self.write()
        self.assertEqual(data['initialBytes'], self.tier['cold'])
        self.assertEqual(data['ambientBytes'], len(body))
        self.assertEqual(data['zipBytes'], self.path.stat().st_size)
        self.assertEqual(data['sha256'], checks.delivery(self.path, 'Light', 'Mockup')['sha256'])
        with self.assertRaises(ValueError):
            checks.inventory(self.path, '0'*64)
        self.entries[name] += b'x'
        with self.assertRaises(ValueError):
            self.write()

    def test_reject_changed_bytes_roles_and_unlisted_members(self):
        good = deepcopy(self.entries)
        for key in ['Build/case.data.gz', 'Build/extra.wasm.br', 'StreamingAssets/aa/unlisted.bundle',
                    '../unexpected', 'fx-unlisted.json', 'index.html']:
            with self.subTest(path=key), self.assertRaises(ValueError):
                self.entries = dict(good, **{key:b'unexpected'})
                self.write()
        self.entries = good
        self.tier['files'][0]['decodedSha'] = 'bad'
        with self.assertRaises(checks.DecodedPayloadError):
            self.write()
        self.tier['files'].append(self.tier['files'][0])
        with self.assertRaises(ValueError):
            self.write()

    def test_matrix_holds_core_hint_and_crosses_network_and_cpu(self):
        rows = [[checks.PROFILE['stress'][n] for n in row] for row in checks.PROFILE['matrix']]
        self.assertEqual(len(rows), 2)
        self.assertEqual(len(set(checks.MATRIX)), 4)
        self.assertGreater(rows[0][0]['mbps'], rows[1][0]['mbps'])
        for a,b in rows:
            self.assertNotIn('cores', a)
            self.assertEqual([a['cpu'],b['cpu']], [1,4])
            self.assertEqual(dict(a, cpu=4), b)
            self.assertTrue(a['reopen'])
        for suite in ('archive','matrix','full'):
            self.assertTrue(set(checks.MATRIX).issubset(checks.SUITES[suite][0][1]))
        self.assertEqual(checks.SUITES['full'][-1][0], 'rounds')

    def test_coverage_identity_cache_and_no_cross_run_results(self):
        package = self.write()
        folder = self.root / "stress"
        folder.mkdir()
        files = [dict(file=Path(x['file']).name, bytes=x['bytes'], transfer=0)
                 for x in package['runtime'].values()]
        for name in checks.MATRIX:
            sample = dict(sha256=package['sha256'], mode='Light', name=name, ok=True,
                          browser='fixture', viewport=dict(width=900,height=600), errors=[],
                          profile=checks.PROFILE['stress'][name], beforeAction=0, acceptMs=12, settleMs=85,
                          cold=dict(visibleMs=103,readyMs=88,cores=8,files=files), fxRequests=0,
                          warm=dict(visibleMs=82,files=files,binaryTransfer=0,cores=8,mode='particle',
                                    hint='device',reason='capability'),
                          idle=dict(frames=120,fps=60,p95=17,mode='particle',reason='test'),
                          spin=dict(frames=40,fps=42,p95=26,stalls=0),
                          transfer=dict(local=0,ambient=0,bundleRequests=0))
            path = folder / (name+'.json')
            path.write_text(json.dumps(sample))
        def verify():
            return checks.summarize(package, folder, checks.MATRIX)
        self.assertEqual(len(verify()['cases']), 4)
        for change in [dict(ok=False), dict(name='wifi'), dict(sha256='wrong'), dict(beforeAction=1),
                       dict(profile={'cpu':4}), dict(cold=dict(sample['cold'],cores=2)),
                       dict(spin=dict(sample['spin'],p95=None)), dict(browser='different'),
                       dict(cold=dict(sample['cold'],files=[])), dict(warm=dict(sample['warm'],binaryTransfer=9600))]:
            path.write_text(json.dumps(dict(sample,**change)))
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify()
        path.unlink()
        with self.assertRaises(ValueError):
            verify()

    def test_revisit_may_transfer_ambient_data_even_with_cached_binaries(self):
        package = dict(ambientFile="fx-test.json",ambientBytes=269)
        cold = dict(cores=8,hint="network")
        fx = dict(file="fx-test.json",bytes=269,transfer=569)
        files = [dict(file="main.wasm.br",transfer=0),fx]
        warm = dict(visibleMs=987,cores=8,mode="vfx",reason="profile",hint="eligible",
                    binaryTransfer=0,files=files)
        result = checks.revisit(package,cold,warm)
        self.assertEqual([result[k] for k in ("binaryTransfer","ambientBody","ambientTransfer")],
                         [0,269,569])
        self.assertEqual(checks.revisit(package,cold,dict(warm,files=[dict(fx,transfer=0)]))["ambientBody"],0)
        for override in [dict(cores=2),dict(hint="network"),dict(files=files+[fx]),
                         dict(files=[dict(fx,file="fx-other.json")]),dict(files=[dict(fx,bytes=300)])]:
            with self.subTest(change=override), self.assertRaises(ValueError):
                checks.revisit(package,cold,dict(warm,**override))

    def test_cpu_capability_and_frame_delay_are_separate(self):
        sample = dict(ok=True,cold=dict(mode='vfx'),idle=dict(frames=180,mode='particle',reason='frame-budget'),
                      fxRequests=1,localRequests=0,spin=dict(frames=37),profile=dict(delay=83))
        checks.verify_effects(sample)
        for change in [dict(profile=dict(cores=2)), dict(localRequests=1), dict(idle=dict(frames=5,mode='vfx')),
                       dict(profile=dict(saveData=True)), dict(spin=dict(frames=0))]:
            with self.assertRaises(ValueError):
                checks.verify_effects(dict(sample, **change))

    def test_shared_browser_probe_rejects_live_target_before_launch(self):
        subprocess.run(['node', '-e', """
const assert=require('node:assert/strict'), p=require(process.argv[1])
for(const url of ['https://example.org','http://127.0.0.1:5000@other.test/','file:///tmp/test'])
  assert.throws(()=>p.local(url))
const calls=[], player={context:()=>({newCDPSession:async()=>({send:async(...a)=>calls.push(a)})}),
                         addInitScript:async(_,n)=>calls.push(['cores',n])}
;(async()=>{
 const spec=await p.rounds(player,'http://127.0.0.1:5000/')
 assert.deepEqual(spec,{mbps:1.2,rttMs:400,cores:2,cpuSlowdown:4})
 assert.equal(calls[1][1].downloadThroughput,150000)
 assert.equal(calls[2][1].rate,4)
 assert.equal(calls[3][1],2)
 await assert.rejects(p.run('stress',{info:{url:'http://127.0.0.1:5000/'},manifest:{server:'Release'}}))
 for (const url of ['https://example.org','http://127.0.0.1:5555/']) {
   let launched=false
   await assert.rejects(p.run('stress',{info:{url:'http://127.0.0.1:5000/',sha256:'a'.repeat(64)},
      manifest:{server:'Mockup'}, game:{url}, launch:()=>{launched=true}}))
   assert.equal(launched,false)
 }
})().catch(e=>{console.error(e);process.exitCode=1})
""", str(checks.HOST/'probe.cjs')],check=True)
