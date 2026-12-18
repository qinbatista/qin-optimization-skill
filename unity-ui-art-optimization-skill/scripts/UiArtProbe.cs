using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.UI;
using Object = UnityEngine.Object;

// Editor-only. Copy to Assets/<asset_tag>/Editor in the disposable replay project.
public static partial class UiArtProbe
{
    [Serializable]
    private sealed class Layer
    {
        public string file;
        public string type;
        public string repeatAxis;
        public int[] border;
        public string tint;
        public int side;
    }

    [Serializable]
    private sealed class Sample
    {
        public int width, height;
        public string fixtureFormat, format, settings, sourceHash, partHash;
        public int blockWidth, blockHeight;
        public int[] block, size, renderSize;
        public Layer original;
        public Layer[] parts;
    }

    [Serializable]
    private sealed class Group
    {
        public bool frames, aligned, gradients;
        public string planHash;
        public bool keepImports;
        public bool compressParts;
        public Sample[] samples;
    }

    public static void Inspect() => Execute(true);

    public static void Run()
    {
        Execute(false);
    }

    private static string Platform()
    {
        BuildTargetGroup group = BuildPipeline.GetBuildTargetGroup(EditorUserBuildSettings.activeBuildTarget);
        return group switch
        {
            BuildTargetGroup.Standalone => "Standalone",
            BuildTargetGroup.iOS => "iPhone",
            BuildTargetGroup.Android => "Android",
            BuildTargetGroup.WebGL => "WebGL",
            _ => throw new InvalidOperationException("Unsupported frame import platform")
        };
    }

    private static string Digest(string path)
    {
        using System.Security.Cryptography.SHA256 hash = System.Security.Cryptography.SHA256.Create();
        return BitConverter.ToString(hash.ComputeHash(File.ReadAllBytes(path))).Replace("-", "").ToLowerInvariant();
    }

    private static void Execute(bool inspect)
    {
        string root = Environment.GetEnvironmentVariable("UNITY_TASK_RUN");
        string tag = Environment.GetEnvironmentVariable("UNITY_TEST_ASSET_TAG");
        if (Path.GetFullPath("Assets") != Path.Combine(root, "Project", "Assets") || string.IsNullOrEmpty(tag)) throw new InvalidOperationException("Expected the tagged replay project");
        string[] plans = Directory.GetFiles("Assets/" + tag, "probe.json", SearchOption.AllDirectories);
        if (plans.Length == 0) throw new InvalidOperationException("No replay cases");
        foreach (string plan in plans)
        {
            string directory = Path.GetDirectoryName(plan);
            Group group = JsonUtility.FromJson<Group>(File.ReadAllText(plan));
            string output = Directory.CreateDirectory(Path.Combine(root, "results", Path.GetFileName(directory))).FullName;
            string receipt = Path.Combine(output, "complete.sha256");
            File.Delete(receipt);
            File.Delete(Path.Combine(output, "comparison.json"));
            if (inspect) File.Delete(Path.Combine(output, "imports.json"));
            bool reference = !group.frames || group.samples.Any(sample => !string.IsNullOrEmpty(sample.fixtureFormat));
            if (reference && (EditorUserBuildSettings.activeBuildTarget != BuildTarget.WebGL || QualitySettings.activeColorSpace != ColorSpace.Gamma)) throw new InvalidOperationException("Reference replay requires WebGL and Gamma");
            if (inspect && (!group.frames || group.aligned)) throw new InvalidOperationException("Inspect a fresh frame plan");
            if (!inspect && group.frames && !group.aligned) throw new InvalidOperationException("Inspect and align frames before running");
            group.planHash = Digest(plan);
            Dictionary<string, Sprite> sprites = new Dictionary<string, Sprite>();
            foreach (Sample sample in group.samples)
            {
                string path = Path.Combine(directory, sample.original.file);
                if (inspect && !string.IsNullOrEmpty(sample.fixtureFormat)) ImportExample(path, sample.fixtureFormat, sample.original);
                Load(directory, sample.original, sprites, group.keepImports);
                if (group.gradients)
                {
                    Layer line = sample.parts.Single();
                    if (group.frames || string.IsNullOrEmpty(line.repeatAxis) || Digest(path) != sample.sourceHash ||
                        Digest(Path.Combine(directory, line.file)) != sample.partHash)
                        throw new InvalidDataException("Invalid or stale gradient plan");
                }
                if (group.frames)
                {
                    InspectFrame(sample, sprites[sample.original.file], path, inspect);
                    if (inspect) continue;
                    Layer part = sample.parts.Single();
                    if (Digest(Path.Combine(directory, part.file)) != sample.partHash) throw new InvalidDataException("Candidate changed after alignment");
                    Load(directory, part, sprites, false, false, path);
                    Sprite candidate = sprites[part.file];
                    Texture2D texture = candidate.texture;
                    if (texture.graphicsFormat.ToString() != sample.format || texture.filterMode != sprites[sample.original.file].texture.filterMode) throw new InvalidDataException("Candidate format or filtering differs from the source");
                    if (texture.width != sample.size[0] || texture.height != sample.size[1] || candidate.border != Border(part)) throw new InvalidDataException("Import changed the candidate size or border");
                }
                else
                {
                    foreach (Layer layer in sample.parts) Load(directory, layer, sprites, false, group.compressParts);
                    if (group.gradients)
                    {
                        Layer line = sample.parts.Single();
                        Texture2D texture = sprites[line.file].texture;
                        if (line.repeatAxis == "U" ? texture.height != sample.height : texture.width != sample.width)
                            throw new InvalidDataException("Unity resized the gradient axis");
                    }
                }
            }

            if (inspect)
            {
                File.WriteAllText(Path.Combine(output, "imports.json"), JsonUtility.ToJson(group, true));
                continue;
            }

            Build(output, "before", group.samples.Select(sample => sample.original), sprites);
            Build(output, "after", group.samples.SelectMany(sample => sample.parts), sprites);
            for (int i = 0; i < group.samples.Length; i++)
            {
                Sample sample = group.samples[i];
                bool matrix = group.frames || group.gradients;
                int[] scales = matrix ? new[] { 50, 75, 100, 125 } : new[] { 100 };
                foreach (int zoom in scales)
                {
                    foreach (bool light in matrix ? new[] { false, true } : new[] { false })
                    {
                        string surface = light ? "light" : "dark";
                        string prefix = Path.Combine(output, matrix ? $"{i}-{zoom}-{surface}-" : $"{i}-");
                        Capture(prefix + "before", sample, new[] { sample.original }, sprites, zoom, light);
                        Capture(prefix + "after", sample, sample.parts, sprites, zoom, light);
                        if (group.keepImports || group.gradients) CaptureSource(prefix + "source", sample, directory, zoom, light);
                    }
                }
            }
            File.WriteAllText(receipt, group.planHash);
        }
    }

