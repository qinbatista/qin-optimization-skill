#if UNITY_EDITOR
using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using NUnit.Framework;
using Unity.Profiling;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Profiling;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;
using UnityEngine.TestTools;
using Object = UnityEngine.Object;

namespace Qin.DrawCalls
{
    // Disposable receiver only. Each job loads a fresh scene and changes only the live copy.
    public sealed partial class DrawCallReplay
    {
        [Serializable]
        private sealed class Receipt
        {
            public string asset_tag = "";
            public string run = "";
        }

        [Serializable]
        private sealed class Plan
        {
            public string id = "";
            public int width = 1280, height = 720, warm = 12, frames = 24;
            public Job[] jobs = Array.Empty<Job>();
        }

        [Serializable]
        private sealed class Job
        {
            public string id = "", scene = "", pipeline = "", revision = "";
            public float[] yaw = Array.Empty<float>();
            public string[] batchPaths = Array.Empty<string>(), stopCasting = Array.Empty<string>();
            public int bloom;
            public bool pointShadowsOff, scan, fixture, inventory, isolate, panel;
        }

        [Serializable]
        private sealed class Reading
        {
            public string role, image, camera, pipeline, graphics, unity, color, device;
            public float yaw, scale;
            public int msaa, renderers, materials, combined, stopped, lights, bloomSteps;
            public long meshBytes;
            public long[] draws, passes, triangles, casters;
            public Matrix4x4 view, projection;
        }

        private static string Root => Path.GetFullPath(Path.Combine(Application.dataPath, "../.."));
        private static string Assets => "Assets/" + Environment.GetEnvironmentVariable("UNITY_TEST_ASSET_TAG") + "/";

        private static Plan ReadPlan()
        {
            var receipt = JsonUtility.FromJson<Receipt>(File.ReadAllText(Path.Combine(Root, "unity-task.json")));
            Assert.AreEqual(receipt.run, Path.GetFileName(Root));
            Assert.AreEqual(Path.Combine(Root, "receiver", "Assets"), Application.dataPath);
            Assert.IsTrue(Regex.IsMatch(receipt.asset_tag, @"^UnityTest_[a-f0-9]{32}$"));
            Assert.AreEqual(receipt.asset_tag, Environment.GetEnvironmentVariable("UNITY_TEST_ASSET_TAG"));
            var plan = JsonUtility.FromJson<Plan>(File.ReadAllText(Path.Combine(Root, "draw-calls.json")));
            Assert.IsTrue(Regex.IsMatch(plan.id, @"^[a-zA-Z0-9_-]+$"));
            Assert.IsTrue(plan.jobs.Length > 0 && plan.width > 0 && plan.height > 0 && plan.warm >= 2 && plan.frames >= 3);
            Assert.AreEqual(plan.jobs.Length, plan.jobs.Select(job => job.id).Distinct(StringComparer.OrdinalIgnoreCase).Count());
            foreach (var job in plan.jobs)
            {
                Assert.IsTrue(Regex.IsMatch(job.id, @"^[a-zA-Z0-9_-]+$") && job.revision.Length > 0);
                if (job.panel)
                {
                    Assert.IsTrue(!job.scan && !job.isolate && plan.width > plan.height);
                    Assert.IsTrue(job.fixture || (ValidPath(job.scene, ".prefab") && ValidPath(job.pipeline, ".asset")));
                    continue;
                }
                Assert.IsTrue(job.yaw.Length > 0 && job.yaw.Distinct().Count() == job.yaw.Length);
                Assert.IsTrue(!job.isolate || (job.inventory && job.scan && job.yaw.Length == 1 && job.yaw[0] == 0f));
                Assert.IsTrue(job.scan || (job.yaw.Length >= 2 && job.yaw.Contains(0f)));
                Assert.IsTrue(job.fixture || (ValidPath(job.scene, ".unity") && ValidPath(job.pipeline, ".asset")));
                Assert.IsTrue(job.batchPaths.All(path => path.Length > 0 && !path.StartsWith("/")));
            }
            return plan;
        }

        private static bool ValidPath(string value, string suffix) =>
            value.EndsWith(suffix, StringComparison.Ordinal) && !Path.IsPathRooted(value)
            && !value.Contains("..") && !value.Contains("\\");

