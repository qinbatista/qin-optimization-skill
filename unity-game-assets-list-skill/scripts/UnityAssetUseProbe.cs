using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UIElements;
using Object = UnityEngine.Object;

namespace Qin.UnityAssets
{
    // Installed only in the isolated receiver. Never inject into a Player.
    public class UnityAssetUseProbe
    {
        [Serializable]
        private class Request
        {
            public string[] paths = Array.Empty<string>();
            public string scene = "", camera = "";
            public int frameWidth = 0, frameHeight = 0;
            public int frames = 0, previews = 0;
            public bool graph = false, inventory = false, nativeHash = false, layouts = false;
        }

        [Serializable]
        private class Report
        {
            public string schema = "unity-asset-probe/1";
            public string target = EditorUserBuildSettings.activeBuildTarget.ToString();
            public string version = Application.unityVersion, scene, cameraFrame;
            public bool fullGraph;
            public bool resolvedOverflowAvailable = ResolvedOverflow != null;
            public int sampledFrames, layoutProbe, skippedLayouts, layoutCanvases, layoutSprites, layoutResolved;
            public List<Row> rows = new();
        }

        [Serializable]
        private class Row
        {
            public string path, guid, format, preview, role, nativeRgbaSha256, nativeHashSkip;
            public int width, height, mips, sprites;
            public long textureBytes;
            public float configuredPPU, effectivePPU;
            public List<string> incoming = new();
            public List<Use> observations = new();
            public List<Use> layouts = new();
        }

        [Serializable]
        private class Use
        {
            public string node, kind, scene;
            public int frame, width, height, viewportWidth, viewportHeight;
            public float u = 1, v = 1;
        }

        private static string Folder => Path.GetDirectoryName(Environment.GetEnvironmentVariable("QIN_ASSET_USE_REQUEST"));
        private static Request request;
        private static Report report;
        private static Dictionary<string, Row> rows;
        public static void Run()
        {
            var path = Environment.GetEnvironmentVariable("QIN_ASSET_USE_REQUEST");
            if (!Application.isBatchMode || !Path.IsPathRooted(path))
                throw new InvalidOperationException("Use the isolated batch runner.");
            request = JsonUtility.FromJson<Request>(File.ReadAllText(path));
            if (request.inventory)
                Type.GetType("Qin.UnityAssets.UnityPlayerAssetReport, Assembly-CSharp-Editor", true)
                    .GetMethod("Run").Invoke(null, null);
            report = new Report { scene = request.scene, fullGraph = request.graph };
            rows = new Dictionary<string, Row>(StringComparer.Ordinal);
            int remaining = request.previews;
            foreach (string asset in request.paths)
            {
                string id = AssetDatabase.AssetPathToGUID(asset);
                if (string.IsNullOrEmpty(id)) throw new InvalidDataException("Unresolved " + asset);
                var row = new Row { path = asset, guid = id };
                rows.Add(asset, row);
                report.rows.Add(row);
                if (AssetImporter.GetAtPath(asset) is TextureImporter importer)
                {
                    row.role = importer.textureType.ToString();
                    if (importer.textureType == TextureImporterType.Sprite) row.configuredPPU = importer.spritePixelsPerUnit;
                }
                if (AssetDatabase.LoadMainAssetAtPath(asset) is not Texture2D texture) continue;
                row.format = texture.format.ToString();
                row.width = texture.width;
                row.height = texture.height;
                row.mips = texture.mipmapCount;
                row.textureBytes = TextureUtilBytes(texture);
                Sprite[] sprites = AssetDatabase.LoadAllAssetsAtPath(asset).OfType<Sprite>().ToArray();
                row.sprites = sprites.Length;
                if (sprites.Length == 1) row.effectivePPU = sprites[0].pixelsPerUnit;
                if (remaining-- > 0)
                {
                    row.preview = id + ".png";
                    Preview(texture, Path.Combine(Folder, row.preview));
                }
            }
            if (request.graph)
            {
                foreach (string parent in AssetDatabase.GetAllAssetPaths())
                {
                    if ((!parent.StartsWith("Assets/") && !parent.StartsWith("Packages/")) ||
                        AssetDatabase.IsValidFolder(parent)) continue;
                    foreach (string dep in AssetDatabase.GetDependencies(parent, false))
                        if (parent != dep && rows.TryGetValue(dep, out var row)) row.incoming.Add(parent);
                }
            }
            if (request.layouts) PreviewLayouts();
            if (request.nativeHash)
            {
                if (!string.IsNullOrEmpty(request.scene) ||
                    Path.GetFullPath(Application.dataPath) != Path.GetFullPath(Path.Combine(Folder, "Project", "Assets")))
                    throw new InvalidOperationException("Native hashing requires the isolated import receiver.");
                foreach (var row in report.rows) HashImport(row);
            }
            if (string.IsNullOrEmpty(request.scene)) Finish();
            else EditorSceneManager.OpenScene(request.scene, OpenSceneMode.Single);
        }

