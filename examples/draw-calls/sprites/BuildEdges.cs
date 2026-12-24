using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;

// A separate sampler test. All three panels use identical generated, opaque pixels.
public static class BuildEdges
{
    static Sprite Panel(string name)
    {
        string path = $"Assets/{name}.png";
        var tex = new Texture2D(40, 20, TextureFormat.RGBA32, false);
        for (int y = 0; y < tex.height; y++)
        for (int x = 0; x < tex.width; x++)
        {
            int border = Mathf.Min(Mathf.Min(x, 39 - x), Mathf.Min(y, 19 - y));
            bool wave = y < 9 + Mathf.Sin(x * .4f) * 2;
            tex.SetPixel(x, y, border == 0 ? new Color32(255, 209, 132, 255) :
                border == 1 ? new Color32(25, 47, 79, 255) :
                wave ? new Color32(36, 116, 155, 255) : new Color32(98, 222, 205, 255));
        }
        File.WriteAllBytes(path, tex.EncodeToPNG());
        Object.DestroyImmediate(tex);
        AssetDatabase.ImportAsset(path);
        var ti = (TextureImporter)AssetImporter.GetAtPath(path);
        ti.textureType = TextureImporterType.Sprite;
        ti.spriteImportMode = SpriteImportMode.Single;
        ti.filterMode = FilterMode.Bilinear;
        ti.wrapMode = TextureWrapMode.Clamp;
        ti.mipmapEnabled = false;
        ti.npotScale = TextureImporterNPOTScale.None;
        ti.SetPlatformTextureSettings(new TextureImporterPlatformSettings { name = "WebGL",
            overridden = true, maxTextureSize = 128, format = TextureImporterFormat.RGBA32 });
        ti.SaveAndReimport();
        return AssetDatabase.LoadAssetAtPath<Sprite>(path);
    }

    public static void Generate()
    {
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var camera = new GameObject("Background", typeof(Camera)).GetComponent<Camera>();
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color32(17, 26, 48, 255);
        var canvas = new GameObject("Edges", typeof(Canvas)).GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        var loose = Panel("Loose");
        var packed = Panel("Packed");
        for (int x = 0; x < 3; x++)
        {
            var image = new GameObject("Panel", typeof(Image)).GetComponent<Image>();
            image.transform.SetParent(canvas.transform, false);
            image.sprite = x == 0 ? loose : packed;
            image.rectTransform.anchoredPosition = new Vector2(400 * (x - 1), 0);
            image.rectTransform.sizeDelta = new Vector2(320, 160);
            if (x == 2) image.gameObject.AddComponent<AtlasBorder>();
        }
        // Render the same page twice to exercise padding on adjacent images.
        var second = new GameObject("Second", typeof(Image)).GetComponent<Image>();
        second.transform.SetParent(canvas.transform, false);
        second.sprite = Panel("Second");
        second.rectTransform.sizeDelta = new Vector2(40, 20);
        second.rectTransform.anchoredPosition = new Vector2(0, -160);
        EditorSceneManager.SaveScene(scene, "Assets/Board.unity");
    }
}