        private static UniversalRenderPipelineAsset Pipeline(Job job)
        {
            var path = Assets + (job.fixture ? "FixturePipeline.asset" : job.pipeline);
            var asset = AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(path);
            Assert.IsNotNull(asset, path);
            GraphicsSettings.defaultRenderPipeline = asset;
            QualitySettings.renderPipeline = asset;
            return asset;
        }

        public static void Configure()
        {
            var plan = ReadPlan();
            if (plan.jobs.Any(job => job.fixture) && !File.Exists(Assets + "FixturePipeline.asset"))
            {
                var renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
                AssetDatabase.CreateAsset(renderer, Assets + "FixtureRenderer.asset");
                AssetDatabase.CreateAsset(UniversalRenderPipelineAsset.Create(renderer), Assets + "FixturePipeline.asset");
            }
            Pipeline(plan.jobs[0]);
            AssetDatabase.SaveAssets();
        }

        private static T[] Active<T>(Scene scene) where T : Component =>
            scene.GetRootGameObjects().Where(root => root.activeInHierarchy)
                .SelectMany(root => root.GetComponentsInChildren<T>(false)).ToArray();

        private static string Hierarchy(Transform item) =>
            item.parent ? Hierarchy(item.parent) + "/" + item.name : item.name;

        private static Mesh SharedMesh(Renderer renderer)
        {
            if (renderer is SkinnedMeshRenderer skin) return skin.sharedMesh;
            return renderer.TryGetComponent<MeshFilter>(out var filter) ? filter.sharedMesh : null;
        }

        private static void MakeGrid(Material material)
        {
            Camera camera = new GameObject("Camera").AddComponent<Camera>();
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(0.035f, 0.06f, 0.12f);
            camera.transform.position = new Vector3(0, 5, -10);
            camera.transform.LookAt(Vector3.zero);
            Light sun = new GameObject("Sun").AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.transform.rotation = Quaternion.Euler(50, -35, 0);
            GameObject root = new GameObject("Grid");
            for (int row = -2; row <= 2; row++)
            for (int column = -3; column <= 3; column++)
            {
                var cube = GameObject.CreatePrimitive(PrimitiveType.Cube);
                cube.name = $"Tile_{row}_{column}";
                cube.transform.SetParent(root.transform);
                cube.transform.localPosition = new Vector3(column * 1.3f, 0, row * 1.3f);
                cube.GetComponent<MeshRenderer>().sharedMaterial = material;
                GameObjectUtility.SetStaticEditorFlags(cube, StaticEditorFlags.BatchingStatic);
            }
        }

        private static int Apply(Job job, Scene scene, Renderer[] renderers, out int stopped, out int lights)
        {
            stopped = lights = 0;
            var selected = renderers.OfType<MeshRenderer>().Where(renderer =>
                job.batchPaths.Any(prefix => Hierarchy(renderer.transform).StartsWith(prefix, StringComparison.Ordinal))
                && Eligible(renderer)).ToArray();
            if (job.batchPaths.Length > 0)
            {
                Assert.Greater(selected.Length, 1, job.id + " needs at least two eligible renderers");
                StaticBatchingUtility.Combine(selected.Select(renderer => renderer.gameObject).ToArray(), null);
                Assert.IsTrue(selected.All(renderer => renderer.isPartOfStaticBatch), job.id + " did not batch all targets");
            }
            foreach (var renderer in renderers.Where(item => job.stopCasting.Contains(Hierarchy(item.transform))))
            {
                Assert.AreNotEqual(ShadowCastingMode.Off, renderer.shadowCastingMode);
                renderer.shadowCastingMode = ShadowCastingMode.Off;
                stopped++;
            }
            Assert.AreEqual(job.stopCasting.Length, stopped);
            if (job.pointShadowsOff)
            {
                foreach (var light in Active<Light>(scene).Where(item => item.enabled && item.type == LightType.Point
                    && item.shadows != LightShadows.None))
                {
                    light.shadows = LightShadows.None;
                    lights++;
                }
                Assert.Greater(lights, 0);
            }
            if (job.bloom > 0)
            {
                Volume volume = new GameObject("Bloom trial").AddComponent<Volume>();
                volume.isGlobal = true;
                volume.priority = 5000;
                volume.profile.Add<Bloom>(false).maxIterations.Override(job.bloom);
            }
            return selected.Length;
        }