    private static void ImportExample(string path, string format, Layer original)
    {
        TextureImporter importer = (TextureImporter)AssetImporter.GetAtPath(path);
        importer.textureType = TextureImporterType.Sprite;
        importer.spriteImportMode = SpriteImportMode.Single;
        importer.spritePixelsPerUnit = 100;
        importer.spriteBorder = Border(original);
        importer.npotScale = TextureImporterNPOTScale.None;
        importer.mipmapEnabled = false;
        importer.alphaIsTransparency = true;
        importer.filterMode = FilterMode.Bilinear;
        TextureImporterPlatformSettings settings = importer.GetPlatformTextureSettings("WebGL");
        settings.overridden = true;
        settings.format = Enum.Parse<TextureImporterFormat>(format);
        importer.SetPlatformTextureSettings(settings);
        importer.SaveAndReimport();
    }

    private static void InspectFrame(Sample sample, Sprite sprite, string path, bool inspect)
    {
        Texture2D texture = sprite.texture;
        if (sample.original.type == "Sliced" && sprite.border != Border(sample.original))
            throw new InvalidDataException($"Expected the original Sprite border on {path}");
        if (texture.width != sample.width || texture.height != sample.height || sprite.pixelsPerUnit != 100) throw new InvalidDataException($"Keep original. Replay needs 1:1 pixels and 100 PPU for {path}");
        TextureImporter importer = (TextureImporter)AssetImporter.GetAtPath(path);
        TextureImporterPlatformSettings platform = importer.GetPlatformTextureSettings(Platform());
        string settings = $"{EditorUserBuildSettings.activeBuildTarget}/{QualitySettings.activeColorSpace}/{texture.filterMode}/{importer.sRGBTexture}/{importer.alphaIsTransparency}/{importer.compressionQuality}/{platform.compressionQuality}";
        GraphicsFormat format = texture.graphicsFormat;
        int width = (int)GraphicsFormatUtility.GetBlockWidth(format);
        int height = (int)GraphicsFormatUtility.GetBlockHeight(format);
        if (width < 1 || height < 1 || format == GraphicsFormat.None) throw new InvalidDataException("Unknown format footprint");
        if (inspect)
        {
            sample.format = format.ToString();
            sample.settings = settings;
            sample.blockWidth = width;
            sample.blockHeight = height;
            sample.sourceHash = Digest(path);
        }
        else if (sample.format != format.ToString() || sample.settings != settings || sample.block[0] != width || sample.block[1] != height || sample.sourceHash != Digest(path))
        {
            throw new InvalidDataException("Original import changed after inspection");
        }
    }

    private static Vector4 Border(Layer layer) => new Vector4(layer.border[0], layer.border[1], layer.border[2], layer.border[3]);

