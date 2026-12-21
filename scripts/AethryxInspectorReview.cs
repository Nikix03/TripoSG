using System;
using System.IO;
using UnityEditor;
using UnityEngine;
using VRC.SDK3.Avatars.Components;
using VRC.SDKBase.Validation.Performance;
using VRC.SDKBase.Validation.Performance.Stats;

// Render the actual prefab Animator inspector and the installed SDK's category ratings.
public class AethryxInspectorReview : EditorWindow
{
    Animator rig;
    Editor inspector;
    AvatarPerformanceStats stats;
    bool showSdk;
    double at;
    string output;

    public static void Run()
    {
        var window = CreateInstance<AethryxInspectorReview>();
        window.titleContent = new GUIContent("AETHRYX · Niki PC");
        window.output = Environment.GetEnvironmentVariable("AETHRYX_MANIFESTATION");
        var prefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/AETHRYX/FinalManifestation/Showcase/Niki_Final_PC.prefab");
        window.rig = prefab.GetComponentInChildren<Animator>();
        window.inspector = Editor.CreateEditor(window.rig);
        var instance = Instantiate(prefab);
        try {
            window.stats = new AvatarPerformanceStats(false);
            AvatarPerformance.CalculatePerformanceStats(prefab.name,instance,window.stats,false);
        } finally { DestroyImmediate(instance); }
        window.position = new Rect(120,110,640,600);
        window.ShowUtility(); window.Focus();
        window.at = EditorApplication.timeSinceStartup + 4;
        EditorApplication.update += window.Record;
    }

    void OnGUI()
    {
        if (!rig) return;
        GUILayout.Space(36);
        EditorGUILayout.LabelField("Niki_Final_PC.prefab",EditorStyles.boldLabel);
        if (showSdk) {
            EditorGUILayout.LabelField("VRChat SDK · AvatarPerformance · Windows PC",EditorStyles.boldLabel);
            foreach (var name in new[]{"Overall","PolyCount","AABB","SkinnedMeshCount","MaterialCount","BoneCount","PhysBoneComponentCount","PhysBoneTransformCount"}) {
                if (Enum.TryParse(name,out AvatarPerformanceCategory category))
                    EditorGUILayout.LabelField(name,stats.GetPerformanceRatingForCategory(category).ToString());
            }
            EditorGUILayout.ObjectField("Descriptor",rig.GetComponent<VRCAvatarDescriptor>(),typeof(VRCAvatarDescriptor),true);
        } else {
            EditorGUILayout.ObjectField("Avatar",rig.avatar,typeof(Avatar),false);
            EditorGUILayout.LabelField("Humanoid",rig.isHuman.ToString());
            EditorGUILayout.LabelField("Avatar válido",rig.avatar.isValid.ToString());
            inspector.DrawHeader();
            inspector.OnInspectorGUI();
        }
    }

    void Record()
    {
        if (EditorApplication.timeSinceStartup < at) { Repaint(); return; }
        try {
            var size = position.size;
            int w = (int)size.x - 8, h = (int)size.y - 38;
            var pixels = UnityEditorInternal.InternalEditorUtility.ReadScreenPixel(position.position + new Vector2(4,32),w,h);
            var tex = new Texture2D(w,h,TextureFormat.RGB24,false);
            tex.SetPixels(pixels); tex.Apply();
            File.WriteAllBytes(Path.Combine(output,"UnityCaptures",showSdk ? "SDK-PC.png" : "Inspector-Humanoid.png"),tex.EncodeToPNG());
            DestroyImmediate(tex);
            if (!showSdk) { showSdk = true; at = EditorApplication.timeSinceStartup + 2; Repaint(); return; }
            EditorApplication.update -= Record; Close(); EditorApplication.Exit(0);
        } catch (Exception ex) { Debug.LogException(ex); EditorApplication.update -= Record; EditorApplication.Exit(1); }
    }
}
