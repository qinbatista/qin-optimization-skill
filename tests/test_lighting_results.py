"""Counter scope, stale input and missing-frame regressions."""
import sys
from pathlib import Path
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"unity-performance-skill/scripts"))
from lighting_results import digest, compare_inputs, verify_rounds


class LightingResults(unittest.TestCase):
    def test_material_and_runner_changes_need_a_replay(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for rel in ("Assets/Paint.mat","LightingBench/rig.cs"):
                (root/rel).parent.mkdir()
                (root/rel).write_bytes(b"initial")
            expected = digest(b"initial")
            args = root,{"Paint.mat":expected},{"rig.cs":expected}
            self.assertEqual(compare_inputs(*args),[])
            (root/"Assets/Paint.mat").write_bytes(b"glossy")
            (root/"LightingBench/rig.cs").unlink()
            self.assertEqual(compare_inputs(*args),["Assets/Paint.mat","LightingBench/rig.cs"])
            with self.assertRaises(ValueError):
                compare_inputs(root,{"../leak":expected},args[2])

    def test_counter_scope_and_missing_data(self):
        frames = [dict(round=0,index=i,wallMs=10,frameStamp=1,gpuMs=4,rssMiB=200) for i in range(2)]
        windows = [dict(round=0,frames=2,startUnixMs=30,endUnixMs=50,elapsedMs=20,processCpuMs=30)]
        gpu = [dict(unixMs=ms,devicePct=value) for ms,value in [(29,99),(30,40),(49,60),(50,99)]]
        data = dict(frames=2,fps=100,p95=10,cpuPct=150,gpuPct=50,gpuMs=4,rss=200,gpuSamples=2,gpuFrames=1)
        totals = verify_rounds(data,windows,frames,gpu,2,1)
        self.assertEqual(totals, dict(gpuTotal=4,loadTotal=100,rssTotal=400,rssSamples=2))
        verify_rounds(dict(data,gpuPct=None,gpuSamples=0),windows,frames,[],2,1)
        for bad in [dict(data,fps=120),dict(data,gpuPct=90),dict(data,gpuFrames=2)]:
            with self.assertRaises(ValueError):
                verify_rounds(bad,windows,frames,gpu,2,1)
        with self.assertRaises(ValueError):
            verify_rounds(data,windows,frames[:1],gpu,2,1)
