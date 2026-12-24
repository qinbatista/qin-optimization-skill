// Unity 6 Editor, uGUI. Run in a disposable copy with the destination build target active.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text.RegularExpressions;
using UnityEditor;
using UnityEditor.U2D;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.U2D;
using UnityEngine.UI;
using Object = UnityEngine.Object;

namespace Qin.Optimization
{
    public static class SpriteAtlasBatch
    {
        [Serializable] public class View
        {
            public string screen, lifetime, layout, prefab;
            public float pixelsPerUnit = 1;
            public Observation[] observations = Array.Empty<Observation>();
        }

        [Serializable] public class Observation
        {
            public string path;
            public int width, height;
            public bool tiled, material, background, solid, persistent;
        }

        [Serializable] public class Input
        {
            public View[] views = Array.Empty<View>();
            public int maxEdge = 1024, padding = 4, reservePercent = 5;
            public bool complete;
        }

        [Serializable] public class Use
        {
            public string screen, lifetime, layout, binding;
            public int width, height;
            public bool active;
        }

        [Serializable] public class Item
        {
            public string path, guid, format, owner, reason;
            public int width, height, sourceWidth, sourceHeight, peakWidth, peakHeight, suggestedMax;
            public long bytes;
            public List<Use> uses = new();
            [NonSerialized] public bool tiled, material, background, solid;
            public void Add(View v, string binding, int w, int h, bool active)
            {
                uses.Add(new Use { screen = v.screen, lifetime = v.lifetime, layout = v.layout,
                    binding = binding, width = w, height = h, active = active });
                peakWidth = Math.Max(peakWidth, w);
                peakHeight = Math.Max(peakHeight, h);
            }
        }

        [Serializable] public class Group
        {
            public string screen, lifetime, existing;
            public int edge;
            public List<string> members = new();
        }

        [Serializable] public class Page
        {
            public string atlas, format, preview, review;
            public int width, height, sprites;
            public float fill;
            public long bytes;
        }

        [Serializable] public class Report
        {
            public string target, pipeline, action, packer;
            public bool complete, srpBatcher;
            public string pipelineBatcher;
            public List<Item> inventory = new();
            public List<string> atlases = new();
            public List<string> reviewPrefabs = new();
            public List<Group> groups = new();
            public List<Page> pages = new();
        }

        static string Arg(string name, string fallback = null)
        {
            string[] args = Environment.GetCommandLineArgs();
            int i = Array.IndexOf(args, name);
            if (i < 0) return fallback;
            if (i + 1 == args.Length || args[i + 1].StartsWith("-") || Array.LastIndexOf(args, name) != i)
                throw new ArgumentException(name);
            return args[i + 1];
        }

        static void Require(bool valid, string message)
        {
            if (!valid) throw new InvalidOperationException(message);
        }

        static long Bytes(Texture2D t)
        {
            long bytes = 0;
            for (int i = 0; i < t.mipmapCount; ++i)
                bytes += GraphicsFormatUtility.ComputeMipmapSize(Math.Max(1, t.width >> i),
                    Math.Max(1, t.height >> i), t.graphicsFormat);
            return bytes;
        }

        static Texture2D Read(Texture2D t)
        {
            var previous = RenderTexture.active;
            var buffer = RenderTexture.GetTemporary(t.width, t.height, 0, RenderTextureFormat.ARGB32);
            try
            {
                Graphics.Blit(t, buffer);
                RenderTexture.active = buffer;
                var pixels = new Texture2D(t.width, t.height, TextureFormat.RGBA32, false);
                pixels.ReadPixels(new Rect(0, 0, t.width, t.height), 0, 0);
                pixels.Apply();
                return pixels;
            }
            finally { RenderTexture.active = previous; RenderTexture.ReleaseTemporary(buffer); }
        }

        static bool Flat(Texture2D t)
        {
            var pixels = Read(t);
            try
            {
                var data = pixels.GetRawTextureData<uint>();
                for (int i = 1; i < data.Length; ++i)
                    if (data[i] != data[0]) return false;
                return true;
            }
            finally { Object.DestroyImmediate(pixels); }
        }

        static IEnumerable<string> Paths(string query) =>
            AssetDatabase.FindAssets(query, new[] { "Assets" }).Select(AssetDatabase.GUIDToAssetPath)
                .Distinct().OrderBy(x => x, StringComparer.Ordinal);