    private static void Load(string directory, Layer layer, Dictionary<string, Sprite> sprites, bool keep, bool compress = false, string original = null)
    {
        if (sprites.ContainsKey(layer.file)) return;
        string path = Path.Combine(directory, layer.file);
        if (!keep)
        {
            TextureImporter importer = (TextureImporter)AssetImporter.GetAtPath(path);
            importer.textureType = TextureImporterType.Sprite;
            importer.spriteImportMode = SpriteImportMode.Single;
            TextureImporterSettings settings = new TextureImporterSettings();
            importer.ReadTextureSettings(settings);
            settings.spriteMeshType = SpriteMeshType.FullRect;
            importer.SetTextureSettings(settings);
            importer.spritePixelsPerUnit = 100;
            importer.spriteBorder = Border(layer);
            importer.npotScale = TextureImporterNPOTScale.None;
            importer.mipmapEnabled = false;
            importer.alphaIsTransparency = false;
            importer.textureCompression = TextureImporterCompression.Uncompressed;
            importer.wrapMode = layer.type == "Tiled" ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
            if (!string.IsNullOrEmpty(layer.repeatAxis))
            {
                if (layer.type != "Simple" || (layer.repeatAxis != "U" && layer.repeatAxis != "V"))
                    throw new InvalidDataException("A line needs a Simple Image and one repeat axis");
                importer.wrapModeU = layer.repeatAxis == "U" ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
                importer.wrapModeV = layer.repeatAxis == "V" ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
            }
            importer.filterMode = FilterMode.Bilinear;
            if (original != null)
            {
                TextureImporter source = (TextureImporter)AssetImporter.GetAtPath(original);
                importer.sRGBTexture = source.sRGBTexture;
                importer.alphaIsTransparency = source.alphaIsTransparency;
                importer.filterMode = source.filterMode;
                importer.SetPlatformTextureSettings(source.GetDefaultPlatformTextureSettings());
                TextureImporterPlatformSettings platform = source.GetPlatformTextureSettings(Platform());
                if (platform.overridden) importer.SetPlatformTextureSettings(platform);
            }
            else if (compress)
            {
                TextureImporterPlatformSettings web = importer.GetPlatformTextureSettings("WebGL");
                web.overridden = true;
                web.format = TextureImporterFormat.ASTC_4x4;
                web.compressionQuality = 100;
                importer.SetPlatformTextureSettings(web);
            }
            importer.SaveAndReimport();
        }

        Sprite sprite = AssetDatabase.LoadAllAssetsAtPath(path).OfType<Sprite>().Single();
        Texture2D texture = sprite.texture;
        if ((!keep && sprite.pixelsPerUnit != 100) || sprite.rect != new Rect(0, 0, texture.width, texture.height) || texture.mipmapCount != 1) throw new InvalidDataException($"{path} {sprite.rect} {texture.width}x{texture.height} ppu={sprite.pixelsPerUnit} mips={texture.mipmapCount}");
        if (!string.IsNullOrEmpty(layer.repeatAxis))
        {
            bool column = layer.repeatAxis == "U";
            if ((column ? texture.width : texture.height) != 1 ||
                (column ? texture.height : texture.width) <= 1 ||
                (column ? texture.wrapModeU : texture.wrapModeV) != TextureWrapMode.Repeat ||
                (column ? texture.wrapModeV : texture.wrapModeU) != TextureWrapMode.Clamp)
                throw new InvalidDataException("Gradient line dimensions or axis wrapping changed");
        }
        uint bytes = GraphicsFormatUtility.ComputeMipmapSize(texture.width, texture.height, texture.graphicsFormat);
        Debug.Log($"UI_ART {path} {texture.width}x{texture.height} {texture.graphicsFormat} level0={bytes} ppu={sprite.pixelsPerUnit} border={sprite.border}");
        sprites.Add(layer.file, sprite);
    }

    private static void Build(string output, string label, IEnumerable<Layer> layers, Dictionary<string, Sprite> sprites)
    {
        string folder = Directory.CreateDirectory(Path.Combine(output, label)).FullName;
        string[] paths = layers.Select(layer => AssetDatabase.GetAssetPath(sprites[layer.file])).Distinct().OrderBy(path => path).ToArray();
        AssetBundleBuild group = new AssetBundleBuild { assetBundleName = "art", assetNames = paths };
        BuildAssetBundleOptions options = BuildAssetBundleOptions.ChunkBasedCompression | BuildAssetBundleOptions.ForceRebuildAssetBundle | BuildAssetBundleOptions.StrictMode;
        if (BuildPipeline.BuildAssetBundles(folder, new[] { group }, options, EditorUserBuildSettings.activeBuildTarget) == null) throw new InvalidDataException(folder);
        long bytes = new FileInfo(Path.Combine(folder, "art")).Length;
        Debug.Log($"UI_ART {folder} count={paths.Length} bundle={bytes}");
    }

