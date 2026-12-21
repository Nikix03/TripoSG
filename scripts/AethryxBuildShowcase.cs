using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;
using VRC.SDK3.Avatars.Components;
using VRC.SDKBase.Validation.Performance;
using VRC.SDKBase.Validation.Performance.Stats;

[InitializeOnLoad]
public static class AethryxBuildShowcase
{
    const string Folder = "Assets/AETHRYX/FinalManifestation/Showcase";
    const string ScenePath = Folder + "/AETHRYX_Niki_Apotheosis_Showcase.unity";

    const string Session = "AETHRYX.Showcase.Capture";
    static string Output => Environment.GetEnvironmentVariable("AETHRYX_MANIFESTATION");
    static double next;
    static int frame, movieFrame;
    static AethryxBuildShowcase() { EditorApplication.update += ReviewFrame; }

    public static void Run()
    {
        string source = File.ReadAllText(Path.Combine(Output,"Evidence/source-prefab.txt")).Trim();
        if (!AssetDatabase.IsValidFolder(Folder)) AssetDatabase.CreateFolder("Assets/AETHRYX/FinalManifestation","Showcase");
        string prefab = Folder + "/Niki_Final_PC.prefab";
        if (!AssetDatabase.LoadAssetAtPath<GameObject>(prefab) && !AssetDatabase.CopyAsset(source, prefab))
            throw new IOException("Prefab copy failed");
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var model = (GameObject)PrefabUtility.InstantiatePrefab(AssetDatabase.LoadAssetAtPath<GameObject>(prefab));
        var animator = model.GetComponentInChildren<Animator>();
        var descriptor = model.GetComponentInChildren<VRCAvatarDescriptor>();
        var skins = model.GetComponentsInChildren<SkinnedMeshRenderer>();
        if (!animator.isHuman || !animator.avatar.isValid || !descriptor || descriptor.VisemeBlendShapes.Length != 15)
            throw new InvalidDataException("Avatar validation failed");
        var perf = new AvatarPerformanceStats(false);
        AvatarPerformance.CalculatePerformanceStats(model.name, model, perf, false);
        var bounds = skins[0].bounds;
        foreach (var skin in skins) bounds.Encapsulate(skin.bounds);
        string report = $"Humanoid={animator.isHuman}, valid={animator.avatar.isValid}, SDK PC={perf.GetPerformanceRatingForCategory(AvatarPerformanceCategory.Overall)}, bounds={bounds}, scale={model.transform.lossyScale}, forward={model.transform.forward}, eyes={descriptor.enableEyeLook}, physBones={model.GetComponentsInChildren<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>().Length}, visemes={string.Join(",", descriptor.VisemeBlendShapes)}, renderers={skins.Length}, materials={skins.Sum(s => s.sharedMaterials.Length)}";
        File.WriteAllText(Path.Combine(Output,"Evidence/SDK.txt"), report);
        // AV3 emulators replace descriptor-bearing scene instances on entering Play Mode.
        // Only the showcase instance is unpacked. The standalone PC prefab retains its SDK components.
        PrefabUtility.UnpackPrefabInstance(model, PrefabUnpackMode.Completely, InteractionMode.AutomatedAction);
        UnityEngine.Object.DestroyImmediate(descriptor);
        foreach (var physics in model.GetComponentsInChildren<VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone>())
            UnityEngine.Object.DestroyImmediate(physics);
        var viewer = new GameObject("Inspection").AddComponent<AethryxShowcase>();
        viewer.avatar = animator;
        Camera CameraAt(string name, Vector3 center, float size) {
            var cam = new GameObject(name).AddComponent<Camera>();
            cam.transform.position = center + Vector3.back * bounds.size.magnitude * 2;
            cam.transform.LookAt(center); cam.orthographic = true; cam.orthographicSize = size;
            cam.clearFlags = CameraClearFlags.SolidColor; cam.backgroundColor = new Color(.16f,.18f,.23f);
            return cam;
        }
        viewer.fullBody = CameraAt("Cuerpo",bounds.center,bounds.extents.y * 1.14f);
        viewer.fullBody.tag = "MainCamera";
        var head = animator.GetBoneTransform(HumanBodyBones.Head);
        viewer.portrait = CameraAt("Rostro",head.position + Vector3.up * bounds.size.y * .065f,bounds.size.y * .18f);
        viewer.portrait.enabled = false;
        var light = new GameObject("Luz principal").AddComponent<Light>();
        light.type = LightType.Directional; light.transform.rotation = Quaternion.Euler(28, -30, 0);
        RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
        RenderSettings.ambientLight = Color.gray;
        EditorSceneManager.SaveScene(scene,ScenePath);
        AssetDatabase.SaveAssets();
        var dependencies = AssetDatabase.GetDependencies(new[]{ScenePath,prefab},true).Where(p=>p.StartsWith("Assets/")).ToArray();
        AssetDatabase.ExportPackage(dependencies,Path.Combine(Output,"Niki_Apotheosis.unitypackage"),ExportPackageOptions.Default);
        foreach (var asset in dependencies) {
            string dest = Path.Combine(Output,"Unity",asset);
            Directory.CreateDirectory(Path.GetDirectoryName(dest));
            File.Copy(asset,dest,true); File.Copy(asset+".meta",dest+".meta",true);
        }
        SessionState.SetBool(Session,true);
        EditorApplication.EnterPlaymode();
    }

