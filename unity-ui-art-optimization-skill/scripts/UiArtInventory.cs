using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.UI;
using Object = UnityEngine.Object;

// Run only in the tagged copy. Record the resolved Prefab instance, including
// inactive children, overrides and each sub-sprite's local file ID.
public static class UiArtInventory
{
    [Serializable]
    private sealed class Sheet
    {
        public string path, format, filter, wrap, mode;
        public int width, height, blockX, blockY, sprites, mips;
        public float ppu;
        public bool full, bordered;
        public string[] roots, atlases;
    }

    [Serializable]
    private sealed class Binding
    {
        public string owner, node, field, asset, sprite, id, tint, display, material;
        public string transition, button;
        public float width, height;
    }

    [Serializable]
    private sealed class Owner
    {
        public string path;
        public string[] roots;
        public int images, buttons;
    }

    [Serializable]
    private sealed class Inventory
    {
        public string target = EditorUserBuildSettings.activeBuildTarget.ToString();
        public string colorSpace = QualitySettings.activeColorSpace.ToString();
        public string editor = Application.unityVersion;
        public string[] scenes, prefabs, enabled;
        public List<Sheet> sheets = new List<Sheet>();
        public List<Owner> owners = new List<Owner>();
        public List<Binding> bindings = new List<Binding>();
        public List<string> issues = new List<string>();
        public int buttons, images, groups;
    }

