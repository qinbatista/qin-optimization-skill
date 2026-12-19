using System;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEditor;

public static class Pipeline
{
    static void Disable(SerializedObject obj, params string[] names)
    {
        foreach (string name in names)
        {
            var field = obj.FindProperty(name);
            if (field == null) continue;
            if (field.propertyType == SerializedPropertyType.Boolean) field.boolValue = false;
            else if (field.propertyType == SerializedPropertyType.Float) field.floatValue = 0;
            else field.intValue = 0;
        }
        obj.ApplyModifiedPropertiesWithoutUndo();
    }

    public static void Configure(Camera camera, string variant)
    {
        const string rendererFile = "Assets/Forward.asset";
        const string pipelineFile = "Assets/SlotPipeline.asset";
        var renderer = ScriptableObject.CreateInstance<UniversalRendererData>();
        renderer.renderingMode = RenderingMode.Forward;
        renderer.intermediateTextureMode = IntermediateTextureMode.Auto;
        renderer.depthPrimingMode = DepthPrimingMode.Disabled;
        if (variant != "defaults") renderer.postProcessData = null;
        AssetDatabase.CreateAsset(renderer, rendererFile);
        var pipe = UniversalRenderPipelineAsset.Create(renderer);
        if (variant != "defaults")
        {
            pipe.supportsHDR = false;
            pipe.msaaSampleCount = 1;
            pipe.renderScale = 1;
            pipe.supportsCameraDepthTexture = false;
            pipe.supportsCameraOpaqueTexture = false;
            pipe.shadowDistance = 0;
            Disable(new SerializedObject(pipe), "m_MainLightRenderingMode","m_AdditionalLightsRenderingMode",
                "m_AdditionalLightsPerObjectLimit","m_MainLightShadowsSupported","m_AdditionalLightShadowsSupported",
                "m_SoftShadowsSupported","m_SupportsTerrainHoles","m_SupportsLightCookies","m_SupportsLightLayers",
                "m_SupportsMixedLighting","m_ReflectionProbeBlending","m_ReflectionProbeBoxProjection",
                "m_ReflectionProbeAtlas","m_EnableLODCrossFade","m_SupportDataDrivenLensFlare",
                "m_SupportScreenSpaceLensFlare","m_UseAdaptivePerformance","m_SupportsDynamicBatching");
        }
        AssetDatabase.CreateAsset(pipe, pipelineFile);
        GraphicsSettings.defaultRenderPipeline = pipe;
        QualitySettings.renderPipeline = pipe;
        var ensure = typeof(UniversalRenderPipelineAsset).Assembly
            .GetType("UnityEngine.Rendering.Universal.UniversalRenderPipelineGlobalSettings")
            .GetMethod("Ensure", System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static);
        var global = (UnityEngine.Object)ensure.Invoke(null,new object[]{true});
        if(GraphicsSettings.TryGetRenderPipelineSettings<URPShaderStrippingSetting>(out var options))
        {
            bool strip = Environment.GetEnvironmentVariable("QIN_NO_STRIP") != "yes" && variant != "defaults";
            options.stripUnusedPostProcessingVariants = strip && Environment.GetEnvironmentVariable("QIN_NO_POST") != "yes";
            options.stripUnusedVariants = true;
#if UNITY_6000_7_OR_NEWER
            options.strip2DUnusedVariants = strip;
            Debug.Log("[Floor] Strip2D=" + options.strip2DUnusedVariants);
#endif
            EditorUtility.SetDirty(global);
            Debug.Log("[Floor] StripPostProcessing=" + options.stripUnusedPostProcessingVariants);
        }
        else throw new Exception("No active URP stripping configuration");
#if UNITY_6000_7_OR_NEWER
        if (Environment.GetEnvironmentVariable("QIN_BLANK_VOLUME") == "yes")
        {
            var profile = ScriptableObject.CreateInstance<VolumeProfile>();
            AssetDatabase.CreateAsset(profile, "Assets/NoOverrides.asset");
            var defaults = GraphicsSettings.GetRenderPipelineSettings<URPDefaultVolumeProfileSettings>();
            defaults.volumeProfile = profile;
            EditorUtility.SetDirty(global);
            Debug.Log("[Floor] Empty default volume profile");
        }
#endif
        var data = camera.GetUniversalAdditionalCameraData();
        data.renderPostProcessing = false;
        data.renderShadows = false;
        data.antialiasing = AntialiasingMode.None;
        data.requiresColorOption = CameraOverrideOption.Off;
        data.requiresDepthOption = CameraOverrideOption.Off;
        Debug.Log($"[Floor] URP={pipe.name} renderer={renderer.renderingMode} HDR={pipe.supportsHDR} main={pipe.mainLightRenderingMode} additional={pipe.additionalLightsRenderingMode} post={renderer.postProcessData}");
        if(GraphicsSettings.currentRenderPipeline != pipe) throw new Exception("Unexpected render pipeline");
    }
}
