using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;

// Compile the isolated preview project. Its assets are copies of the showcase dependencies.
public static class AethryxStandalone
{
    public static void Build()
    {
        string scene = AssetDatabase.GUIDToAssetPath(AssetDatabase.FindAssets("AETHRYX_Niki_Apotheosis_Showcase t:Scene").Single());
        foreach (var guid in AssetDatabase.FindAssets("t:Material", new[]{"Assets"})) {
            var path = AssetDatabase.GUIDToAssetPath(guid);
            var material = AssetDatabase.LoadAssetAtPath<Material>(path);
            var suffix = Path.GetFileNameWithoutExtension(path).Split('-').Last();
            string texturePath = Path.GetDirectoryName(path) + "/color-" + suffix + ".asset";
            var color = AssetDatabase.LoadAssetAtPath<Texture2D>(texturePath);
            if (!color) throw new FileNotFoundException(texturePath);
            material.shader = Shader.Find("Unlit/Texture");
            material.mainTexture = color;
            EditorUtility.SetDirty(material);
        }
        AssetDatabase.SaveAssets();
        PlayerSettings.productName = "Niki Apotheosis";
        PlayerSettings.companyName = "AETHRYX";
        PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
        PlayerSettings.defaultScreenWidth = 1100;
        PlayerSettings.defaultScreenHeight = 800;
        string dest = Path.Combine(Environment.GetEnvironmentVariable("AETHRYX_MANIFESTATION"),"Windows/Niki.exe");
        Directory.CreateDirectory(Path.GetDirectoryName(dest));
        var report = BuildPipeline.BuildPlayer(new[]{scene}, dest, BuildTarget.StandaloneWindows64,BuildOptions.None);
        if (report.summary.result != UnityEditor.Build.Reporting.BuildResult.Succeeded)
            throw new Exception(report.summary.result.ToString());
        Debug.Log($"AETHRYX_WINDOWS_OK bytes={report.summary.totalSize}");
    }
}