    static void ReviewFrame()
    {
        if (!SessionState.GetBool(Session,false) || !EditorApplication.isPlaying || EditorApplication.isPaused ||
            Time.frameCount < 6 || EditorApplication.timeSinceStartup < next) return;
        try {
            var v = UnityEngine.Object.FindObjectOfType<AethryxShowcase>();
            if (!v || !v.avatar || !v.IsReady) throw new InvalidOperationException("Missing active showcase rig in Play Mode");
            if (frame == 13) {
                Time.captureFramerate = 15;
                int segment = movieFrame / 24;
                v.motion = segment % 7; v.expression = segment >= 7 ? 1 + (segment - 7) % 5 : 0;
                v.closeUp = segment >= 7; v.orbit = segment == 6 ? 2 * (movieFrame % 24) : 0;
                Capture(v.closeUp ? v.portrait : v.fullBody,Path.Combine(Output,"Evidence/Frames",$"{movieFrame:D4}.jpg"),true);
                movieFrame++;
                if (movieFrame == 288) {
                    SessionState.SetBool(Session,false); Debug.Log("AETHRYX_PLAY_OK frames=288");
                    EditorApplication.ExitPlaymode(); EditorApplication.Exit(0);
                }
                return;
            }
            if (frame > 0) {
                var cam = v.closeUp ? v.portrait : v.fullBody;
                Capture(cam,Path.Combine(Output,$"UnityCaptures/{frame:D2}-{AethryxShowcase.Motions[v.motion]}-{v.expression}.png"),false);
            }
            if (frame == 12) {
                Directory.CreateDirectory(Path.Combine(Output,"Evidence/Frames")); frame++; return;
            }
            v.motion = frame < 7 ? frame : 0; v.expression = frame < 7 ? 0 : frame-6;
            v.closeUp = frame >= 7; v.orbit = frame == 6 ? 155 : 0;
            frame++; next = EditorApplication.timeSinceStartup + .75;
        } catch (Exception e) { Debug.LogException(e); SessionState.SetBool(Session,false); EditorApplication.Exit(2); }
    }

    static void Capture(Camera cam,string path,bool jpeg)
    {
        var rt = RenderTexture.GetTemporary(640,800,24);
        var old = RenderTexture.active;
        cam.targetTexture = rt; cam.Render(); RenderTexture.active = rt;
        var tex = new Texture2D(640,800,TextureFormat.RGB24,false);
        tex.ReadPixels(new Rect(0,0,640,800),0,0); tex.Apply();
        File.WriteAllBytes(path, jpeg ? tex.EncodeToJPG(88) : tex.EncodeToPNG());
        cam.targetTexture = null; RenderTexture.active = old; RenderTexture.ReleaseTemporary(rt);
        UnityEngine.Object.Destroy(tex);
    }
}