        private static void Capture(RenderTexture target, string file)
        {
            var previous = RenderTexture.active;
            Texture2D image = new Texture2D(target.width, target.height, TextureFormat.RGB24, false);
            try
            {
                RenderTexture.active = target;
                image.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0);
                File.WriteAllBytes(file, image.EncodeToPNG());
            }
            finally
            {
                RenderTexture.active = previous;
                Object.Destroy(image);
            }
        }

        private static IEnumerator Replay(Plan plan, Job job, Scene scene, UniversalRenderPipelineAsset pipeline,
            ProfilerRecorder[] counters, string folder)
        {
            Directory.CreateDirectory(folder);
            var evidence = Path.Combine(folder, "audit");
            if (job.inventory)
            {
                Directory.CreateDirectory(evidence);
                WriteInventory(evidence, job, scene);
            }
            var cameras = Active<Camera>(scene).Where(camera => camera.enabled).ToArray();
            foreach (var item in cameras) item.enabled = false;
            var renderers = Active<Renderer>(scene).Where(renderer => renderer.enabled).ToArray();
            var materials = renderers.SelectMany(renderer => renderer.sharedMaterials).Distinct().ToArray();
            var reason = cameras.Length != 1 ? "camera-count-" + cameras.Length :
                materials.Any(material => !material || !material.shader || !material.shader.isSupported ||
                    material.shader.name == "Standard" || material.shader.name.StartsWith("Legacy Shaders/") ||
                    material.shader.name.Contains("InternalErrorShader")) ? "material" : "";
            if (Active<Canvas>(scene).Any(canvas => canvas.enabled && canvas.renderMode == RenderMode.ScreenSpaceOverlay))
                reason = "overlay-requires-player";
            if (Active<Behaviour>(scene).Any(panel => panel && panel.enabled && panel.GetType().FullName == "UnityEngine.UIElements.UIDocument"))
                reason = "panel-requires-player";
            if (reason.Length > 0)
            {
                File.WriteAllText(Path.Combine(folder, "skip.txt"), reason);
                Assert.IsTrue(job.scan, job.id + " " + reason);
                yield break;
            }
            var camera = cameras[0];
            var orientation = camera.transform.rotation;
            RenderTexture target = new RenderTexture(plan.width, plan.height, 24, RenderTextureFormat.ARGB32)
            {
                antiAliasing = camera.allowMSAA ? pipeline.msaaSampleCount : 1
            };
            Assert.IsTrue(target.Create());
            camera.targetTexture = target;
            int combined = 0, stopped = 0, lights = 0;
            try
            {
                for (int state = 0; state < (job.scan ? 1 : 2); state++)
                {
                    if (state == 1) combined = Apply(job, scene, renderers, out stopped, out lights);
                    for (int lens = 0; lens < job.yaw.Length; lens++)
                    {
                        camera.transform.rotation = Quaternion.AngleAxis(job.yaw[lens], Vector3.up) * orientation;
                        string role = state == 0 ? "current" : "candidate";
                        string key = role + "-" + lens;
                        Reading row = new Reading
                        {
                            role = role, image = key + ".png", yaw = job.yaw[lens], camera = Hierarchy(camera.transform),
                            unity = Application.unityVersion, graphics = SystemInfo.graphicsDeviceType.ToString(),
                            device = SystemInfo.graphicsDeviceName, color = QualitySettings.activeColorSpace.ToString(),
                            scale = pipeline.renderScale, msaa = target.antiAliasing, pipeline = pipeline.name,
                            renderers = renderers.Length, materials = materials.Length, combined = combined,
                            stopped = stopped, lights = lights, draws = new long[plan.frames], passes = new long[plan.frames],
                            triangles = new long[plan.frames], casters = new long[plan.frames],
                            meshBytes = renderers.Select(SharedMesh).Where(mesh => mesh).Distinct()
                                .Sum(mesh => Profiler.GetRuntimeMemorySizeLong(mesh))
                        };
                        for (int frame = -plan.warm; frame < plan.frames; frame++)
                        {
                            camera.Render();
                            yield return null;
                            if (frame < 0) continue;
                            row.draws[frame] = counters[0].LastValue;
                            row.passes[frame] = counters[1].LastValue;
                            row.triangles[frame] = counters[2].LastValue;
                            row.casters[frame] = counters[3].LastValue;
                        }
                        Assert.AreEqual(pipeline, GraphicsSettings.currentRenderPipeline);
                        row.view = camera.worldToCameraMatrix;
                        row.projection = camera.projectionMatrix;
                        var bloom = VolumeManager.instance.stack.GetComponent<Bloom>();
                        row.bloomSteps = bloom && bloom.IsActive() ? bloom.maxIterations.value : 0;
                        Capture(target, Path.Combine(folder, row.image));
                        File.WriteAllText(Path.Combine(folder, key + ".json"), JsonUtility.ToJson(row));
                        Debug.Log($"DrawCallReplay {job.id} {key} draws {row.draws.Last()} combined {combined}");
                    }
                }
                if (job.isolate) yield return Isolate(plan, scene, camera, renderers, counters, evidence);
            }
            finally
            {
                camera.targetTexture = null;
                target.Release();
                Object.Destroy(target);
            }
        }

