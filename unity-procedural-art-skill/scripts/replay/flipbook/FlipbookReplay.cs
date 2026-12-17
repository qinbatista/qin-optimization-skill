using System;
using System.IO;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

public static class FlipbookReplay
{
    private const int Side = 128;
    private const int Count = 16;
    private static string Folder => "Assets/" + Environment.GetEnvironmentVariable("UNITY_TEST_ASSET_TAG");

    [Serializable]
    private sealed class Take
    {
        public string schema = "qin-procedural-capture/1", subject, camera;
        public string editor = Application.unityVersion, api = SystemInfo.graphicsDeviceType.ToString();
        public string platform = EditorUserBuildSettings.activeBuildTarget.ToString();
        public string colorSpace = QualitySettings.activeColorSpace.ToString();
        public string backdrop, source, revision;
        public int width = Side, height = Side, fps = 30, frames = 65;
        public int loopStart = 0, loopFrames = 32, stopFrame = 64;
    }

    // Author the reference independently on the CPU. The alternative never loads the sheet.
    private static Texture2D MakeSheet()
    {
        Color32[] pixels = new Color32[Side * Side * Count];
        for (int frame = 0; frame < Count; frame++)
        {
            int radius = 14 + frame * 6;
            for (int y = 0; y < Side; y++)
            for (int x = 0; x < Side; x++)
            {
                int dx = x * 2 - 127, dy = y * 2 - 127;
                int gap = Math.Abs(dx * dx + dy * dy - radius * radius);
                int alpha = Mathf.Clamp(255 - gap / 8, 0, 255 - 12 * frame);
                int index = (frame / 4 * Side + y) * Side * 4 + frame % 4 * Side + x;
                pixels[index] = new Color32(64, 217, 255, (byte)alpha);
            }
        }
        Texture2D sheet = new Texture2D(Side * 4, Side * 4, TextureFormat.RGBA32, false);
        sheet.SetPixels32(pixels);
        sheet.Apply(false);
        return ImportSheet(sheet, "Ripple");
    }

