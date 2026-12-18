using System;
using System.IO;
using UnityEditor;
using UnityEngine;

internal static class DesktopAlignment
{
    // Unity can silently revert to raw color when a desktop block has incomplete edges.
    // Only this disposable copy changes. Preserve the HUD's symmetric quarter trim.
    public static void AlignColorCopies(string folder, string trimTag)
    {
        foreach(var file in Directory.GetFiles(folder,"*.png"))
        {
            var importer = (TextureImporter)AssetImporter.GetAtPath(file);
            if (importer.textureType != TextureImporterType.Default || importer.mipmapEnabled)
                throw new InvalidOperationException("Review new skin settings " + file);
            importer.GetSourceTextureWidthAndHeight(out int w,out int h);
            float ratio=Mathf.Min(1f, (float)importer.maxTextureSize/Mathf.Max(w,h));
            int newW=Mathf.Max(4,Mathf.RoundToInt(w * ratio /4f)*4);
            int newH=Mathf.Max(4,Mathf.RoundToInt(h * ratio /4f)*4);
            if (importer.userData==trimTag)
            {
                newH=Mathf.Max(8,Mathf.FloorToInt(h * ratio / 8f)*8);
                newW=Mathf.RoundToInt((float)newH * w/h/4f)*4;
            }
            else if (Mathf.RoundToInt(w*ratio)%4==0 && Mathf.RoundToInt(h*ratio)%4==0) continue;
            if (newW==w && newH==h) continue;
            if (w < 4 || h < 4 || newW > importer.maxTextureSize || newH > importer.maxTextureSize)
                throw new InvalidOperationException("Unexpected block alignment " + file);
            var tex = new Texture2D(2,2,TextureFormat.RGBA32,false,true);
            var resized = new Texture2D(newW,newH,TextureFormat.RGBA32,false,true);
            try
            {
                if (!tex.LoadImage(File.ReadAllBytes(file))) throw new InvalidOperationException(file);
                tex.wrapMode=TextureWrapMode.Clamp;
                Color32[] pixels = new Color32[newW*newH];
                for (int y=0;y<newH;y++)
                for (int x=0;x<newW;x++)
                    pixels[y*newW+x]=tex.GetPixelBilinear((x+.5f)/newW,(y+.5f)/newH);
                resized.SetPixels32(pixels);
                resized.Apply(false,false);
                File.WriteAllBytes(file,resized.EncodeToPNG());
                Debug.Log($"[Align] {file} {w}x{h} -> {newW}x{newH}");
            }
            finally { UnityEngine.Object.DestroyImmediate(tex);UnityEngine.Object.DestroyImmediate(resized); }
        }
        AssetDatabase.Refresh();
    }
}