        [UnityTest, Timeout(1800000)]
        public IEnumerator Measure()
        {
            var plan = ReadPlan();
            string output = Path.Combine(Root, "review", plan.id);
            Assert.IsFalse(Directory.Exists(output), "Use a fresh plan ID");
            Directory.CreateDirectory(output);
            File.WriteAllText(Path.Combine(output, "plan.json"), JsonUtility.ToJson(plan, true));
            var main = SceneManager.GetActiveScene();
            var originalCameras = Active<Camera>(main).Where(camera => camera.enabled).ToArray();
            foreach (var camera in originalCameras) camera.enabled = false;
            bool asyncCompilation = ShaderUtil.allowAsyncCompilation;
            ShaderUtil.allowAsyncCompilation = false;
            var counters = new[] { "Draw Calls Count", "SetPass Calls Count", "Triangles Count", "Shadow Casters Count" }
                .Select(name => ProfilerRecorder.StartNew(ProfilerCategory.Render, name, 64)).ToArray();
            try
            {
                Assert.IsTrue(counters.All(counter => counter.Valid));
                foreach (var job in plan.jobs)
                {
                    Debug.Log("DrawCallReplay starting " + job.id);
                    var pipeline = Pipeline(job);
                    yield return null;
                    yield return null;
                    Scene scene;
                    Material grid = null;
                    if (job.panel)
                    {
                        scene = SceneManager.CreateScene(job.id);
                        SceneManager.SetActiveScene(scene);
                        yield return Panel(plan, job, scene, Path.Combine(output, job.id), counters);
                        SceneManager.SetActiveScene(main);
                        yield return SceneManager.UnloadSceneAsync(scene);
                        continue;
                    }
                    if (job.fixture)
                    {
                        scene = SceneManager.CreateScene(job.id);
                        SceneManager.SetActiveScene(scene);
                        grid = new Material(Shader.Find("Universal Render Pipeline/Lit"));
                        grid.color = new Color(0.06f, 0.68f, 0.9f);
                        MakeGrid(grid);
                    }
                    else
                    {
                        var path = Assets + job.scene;
                        Assert.IsTrue(File.Exists(path), path);
                        if (job.scan && Regex.Matches(File.ReadAllText(path), @"m_(?:SourcePrefab|ParentPrefab): .*?guid: ([a-f0-9]{32})")
                            .Cast<Match>().Any(match => string.IsNullOrEmpty(AssetDatabase.GUIDToAssetPath(match.Groups[1].Value))))
                        {
                            string folder = Directory.CreateDirectory(Path.Combine(output, job.id)).FullName;
                            File.WriteAllText(Path.Combine(folder, "skip.txt"), "missing-prefab");
                            continue;
                        }
                        yield return EditorSceneManager.LoadSceneAsyncInPlayMode(path, new LoadSceneParameters(LoadSceneMode.Additive));
                        scene = SceneManager.GetSceneByPath(path);
                        SceneManager.SetActiveScene(scene);
                    }
                    yield return Replay(plan, job, scene, pipeline, counters, Path.Combine(output, job.id));
                    SceneManager.SetActiveScene(main);
                    yield return SceneManager.UnloadSceneAsync(scene);
                    if (grid) Object.Destroy(grid);
                }
            }
            finally
            {
                foreach (var counter in counters) counter.Dispose();
                foreach (var camera in originalCameras) camera.enabled = true;
                ShaderUtil.allowAsyncCompilation = asyncCompilation;
            }
        }
    }
}
#endif
