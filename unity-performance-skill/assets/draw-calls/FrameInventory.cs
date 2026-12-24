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
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using Object = UnityEngine.Object;

namespace Qin.DrawCalls
{
    public sealed partial class DrawCallReplay
    {
        // A renderer, submesh, material, camera or asset is not itself a draw count.
        [Serializable]
        private sealed class Entry
        {
            public string path, kind, group, mesh, texture, shader, settings;
            public bool enabled, batchable;
            public int slots, submeshes, vertices, liveParticles, layer;
            public string[] materials, textures;
        }

        [Serializable]
        private sealed class Inventory
        {
            public string source;
            public Entry[] entries;
        }

        [Serializable]
        private sealed class Exclusion
        {
            public string group;
            public int owners;
            public long[] draws, passes, triangles;
        }

        [Serializable]
        private sealed class Isolation
        {
            public Exclusion[] samples;
        }

        private static string Relative(string path) =>
            path.StartsWith(Assets, StringComparison.Ordinal) ? path.Substring(Assets.Length) : path;

        private static string Identity(Object item)
        {
            if (!item) return "";
            string path = Relative(AssetDatabase.GetAssetPath(item));
            return (path.Length == 0 ? "(runtime)" : path) + "#" + item.name;
        }

        private static IEnumerable<Texture> Maps(Material material)
        {
            if (!material || !material.shader) yield break;
            foreach (var name in material.GetTexturePropertyNames())
            {
                var texture = material.GetTexture(name);
                if (texture) yield return texture;
            }
        }

        private static string Group(Renderer renderer)
        {
            if (renderer is ParticleSystemRenderer) return "particles";
            if (renderer is SkinnedMeshRenderer) return "skinned";
            if (renderer is SpriteRenderer) return "sprites";
            if (renderer is TrailRenderer || renderer is LineRenderer) return "lines-trails";
            if (renderer is MeshRenderer)
                return renderer.sharedMaterials.Any(m => m && m.renderQueue > 2500) ? "transparent-mesh" : "opaque-mesh";
            return renderer.GetType().Name;
        }

        private static bool Eligible(MeshRenderer renderer) =>
            renderer.enabled && renderer.gameObject.activeInHierarchy && !renderer.forceRenderingOff
            && (GameObjectUtility.GetStaticEditorFlags(renderer.gameObject) & StaticEditorFlags.BatchingStatic) != 0
            && SharedMesh(renderer) && SharedMesh(renderer).isReadable && !renderer.isPartOfStaticBatch
            && !renderer.HasPropertyBlock() && !renderer.GetComponentInParent<Animator>()
            && !renderer.GetComponentInParent<Animation>() && !renderer.GetComponentInParent<Rigidbody>()
            && !renderer.GetComponentInParent<LODGroup>() && renderer.sharedMaterials.Length > 0
            && renderer.sharedMaterials.All(material => material && material.renderQueue <= 2500);

        private static Entry Describe(Component item)
        {
            Entry row = new Entry
            {
                path = Hierarchy(item.transform), kind = item.GetType().Name,
                layer = item.gameObject.layer, enabled = item.gameObject.activeInHierarchy
            };
            if (item is Behaviour behaviour) row.enabled &= behaviour.enabled;
            if (item is Renderer renderer)
            {
                row.enabled &= renderer.enabled && !renderer.forceRenderingOff;
                row.group = Group(renderer);
                var mesh = SharedMesh(renderer);
                row.mesh = Identity(mesh);
                row.submeshes = mesh ? mesh.subMeshCount : 0;
                row.vertices = mesh ? mesh.vertexCount : 0;
                row.batchable = renderer is MeshRenderer mr && Eligible(mr);
                var materials = renderer.sharedMaterials;
                row.slots = materials.Length;
                row.materials = materials.Select(Identity).ToArray();
                row.shader = string.Join(" | ", materials.Where(m => m && m.shader).Select(m => m.shader.name));
                row.textures = materials.SelectMany(Maps).Select(Identity).Distinct().ToArray();
                row.settings = $"casting={renderer.shadowCastingMode} receive={renderer.receiveShadows} " +
                    $"lightmap={renderer.lightmapIndex} staticBatch={renderer.isPartOfStaticBatch} " +
                    $"propertyBlock={renderer.HasPropertyBlock()} sorting={renderer.sortingLayerName}/{renderer.sortingOrder}";
                if (renderer is SpriteRenderer sprite && sprite.sprite) row.texture = Identity(sprite.sprite.texture);
                if (renderer.TryGetComponent<ParticleSystem>(out var ps))
                {
                    row.liveParticles = ps.particleCount;
                    row.settings += $" playOnAwake={ps.main.playOnAwake} trails={ps.trails.enabled}";
                }
            }
            else if (item is Graphic graphic)
            {
                row.group = "uGUI";
                row.texture = Identity(graphic.mainTexture);
                row.materials = new[] { Identity(graphic.material) };
                row.settings = $"raycast={graphic.raycastTarget} mask={graphic.GetComponentInParent<Mask>() != null} " +
                    $"rectMask={graphic.GetComponentInParent<RectMask2D>() != null}";
            }
            else if (item is Canvas canvas)
            {
                row.group = "Canvas";
                row.settings = canvas.renderMode.ToString();
            }
            else if (item is Camera camera)
            {
                row.group = "camera";
                row.settings = $"mask={camera.cullingMask} target={Identity(camera.targetTexture)}";
                if (camera.TryGetComponent<UniversalAdditionalCameraData>(out var extra))
                    row.settings += $" type={extra.renderType} post={extra.renderPostProcessing}";
            }
            else if (item is Light light)
            {
                row.group = "light";
                row.settings = $"{light.type} {light.shadows} {light.lightmapBakeType}";
                row.texture = Identity(light.cookie);
            }
            else if (item is Volume volume)
            {
                row.group = "volume";
                row.settings = Identity(volume.sharedProfile);
            }
            else row.group = row.kind;
            return row;
        }

