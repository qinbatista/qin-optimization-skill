using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public static class BuildBoard
{
    const string Scene = "Assets/Board.unity";
    const string Prefab = "Assets/Board.prefab";

    // Analytic enamel badges. Each silhouette is generated at its own import resolution.
    static Sprite Make(string name, int width, int height, int index, bool repeat = false)
    {
        var t = new Texture2D(width, height, TextureFormat.RGBA32, false);
        var color = Color.HSVToRGB((.06f + (index % 4) * .19f + (index / 4) * .04f) % 1, .76f, .96f);
        Color ink = new Color32(16, 26, 51, 255);
        Color cream = new Color32(255, 247, 208, 255);
        for (int y = 0; y < height; y++)
        for (int x = 0; x < width; x++)
        {
            float u = (2f * x + 1) / width - 1, v = (2f * y + 1) / height - 1;
            float r = Mathf.Sqrt(u*u + v*v), angle = Mathf.Atan2(u, v);
            float wave = Mathf.Cos((3 + index / 4) * angle);
            float edge = .44f + .15f * wave;
            Color c = r > .99f ? Color.clear : r > .92f ? ink :
                r > .86f ? cream : r > .78f ? color * .65f :
                r > edge ? Color.Lerp(color, cream, .19f * (1 + v)) :
                r > edge - .08f ? ink : r < .13f ? color : cream;
            if (r <= .99f)
            {
                c.a = Mathf.Clamp01((.99f - r) * 18);
                float light = Mathf.Clamp01(1 - 3 * Mathf.Sqrt((u+.36f)*(u+.36f) + (v-.44f)*(v-.44f)));
                c = Color.Lerp(c, Color.white, .35f * light);
            }
            t.SetPixel(x, y, index < 0 ? Color.white : c);
        }
        string path = $"Assets/{name}.png";
        File.WriteAllBytes(path, t.EncodeToPNG());
        UnityEngine.Object.DestroyImmediate(t);
        AssetDatabase.ImportAsset(path);
        var ti = (TextureImporter)AssetImporter.GetAtPath(path);
        ti.textureType = TextureImporterType.Sprite;
        ti.spriteImportMode = SpriteImportMode.Single;
        var settings = new TextureImporterSettings();
        ti.ReadTextureSettings(settings);
        settings.spriteMeshType = SpriteMeshType.FullRect;
        ti.SetTextureSettings(settings);
        ti.filterMode = FilterMode.Bilinear;
        ti.wrapMode = repeat ? TextureWrapMode.Repeat : TextureWrapMode.Clamp;
        ti.mipmapEnabled = false;
        ti.npotScale = TextureImporterNPOTScale.None;
        ti.SetPlatformTextureSettings(new TextureImporterPlatformSettings { name = "WebGL",
            overridden = true, maxTextureSize = 256, format = TextureImporterFormat.ASTC_4x4, compressionQuality = 100 });
        ti.SaveAndReimport();
        return AssetDatabase.LoadAssetAtPath<Sprite>(path);
    }

    static Image Add(Transform parent, Sprite sprite, Vector2 position)
    {
        var go = new GameObject(sprite.name, typeof(RectTransform), typeof(Image));
        go.transform.SetParent(parent, false);
        var image = go.GetComponent<Image>();
        image.sprite = sprite;
        image.rectTransform.anchoredPosition = position;
        image.rectTransform.sizeDelta = Vector2.one * 60;
        return image;
    }

    public static void Generate()
    {
        if (File.Exists(Scene) || File.Exists(Prefab)) throw new InvalidOperationException("Use an empty fixture");
        EditorSettings.spritePackerMode = SpritePackerMode.SpriteAtlasV2;
        PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Gzip;
        PlayerSettings.WebGL.decompressionFallback = false;
        PlayerSettings.defaultWebScreenWidth = 1280;
        PlayerSettings.defaultWebScreenHeight = 720;
        EditorUserBuildSettings.webGLBuildSubtarget = WebGLTextureSubtarget.ASTC;
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var camera = new GameObject("Backdrop", typeof(Camera)).GetComponent<Camera>();
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color32(17, 26, 48, 255);
        new GameObject("Input", typeof(EventSystem), typeof(StandaloneInputModule));
        var root = new GameObject("Board", typeof(Canvas), typeof(GraphicRaycaster), typeof(BadgeBoard));
        root.GetComponent<Canvas>().renderMode = RenderMode.ScreenSpaceOverlay;
        var badges = new Sprite[15];
        for (int i = 0; i < 15; ++i)
        {
            int edge = i == 0 ? 240 : 60;
            badges[i] = Make($"Badge{i:D2}", edge, edge, i);
        }
        for (int y = 0; y < 8; ++y)
        for (int x = 0; x < 15; ++x)
        {
            var image = Add(root.transform, badges[(x + 5*y) % 15], new Vector2((x - 7f) * 76, (3.5f - y) * 72));
            image.gameObject.AddComponent<Button>().transition = Selectable.Transition.None;
        }
        PrefabUtility.SaveAsPrefabAssetAndConnect(root, Prefab, InteractionMode.AutomatedAction);
        EditorSceneManager.SaveScene(scene, Scene);

        // Editor-only negative controls. Keep the player workload constant.
        var test = new GameObject("Controls", typeof(RectTransform));
        Add(test.transform, Make("Hairline", 1, 56, 1), Vector2.zero);
        Add(test.transform, Make("Tile", 48, 48, 2, true), Vector2.zero).type = Image.Type.Tiled;
        Add(test.transform, Make("Solid", 32, 32, -1), Vector2.zero);
        var shared = Make("Shared", 48, 48, 0);
        Add(test.transform, shared, Vector2.zero);
        var material = new Material(Shader.Find("UI/Default")) { mainTexture = shared.texture };
        AssetDatabase.CreateAsset(material, "Assets/Shared.mat");
        PrefabUtility.SaveAsPrefabAsset(test, "Assets/Controls.prefab");
        UnityEngine.Object.DestroyImmediate(test);
        var other = new GameObject("Archive", typeof(RectTransform));
        Add(other.transform, Make("Other", 58, 58, 5), Vector2.zero);
        PrefabUtility.SaveAsPrefabAsset(other, "Assets/Archive.prefab");
        UnityEngine.Object.DestroyImmediate(other);
        AssetDatabase.SaveAssets();
    }

    public static void Build()
    {
        var output = Environment.GetEnvironmentVariable("BOARD_OUT");
        if (!Path.IsPathRooted(output) || Directory.Exists(output)) throw new ArgumentException("Use a fresh BOARD_OUT");
        var result = BuildPipeline.BuildPlayer(new[] { Scene }, output, BuildTarget.WebGL, BuildOptions.None);
        if (result.summary.result != BuildResult.Succeeded || result.summary.totalErrors != 0)
            throw new Exception("Check player log");
    }
}