    private static void CaptureSource(string name, Sample sample, string directory, int zoom, bool light)
    {
        Texture2D texture = new Texture2D(2, 2, TextureFormat.RGBA32, false);
        if (!texture.LoadImage(File.ReadAllBytes(Path.Combine(directory, sample.original.file)))) throw new InvalidDataException(sample.original.file);
        texture.wrapMode = TextureWrapMode.Clamp;
        Sprite sprite = Sprite.Create(texture, new Rect(0, 0, texture.width, texture.height), Vector2.one / 2, 100, 0, SpriteMeshType.FullRect, Border(sample.original));
        Capture(name, sample, new[] { sample.original }, new Dictionary<string, Sprite> { [sample.original.file] = sprite }, zoom, light);
        Object.DestroyImmediate(sprite);
        Object.DestroyImmediate(texture);
    }

    private static int Capture(string name, Sample sample, Layer[] layers, Dictionary<string, Sprite> sprites, int zoom, bool light, bool surround = false)
    {
        GameObject host = new GameObject("Probe", typeof(RectTransform), typeof(Canvas)) { layer = 31 };
        Camera camera = new GameObject("Probe camera").AddComponent<Camera>();
        float scale = zoom / 100f;
        int padding = zoom == 100 && !surround ? 0 : 16;
        int width = Mathf.CeilToInt(sample.width * scale) + padding;
        int height = Mathf.CeilToInt(sample.height * scale) + padding;
        RenderTexture target = new RenderTexture(width, height, 24);
        RenderTexture previous = RenderTexture.active;
        Texture2D capture = new Texture2D(width, height, TextureFormat.RGBA32, false);
        try
        {
            camera.enabled = false;
            camera.orthographic = true;
            camera.transform.position = Vector3.back * 10;
            camera.orthographicSize = height / 2f;
            camera.targetTexture = target;
            camera.cullingMask = 1 << 31;
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = light ? new Color32(245, 238, 222, 255) : new Color32(24, 31, 48, 255);
            Canvas canvas = host.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.WorldSpace;
            canvas.referencePixelsPerUnit = 100;
            canvas.worldCamera = camera;
            Vector2 size = new Vector2(sample.width, sample.height);
            ((RectTransform)host.transform).sizeDelta = size;
            host.transform.localScale = new Vector3(scale, scale, 1);
            foreach (Layer layer in layers)
            {
                GameObject item = new GameObject(layer.file, typeof(RectTransform), typeof(Image)) { layer = 31 };
                Image image = item.GetComponent<Image>();
                image.rectTransform.SetParent(host.transform, false);
                image.rectTransform.sizeDelta = layer.side > 0 ? Vector2.one * layer.side : size;
                image.sprite = sprites[layer.file];
                image.type = Enum.Parse<Image.Type>(layer.type);
                if (!ColorUtility.TryParseHtmlString(layer.tint, out Color tint)) throw new InvalidDataException(layer.tint);
                image.color = tint;
                image.raycastTarget = false;
            }

            Canvas.ForceUpdateCanvases();
            camera.Render();
            int vertices = 0;
            foreach (Image image in host.GetComponentsInChildren<Image>())
            {
                Mesh mesh = image.canvasRenderer.GetMesh();
                if (!mesh || mesh.vertexCount == 0 || image.material.shader.name != "UI/Default") throw new InvalidOperationException(image.name);
                if (!surround && image.type == Image.Type.Sliced)
                {
                    Vector4 cuts = image.sprite.border;
                    int columns = 1 + (cuts.x > 0 ? 1 : 0) + (cuts.z > 0 ? 1 : 0);
                    int rows = 1 + (cuts.y > 0 ? 1 : 0) + (cuts.w > 0 ? 1 : 0);
                    if (mesh.vertexCount != 4 * columns * rows)
                        throw new InvalidDataException($"Expected {columns} by {rows} sliced quads");
                }
                if (!string.IsNullOrEmpty(layers.First(l => l.file == image.name).repeatAxis) && mesh.vertexCount != 4)
                    throw new InvalidDataException("Gradient generated extra geometry");
                vertices += mesh.vertexCount;
            }
            RenderTexture.active = target;
            capture.ReadPixels(new Rect(0, 0, width, height), 0, 0);
            capture.Apply();
            File.WriteAllBytes(name + ".png", capture.EncodeToPNG());
            Debug.Log($"UI_ART {name} layers={layers.Length} vertices={vertices}");
            return vertices;
        }
        finally
        {
            RenderTexture.active = previous;
            camera.targetTexture = null;
            Object.DestroyImmediate(capture);
            Object.DestroyImmediate(target);
            Object.DestroyImmediate(host);
            Object.DestroyImmediate(camera.gameObject);
        }
    }
}
