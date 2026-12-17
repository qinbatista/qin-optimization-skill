using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

// Shares the exact camera, Image setup and bundle builder with the frame replay.
public static partial class UiArtProbe
{
    [Serializable]
    private sealed class Proof
    {
        public string plan, inventory, target, colorSpace, error;
        public List<string> importers = new List<string>();
        public List<int> vertices = new List<int>();
        public List<string> hashes = new List<string>();
    }

    public static void Compare()
    {
        string root = Environment.GetEnvironmentVariable("UNITY_TASK_RUN");
        string tag = Environment.GetEnvironmentVariable("UNITY_TEST_ASSET_TAG");
        if (!Application.isBatchMode || string.IsNullOrEmpty(root) || string.IsNullOrEmpty(tag) ||
            Path.GetFullPath("Assets") != Path.Combine(root, "Project", "Assets"))
            throw new InvalidOperationException("Expected the tagged replay project");
        string inventory = Digest(Path.Combine(root, "ui-inventory.json"));
        string[] plans = Directory.GetFiles("Assets/" + tag + "/Cases", "case.json", SearchOption.AllDirectories);
        if (plans.Length == 0) throw new InvalidDataException("No candidates");
        foreach (string plan in plans.OrderBy(path => path))
        {
            string directory = Path.GetDirectoryName(plan);
            string output = Directory.CreateDirectory(Path.Combine(root, "comparisons", Path.GetFileName(directory))).FullName;
            string receipt = Path.Combine(output, "proof.json");
            File.Delete(receipt);
            Proof proof = new Proof { plan = Digest(plan), inventory = inventory,
                target = EditorUserBuildSettings.activeBuildTarget.ToString(), colorSpace = QualitySettings.activeColorSpace.ToString() };
            try
            {
                Group group = JsonUtility.FromJson<Group>(File.ReadAllText(plan));
                Dictionary<string, Sprite> sprites = new Dictionary<string, Sprite>();
                foreach (Sample sample in group.samples)
                {
                    Layer part = sample.parts.Single();
                    string source = sample.original.file;
                    bool existing = part.file.StartsWith("Assets/", StringComparison.Ordinal);
                    string candidate = existing ? part.file : Path.Combine(directory, part.file);
                    if (!source.StartsWith("Assets/", StringComparison.Ordinal) || (!existing && Path.GetFileName(part.file) != part.file)
                        || Digest(source) != sample.sourceHash || Digest(candidate) != sample.partHash)
                        throw new InvalidDataException("Changed source or candidate");
                    Load("", sample.original, sprites, true);
                    Load(existing ? "" : directory, part, sprites, existing, false, existing ? null : source);
                    Sprite before = sprites[source], after = sprites[part.file];
                    if (before.texture.width != sample.width || before.texture.height != sample.height ||
                        before.texture.graphicsFormat.ToString() != sample.format || after.texture.graphicsFormat != before.texture.graphicsFormat ||
                        after.texture.filterMode != before.texture.filterMode || before.pixelsPerUnit != 100 || after.pixelsPerUnit != 100 ||
                        after.texture.width != sample.size[0] || after.texture.height != sample.size[1] || after.border != Border(part))
                        throw new InvalidDataException("Incompatible import, format, size, filtering or border");
                    if (part.type == "Tiled" && (after.texture.wrapModeU != TextureWrapMode.Repeat || after.texture.wrapModeV != TextureWrapMode.Repeat))
                        throw new InvalidDataException("Repeat import changed");
                    proof.importers.Add(Digest(source + ".meta"));
                    proof.importers.Add(Digest(candidate + ".meta"));
                }
                Build(output, "before", group.samples.Select(s => s.original), sprites);
                Build(output, "after", group.samples.SelectMany(s => s.parts), sprites);
                for (int i = 0; i < group.samples.Length; i++)
                {
                    Sample sample = group.samples[i];
                    sample.width = sample.renderSize[0];
                    sample.height = sample.renderSize[1];
                    foreach (int zoom in new[] { 50, 75, 100, 125 })
                    foreach (string surface in new[] { "dark", "light" })
                    foreach (string state in new[] { "before", "after" })
                    {
                        string name = Path.Combine(output, $"{i}-{zoom}-{surface}-{state}");
                        Layer[] layers = state == "before" ? new[] { sample.original } : sample.parts;
                        proof.vertices.Add(Capture(name, sample, layers, sprites, zoom, surface == "light", true));
                        proof.hashes.Add(Digest(name + ".png"));
                    }
                }
                foreach (string state in new[] { "before", "after" }) proof.hashes.Add(Digest(Path.Combine(output, state, "art")));
            }
            catch (Exception ex)
            {
                proof.error = ex.Message;
                Debug.LogWarning($"UI_AUDIT keep original {plan}: {ex}");
            }
            File.WriteAllText(receipt, JsonUtility.ToJson(proof, true));
        }
    }
}