        // Layout samples are not gameplay observations. Keep them out of draw and retirement proofs.
        private static void PreviewLayouts()
        {
            if (!request.graph || !string.IsNullOrEmpty(request.scene) ||
                Path.GetFullPath(Application.dataPath) != Path.GetFullPath(Path.Combine(Folder, "Project", "Assets")))
                throw new InvalidOperationException("Layout checks require an isolated dependency scan.");
            report.layoutProbe = 3;
            var image = Type.GetType("UnityEngine.UI.Image, UnityEngine.UI");
            if (image == null) return;
            var rebuild = Type.GetType("UnityEngine.UI.LayoutRebuilder, UnityEngine.UI")
                ?.GetMethod("ForceRebuildLayoutImmediate");
            foreach (string path in AssetDatabase.FindAssets("t:Prefab", new[] { "Assets" })
                         .Select(AssetDatabase.GUIDToAssetPath).Where(p => p.EndsWith(".prefab")).OrderBy(p => p))
            {
                GameObject root = null;
                try
                {
                    var saved = AssetDatabase.LoadAssetAtPath<GameObject>(path);
                    if (!saved || !saved.GetComponentInChildren<Canvas>(true) ||
                        !saved.GetComponentInChildren(image, true)) continue;
                    root = PrefabUtility.LoadPrefabContents(path);
                    foreach (var canvas in root.GetComponentsInChildren<Canvas>(true))
                    {
                        // rootCanvas can be null in a preview scene. Use the saved hierarchy and render mode.
                        if (canvas.transform is not RectTransform rect ||
                            (rect.parent && rect.parent.GetComponentInParent<Canvas>(true))) continue;
                        using var canvasData = new SerializedObject(canvas);
                        int mode = canvasData.FindProperty("m_RenderMode")?.intValue ?? (int)canvas.renderMode;
                        if (mode == (int)RenderMode.WorldSpace) continue;
                        report.layoutCanvases++;
                        // Isolate a pixel-sized design canvas without opening or playing a game scene.
                        canvas.renderMode = RenderMode.WorldSpace;
                        rect.localScale = Vector3.one;
                        foreach (var viewport in new[] { new Vector2Int(1920, 1080), new Vector2Int(1080, 1920) })
                        {
                            rect.SetSizeWithCurrentAnchors(RectTransform.Axis.Horizontal, viewport.x);
                            rect.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical, viewport.y);
                            rebuild?.Invoke(null, new object[] { rect });
                            rect.ForceUpdateRectTransforms();
                            MeasureImages(rect, image, path, viewport);
                        }
                    }
                }
                catch (Exception ex)
                {
                    report.skippedLayouts++;
                    Debug.LogWarning("Layout unavailable for " + path + ": " + ex.Message);
                }
                finally
                {
                    if (root) PrefabUtility.UnloadPrefabContents(root);
                }
            }
            Debug.Log($"Prefab layouts: {report.layoutCanvases} canvases, {report.layoutSprites} sprite bindings, " +
                      $"{report.rows.Sum(r => r.layouts.Count)} boxes, {report.skippedLayouts} incomplete.");
        }

        private static void MeasureImages(RectTransform root, Type image, string path, Vector2Int viewport)
        {
            var corners = new Vector3[4];
            foreach (Component component in root.GetComponentsInChildren(image, true))
            {
                if (component.transform is not RectTransform rect) continue;
                using var data = new SerializedObject(component);
                if (data.FindProperty("m_Sprite")?.objectReferenceValue is not Sprite sprite) continue;
                report.layoutSprites++;
                string asset = AssetDatabase.GetAssetPath(sprite);
                if (!rows.TryGetValue(asset, out Row row))
                {
                    if (!AssetDatabase.TryGetGUIDAndLocalFileIdentifier(sprite, out string guid, out long _) ||
                        !rows.TryGetValue(AssetDatabase.GUIDToAssetPath(guid), out row)) continue;
                }
                report.layoutResolved++;
                // In batch mode the screen canvas or a parent can have zero world scale.
                // Only compose transforms below the chosen root, including inactive controls.
                var matrix = Matrix4x4.identity;
                for (Transform t = rect; t && t != root; t = t.parent)
                    matrix = Matrix4x4.TRS(t.localPosition, t.localRotation, t.localScale) * matrix;
                rect.GetLocalCorners(corners);
                for (int i = 0; i < 4; i++) corners[i] = matrix.MultiplyPoint3x4(corners[i]);
                int width = Mathf.CeilToInt(Vector3.Distance(corners[1], corners[2]));
                int height = Mathf.CeilToInt(Vector3.Distance(corners[0], corners[1]));
                if (width <= 0 || height <= 0) continue;
                row.layouts.Add(new Use {
                    scene = path, node = AnimationUtility.CalculateTransformPath(rect, root),
                    kind = image.GetProperty("type")?.GetValue(component)?.ToString() ?? "Unknown",
                    viewportWidth = viewport.x, viewportHeight = viewport.y, width = width, height = height
                });
            }
        }

