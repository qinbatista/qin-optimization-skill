using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.VFX;

public static class GraphDelivery
{
    public static void Run()
    {
        string root = Path.Combine(Environment.GetEnvironmentVariable("UNITY_TASK_RUN"), "NativeVFX");
        string tag = Environment.GetEnvironmentVariable("UNITY_TEST_ASSET_TAG");
        string dest = Path.Combine(root, "Players");
        if (!Application.isBatchMode || string.IsNullOrEmpty(tag) ||
            Path.GetRelativePath(Path.Combine(root, "Project", "Assets"), Application.dataPath) != "." ||
            !File.Exists(".qin-graph-trials") || Directory.Exists(dest))
            throw new InvalidOperationException("Use a fresh disposable graph project.");

        string[] subjects = { "Embers", "Fountain", "Motes", "Leaves", "Rain" };
        string path = "Assets/" + tag + "/Fixture.unity";
        if (File.Exists(path)) throw new InvalidOperationException("Use a fresh scene path.");
        foreach (int count in new[] { 0, 1, 5 })
        {
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            Camera camera = new GameObject("Camera").AddComponent<Camera>();
            camera.transform.position = new Vector3(0, 0, -10);
            camera.orthographic = true;
            camera.orthographicSize = 3.5f;
            camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = Color.black;
            for (int i = 0; i < count; i++)
            {
                string subject = subjects[i];
                var graph = AssetDatabase.LoadAssetAtPath<VisualEffectAsset>("Assets/GraphTrials/" + subject + "-2.vfx");
                if (!graph) throw new InvalidOperationException(subject);
                new GameObject(subject).AddComponent<VisualEffect>().visualEffectAsset = graph;
            }
            if (!EditorSceneManager.SaveScene(scene, path)) throw new InvalidOperationException(path);
            string output = Path.Combine(dest, count.ToString(), "Sample.app");
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                target = BuildTarget.StandaloneOSX, locationPathName = output, scenes = new[] { path },
                options = BuildOptions.DetailedBuildReport
            });
            if (report.summary.result != BuildResult.Succeeded || report.summary.totalErrors != 0)
                throw new InvalidOperationException("Player build failed.");
            Debug.Log($"GRAPH_DELIVERY {count} graphs {report.summary.totalSize} bytes");
            using StreamWriter detail = new StreamWriter(Path.Combine(dest, count.ToString(), "packed.tsv"));
            foreach (var group in report.packedAssets)
            foreach (var item in group.contents)
                detail.WriteLine($"{item.packedSize}\t{item.sourceAssetPath}");
        }
    }
}