    public static void Scan()
    {
        string root = Environment.GetEnvironmentVariable("UNITY_TASK_RUN");
        string tag = Environment.GetEnvironmentVariable("UNITY_TEST_ASSET_TAG");
        if (!Application.isBatchMode || string.IsNullOrEmpty(root) || string.IsNullOrEmpty(tag) ||
            Path.GetFullPath("Assets") != Path.Combine(root, "Project", "Assets") || !Directory.Exists("Assets/" + tag))
            throw new InvalidOperationException("Run in the tagged disposable project");
        string output = Path.Combine(root, "ui-inventory.json");
        File.Delete(output);
        string[] paths = AssetDatabase.GetAllAssetPaths().Where(p => p.StartsWith("Assets/", StringComparison.Ordinal)
            && !p.StartsWith($"Assets/{tag}/", StringComparison.Ordinal) && File.Exists(p)).OrderBy(p => p).ToArray();
        Inventory data = new Inventory
        {
            scenes = paths.Where(p => p.EndsWith(".unity", StringComparison.OrdinalIgnoreCase)).ToArray(),
            prefabs = paths.Where(p => p.EndsWith(".prefab", StringComparison.OrdinalIgnoreCase)).ToArray(),
            enabled = EditorBuildSettings.scenes.Where(s => s.enabled).Select(s => s.path).ToArray()
        };
        Dictionary<string, HashSet<string>> roots = new Dictionary<string, HashSet<string>>();
        foreach (string scene in data.enabled) Add(roots, scene, new[] { scene });
        Add(roots, "Resources", paths.Where(p => p.Contains("/Resources/") && !p.Contains("/Editor/")));
        foreach (string guid in AssetDatabase.FindAssets("t:AddressableAssetGroup", new[] { "Assets" }))
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            Object group = AssetDatabase.LoadMainAssetAtPath(path);
            if (!group) continue;
            data.groups++;
            using SerializedObject serialized = new SerializedObject(group);
            SerializedProperty entries = serialized.FindProperty("m_SerializeEntries");
            if (entries == null || !entries.isArray)
            {
                data.issues.Add($"Unresolved group {path}");
                continue;
            }
            List<string> files = new List<string>();
            for (int i = 0; i < entries.arraySize; i++)
            {
                string id = entries.GetArrayElementAtIndex(i).FindPropertyRelative("m_GUID")?.stringValue;
                string source = string.IsNullOrEmpty(id) ? "" : AssetDatabase.GUIDToAssetPath(id);
                if (string.IsNullOrEmpty(source)) data.issues.Add($"Unresolved entry {path} {id}");
                else if (AssetDatabase.IsValidFolder(source)) files.AddRange(paths.Where(p => p.StartsWith(source + "/", StringComparison.Ordinal)));
                else files.Add(source);
            }
            Add(roots, path, files);
        }
        Dictionary<string, HashSet<string>> atlases = new Dictionary<string, HashSet<string>>();
        foreach (string path in paths.Where(p => p.EndsWith(".spriteatlasv2") || p.EndsWith(".spriteatlas")))
        {
            string[] contents = AssetDatabase.GetDependencies(path, false);
            Add(atlases, path, contents.Concat(contents.Where(AssetDatabase.IsValidFolder)
                .SelectMany(dir => paths.Where(p => p.StartsWith(dir + "/", StringComparison.Ordinal)))), false);
        }
        foreach (string path in paths)
        {
            if (AssetImporter.GetAtPath(path) is not TextureImporter importer) continue;
            Texture2D t = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
            if (!t) continue;
            Sprite[] sprites = AssetDatabase.LoadAllAssetsAtPath(path).OfType<Sprite>().ToArray();
            Sprite one = sprites.Length == 1 ? sprites[0] : null;
            data.sheets.Add(new Sheet
            {
                path = path, width = t.width, height = t.height, format = t.graphicsFormat.ToString(),
                filter = t.filterMode.ToString(), wrap = $"{t.wrapModeU}/{t.wrapModeV}", mips = t.mipmapCount,
                mode = importer.textureType.ToString(), sprites = sprites.Length, ppu = one ? one.pixelsPerUnit : 0,
                full = one && one.rect == new Rect(0, 0, t.width, t.height), bordered = one && one.border != Vector4.zero,
                blockX = (int)GraphicsFormatUtility.GetBlockWidth(t.graphicsFormat),
                blockY = (int)GraphicsFormatUtility.GetBlockHeight(t.graphicsFormat),
                roots = Labels(roots, path), atlases = Labels(atlases, path)
            });
        }
        foreach (string path in data.prefabs)
        {
            int images = data.images, buttons = data.buttons;
            GameObject prefab = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            if (prefab) Visit(data, path, prefab);
            else data.issues.Add($"Unreadable Prefab {path}");
            data.owners.Add(new Owner { path = path, roots = Labels(roots, path), images = data.images - images, buttons = data.buttons - buttons });
        }
        foreach (string path in data.scenes)
        {
            int images = data.images, buttons = data.buttons;
            var scene = EditorSceneManager.OpenPreviewScene(path);
            try
            {
                foreach (GameObject obj in scene.GetRootGameObjects()) Visit(data, path, obj);
            }
            finally { EditorSceneManager.ClosePreviewScene(scene); }
            data.owners.Add(new Owner { path = path, roots = Labels(roots, path), images = data.images - images, buttons = data.buttons - buttons });
        }
        File.WriteAllText(output, JsonUtility.ToJson(data, true));
        Debug.Log($"UI_AUDIT sheets={data.sheets.Count} images={data.images} buttons={data.buttons} bindings={data.bindings.Count}");
    }

    private static string[] Labels(Dictionary<string, HashSet<string>> map, string key)
        => map.TryGetValue(key, out var names) ? names.OrderBy(x => x).ToArray() : Array.Empty<string>();

    private static void Add(Dictionary<string, HashSet<string>> map, string label, IEnumerable<string> files, bool recursive = true)
    {
        string[] paths = files.Distinct().ToArray();
        if (paths.Length == 0) return;
        foreach (string path in recursive ? AssetDatabase.GetDependencies(paths, true) : paths)
        {
            if (!map.TryGetValue(path, out var names)) map.Add(path, names = new HashSet<string>());
            names.Add(label);
        }
    }

    private static string Node(Transform t)
        => (t.parent ? Node(t.parent) + "/" : "") + t.name + "[" + t.GetSiblingIndex() + "]";

    private static void Visit(Inventory data, string path, GameObject obj)
    {
        foreach (MonoBehaviour component in obj.GetComponentsInChildren<MonoBehaviour>(true))
        {
            if (!component) { data.issues.Add($"Missing component in {path}"); continue; }
            if (component is Button) data.buttons++;
            if (component is Image || component is RawImage) data.images++;
            if (component is Button button && button.targetGraphic is Image image)
                Record(data, path, button, "targetGraphic", image.sprite, image);
            using SerializedObject serialized = new SerializedObject(component);
            SerializedProperty property = serialized.GetIterator();
            bool enter = true;
            while (property.Next(enter))
            {
                enter = property.propertyType == SerializedPropertyType.Generic && property.depth < 12;
                if (property.propertyType != SerializedPropertyType.ObjectReference) continue;
                Object value = property.objectReferenceValue;
                if (value is Sprite || value is Texture2D)
                    Record(data, path, component, property.propertyPath, value,
                        component is Selectable control ? control.targetGraphic : component as Graphic);
            }
        }
    }

    private static void Record(Inventory data, string path, MonoBehaviour component, string field, Object value, Graphic graphic)
    {
        string asset = value ? AssetDatabase.GetAssetPath(value) : "";
        if (!asset.StartsWith("Assets/", StringComparison.Ordinal)) return;
        AssetDatabase.TryGetGUIDAndLocalFileIdentifier(value, out string guid, out long id);
        Selectable control = component as Selectable;
        RectTransform rect = graphic ? graphic.rectTransform : component.transform as RectTransform;
        data.bindings.Add(new Binding
        {
            owner = path, node = Node(component.transform), field = component.GetType().Name + "." + field,
            asset = asset, sprite = value.name, id = $"{guid}:{id}",
            button = control is Button ? Node(control.transform) : "", transition = control ? control.transition.ToString() : "",
            width = rect ? rect.rect.width : 0, height = rect ? rect.rect.height : 0,
            tint = graphic ? ColorUtility.ToHtmlStringRGBA(graphic.color) : "",
            display = graphic is Image img ? img.type.ToString() : "", material = graphic && graphic.material ? graphic.material.name : ""
        });
    }
}
