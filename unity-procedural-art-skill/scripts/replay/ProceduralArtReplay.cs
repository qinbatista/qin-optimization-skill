using System;
using System.Collections;
using System.IO;
using NUnit.Framework;
using Qin.UnityEffects;
using UnityEditor;
using UnityEngine;
using UnityEngine.TestTools;
using Object = UnityEngine.Object;

public sealed class ProceduralArtReplay
{
    private const int Width = 640, Height = 360;
    private const string Original = "Assets/FlowSky2D/FlowSky2D.prefab";
    private const string Generated = "Assets/Generated/NorthernSky_Curtains.prefab";
    private Camera _camera;
    private RenderTexture _target;
    private Texture2D _pixels;
    private bool _previousMode;
    private EnterPlayModeOptions _previousOptions;
    private string _root;

    [Serializable]
    private sealed class Take
    {
        public string schema = "qin-procedural-capture/1";
        public string subject = "Aurora", camera = "XY orthographic 1", backdrop, source, revision;
        public string editor = Application.unityVersion, platform = EditorUserBuildSettings.activeBuildTarget.ToString();
        public string api = SystemInfo.graphicsDeviceType.ToString(), colorSpace = QualitySettings.activeColorSpace.ToString();
        public int width = Width, height = Height, fps = 30, frames = 150, loopStart = 16, loopFrames = 120, stopFrame = 137;
    }

    [UnitySetUp]
    public IEnumerator Prepare()
    {
        Assert.IsTrue(File.Exists(".qin-procedural-test"), "Only run in the disposable receiver.");
        _root = Environment.GetEnvironmentVariable("QIN_PROCEDURAL_CAPTURE");
        Assert.IsTrue(Path.IsPathRooted(_root) && !Directory.Exists(_root), "Use a fresh absolute output directory.");
        _previousMode = EditorSettings.enterPlayModeOptionsEnabled;
        _previousOptions = EditorSettings.enterPlayModeOptions;
        EditorSettings.enterPlayModeOptionsEnabled = true;
        EditorSettings.enterPlayModeOptions = EnterPlayModeOptions.DisableDomainReload;
        yield return new EnterPlayMode(expectDomainReload: false);
        _camera = new GameObject("Procedural comparison").AddComponent<Camera>();
        _camera.enabled = false;
        _camera.orthographic = true;
        _camera.orthographicSize = 1;
        _camera.aspect = (float)Width / Height;
        _camera.clearFlags = CameraClearFlags.SolidColor;
        _camera.transform.position = new Vector3(0, 0, -3);
        _camera.allowHDR = false;
        _camera.allowMSAA = false;
        _camera.cullingMask = 1 << 30;
        _target = new RenderTexture(Width, Height, 24, RenderTextureFormat.ARGB32);
        _camera.targetTexture = _target;
        _pixels = new Texture2D(Width, Height, TextureFormat.RGBA32, false);
    }

    private void Capture(string path)
    {
        _camera.Render();
        RenderTexture previous = RenderTexture.active;
        try
        {
            RenderTexture.active = _target;
            _pixels.ReadPixels(new Rect(0, 0, Width, Height), 0, 0);
            _pixels.Apply(false);
            File.WriteAllBytes(path, _pixels.EncodeToPNG());
        }
        finally { RenderTexture.active = previous; }
    }

