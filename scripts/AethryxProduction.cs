using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using Nikix.Aethryx;

public static class AethryxProduction
{
    static string Folder => Environment.GetEnvironmentVariable("AETHRYX_REVIEW_FOLDER");

    public static void Show()
    {
        EditorSceneManager.OpenScene(Folder + "/Review.unity");
        Selection.activeGameObject = GameObject.Find("GenesisAvatar");
        EditorApplication.delayCall += () => {
            if (SceneView.lastActiveSceneView != null)
                SceneView.lastActiveSceneView.LookAt(
                    Selection.activeGameObject.GetComponentsInChildren<SkinnedMeshRenderer>()
                        .OrderByDescending(r => r.sharedMesh.vertexCount).First().bounds.center,
                    Quaternion.identity, Camera.main.orthographicSize, true);
        };
    }

    public static void Build()
    {
        var folder = Folder;
        if (!folder.StartsWith("Assets/AETHRYX/Production/") || folder.Contains("..") ||
            Directory.Exists(folder)) throw new IOException("Ruta ocupada o no válida");
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        var root = AethryxImporter.Import(Environment.GetEnvironmentVariable("AETHRYX_UNITY_FIXTURE"));
        var animator = root.GetComponent<Animator>();
        if (!animator || !animator.isHuman || !animator.avatar.isValid)
            throw new InvalidDataException("Humanoid inválido");
        var origin = Path.GetDirectoryName(AssetDatabase.GetAssetPath(animator.avatar)).Replace('\\','/');
        var error = AssetDatabase.MoveAsset(origin, folder);
        if (error.Length > 0) throw new IOException(error);
        var renderers = root.GetComponentsInChildren<SkinnedMeshRenderer>();
        var body = renderers.OrderByDescending(r => r.sharedMesh.vertexCount).First();
        var arm = animator.GetBoneTransform(HumanBodyBones.LeftUpperArm);
        var saved = arm.localRotation;
        var before = new Mesh();
        var after = new Mesh();
        body.BakeMesh(before);
        arm.localRotation *= Quaternion.Euler(0,0,20);
        body.BakeMesh(after);
        arm.localRotation = saved;
        var displacement = before.vertices.Zip(after.vertices, Vector3.Distance).Max();
        if (!(displacement > .001f)) throw new InvalidDataException("Sin deformación de brazo");
        var controller = AnimatorController.CreateAnimatorControllerAtPath(folder + "/Review.controller");
        var clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(folder + "/clip-0.anim");
        controller.layers[0].stateMachine.AddState("Reposo");
        if (clip) controller.AddMotion(clip);
        animator.runtimeAnimatorController = controller;
        var shader = Shader.Find(".poiyomi/Poiyomi Toon");
        var usePoi = shader && shader.isSupported && !ShaderUtil.ShaderHasError(shader);
        var materials = renderers.SelectMany(r => r.sharedMaterials).Distinct().ToArray();
        var bounds = body.bounds;
        foreach (var r in renderers) bounds.Encapsulate(r.bounds);
        RenderSettings.ambientMode = AmbientMode.Flat;
        RenderSettings.ambientLight = new Color(.73f,.73f,.73f);
        var light = new GameObject("Key").AddComponent<Light>();
        light.type = LightType.Directional;
        light.intensity = 1.05f;
        light.transform.rotation = Quaternion.Euler(25,-25,0);
        var camera = new GameObject("Review Camera").AddComponent<Camera>();
        camera.gameObject.tag = "MainCamera";
        camera.orthographic = true;
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(.32f,.32f,.36f);
        var target = new RenderTexture(900,1200,24);
        camera.targetTexture = target;
        var image = new Texture2D(900,1200,TextureFormat.RGB24,false);
        void Capture(string name, Vector3 direction, bool face = false)
        {
            var center = face ? animator.GetBoneTransform(HumanBodyBones.Head).position + Vector3.up * bounds.size.y * .035f : bounds.center;
            camera.orthographicSize = face ? bounds.size.y * .17f : Mathf.Max(bounds.extents.y, bounds.extents.x / .75f) * 1.08f;
            camera.transform.position = center + direction * bounds.size.magnitude * 2;
            camera.transform.LookAt(center);
            camera.Render();
            var previous = RenderTexture.active;
            RenderTexture.active = target;
            image.ReadPixels(new Rect(0,0,900,1200),0,0);
            RenderTexture.active = previous;
            File.WriteAllBytes(folder + "/" + name + ".png", image.EncodeToPNG());
        }
        var oldTint = materials.Select(m => m.color).ToArray();
        foreach (var m in materials) m.color = new Color(.4f,.4f,.4f,1);
        Capture("TintComparison", Vector3.back);
        for (int i = 0; i < materials.Length; i++) materials[i].color = oldTint[i];
        Capture("Standard",Vector3.back);
        if (usePoi)
        {
            foreach (var r in renderers)
                r.sharedMaterials = r.sharedMaterials.Select(m => {
                    var path = folder + "/Toon-" + Array.IndexOf(materials,m) + ".mat";
                    var copy = AssetDatabase.LoadAssetAtPath<Material>(path);
                    if (copy) return copy;
                    copy = new Material(shader);
                    copy.SetTexture("_MainTex",m.mainTexture);
                    copy.SetColor("_Color",m.color);
                    AssetDatabase.CreateAsset(copy,path);
                    return copy;
                }).ToArray();
        }
        Capture("Back", Vector3.forward);
        Capture("Side", Vector3.right);
        Capture("Face", Vector3.back,true);
        arm.localRotation *= Quaternion.Euler(0,0,20);
        // Batch mode can reuse the first skinned frame. Render the explicitly baked pose.
        var pose = new GameObject("Baked pose");
        pose.transform.SetParent(body.transform, false);
        pose.AddComponent<MeshFilter>().sharedMesh = after;
        pose.AddComponent<MeshRenderer>().sharedMaterials = body.sharedMaterials;
        body.enabled = false;
        Capture("Arm", Vector3.back);
        body.enabled = true;
        UnityEngine.Object.DestroyImmediate(pose);
        UnityEngine.Object.DestroyImmediate(before);
        UnityEngine.Object.DestroyImmediate(after);
        arm.localRotation = saved;
        Capture("Front", Vector3.back);
        if (usePoi && ShaderUtil.ShaderHasError(shader)) throw new InvalidDataException("Error Poiyomi");
        camera.targetTexture = null;
        target.Release();
        try { AethryxVrchat.Configure(root); }
        catch (InvalidOperationException ex)
        {
            Debug.LogWarning(ex.Message);
            // An incomplete face must not advertise visemes or eye tracking.
            var type = AppDomain.CurrentDomain.GetAssemblies()
                .Select(a => a.GetType("VRC.SDK3.Avatars.Components.VRCAvatarDescriptor"))
                .FirstOrDefault(t => t != null);
            if (type == null || root.GetComponent(type)) throw;
            var descriptor = new SerializedObject(root.AddComponent(type));
            var view = descriptor.FindProperty("ViewPosition");
            var left = animator.GetBoneTransform(HumanBodyBones.LeftEye);
            var right = animator.GetBoneTransform(HumanBodyBones.RightEye);
            if (left && right && view != null)
                view.vector3Value = root.transform.InverseTransformPoint((left.position + right.position) * .5f);
            var sync = descriptor.FindProperty("lipSync");
            if (sync != null && Array.IndexOf(sync.enumNames, "Default") >= 0)
                sync.enumValueIndex = Array.IndexOf(sync.enumNames, "Default");
            descriptor.ApplyModifiedPropertiesWithoutUndo();
            Debug.Log("AETHRYX_DESCRIPTOR_REVIEW_ONLY");
        }
        catch (NotSupportedException ex) { Debug.LogWarning(ex.Message); }
        Debug.Log(AethryxVrchat.ReportPerformance(root));
        if (!PrefabUtility.SaveAsPrefabAsset(root,folder + "/Review.prefab") ||
            !EditorSceneManager.SaveScene(scene, folder + "/Review.unity"))
            throw new IOException("No se pudo guardar la revisión");
        AssetDatabase.SaveAssets();
        Debug.Log($"AETHRYX_REVIEW_OK arm={displacement} poi={usePoi} materials={materials.Length} clip={clip != null} textures={materials.Count(m => m.mainTexture)}");
    }
}
