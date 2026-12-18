using System;
using UnityEditor;
using UnityEngine;

// Opt-in importer. The SHA-checked masters and their catalog stay untouched.
internal sealed class QinSkinImport : AssetPostprocessor
{
    public override uint GetVersion() => 1;

    private void OnPostprocessTexture(Texture2D _texture)
    {
        const string folder = "Assets/Resources/Skin/";
        if (!assetPath.StartsWith(folder, StringComparison.Ordinal)) return;
        string tag = assetImporter.userData;
        bool trim = tag == "qin-hud-v1" && assetPath == folder + "hud.png";
        if (!trim && tag != "qin-alpha-v1") return;
        var importer = (TextureImporter)assetImporter;
        if (importer.mipmapEnabled || importer.textureType != TextureImporterType.Default ||
            importer.wrapMode != TextureWrapMode.Clamp || !importer.DoesSourceTextureHaveAlpha()) return;
        int w = _texture.width, h = _texture.height;
        Color32[] pixels = _texture.GetPixels32();
        // Retain a two-texel guard around every visible pixel for filtering and highlights.
        var keep = new bool[pixels.Length];
        for (int y = 0; y < h; ++y)
        for (int x = 0; x < w; ++x)
        {
            int i = y * w + x;
            if (pixels[i].a <= 1) continue;
            keep[i] = true;
            if (pixels[i].a == 255 && x > 0 && y > 0 && x+1 < w && y+1 < h &&
                pixels[i-1].a > 1 && pixels[i+1].a > 1 && pixels[i-w].a > 1 && pixels[i+w].a > 1)
                continue;
            for (int j = Math.Max(0, y-2); j <= Math.Min(h-1, y+2); ++j)
            for (int k = Math.Max(0, x-2); k <= Math.Min(w-1, x+2); ++k)
                keep[j*w+k] = true;
        }
        int cut = trim ? h/4 : 0;
        for (int i = 0; i < pixels.Length; ++i)
        {
            if (!keep[i]) pixels[i] = default;
            else if (i < (cut+1)*w || i >= (h-cut-1)*w) cut = 0;
        }
        if (cut > 0)
        {
            var strip = new Color32[w * (h-2*cut)];
            Array.Copy(pixels, w*cut, strip, 0, strip.Length);
            if (!_texture.Reinitialize(w, h-2*cut, TextureFormat.RGBA32, false))
                throw new InvalidOperationException("HUD import failed");
            pixels = strip;
        }
        _texture.SetPixels32(pixels);
        _texture.Apply(false, false);
        Debug.Log($"[QinImport] {assetPath} {w}x{h} -> {_texture.width}x{_texture.height}");
    }
}