        static void Bind(View v, Dictionary<string, Item> items)
        {
            Require(!string.IsNullOrWhiteSpace(v.layout) && !string.IsNullOrWhiteSpace(v.screen)
                && !string.IsNullOrWhiteSpace(v.lifetime), "Missing layout, screen or load lifetime");
            if (!string.IsNullOrEmpty(v.prefab))
            {
                GameObject root = AssetDatabase.LoadAssetAtPath<GameObject>(v.prefab);
                Require(root && v.pixelsPerUnit > 0, "Invalid view " + v.prefab);
                foreach (var component in root.GetComponentsInChildren<Component>(true))
                {
                    Require(component, "Missing component in " + v.prefab);
                    if (component is Transform) continue;
                    using var so = new SerializedObject(component);
                    var field = so.GetIterator();
                    while (field.Next(true))
                    {
                        if (field.propertyType != SerializedPropertyType.ObjectReference) continue;
                        var obj = field.objectReferenceValue;
                        if (!(obj is Sprite || obj is Texture2D) ||
                            !items.TryGetValue(AssetDatabase.GetAssetPath(obj), out Item item)) continue;
                        var rt = component.transform as RectTransform;
                        bool image = component is Image ui && ui.sprite == obj;
                        bool visible = image && ((Image)component).enabled &&
                            !component.GetComponentsInParent<Transform>(true).Any(p => !p.gameObject.activeSelf);
                        // Overlay Canvas roots serialize with zero scale. The supplied view scale
                        // already maps Canvas units to pixels, so only multiply child scales.
                        Vector2 extent = rt ? rt.rect.size * v.pixelsPerUnit : Vector2.zero;
                        for (Transform node = rt; node != null && !node.GetComponent<Canvas>(); node = node.parent)
                            extent = Vector2.Scale(extent, node.localScale);
                        item.tiled |= component is Image i && i.type == Image.Type.Tiled ||
                            component is SpriteRenderer renderer && renderer.drawMode == SpriteDrawMode.Tiled;
                        item.material |= obj is Texture2D;
                        item.Add(v, component.name + "." + field.propertyPath,
                            Mathf.CeilToInt(Math.Abs(extent.x)), Mathf.CeilToInt(Math.Abs(extent.y)), visible);
                    }
                }
            }
            foreach (Observation o in v.observations ?? Array.Empty<Observation>())
            {
                Require(items.TryGetValue(o.path, out var item) && o.width > 0 && o.height > 0, "Invalid observation " + o.path);
                item.Add(v, "measured", o.width, o.height, o.persistent);
                item.tiled |= o.tiled;
                item.material |= o.material;
                item.background |= o.background;
                item.solid |= o.solid;
            }
        }

        static void Classify(Input input, Item item)
        {
            var ti = (TextureImporter)AssetImporter.GetAtPath(item.path);
            var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(item.path);
            if (!texture) { item.reason = "no imported 2D texture for this target"; return; }
            int w = item.width = texture.width, h = item.height = texture.height;
            ti.GetSourceTextureWidthAndHeight(out item.sourceWidth, out item.sourceHeight);
            item.bytes = Bytes(texture);
            item.format = texture.format.ToString();
            if (item.material) item.reason = "material or raw texture";
            else if (item.tiled || ti.wrapModeU != TextureWrapMode.Clamp || ti.wrapModeV != TextureWrapMode.Clamp) item.reason = "tiled or repeating";
            else if (Math.Min(w, h) <= 4 || Math.Max(w, h) >= 16 * Math.Min(w, h)) item.reason = "thin strip";
            else if (!item.uses.Any()) item.reason = "no observed use";
            else if (item.uses.Select(x => (x.screen, x.lifetime)).Distinct().Count() != 1) item.reason = "different screen or lifetime";
            else if (ti.textureType != TextureImporterType.Sprite || (ti.spriteImportMode != SpriteImportMode.Single &&
                AssetDatabase.LoadAllAssetsAtPath(item.path).OfType<Sprite>().Count() != 1) ||
                ti.mipmapEnabled || ti.isReadable || !ti.sRGBTexture || ti.filterMode == FilterMode.Point)
                item.reason = "incompatible import contract";
            else if (item.background || Math.Max(w, h) >= input.maxEdge ||
                (long)w * h > input.maxEdge * input.maxEdge / 2) item.reason = "large or background";
            else if (item.peakWidth == 0 || item.peakHeight == 0) item.reason = "missing display measurement";
            else if (item.solid || Flat(texture)) item.reason = "solid";
            else if (input.complete && ti.spriteImportMode == SpriteImportMode.Single && item.uses.All(x => x.width > 0 && x.height > 0)
                     && ti.spriteBorder == Vector4.zero)
            {
                // Cover both axes at the original aspect ratio. Never infer missing layouts.
                double ratio = Math.Max((double)item.peakWidth / w, (double)item.peakHeight / h);
                int cap = Math.Max(32, Mathf.NextPowerOfTwo((int)Math.Ceiling(ratio * Math.Max(w, h))));
                if (cap < Math.Max(w, h)) item.suggestedMax = cap;
            }
            if (item.reason == null && !string.IsNullOrEmpty(item.owner)) item.reason = "already packed";
        }

