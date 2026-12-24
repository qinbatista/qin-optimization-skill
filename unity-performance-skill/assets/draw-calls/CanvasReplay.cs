#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using NUnit.Framework;
using Unity.Profiling;
using UnityEditor;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using Object = UnityEngine.Object;

namespace Qin.DrawCalls
{
    public sealed partial class DrawCallReplay
    {
        [Serializable]
        private sealed class CanvasReading
        {
            public string role, image, source, originalMode, api, unity, device;
            public int width, height, graphics, images, sourcePages, atlasPages, targets, text, masks;
            public long[] draws, passes, triangles;
            public string[] controls;
        }

        private static GameObject PanelGrid(List<Object> temporary)
        {
            GameObject root = new GameObject("Panel", typeof(RectTransform), typeof(Canvas));
            root.GetComponent<Canvas>().renderMode = RenderMode.ScreenSpaceCamera;
            for (int i = 0; i < 24; i++)
            {
                Texture2D map = new Texture2D(64, 64, TextureFormat.RGBA32, false);
                map.filterMode = FilterMode.Point;
                map.wrapMode = TextureWrapMode.Clamp;
                var tint = Color.HSVToRGB(0.43f + i / 115f, 0.72f, 0.98f);
                for (int y = 0; y < 64; y++)
                for (int x = 0; x < 64; x++)
                {
                    int radius = (x - 32) * (x - 32) + (y - 32) * (y - 32);
                    map.SetPixel(x, y, radius > 925 ? Color.clear : radius < 45 + (i % 6) * 46 ? Color.white : tint);
                }
                map.Apply(false);
                var sprite = Sprite.Create(map, new Rect(0, 0, 64, 64), Vector2.one * .5f, 100, 0, SpriteMeshType.FullRect);
                temporary.Add(sprite);
                temporary.Add(map);
                Image icon = new GameObject("Icon " + i, typeof(RectTransform), typeof(Image)).GetComponent<Image>();
                icon.transform.SetParent(root.transform, false);
                icon.sprite = sprite;
                icon.rectTransform.sizeDelta = Vector2.one * 64;
                icon.rectTransform.anchoredPosition = new Vector2((i % 6 - 2.5f) * 86, (1.5f - i / 6) * 86);
                icon.raycastTarget = i % 3 == 0;
            }
            return root;
        }

        // Frozen preview only. Preserve each rect, border, tint, material, hit target and sibling.
        private static void TrialPage(Image[] images, List<Object> temporary)
        {
            var supported = images.Where(image => image.sprite && !image.sprite.packed
                && image.overrideSprite == image.sprite && image.material == Graphic.defaultGraphicMaterial
                && !image.useSpriteMesh && (image.type == Image.Type.Simple || image.type == Image.Type.Sliced)
                && image.alphaHitTestMinimumThreshold == 0 && !image.sprite.associatedAlphaSplitTexture
                && image.sprite.texture.wrapMode == TextureWrapMode.Clamp);
            foreach (var group in supported.GroupBy(image => image.sprite.texture.filterMode).ToArray())
            {
                var originals = group.Select(image => image.sprite.texture).Distinct().ToArray();
                if (originals.Length < 2 || originals.Any(map => map.width > 1024 || map.height > 1024)) continue;
                int side = Mathf.NextPowerOfTwo(Mathf.CeilToInt(Mathf.Sqrt(originals.Length)) *
                    (originals.Max(map => Mathf.Max(map.width, map.height)) + 8));
                if (side > Mathf.Min(2048, SystemInfo.maxTextureSize)) continue;
                Texture2D atlas = new Texture2D(side, side, TextureFormat.RGBA32, false);
                atlas.filterMode = group.Key;
                atlas.wrapMode = TextureWrapMode.Clamp;
                temporary.Add(atlas);
                Dictionary<Texture2D, Vector2> offsets = new Dictionary<Texture2D, Vector2>();
                int x = 4, y = 4, height = 0;
                var previous = RenderTexture.active;
                foreach (var source in originals)
                {
                    if (x + source.width + 4 > side) { x = 4; y += height + 8; height = 0; }
                    Assert.LessOrEqual(y + source.height + 4, side);
                    var buffer = RenderTexture.GetTemporary(source.width, source.height, 0, RenderTextureFormat.ARGB32,
                        RenderTextureReadWrite.sRGB);
                    try
                    {
                        Graphics.Blit(source, buffer);
                        RenderTexture.active = buffer;
                        atlas.ReadPixels(new Rect(0, 0, source.width, source.height), x, y, false);
                    }
                    finally
                    {
                        RenderTexture.active = previous;
                        RenderTexture.ReleaseTemporary(buffer);
                    }
                    offsets.Add(source, new Vector2(x, y));
                    x += source.width + 8;
                    height = Mathf.Max(height, source.height);
                }
                atlas.Apply(false);
                foreach (var image in group)
                {
                    var old = image.sprite;
                    var rect = old.rect;
                    rect.position += offsets[old.texture];
                    var sprite = Sprite.Create(atlas, rect, old.pivot / rect.size, old.pixelsPerUnit, 0,
                        SpriteMeshType.FullRect, old.border);
                    temporary.Add(sprite);
                    image.sprite = sprite;
                }
            }
        }