    private IEnumerator Record(string source, string variant, string backdrop, Color background)
    {
        string folder = Path.Combine(_root, backdrop, variant);
        Directory.CreateDirectory(folder);
        Take take = new Take { source = source, revision = AssetDatabase.GetAssetDependencyHash(source).ToString(), backdrop = backdrop };
        GameObject instance = Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(source));
        instance.layer = 30;
        FlowSky2DPlayer player = instance.GetComponent<FlowSky2DPlayer>();
        MeshRenderer renderer = instance.GetComponent<MeshRenderer>();
        player.AutomaticClock = false;
        try
        {
            Assert.IsTrue(renderer.sharedMaterial.shader.isSupported);
            Assert.IsEmpty(ShaderUtil.GetShaderMessages(renderer.sharedMaterial.shader));
            Assert.IsEmpty(renderer.sharedMaterial.GetTexturePropertyNames());
            if (source == Original) player.Play(FlowSky2DCase.Aurora);
            Assert.AreEqual(FlowSky2DCase.Aurora, player.Subject);
            Assert.AreEqual(FlowSky2DStage.Prepare, player.Stage);
            _camera.backgroundColor = background;
            renderer.enabled = false;
            Capture(Path.Combine(folder, "empty.png"));
            renderer.enabled = true;
            for (int frame = 0; frame < take.frames; frame++)
            {
                if (frame == take.stopFrame) player.Stop();
                if (frame == 34 && variant == "shift") player.Advance(.25f);
                if (frame > 0 && (variant != "freeze" || frame < 45 || frame >= take.stopFrame)) player.Advance(1f / take.fps);
                Capture(Path.Combine(folder, frame.ToString("D4") + ".png"));
                if (frame % 15 == 0) yield return null;
            }
            Assert.AreEqual(FlowSky2DStage.Recycled, player.Stage);
            Assert.IsFalse(renderer.enabled);
            File.WriteAllText(Path.Combine(folder, "take.json"), JsonUtility.ToJson(take, true));
        }
        finally
        {
            instance.SetActive(false);
            Object.Destroy(instance);
        }
    }

    [UnityTest]
    public IEnumerator CheckGeneratedSet()
    {
        _camera.backgroundColor = Color.clear;
        foreach (FlowSky2DCase subject in Enum.GetValues(typeof(FlowSky2DCase)))
        {
            string path = $"Assets/Generated/Replay_{subject}.prefab";
            GameObject instance = Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>(path));
            instance.layer = 30;
            FlowSky2DPlayer player = instance.GetComponent<FlowSky2DPlayer>();
            MeshRenderer renderer = instance.GetComponent<MeshRenderer>();
            player.AutomaticClock = false;
            try
            {
                Assert.AreEqual(subject, player.Subject);
                Assert.IsTrue(renderer.sharedMaterial.shader.isSupported);
                Assert.IsEmpty(ShaderUtil.GetShaderMessages(renderer.sharedMaterial.shader));
                Assert.IsEmpty(renderer.sharedMaterial.GetTexturePropertyNames());
                player.Advance(1.2f);
                Directory.CreateDirectory(_root);
                Capture(Path.Combine(_root, subject + ".png"));
                Assert.IsTrue(Array.Exists(_pixels.GetPixels32(), pixel => pixel.a > 32), path);
                player.Stop();
                player.Advance(.4f);
                Assert.IsFalse(renderer.enabled);
            }
            finally
            {
                instance.SetActive(false);
                Object.Destroy(instance);
            }
            yield return null;
        }
    }

    [UnityTest]
    public IEnumerator CompareAurora()
    {
        Color dark = new Color(.026f, .045f, .085f, 1);
        foreach (string backdrop in new[] { "dark", "light", "transparent" })
        {
            Color background = backdrop == "dark" ? dark : backdrop == "light" ? Color.white : Color.clear;
            yield return Record(Original, "original", backdrop, background);
            yield return Record(Generated, "candidate", backdrop, background);
        }
        foreach (string control in new[] { "freeze", "shift" }) yield return Record(Generated, control, "dark", dark);
        yield return Record("Assets/Generated/NorthernSky_Dusk.prefab", "tint", "dark", dark);
    }

    [UnityTearDown]
    public IEnumerator Restore()
    {
        if (_camera != null)
        {
            _camera.targetTexture = null;
            Object.Destroy(_camera.gameObject);
        }
        if (_pixels != null) Object.Destroy(_pixels);
        if (_target != null) Object.Destroy(_target);
        yield return null;
        yield return new ExitPlayMode();
        EditorSettings.enterPlayModeOptionsEnabled = _previousMode;
        EditorSettings.enterPlayModeOptions = _previousOptions;
    }
}