        static void Plan(Input input, Report report)
        {
            var items = Paths("t:Texture2D").Where(p => AssetImporter.GetAtPath(p) is TextureImporter)
                .ToDictionary(p => p, p => new Item { path = p, guid = AssetDatabase.AssetPathToGUID(p) });
            report.atlases = AssetDatabase.GetAllAssetPaths().Where(p => p.StartsWith("Assets/") &&
                (p.EndsWith(".spriteatlas") || p.EndsWith(".spriteatlasv2"))).OrderBy(p => p, StringComparer.Ordinal).ToList();
            foreach (string path in report.atlases)
            {
                var atlas = AssetDatabase.LoadAssetAtPath<SpriteAtlas>(path);
                Require(atlas, "Cannot resolve atlas " + path);
                var members = new HashSet<string>(AssetDatabase.GetDependencies(path));
                foreach (var obj in atlas.GetPackables())
                {
                    string p = AssetDatabase.GetAssetPath(obj);
                    if (AssetDatabase.IsValidFolder(p))
                        members.UnionWith(items.Keys.Where(x => x.StartsWith(p + "/", StringComparison.Ordinal)));
                    else members.Add(p);
                }
                foreach (string p in members)
                    if (items.TryGetValue(p, out var item)) item.owner = item.owner == null ? path : item.owner + "|" + path;
            }
            foreach (string p in Paths("t:Material"))
                foreach (string dependency in AssetDatabase.GetDependencies(p, false))
                    if (items.TryGetValue(dependency, out var item)) item.material = true;
            // A serialized factory may mount another prefab at runtime. Trace it without
            // assuming its screen, visibility, pixel scale or load lifetime.
            var roots = input.views.Select(v => v.prefab).Where(p => !string.IsNullOrEmpty(p)).Distinct().ToArray();
            report.reviewPrefabs = roots.SelectMany(p => AssetDatabase.GetDependencies(p, true))
                .Where(p => p.EndsWith(".prefab", StringComparison.OrdinalIgnoreCase)).Except(roots)
                .OrderBy(p => p, StringComparer.Ordinal).ToList();
            foreach (View view in input.views) Bind(view, items);
            foreach (var item in items.Values)
            {
                Classify(input, item);
                report.inventory.Add(item);
            }

            var byScreen = items.Values.SelectMany(t => t.uses.Select(u => (u.screen, u.lifetime, item: t)))
                .GroupBy(u => (u.screen, u.lifetime));
            foreach (var bindings in byScreen)
            {
                var bucket = bindings.Select(u => u.item).Distinct().ToArray();
                var group = new Group { screen = bindings.Key.screen, lifetime = bindings.Key.lifetime };
                var owners = bucket.Where(i => i.owner != null).Select(i => i.owner).Distinct().ToArray();
                group.existing = string.Join("|", owners);
                // Start with size trials and compact controls. Prefer visible art to rare states.
                // Leave a fragmentation reserve for mixed-size rectangles on a full page.
                var candidates = bucket.Where(t => t.reason == null).ToArray();
                bool mixed = candidates.Select(t => (t.width, t.height)).Distinct().Count() > 2;
                long budget = (long)input.maxEdge * input.maxEdge * (mixed ? 100 - input.reservePercent : 100) / 100;
                long area = 0;
                int side = 32;
                foreach (var item in candidates.OrderByDescending(t => t.suggestedMax > 0)
                    .ThenByDescending(t => Math.Max(t.width, t.height) <= input.maxEdge / 4)
                    .ThenByDescending(t => t.uses.Any(u => u.binding.EndsWith(".m_Sprite") || u.active))
                    .ThenByDescending(t => t.uses.Count(u => u.active)).ThenBy(t => t.width * t.height)
                    .ThenBy(t => t.guid, StringComparer.Ordinal))
                {
                    int w = item.width + 2 * input.padding, h = item.height + 2 * input.padding;
                    if (Math.Max(w, h) > input.maxEdge || area + w * h > budget)
                    { item.reason = "outside page budget"; continue; }
                    area += w * h;
                    side = Math.Max(side, Math.Max(w, h));
                    group.members.Add(item.path);
                }
                group.edge = Mathf.NextPowerOfTwo(Math.Max(side, Mathf.CeilToInt(Mathf.Sqrt(area))));
                report.groups.Add(group);
            }
        }
        static void Measure(string folder, Report report)
        {
            if (report.atlases.Count == 0) return;
            SpriteAtlasUtility.PackAllAtlases(EditorUserBuildSettings.activeBuildTarget, false);
            foreach (string path in report.atlases)
            {
                var atlas = AssetDatabase.LoadAssetAtPath<SpriteAtlas>(path);
                var sprites = new Sprite[atlas.spriteCount];
                atlas.GetSprites(sprites);
                try
                {
                    // Build-only packing leaves Sprite.texture bound to the source in the Editor.
                    var preview = typeof(SpriteAtlasExtensions).GetMethod("GetPreviewTextures",
                        BindingFlags.NonPublic | BindingFlags.Public | BindingFlags.Static);
                    Require(preview != null, "Unsupported Editor atlas preview API");
                    var pages = (Texture2D[])preview.Invoke(null, new object[] { atlas });
                    Require(pages != null && (pages.Length > 0 || sprites.Length == 0), "Packing failed " + path);
                    // Resolve each packed binding exactly once, even when the Editor displays
                    // loose source textures. Never infer a page from a sprite name or its dimensions.
                    var bindings = typeof(SpriteAtlasExtensions).Assembly.GetType("UnityEditor.U2D.SpriteEditorExtension");
                    var active = bindings?.GetMethod("GetActiveAtlasTexture",
                        BindingFlags.NonPublic | BindingFlags.Public | BindingFlags.Static);
                    Texture2D BoundPage(Sprite sprite)
                    {
                        if (pages.Length == 1) return pages[0];
                        var page = active?.Invoke(null, new object[] { sprite }) as Texture2D;
                        if (!page || !pages.Contains(page)) page = sprite.texture;
                        Require(page && pages.Contains(page), "Unresolved page for " + path);
                        return page;
                    }
                    var grouped = sprites.ToLookup(BoundPage);
                    foreach (Texture2D t in pages)
                    {
                        var page = grouped[t].ToArray();
                        Require(page.Length > 0, "Missing packed sprites for " + path);
                        Require(t, "Missing packed page for " + path);
                        var pixels = Read(t);
                        string file = $"page-{report.pages.Count:D3}.png";
                        try { File.WriteAllBytes(Path.Combine(folder, file), pixels.EncodeToPNG()); }
                        finally { Object.DestroyImmediate(pixels); }
                        // Rectangular UI packing. Tight packing needs mesh area instead of bounding boxes.
                        float area = page.Sum(s => s.packed && s.packingMode == SpritePackingMode.Tight
                            ? TriangleArea(s, t) : s.rect.width * s.rect.height);
                        float fill = area / ((float)t.width * t.height);
                        report.pages.Add(new Page { atlas = path, preview = file, width = t.width,
                            height = t.height, format = t.format.ToString(), bytes = Bytes(t),
                            sprites = page.Count(), fill = fill,
                            review = fill < .8f ? "Check page limit, padding and co-resident shapes. Document remaining space." : "" });
                    }
                }
                finally { foreach (var sprite in sprites) if (sprite) Object.DestroyImmediate(sprite); }
            }
        }