        // Read back the original import format. Only the disposable copy can change readability.
        private static void HashImport(Row row)
        {
            if (row.format != "RGBA32" || row.mips != 1 ||
                AssetImporter.GetAtPath(row.path) is not TextureImporter importer)
            {
                row.nativeHashSkip = "Requires a single-mip RGBA32 texture.";
                return;
            }
            bool wasReadable = importer.isReadable;
            try
            {
                if (!wasReadable)
                {
                    importer.isReadable = true;
                    importer.SaveAndReimport();
                }
                var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(row.path);
                if (texture == null || !texture.isReadable || texture.format != TextureFormat.RGBA32 ||
                    texture.width != row.width || texture.height != row.height || texture.mipmapCount != 1 ||
                    AssetDatabase.AssetPathToGUID(row.path) != row.guid)
                    throw new InvalidDataException("Import changed during readback of " + row.path);
                byte[] pixels = texture.GetRawTextureData();
                if (pixels.LongLength != 4L * row.width * row.height) throw new InvalidDataException(row.path);
                using var sha = System.Security.Cryptography.SHA256.Create();
                row.nativeRgbaSha256 = BitConverter.ToString(sha.ComputeHash(pixels)).Replace("-", "").ToLowerInvariant();
            }
            finally
            {
                if (!wasReadable)
                {
                    importer.isReadable = false;
                    importer.SaveAndReimport();
                }
            }
        }

#if UNITY_INCLUDE_TESTS && QIN_ASSET_PLAY_PROBE
        [UnityEngine.TestTools.UnityTest]
        public System.Collections.IEnumerator Capture()
        {
            Run();
            EditorSettings.enterPlayModeOptionsEnabled = true;
            EditorSettings.enterPlayModeOptions = EnterPlayModeOptions.DisableDomainReload;
            yield return new UnityEngine.TestTools.EnterPlayMode(expectDomainReload: false);
            for (int i = 0; i < request.frames; i++)
            {
                yield return null;
                if (!Application.isPlaying) throw new InvalidOperationException("Play stopped during capture.");
                if (i + 1 == request.frames && request.camera.Length > 0) RenderFrame();
                else if (i % 4 == 0 || i + 1 == request.frames) Observe();
                report.sampledFrames++;
            }
            yield return new UnityEngine.TestTools.ExitPlayMode();
            Finish();
        }
#endif