        private static IEnumerator Panel(Plan plan, Job job, Scene scene, string folder, ProfilerRecorder[] counters)
        {
            Directory.CreateDirectory(folder);
            List<Object> temporary = new List<Object>();
            Camera camera = new GameObject("UI Camera").AddComponent<Camera>();
            camera.enabled = false;
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(.04f, .08f, .13f);
            camera.orthographic = true;
            camera.allowMSAA = false;
            camera.allowHDR = false;
            var instance = job.fixture ? PanelGrid(temporary) :
                Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(Assets + job.scene));
            var canvases = instance.GetComponentsInChildren<Canvas>(true);
            Assert.AreEqual(1, canvases.Length, "Select a single Canvas prefab");
            var canvas = canvases[0];
            string mode = canvas.renderMode.ToString();
            Assert.AreNotEqual(RenderMode.WorldSpace, canvas.renderMode, "Use the owning scene for a world Canvas");
            canvas.renderMode = RenderMode.ScreenSpaceCamera;
            canvas.worldCamera = camera;
            canvas.planeDistance = 10;
            Canvas.ForceUpdateCanvases();
            yield return null;
            Directory.CreateDirectory(Path.Combine(folder, "audit"));
            WriteInventory(Path.Combine(folder, "audit"), job, scene);
            var graphics = instance.GetComponentsInChildren<Graphic>().Where(g => g.isActiveAndEnabled).ToArray();
            var images = graphics.OfType<Image>().ToArray();
            int pages = images.Where(i => i.sprite).Select(i => i.sprite.texture).Distinct().Count();
            if (!canvas.isActiveAndEnabled || graphics.Length == 0)
            {
                File.WriteAllText(Path.Combine(folder, "skip.txt"), "no-active-graphics");
                yield break;
            }
            try
            {
                for (int state = 0; state < 2; state++)
                {
                    if (state == 1) TrialPage(images, temporary);
                    for (int lens = 0; lens < 2; lens++)
                    {
                        string role = state == 0 ? "current" : "candidate";
                        string key = role + "-" + lens;
                        int w = lens == 0 ? plan.width : plan.height, h = lens == 0 ? plan.height : plan.width;
                        RenderTexture target = new RenderTexture(w, h, 24, RenderTextureFormat.ARGB32);
                        Assert.IsTrue(target.Create());
                        camera.targetTexture = target;
                        try
                        {
                            Canvas.ForceUpdateCanvases();
                            CanvasReading row = new CanvasReading
                            {
                                role = role, image = key + ".png", width = w, height = h, source = job.scene,
                                originalMode = mode, api = SystemInfo.graphicsDeviceType.ToString(),
                                unity = Application.unityVersion, device = SystemInfo.graphicsDeviceName,
                                graphics = graphics.Length, text = graphics.OfType<Text>().Count(), images = images.Length,
                                sourcePages = pages, targets = graphics.Count(g => g.raycastTarget),
                                masks = instance.GetComponentsInChildren<Mask>().Length + instance.GetComponentsInChildren<RectMask2D>().Length,
                                atlasPages = images.Where(i => i.sprite).Select(i => i.sprite.texture).Distinct().Count(),
                                draws = new long[plan.frames], passes = new long[plan.frames], triangles = new long[plan.frames]
                            };
                            for (int i = -plan.warm; i < plan.frames; i++)
                            {
                                camera.Render();
                                yield return null;
                                if (i < 0) continue;
                                row.draws[i] = counters[0].LastValue;
                                row.passes[i] = counters[1].LastValue;
                                row.triangles[i] = counters[2].LastValue;
                            }
                            row.controls = graphics.Select(g => Hierarchy(g.transform) + "|" + g.transform.GetSiblingIndex()
                                + "|" + g.raycastTarget + "|" + g.rectTransform.rect.ToString("F4")
                                + "|" + g.rectTransform.anchoredPosition.ToString("F4")).ToArray();
                            Capture(target, Path.Combine(folder, row.image));
                            File.WriteAllText(Path.Combine(folder, key + ".json"), JsonUtility.ToJson(row));
                            Debug.Log($"CanvasReplay {job.id} {key} pages {row.atlasPages} draws {row.draws.Last()}");
                        }
                        finally
                        {
                            camera.targetTexture = null;
                            target.Release();
                            Object.Destroy(target);
                        }
                    }
                }
            }
            finally
            {
                foreach (var item in temporary) if (item) Object.Destroy(item);
            }
        }
    }
}
#endif