        static float TriangleArea(Sprite sprite, Texture2D page)
        {
            var uv = sprite.uv;
            var indices = sprite.triangles;
            float area = 0;
            for (int i = 0; i < indices.Length; i += 3)
            {
                var a = uv[indices[i + 1]] - uv[indices[i]];
                var b = uv[indices[i + 2]] - uv[indices[i]];
                area += Math.Abs(a.x * b.y - a.y * b.x) * .5f;
            }
            return area * page.width * page.height;
        }

        static TextureImporterFormat Codec()
        {
            string name = Arg("-atlasFormat", "Automatic");
            Require(Enum.TryParse(name, out TextureImporterFormat format) && format.ToString() == name &&
                Enum.IsDefined(typeof(TextureImporterFormat), format), "Invalid atlas format");
            return format;
        }

        static void Create(Input input, Group group, string platform)
        {
            Require(group.members.Count >= 2 && string.IsNullOrEmpty(group.existing), "Review existing atlas or singleton");
            string path = Arg("-atlasPath");
            bool v2 = EditorSettings.spritePackerMode.ToString().StartsWith("SpriteAtlasV2");
            string suffix = v2 ? ".spriteatlasv2" : ".spriteatlas";
            Require(path != null && Regex.IsMatch(path, @"^Assets/([\w -]+/)*[\w -]+\.spriteatlas(v2)?$") &&
                path.EndsWith(suffix) && AssetDatabase.IsValidFolder(Path.GetDirectoryName(path).Replace('\\', '/')) &&
                !File.Exists(path) && !File.Exists(path + ".meta") && string.IsNullOrEmpty(AssetDatabase.AssetPathToGUID(path)),
                "Use an unused atlas path in an existing Assets folder with suffix " + suffix);
            var packing = new SpriteAtlasPackingSettings { blockOffset = 1, padding = input.padding,
                enableRotation = false, enableTightPacking = false, enableAlphaDilation = true };
            // Keep Unity's initialized encoding and default page settings, including private fields.
            SpriteAtlasTextureSettings Settings(SpriteAtlasTextureSettings current)
            {
                current.filterMode = FilterMode.Bilinear;
                current.generateMipMaps = false;
                current.readable = false;
                current.sRGB = true;
                return current;
            }
            var target = new TextureImporterPlatformSettings { name = platform, overridden = true,
                maxTextureSize = group.edge, format = Codec(), compressionQuality = 100 };
            Object[] sources = group.members.Select(AssetDatabase.LoadAssetAtPath<Texture2D>).ToArray<Object>();
            if (v2)
            {
                var asset = new SpriteAtlasAsset();
                asset.Add(sources);
                SpriteAtlasAsset.Save(asset, path);
                AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceSynchronousImport);
                var importer = (SpriteAtlasImporter)AssetImporter.GetAtPath(path);
                importer.packingSettings = packing;
                importer.textureSettings = Settings(importer.textureSettings);
                importer.SetPlatformSettings(target);
                importer.includeInBuild = true;
                importer.SaveAndReimport();
            }
            else
            {
                var atlas = new SpriteAtlas();
                atlas.SetPackingSettings(packing);
                atlas.SetTextureSettings(Settings(atlas.GetTextureSettings()));
                atlas.SetPlatformSettings(target);
                atlas.SetIncludeInBuild(true);
                atlas.Add(sources);
                AssetDatabase.CreateAsset(atlas, path);
                AssetDatabase.SaveAssetIfDirty(atlas);
            }
        }

