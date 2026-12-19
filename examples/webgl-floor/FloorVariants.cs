#if UNITY_6000_7_OR_NEWER
using System;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Rendering;
using UnityEngine;

// Only available in the generated single-camera probe. Never import into a game.
public sealed class FloorVariants : IPreprocessShaders, IPreprocessComputeShaders
{
    public int callbackOrder => 10000;

    static readonly HashSet<string> Unused = new HashSet<string>(StringComparer.Ordinal)
    {
        "ClusterDeferred.shader", "StencilDeferred.shader", "DebugReplacement.shader",
        "HDRDebugView.shader", "CameraMotionVectors.shader", "VrsVisualization.shader",
        "UpscalerReactiveMask.shader", "ColorPyramidPS.shader", "UIBackdropFilterComposite.shader",
        "StencilDitherMaskSeed.shader", "ColorPyramid.compute", "DepthPyramid.compute"
    };

    static void Filter(UnityEngine.Object shader, IList<ShaderCompilerData> variants)
    {
        if (Environment.GetEnvironmentVariable("QIN_VARIANTS") != "yes" ||
            !File.Exists("floor-probe") || EditorUserBuildSettings.activeBuildTarget != BuildTarget.WebGL)
            return;
        string path = AssetDatabase.GetAssetPath(shader);
        if (!path.StartsWith("Packages/com.unity.render-pipelines.", StringComparison.Ordinal) ||
            !Unused.Contains(Path.GetFileName(path)) || variants.Count == 0)
            return;
        Debug.Log($"[Floor] Skip {variants.Count} variants of {path}");
        variants.Clear();
    }

    public void OnProcessShader(Shader shader, ShaderSnippetData snippet, IList<ShaderCompilerData> variants)
        => Filter(shader, variants);

    public void OnProcessComputeShader(ComputeShader shader, string kernel, IList<ShaderCompilerData> variants)
        => Filter(shader, variants);
}
#endif
