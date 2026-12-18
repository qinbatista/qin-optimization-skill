using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Profile;
using UnityEditor.Build.Reporting;
using UnityEngine;

internal static class WebRelease
{
    [Serializable] private sealed class Import
    {
        public string name;
        public int block;
    }

    [Serializable] private sealed class Tier
    {
        public string id;
        public Import[] imports;
        public int frame, hud, side, spin, symbols, background;
        public int Block(string name)
        {
            if (id == "lite")
            {
                foreach (var rule in imports)
                    if (rule.name == name && rule.block > 0) return rule.block;
                throw new InvalidOperationException("Missing Data Saver rule for " + name);
            }
            if (name.StartsWith("symbol-", StringComparison.Ordinal)) return symbols;
            switch (name)
            {
                case "frame": return frame;
                case "hud": return hud;
                case "side": return side;
                case "spin": return spin;
                case "background": return background;
                default: return symbols;
            }
        }
    }

    [Serializable] private sealed class Plan
    {
        public Tier[] tiers;
        public int quality;
        public string title;
    }

    public static void Build()
    {
        string output = Environment.GetEnvironmentVariable("QIN_WEB");
        if (string.IsNullOrEmpty(output) || !File.Exists("release.json") ||
            !File.Exists("isolated-web-build") || EditorUserBuildSettings.activeBuildTarget != BuildTarget.WebGL)
            throw new InvalidOperationException("WebGL release requires the isolated builder");
        var plan = JsonUtility.FromJson<Plan>(File.ReadAllText("release.json"));
        var profile = AssetDatabase.LoadAssetAtPath<BuildProfile>("Assets/Settings/Build Profiles/WebGL Release.asset");
        if (!profile) throw new InvalidOperationException("Expected WebGL Release profile");
        PlayerSettings.productName = plan.title;
        PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Gzip;
        PlayerSettings.WebGL.decompressionFallback = false;
        PlayerSettings.WebGL.dataCaching = true;
        PlayerSettings.stripEngineCode = true;
        PlayerSettings.SetManagedStrippingLevel(NamedBuildTarget.WebGL, ManagedStrippingLevel.High);
        PlayerSettings.SetIl2CppCodeGeneration(NamedBuildTarget.WebGL, Il2CppCodeGeneration.OptimizeSize);
        Debug.Log($"[WebRelease] profile={profile.name} gzip={PlayerSettings.WebGL.compressionFormat} strip={PlayerSettings.GetManagedStrippingLevel(NamedBuildTarget.WebGL)} il2cpp={PlayerSettings.GetIl2CppCodeGeneration(NamedBuildTarget.WebGL)} exceptions={PlayerSettings.WebGL.exceptionSupport}");
        string[] files = Directory.GetFiles("Assets/Resources/Skin", "*.png");
        foreach (Tier tier in plan.tiers)
        {
            string folder = Path.Combine(output, tier.id);
            Directory.CreateDirectory(folder);
            foreach (string path in files)
            {
                int block = tier.Block(Path.GetFileNameWithoutExtension(path));
                if (block == 0) continue;
                var importer = (TextureImporter)AssetImporter.GetAtPath(path);
                var settings = importer.GetPlatformTextureSettings("WebGL");
                settings.name = "WebGL";
                settings.overridden = true;
                settings.textureCompression = TextureImporterCompression.CompressedHQ;
                settings.maxTextureSize = importer.maxTextureSize;
                settings.compressionQuality = plan.quality;
                settings.crunchedCompression = false;
                settings.format = (TextureImporterFormat)Enum.Parse(typeof(TextureImporterFormat), $"ASTC_{block}x{block}");
                importer.SetPlatformTextureSettings(settings);
                importer.SaveAndReimport();
            }
            using (var table = new StreamWriter(Path.Combine(folder, "imports.tsv")))
            foreach (string path in files)
            {
                var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
                table.WriteLine($"{tex.name}\t{tex.width}\t{tex.height}\t{tex.format}");
            }
            Debug.Log($"[WebRelease] begin={tier.id}");
            var report = BuildPipeline.BuildPlayer(new BuildPlayerWithProfileOptions
            {
                buildProfile = profile, locationPathName = Path.Combine(folder,"WebGL"),
                options = BuildOptions.DetailedBuildReport
            });
            if (report == null || report.summary.result != BuildResult.Succeeded || report.summary.totalErrors > 0 ||
                report.summary.platform != BuildTarget.WebGL) throw new InvalidOperationException("Build failed " + tier.id);
            using (var table = new StreamWriter(Path.Combine(folder, "packed.tsv")))
            foreach (var archive in report.packedAssets)
            foreach (var item in archive.contents)
                table.WriteLine($"{archive.shortPath}\t{item.sourceAssetPath}\t{item.type}\t{item.packedSize}");
            Debug.Log($"[WebRelease] complete={tier.id}");
        }
    }
}