        static void Apply(Input input, Report report)
        {
            Require(input.complete, "Confirm coverage of every layout and lifetime before writing");
            string path = Arg("-atlasPath");
            switch (report.action)
            {
                case "resize":
                    Item item = report.inventory.Single(t => t.path == path && t.suggestedMax > 0);
                    Require(int.TryParse(Arg("-atlasMax", item.suggestedMax.ToString()), out int cap)
                        && Mathf.IsPowerOfTwo(cap) && cap >= item.suggestedMax && cap < Math.Max(item.width, item.height),
                        "Choose a smaller cap that still covers all measured uses");
                    var ti = (TextureImporter)AssetImporter.GetAtPath(path);
                    var size = ti.GetPlatformTextureSettings(report.target);
                    size.overridden = true;
                    size.maxTextureSize = cap;
                    ti.SetPlatformTextureSettings(size);
                    ti.SaveAndReimport();
                    var texture = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
                    Require(texture.width >= item.peakWidth && texture.height >= item.peakHeight, "Revert undersized import");
                    break;
                case "create":
                    Require(EditorSettings.spritePackerMode != SpritePackerMode.Disabled, "Check packer mode");
                    Create(input, report.groups.Single(g => g.screen == Arg("-atlasScreen") &&
                        g.lifetime == Arg("-atlasLifetime")), report.target);
                    break;
                case "limit":
                case "format":
                    Require(report.atlases.Contains(path), "Select an existing atlas");
                    var atlas = AssetDatabase.LoadAssetAtPath<SpriteAtlas>(path);
                    var importer = AssetImporter.GetAtPath(path) as SpriteAtlasImporter;
                    var config = importer ? importer.GetPlatformSettings(report.target) : atlas.GetPlatformSettings(report.target);
                    if (report.action == "limit")
                    {
                        Require(int.TryParse(Arg("-atlasMax"), out int limit) && Mathf.IsPowerOfTwo(limit)
                            && limit >= 32 && limit <= 8192 && limit < config.maxTextureSize,
                            "Choose a smaller power-of-two page limit");
                        config.maxTextureSize = limit;
                    }
                    else
                    {
                        Require(Arg("-atlasFormat") != null, "Specify the target format");
                        config.format = Codec();
                    }
                    config.overridden = true;
                    if (importer)
                    {
                        importer.SetPlatformSettings(config);
                        importer.SaveAndReimport();
                    }
                    else
                    {
                        atlas.SetPlatformSettings(config);
                        EditorUtility.SetDirty(atlas);
                        AssetDatabase.SaveAssetIfDirty(atlas);
                    }
                    break;
                default: throw new ArgumentException("Unknown -atlasApply action");
            }
        }

