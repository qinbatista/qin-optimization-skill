using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

// Only for the empty disposable receiver in the asset use replay.
public static class AssetUseFixture
{
    public static void Create()
    {
        if (!Application.isBatchMode || !File.Exists("fixture-only") || File.Exists("Assets/Probe.unity"))
            throw new InvalidOperationException("Expected a fresh isolated fixture.");
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var camera = new GameObject("Camera").AddComponent<Camera>();
        camera.transform.position = new Vector3(0, 0, -10);
        camera.orthographic = true;
        camera.orthographicSize = 5;
        var importer = (TextureImporter)AssetImporter.GetAtPath("Assets/Ground.png");
        importer.textureType = TextureImporterType.Sprite;
        importer.spriteImportMode = SpriteImportMode.Single;
        importer.spritePixelsPerUnit = 1000;
        importer.SaveAndReimport();
        var ground = new GameObject("Floor").AddComponent<SpriteRenderer>();
        ground.sprite = AssetDatabase.LoadAssetAtPath<Sprite>("Assets/Ground.png");
        var m = new Material(Shader.Find("Unlit/Texture"));
        m.mainTexture = AssetDatabase.LoadAssetAtPath<Texture2D>("Assets/TreeBase.png");
        AssetDatabase.CreateAsset(m, "Assets/TestSurface.mat");
        var surface = GameObject.CreatePrimitive(PrimitiveType.Quad);
        surface.transform.position = Vector3.right * 1.5f;
        surface.GetComponent<MeshRenderer>().sharedMaterial = m;
        if (!EditorSceneManager.SaveScene(scene, "Assets/Probe.unity")) throw new InvalidOperationException();
        EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene("Assets/Probe.unity", true) };
        AssetDatabase.SaveAssets();
    }
}