    private static Texture2D ImportSheet(Texture2D sheet, string name)
    {
        string path = Folder + "/" + name + ".png";
        File.WriteAllBytes(path, sheet.EncodeToPNG());
        Object.DestroyImmediate(sheet);
        AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceSynchronousImport);
        var importer = (TextureImporter)AssetImporter.GetAtPath(path);
        importer.textureCompression = TextureImporterCompression.Uncompressed;
        importer.mipmapEnabled = false;
        importer.filterMode = FilterMode.Point;
        importer.SaveAndReimport();
        return AssetDatabase.LoadAssetAtPath<Texture2D>(path);
    }

    private static Material Create(string name, string shaderName, Texture2D sheet = null)
    {
        var shader = AssetDatabase.LoadAssetAtPath<Shader>(Folder + "/" + shaderName + ".shader");
        if (shader == null || !shader.isSupported || ShaderUtil.ShaderHasError(shader))
            throw new InvalidOperationException(name);
        Material material = new Material(shader);
        if (sheet != null) material.mainTexture = sheet;
        AssetDatabase.CreateAsset(material, Folder + "/" + name + ".mat");
        return material;
    }

    private static void Save(RenderTexture target, Texture2D readback, string path)
    {
        RenderTexture.active = target;
        readback.ReadPixels(new Rect(0, 0, Side, Side), 0, 0);
        readback.Apply(false);
        File.WriteAllBytes(path, readback.EncodeToPNG());
    }

    private static void Record(string root, Material material, string variant, bool light, string subject = "Ripple")
    {
        string backdrop = light ? "light" : "dark";
        string directory = Directory.CreateDirectory(Path.Combine(root, variant, backdrop)).FullName;
        Take take = new Take
        {
            subject = subject, camera = "Blit 1:1",
            source = variant, backdrop = backdrop,
            revision = AssetDatabase.GetAssetDependencyHash(AssetDatabase.GetAssetPath(material)).ToString()
        };
        var background = light ? new Color32(218, 211, 188, 255) : new Color32(13, 24, 41, 255);
        var prior = RenderTexture.active;
        var target = RenderTexture.GetTemporary(Side, Side, 0, RenderTextureFormat.ARGB32);
        Texture2D pixels = new Texture2D(Side, Side, TextureFormat.RGBA32, false);
        try
        {
            material.SetColor("_Backdrop", background);
            for (int tick = -1; tick < take.frames; tick++)
            {
                if (tick < 0 || tick >= take.stopFrame)
                {
                    RenderTexture.active = target;
                    GL.Clear(false, true, background);
                }
                else
                {
                    int frame = tick / 2 % Count;
                    if (variant == "sparse") frame -= frame % 2;
                    material.SetFloat("_Frame", frame);
                    Graphics.Blit(variant == "math" ? null : material.mainTexture, target, material);
                }
                Save(target, pixels, Path.Combine(directory, tick < 0 ? "empty.png" : $"{tick:D4}.png"));
            }
            File.WriteAllText(Path.Combine(directory, "take.json"), JsonUtility.ToJson(take, true));
        }
        finally
        {
            RenderTexture.active = prior;
            RenderTexture.ReleaseTemporary(target);
            Object.DestroyImmediate(pixels);
        }
    }

    private static void Measure(string root, Material material, string name)
    {
        string output = Directory.CreateDirectory(Path.Combine(root, name, "bundles")).FullName;
        AssetBundleBuild art = new AssetBundleBuild
        {
            assetBundleName = "art", assetNames = new[] { AssetDatabase.GetAssetPath(material) }
        };
        var report = BuildPipeline.BuildAssetBundles(output, new[] { art },
            BuildAssetBundleOptions.ChunkBasedCompression | BuildAssetBundleOptions.ForceRebuildAssetBundle, EditorUserBuildSettings.activeBuildTarget);
        if (report == null) throw new InvalidOperationException("Bundle failed");
        Debug.Log($"FLIPBOOK {name} {new FileInfo(Path.Combine(output, "art")).Length} bytes");
    }

    private static string Prepare(string example)
    {
        string run = Environment.GetEnvironmentVariable("UNITY_TASK_RUN");
        string tag = Environment.GetEnvironmentVariable("UNITY_TEST_ASSET_TAG");
        if (string.IsNullOrEmpty(run) || string.IsNullOrEmpty(tag) ||
            Path.GetRelativePath(Path.Combine(run, "Project", "Assets"), Application.dataPath) != "." ||
            !File.Exists(Folder + "/Editor/FlipbookReplay.cs"))
            throw new InvalidOperationException("Use the tagged disposable project.");
        string output = Path.Combine(run, example);
        if (Directory.Exists(output) || Directory.GetFiles(Folder, "*.png").Length > 0 ||
            Directory.GetFiles(Folder, "*.mat").Length > 0)
            throw new InvalidOperationException("Use fresh inputs and output.");
        return output;
    }

    public static void RunRipple()
    {
        string output = Prepare("ripples");
        var original = Create("Sheet", "RippleSheet", MakeSheet());
        var candidate = Create("Math", "RippleMath");
        foreach (bool light in new[] { false, true })
        {
            Record(output, original, "sheet", light);
            Record(output, candidate, "math", light);
            Record(output, original, "sparse", light);
        }
        Measure(output, original, "sheet");
        Measure(output, candidate, "math");
    }

    private static Texture2D CrystalSheet(string views, int first, int count, string name)
    {
        Texture2D sheet = new Texture2D(Side * 4, Side * (count / 4), TextureFormat.RGBA32, false);
        Texture2D view = new Texture2D(Side, Side, TextureFormat.RGBA32, false);
        for (int i = 0; i < count; i++)
        {
            string file = Path.Combine(views, $"{first + i:D2}.png");
            if (!view.LoadImage(File.ReadAllBytes(file)) || view.width != Side || view.height != Side)
                throw new InvalidOperationException(file);
            sheet.SetPixels32(i % 4 * Side, i / 4 * Side, Side, Side, view.GetPixels32());
        }
        Object.DestroyImmediate(view);
        sheet.Apply(false);
        return ImportSheet(sheet, name);
    }

    public static void RunCrystal()
    {
        string output = Prepare("crystals");
        string views = Path.Combine(Environment.GetEnvironmentVariable("UNITY_TASK_RUN"), "crystal-views");
        var original = Create("Full", "Crystal", CrystalSheet(views, 0, Count, "Full"));
        var candidate = Create("Keys", "Crystal", CrystalSheet(views, Count, Count / 2, "Keys"));
        foreach (bool light in new[] { false, true })
        {
            Record(output, original, "full", light, "Crystal");
            Record(output, candidate, "keys", light, "Crystal");
        }
        Measure(output, original, "full");
        Measure(output, candidate, "keys");
    }
}