        public static void Run()
        {
            string folder = Arg("-atlasOut");
            Require(!string.IsNullOrEmpty(folder) && Path.IsPathRooted(folder) && !Directory.Exists(folder) &&
                !Path.GetFullPath(folder).StartsWith(Application.dataPath, StringComparison.OrdinalIgnoreCase),
                "Use a fresh absolute -atlasOut outside Assets");
            string source = Arg("-atlasInput");
            Input input = source == null ? new Input() : JsonUtility.FromJson<Input>(File.ReadAllText(source));
            Require(input.maxEdge >= 32 && input.maxEdge <= 8192 && Mathf.IsPowerOfTwo(input.maxEdge)
                && input.reservePercent >= 0 && input.reservePercent <= 25
                && (input.padding == 2 || input.padding == 4 || input.padding == 8), "Check page limit and padding");
            Directory.CreateDirectory(folder);
            var pipeline = UnityEngine.Rendering.GraphicsSettings.currentRenderPipeline;
            Report report = new Report {
                target = BuildPipeline.GetBuildTargetName(EditorUserBuildSettings.activeBuildTarget),
                pipeline = pipeline ? pipeline.name : "Built-in",
                srpBatcher = UnityEngine.Rendering.GraphicsSettings.useScriptableRenderPipelineBatching,
                packer = EditorSettings.spritePackerMode.ToString(), complete = input.complete,
                action = Arg("-atlasApply", "plan")
            };
            if (pipeline)
            {
                using var fields = new SerializedObject(pipeline);
                var setting = fields.FindProperty("m_UseSRPBatcher");
                report.pipelineBatcher = setting == null ? "unknown" : setting.boolValue.ToString();
            }
            Plan(input, report);
            if (report.action != "plan")
            {
                File.WriteAllText(Path.Combine(folder, "before.json"), JsonUtility.ToJson(report, true));
                Apply(input, report);
                report.groups.Clear();
                report.inventory.Clear();
                Plan(input, report);
            }
            Measure(folder, report);
            File.WriteAllText(Path.Combine(folder, "report.json"), JsonUtility.ToJson(report, true));
            Debug.Log($"Atlas {report.action}: {report.inventory.Count} textures, {report.atlases.Count} atlases, {report.pages.Count} pages");
        }
    }
}