        private static void WriteInventory(string folder, Job job, Scene scene)
        {
            var entries = scene.GetRootGameObjects()
                .SelectMany(root => root.GetComponentsInChildren<Component>(true))
                .Where(c => c && (c is Renderer || c is Graphic || c is Canvas || c is Camera || c is Light
                    || c is Volume || c is Mask || c is RectMask2D || c is Terrain || c is ReflectionProbe
                    || c is LODGroup || c.GetType().Name == "Projector" || c is CanvasRenderer || c.GetType().FullName == "UnityEngine.UIElements.UIDocument"
                    || c.GetType().Name == "DecalProjector" || c.GetType().Name == "VisualEffect"))
                .Select(Describe).ToArray();
            Inventory inventory = new Inventory { source = job.scene, entries = entries };
            File.WriteAllText(Path.Combine(folder, "inventory.json"), JsonUtility.ToJson(inventory));
        }

        // These interventions deliberately change the picture. They are diagnostic only.
        private static IEnumerator Isolate(Plan plan, Scene scene, Camera camera, Renderer[] renderers,
            ProfilerRecorder[] counters, string folder)
        {
            List<Exclusion> trials = new List<Exclusion>();
            IEnumerator Sample(string group, int owners)
            {
                Exclusion trial = new Exclusion
                {
                    group = group, owners = owners, draws = new long[plan.frames],
                    passes = new long[plan.frames], triangles = new long[plan.frames]
                };
                for (int i = -plan.warm; i < plan.frames; i++)
                {
                    camera.Render();
                    yield return null;
                    if (i < 0) continue;
                    trial.draws[i] = counters[0].LastValue;
                    trial.passes[i] = counters[1].LastValue;
                    trial.triangles[i] = counters[2].LastValue;
                }
                trials.Add(trial);
            }

            yield return Sample("control", 0);
            foreach (var group in renderers.Where(r => !r.forceRenderingOff).GroupBy(Group))
            {
                var targets = group.ToArray();
                try
                {
                    foreach (var item in targets) item.forceRenderingOff = true;
                    yield return Sample(group.Key, targets.Length);
                }
                finally
                {
                    foreach (var item in targets) if (item) item.forceRenderingOff = false;
                }
            }
            var lights = Active<Light>(scene).Where(l => l.enabled && l.shadows != LightShadows.None)
                .ToDictionary(light => light, light => light.shadows);
            if (lights.Count > 0)
            {
                try
                {
                    foreach (var pair in lights) pair.Key.shadows = LightShadows.None;
                    yield return Sample("shadows", lights.Count);
                }
                finally
                {
                    foreach (var pair in lights) if (pair.Key) pair.Key.shadows = pair.Value;
                }
            }
            if (camera.TryGetComponent<UniversalAdditionalCameraData>(out var extra) && extra.renderPostProcessing)
            {
                try
                {
                    extra.renderPostProcessing = false;
                    yield return Sample("post-processing", 1);
                }
                finally { extra.renderPostProcessing = true; }
            }
            yield return Sample("restored", 0);
            Isolation delta = new Isolation { samples = trials.ToArray() };
            File.WriteAllText(Path.Combine(folder, "isolation.json"), JsonUtility.ToJson(delta));
        }
    }
}
#endif
