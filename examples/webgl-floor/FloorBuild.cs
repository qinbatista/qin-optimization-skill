using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;

public static class FloorBuild
{
    static string Read(string key) => Environment.GetEnvironmentVariable("QIN_" + key);
    public static void Run()
    {
        if (!File.Exists("floor-probe") || EditorUserBuildSettings.activeBuildTarget != BuildTarget.WebGL)
            throw new InvalidOperationException("Requires a disposable WebGL probe");
        var output = Read("OUTPUT");
        if (string.IsNullOrWhiteSpace(output) || Directory.Exists(output))
            throw new InvalidOperationException("Use a new probe output directory");
        var mode = Read("MODE") ?? "DiskSizeLTO";
        var variant = Read("VARIANT") ?? "quad";
        var type = AppDomain.CurrentDomain.GetAssemblies().Select(x => x.GetType("UnityEditor.WebGL.UserBuildSettings")).FirstOrDefault(x=>x!=null);
        if(type == null) throw new Exception("WebGL settings not loaded");
        var field = type.GetProperty("codeOptimization");
        Debug.Log("[Floor] available " + string.Join(", ",Enum.GetNames(field.PropertyType)));
        field.SetValue(null, Enum.Parse(field.PropertyType, mode));
        var wasm = typeof(PlayerSettings.WebGL).GetProperty("wasm2023", System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static);
        if (wasm == null) throw new InvalidOperationException("WebAssembly 2023 setting unavailable");
        wasm.SetValue(null, Read("WASM") == "yes");
        Debug.Log($"[Floor] wasm2023={wasm.GetValue(null)} APIs={string.Join(", ", PlayerSettings.GetGraphicsAPIs(BuildTarget.WebGL))}");
        PlayerSettings.productName = "SlotFloor";
        PlayerSettings.companyName = "Qin";
        PlayerSettings.colorSpace = ColorSpace.Linear;
        PlayerSettings.defaultWebScreenWidth = 1280;
        PlayerSettings.defaultWebScreenHeight = 720;
        PlayerSettings.SplashScreen.show = false;
        PlayerSettings.SplashScreen.showUnityLogo = false;
        PlayerSettings.WebGL.compressionFormat = WebGLCompressionFormat.Gzip;
        PlayerSettings.WebGL.decompressionFallback = false;
        PlayerSettings.WebGL.dataCaching = true;
        PlayerSettings.WebGL.exceptionSupport = Read("EXPLICIT")=="yes" ? WebGLExceptionSupport.ExplicitlyThrownExceptionsOnly : WebGLExceptionSupport.None;
        PlayerSettings.WebGL.debugSymbolMode = WebGLDebugSymbolMode.Off;
        PlayerSettings.stripEngineCode = true;
        PlayerSettings.SetManagedStrippingLevel(NamedBuildTarget.WebGL, ManagedStrippingLevel.High);
        PlayerSettings.SetIl2CppCodeGeneration(NamedBuildTarget.WebGL, Il2CppCodeGeneration.OptimizeSize);
        PlayerSettings.SetIl2CppCompilerConfiguration(NamedBuildTarget.WebGL, Il2CppCompilerConfiguration.Master);
        PlayerSettings.WebGL.emscriptenArgs = Read("ARGS") ?? "";
        foreach (LogType level in Enum.GetValues(typeof(LogType)))
            PlayerSettings.SetStackTraceLogType(level, StackTraceLogType.None);
        if (variant != "defaults")
        {
            var graphics = new SerializedObject(AssetDatabase.LoadAllAssetsAtPath("ProjectSettings/GraphicsSettings.asset")[0]);
            graphics.FindProperty("m_AlwaysIncludedShaders").arraySize = 0;
            graphics.FindProperty("m_PreloadedShaders").arraySize = 0;
            if (Read("KEEP_PROBE") != "yes")
            {
                foreach (var slot in new[]{"m_Deferred","m_DeferredReflections","m_ScreenSpaceShadows","m_DepthNormals","m_MotionVectors","m_LightHalo","m_LensFlare"})
                {
                    var use = graphics.FindProperty(slot + ".m_Mode");
                    if(use!=null) use.intValue=0;
                }
                foreach(var key in new[]{"m_LightmapStripping","m_FogStripping"})
                {
                    var strip = graphics.FindProperty(key);
                    if(strip!=null) strip.intValue = 1;
                }
                var current = graphics.GetIterator();
                while(current.Next(true))
                    if(current.name.StartsWith("m_LightmapKeep",StringComparison.Ordinal) || current.name.StartsWith("m_FogKeep",StringComparison.Ordinal))
                        current.boolValue=false;
            }
            graphics.ApplyModifiedPropertiesWithoutUndo();
        }
        QualitySettings.antiAliasing = 0;
        QualitySettings.shadows = ShadowQuality.Disable;
        QualitySettings.softParticles = false;
        QualitySettings.realtimeReflectionProbes = false;
        QualitySettings.pixelLightCount = 0;
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        RenderSettings.skybox = null;
        RenderSettings.fog = false;
        if (variant != "defaults" && Read("KEEP_PROBE") != "yes")
        {
            RenderSettings.defaultReflectionMode = DefaultReflectionMode.Custom;
            RenderSettings.defaultReflectionResolution = 16;
            RenderSettings.reflectionIntensity = 0;
            RenderSettings.customReflectionTexture = null;
        }
        RenderSettings.ambientMode = AmbientMode.Flat;
        var camera = new GameObject("SlotCamera").AddComponent<Camera>();
        camera.transform.position = new Vector3(0,0,-5);
        camera.orthographic = true;
        camera.orthographicSize = 1;
        camera.allowHDR = false;
        camera.allowMSAA = false;
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(0.07f,0.13f,0.24f);
        string shaderName = "Qin/SinglePass";
#if FLOOR_URP
        Pipeline.Configure(camera, variant);
        if (variant=="defaults" || variant=="stock") shaderName = "Universal Render Pipeline/Unlit";
#else
        GraphicsSettings.defaultRenderPipeline = null;
        if (variant=="defaults" || variant=="stock") shaderName = "Unlit/Color";
#endif
#if FLOOR_CANVAS
        shaderName = "UI/Default";
        var canvas = new GameObject("Overlay", typeof(RectTransform), typeof(Canvas)).GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceOverlay;
        var image = new GameObject("Tile", typeof(RectTransform), typeof(CanvasRenderer),
            typeof(UnityEngine.UI.Image)).GetComponent<UnityEngine.UI.Image>();
        image.rectTransform.SetParent(canvas.transform, false);
        image.rectTransform.sizeDelta = new Vector2(504, 338);
        image.rectTransform.anchoredPosition = Vector2.zero;
        image.raycastTarget = false;
        image.color = new Color(.1f, .83f, .58f, 1);
        var uiShader = Shader.Find(shaderName);
        if (!uiShader) throw new InvalidOperationException("Missing " + shaderName);
        var uiMaterial = new Material(uiShader);
        AssetDatabase.CreateAsset(uiMaterial, "Assets/Overlay.mat");
        image.material = uiMaterial;
#else
        if(variant != "clear")
        {
            var quad = new GameObject("Symbol");
            var mesh = new Mesh {name="Quad"};
            mesh.vertices = new[]{new Vector3(-0.7f,-0.47f), new Vector3(-0.7f,0.47f),new Vector3(0.7f,0.47f),new Vector3(0.7f,-0.47f)};
            mesh.uv = new[]{Vector2.zero, Vector2.up, Vector2.one, Vector2.right};
            mesh.triangles = new[]{0,1,2,2,3,0};
            mesh.RecalculateBounds();
            mesh.RecalculateNormals();
            AssetDatabase.CreateAsset(mesh,"Assets/Quad.asset");
            quad.AddComponent<MeshFilter>().sharedMesh = mesh;
            var renderer = quad.AddComponent<MeshRenderer>();
            renderer.shadowCastingMode = ShadowCastingMode.Off;
            renderer.receiveShadows = false;
            renderer.lightProbeUsage = LightProbeUsage.Off;
            renderer.reflectionProbeUsage = ReflectionProbeUsage.Off;
            var shader = Shader.Find(shaderName);
            if(!shader) throw new InvalidOperationException("Missing " + shaderName);
            var material = new Material(shader);
            var tint = new Color(.1f,.83f,.58f,1);
            material.SetColor(material.HasProperty("_BaseColor")?"_BaseColor":"_Color",tint);
            AssetDatabase.CreateAsset(material,"Assets/Symbol.mat");
            renderer.sharedMaterial = material;
        }
#endif
        const string path = "Assets/Floor.unity";
        if(!EditorSceneManager.SaveScene(scene, path)) throw new Exception("Cannot save probe scene");
        if (Read("KEEP_PROBE") != "yes" && variant != "defaults")
        {
            string text = File.ReadAllText(path);
            var cleaned = System.Text.RegularExpressions.Regex.Replace(text, @"(?m)^(  m_(?:SpotCookie|LightingDataAsset): ).+$", "$1{fileID: 0}")
                .Replace("m_EnableBakedLightmaps: 1", "m_EnableBakedLightmaps: 0");
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            File.WriteAllText(path, cleaned);
            AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceSynchronousImport);
            EditorSceneManager.OpenScene(path, OpenSceneMode.Single);
        }
        AssetDatabase.SaveAssets();
        var pipeline = GraphicsSettings.currentRenderPipeline;
#if FLOOR_URP
        if (pipeline == null) throw new Exception("Missing URP after scene import");
#else
        if (pipeline != null) throw new Exception("Expected the built-in render pipeline");
#endif
        Debug.Log($"[Floor] editor={Application.unityVersion} pipeline={(pipeline ? pipeline.GetType().FullName : "BuiltIn")} mode={field.GetValue(null)} variant={variant} shader={(variant == "clear" ? "none" : shaderName)} exceptions={PlayerSettings.WebGL.exceptionSupport} args={PlayerSettings.WebGL.emscriptenArgs}");
        Directory.CreateDirectory(output);
        var report=BuildPipeline.BuildPlayer(new BuildPlayerOptions {scenes=new[]{path},target=BuildTarget.WebGL,
            locationPathName=Path.Combine(output,"Web"),options=BuildOptions.DetailedBuildReport});
        Debug.Log($"[Floor] result={report.summary.result} errors={report.summary.totalErrors} time={report.summary.totalTime.TotalSeconds}");
        if(report.summary.result!= BuildResult.Succeeded) throw new Exception("Build failed");
        File.WriteAllLines(Path.Combine(output,"packed.tsv"), report.packedAssets.SelectMany(a=>a.contents)
            .Select(o=>o.packedSize+"\t"+o.type+"\t"+o.sourceAssetPath));
    }
}