        private static void RenderFrame()
        {
            Camera camera = Camera.allCameras.Single(c => c.name == request.camera);
            var previous = camera.targetTexture;
            var before = RenderTexture.active;
            var target = RenderTexture.GetTemporary(request.frameWidth, request.frameHeight, 24, RenderTextureFormat.ARGB32);
            var copy = new Texture2D(target.width, target.height, TextureFormat.RGB24, false);
            try
            {
                camera.targetTexture = target;
                camera.Render();
                Observe();
                RenderTexture.active = target;
                copy.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0);
                copy.Apply(false);
                report.cameraFrame = "camera.png";
                File.WriteAllBytes(Path.Combine(Folder, report.cameraFrame), copy.EncodeToPNG());
            }
            finally
            {
                camera.targetTexture = previous;
                RenderTexture.active = before;
                RenderTexture.ReleaseTemporary(target);
                Object.DestroyImmediate(copy);
            }
        }

        // Unity reports allocation including resident overhead. This is distinct from file size.
        private static long TextureUtilBytes(Texture2D texture) =>
            UnityEngine.Profiling.Profiler.GetRuntimeMemorySizeLong(texture);

        private static void Preview(Texture2D texture, string file)
        {
            float scale = Mathf.Min(1f, 256f / Mathf.Max(texture.width, texture.height));
            int w = Mathf.Max(1, Mathf.RoundToInt(texture.width * scale));
            int h = Mathf.Max(1, Mathf.RoundToInt(texture.height * scale));
            var before = RenderTexture.active;
            var target = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32);
            var copy = new Texture2D(w, h, TextureFormat.RGBA32, false);
            try
            {
                Graphics.Blit(texture, target);
                RenderTexture.active = target;
                copy.ReadPixels(new Rect(0, 0, w, h), 0, 0);
                copy.Apply(false);
                File.WriteAllBytes(file, copy.EncodeToPNG());
            }
            finally
            {
                RenderTexture.active = before;
                RenderTexture.ReleaseTemporary(target);
                Object.DestroyImmediate(copy);
            }
        }

        private static void Hit(Object obj, string kind, string node, int vw, int vh, float w = 0,
            float h = 0, float u = 1, float v = 1)
        {
            if (!obj || !rows.TryGetValue(AssetDatabase.GetAssetPath(obj), out Row row)) return;
            var scene = SceneManager.GetActiveScene().path;
            var sample = row.observations.FirstOrDefault(x => x.kind == kind && x.node == node && x.scene == scene &&
                x.viewportWidth == vw && x.viewportHeight == vh);
            if (sample == null)
            {
                sample = new Use { kind = kind, node = node, scene = scene };
                row.observations.Add(sample);
            }
            else if (sample.width * sample.height >= w * h) return;
            sample.width = Mathf.CeilToInt(w);
            sample.height = Mathf.CeilToInt(h);
            sample.frame = Time.frameCount;
            sample.viewportWidth = vw;
            sample.viewportHeight = vh;
            sample.u = Mathf.Abs(u);
            sample.v = Mathf.Abs(v);
        }

        private static void Observe()
        {
            foreach (var r in Object.FindObjectsByType<Renderer>(FindObjectsSortMode.None))
            {
                if (!r.enabled || r.forceRenderingOff) continue;
                if (r is SpriteRenderer sr && sr.sprite)
                {
                    Hit(sr.sprite, "sprite-binding", r.name, 0, 0);
                    foreach (Camera camera in Camera.allCameras)
                    {
                        if ((camera.cullingMask & (1 << r.gameObject.layer)) == 0 ||
                            !GeometryUtility.TestPlanesAABB(GeometryUtility.CalculateFrustumPlanes(camera), r.bounds)) continue;
                        Vector3 lo = r.bounds.min, hi = r.bounds.max;
                        Vector2 min = Vector2.positiveInfinity, max = Vector2.negativeInfinity;
                        for (int i = 0; i < 8; ++i)
                        {
                            Vector3 p = camera.WorldToScreenPoint(new Vector3((i & 1) == 0 ? lo.x : hi.x,
                                (i & 2) == 0 ? lo.y : hi.y, (i & 4) == 0 ? lo.z : hi.z));
                            if (p.z <= 0) continue;
                            min = Vector2.Min(min, p);
                            max = Vector2.Max(max, p);
                        }
                        if (max.x > min.x && max.y > min.y)
                            Hit(sr.sprite, "projected-bounds", camera.name + "/" + r.name,
                                camera.pixelWidth, camera.pixelHeight, max.x - min.x, max.y - min.y);
                    }
                }
                foreach (var m in r.sharedMaterials)
                {
                    if (!m) continue;
                    Hit(m, "material", r.name, 0, 0);
                    Hit(m.shader, "shader", r.name, 0, 0);
                    foreach (string slot in m.GetTexturePropertyNames())
                        Hit(m.GetTexture(slot), "material-slot", r.name + "/" + slot, 0, 0);
                }
                if (r.HasPropertyBlock())
                {
                    var block = new MaterialPropertyBlock();
                    r.GetPropertyBlock(block);
                    var materials = r.sharedMaterials;
                    var perSlot = new MaterialPropertyBlock();
                    for (int i = 0; i < materials.Length; i++)
                    {
                        var m = materials[i];
                        if (!m) continue;
                        r.GetPropertyBlock(perSlot, i);
                        foreach (string slot in m.GetTexturePropertyNames())
                            Hit((perSlot.isEmpty ? block : perSlot).GetTexture(slot), "renderer-override",
                                r.name + "/" + i + "/" + slot, 0, 0);
                    }
                }
            }
            var graphic = Type.GetType("UnityEngine.UI.Graphic, UnityEngine.UI");
            if (graphic != null)
            {
                var corners = new Vector3[4];
                foreach (var obj in Object.FindObjectsByType(graphic, FindObjectsSortMode.None))
                {
                    if (obj is not Behaviour b || !b.isActiveAndEnabled || b.transform is not RectTransform rect) continue;
                    var canvas = b.GetComponentInParent<Canvas>();
                    if (!canvas || !canvas.isActiveAndEnabled) continue;
                    var cam = canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera;
                    if (canvas.renderMode == RenderMode.WorldSpace && !cam) continue;
                    rect.GetWorldCorners(corners);
                    var points = corners.Select(p => RectTransformUtility.WorldToScreenPoint(cam, p)).ToArray();
                    float w = points.Max(p => p.x) - points.Min(p => p.x);
                    float h = points.Max(p => p.y) - points.Min(p => p.y);
                    void Add(Object value) => Hit(value, "ugui-bounds", b.name, cam ? cam.pixelWidth : Screen.width,
                        cam ? cam.pixelHeight : Screen.height, w, h);
                    Add(graphic.GetProperty("mainTexture")?.GetValue(b) as Object);
                    Add(b.GetType().GetProperty("overrideSprite")?.GetValue(b) as Object);
                }
            }
            var panels = new HashSet<IPanel>();
            foreach (var d in Object.FindObjectsByType<UIDocument>(FindObjectsSortMode.None))
                if (d.isActiveAndEnabled) Panel(d.rootVisualElement, d.panelSettings, panels);
            // PanelRenderer is present only on newer UI Toolkit versions.
            var type = typeof(UIDocument).Assembly.GetType("UnityEngine.UIElements.PanelRenderer");
            if (type != null)
                foreach (var obj in Object.FindObjectsByType(type, FindObjectsSortMode.None))
                    if (obj is Behaviour b && b.isActiveAndEnabled)
                        Panel(type.GetProperty("rootVisualElement")?.GetValue(obj) as VisualElement,
                            type.GetProperty("panelSettings")?.GetValue(obj) as PanelSettings, panels);
        }

        private static void Panel(VisualElement doc, PanelSettings settings, HashSet<IPanel> seen)
        {
            if (doc?.panel == null || !settings || !seen.Add(doc.panel)) return;
            var root = doc.panel.visualTree;
            var target = settings.targetTexture;
            int w = target ? target.width : Screen.width, h = target ? target.height : Screen.height;
            if (root.worldBound.width > 0 && root.worldBound.height > 0)
                Visit(root, root.worldBound, w, h, w / root.worldBound.width, h / root.worldBound.height);
        }

        // Some Unity 6 releases expose only inline overflow. Leave unknown stylesheet clips
        // open in that case, and report this limitation alongside the sampled bounds.
        private static readonly System.Reflection.PropertyInfo ResolvedOverflow =
            typeof(IResolvedStyle).GetProperty("overflow");

        private static void Visit(VisualElement e, Rect clip, int vw, int vh, float sx, float sy)
        {
            var style = e.resolvedStyle;
            if (style.display == DisplayStyle.None || style.opacity <= 0) return;
            var b = e.worldBound;
            var c = Rect.MinMaxRect(Mathf.Max(b.xMin, clip.xMin), Mathf.Max(b.yMin, clip.yMin),
                Mathf.Min(b.xMax, clip.xMax), Mathf.Min(b.yMax, clip.yMax));
            if (c.width > 0 && c.height > 0 && style.visibility == Visibility.Visible)
            {
                string name = string.IsNullOrEmpty(e.name) ? string.Join(".", e.GetClasses()) : e.name;
                void Add(Object o, float u = 1, float v = 1) => Hit(o, "ui-bounds", name, vw, vh, c.width * sx, c.height * sy, u, v);
                Add(style.backgroundImage.texture);
                Add(style.backgroundImage.sprite);
                if (e is Image image)
                {
                    Add(image.image, image.uv.width, image.uv.height);
                    Add(image.sprite, image.uv.width, image.uv.height);
                }
            }
            bool hidden = ResolvedOverflow?.GetValue(style) is Overflow resolved
                ? resolved == Overflow.Hidden
                : e.style.overflow.keyword == StyleKeyword.Undefined && e.style.overflow.value == Overflow.Hidden;
            if (hidden) { if (c.width <= 0 || c.height <= 0) return; clip = c; }
            for (int i = 0; i < e.hierarchy.childCount; i++) Visit(e.hierarchy[i], clip, vw, vh, sx, sy);
        }

        private static void Finish()
        {
            File.WriteAllText(Path.Combine(Folder, "native.json"), JsonUtility.ToJson(report));
        }
    }
}
