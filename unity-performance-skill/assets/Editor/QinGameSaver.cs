using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEngine;

namespace Qin.UnityPerformance
{
    // Run in the isolated receiver before building bundles and the player.
    public static class QinGameSaver
    {
        [Serializable] private sealed class Plan
        {
            public string target, platform, defaultTier;
            public Entry[] imports;
        }

        [Serializable] private sealed class Entry
        {
            public string path, format, reason;
            public int quality;
        }

        public static void Apply(string planPath)
        {
            var plan = JsonUtility.FromJson<Plan>(File.ReadAllText(planPath));
            if (plan.defaultTier != "lite" || plan.target != EditorUserBuildSettings.activeBuildTarget.ToString())
                throw new InvalidOperationException("Data Saver plan and active target differ");
            Debug.Log($"[Data Saver] {plan.target} enabled before packaging {plan.imports.Length} textures");
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (var entry in plan.imports)
            {
                if (!entry.path.StartsWith("Assets/", StringComparison.Ordinal) || !seen.Add(entry.path))
                    throw new ArgumentException($"Invalid or duplicate texture {entry.path}");
                var importer = AssetImporter.GetAtPath(entry.path) as TextureImporter;
                if (importer == null) throw new ArgumentException($"Expected a texture at {entry.path}");
                if (entry.format == "Preserve" && !string.IsNullOrWhiteSpace(entry.reason))
                {
                    Debug.Log($"[Data Saver] Preserved {entry.path} for {entry.reason}");
                    continue;
                }
                if (importer.textureType != TextureImporterType.Default && importer.textureType != TextureImporterType.Sprite)
                    throw new InvalidOperationException($"Review special-purpose texture {entry.path} before conversion");
                var settings = importer.GetPlatformTextureSettings(plan.platform);
                settings.name = plan.platform;
                if (!settings.overridden) settings.maxTextureSize = importer.maxTextureSize;
                settings.overridden = true;
                settings.format = (TextureImporterFormat)Enum.Parse(typeof(TextureImporterFormat), entry.format);
                settings.crunchedCompression = entry.format.EndsWith("Crunched", StringComparison.Ordinal);
                settings.textureCompression = TextureImporterCompression.CompressedHQ;
                settings.compressionQuality = entry.quality;
                importer.SetPlatformTextureSettings(settings);
                importer.SaveAndReimport();
                var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(entry.path);
                if (!tex || tex.format == TextureFormat.RGBA32 || tex.format == TextureFormat.RGB24)
                    throw new InvalidOperationException($"Data Saver import fell back to raw color for {entry.path}");
                Debug.Log($"[Data Saver] {entry.path} {tex.width}x{tex.height} {tex.format}");
            }
        }
    }
}
