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

    static void PrepareMobileChain(Transform root, SkinnedMeshRenderer[] renderers)
    {
        var joints = root.GetComponentsInChildren<Transform>();
        if (joints.Length != 4 || joints[3].childCount != 0 ||
            !renderers.Any(r => Enumerable.Range(0,3).All(j => {
                int slot=Array.IndexOf(r.bones,joints[j]);
                return slot>=0 && r.sharedMesh.GetAllBoneWeights().ToArray()
                    .Any(w=>w.boneIndex==slot && w.weight>0);
            }))) throw new InvalidDataException("Cadena Mobile sin tres articulaciones activas");
        if (renderers.Any(r=>Array.IndexOf(r.bones,joints[3])>=0)) {
            AethryxVrchat.PrepareHairChain(root);
            return;
        }
        var type=AppDomain.CurrentDomain.GetAssemblies()
            .Select(a=>a.GetType("VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBone"))
            .First(t=>t!=null);
        if (root.GetComponent(type)) throw new InvalidDataException("PhysBone duplicado");
        using(var data=new SerializedObject(root.gameObject.AddComponent(type))) {
            data.FindProperty("rootTransform").objectReferenceValue=root;
            data.ApplyModifiedPropertiesWithoutUndo();
        }
    }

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
        if (folder.Contains("/NikiRebirth/"))
        {
            var hand = animator.GetBoneTransform(HumanBodyBones.LeftHand);
            body = renderers.OrderByDescending(r => {
                var index = Array.IndexOf(r.bones, hand);
                return r.sharedMesh.boneWeights.Count(w => w.boneIndex0 == index && w.weight0 > .1f);
            }).First();
        }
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
        var mobile = folder.Contains("/Mobile-");
        var shader = Shader.Find(mobile ? "VRChat/Mobile/Toon Lit" : ".poiyomi/Poiyomi Toon");
        var usePoi = shader && shader.isSupported && !ShaderUtil.ShaderHasError(shader);
        if (mobile && !usePoi) throw new InvalidDataException("Falta el shader Mobile Toon Lit");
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
            if (name=="Hands" || name=="OtherHand") {
                center = animator.GetBoneTransform(name=="Hands"?HumanBodyBones.LeftHand:HumanBodyBones.RightHand).position;
                camera.orthographicSize=bounds.size.y*.12f;
            }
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
                    if (copy.HasProperty("_Color")) copy.SetColor("_Color",m.color);
                    AssetDatabase.CreateAsset(copy,path);
                    return copy;
                }).ToArray();
        }
        if (folder.Contains("/NikiRebirth/"))
        {
            var faceMesh = renderers.Single(r=>r.sharedMesh.GetBlendShapeIndex("Blink")>=0);
            var morphMesh=faceMesh.sharedMesh;
            var deltaVertices=new Vector3[morphMesh.vertexCount];
            foreach (var suffix in new[]{"sil","pp","ff","th","dd","kk","ch","ss","nn","rr","aa","e","ih","oh","ou"})
            {
                var index=morphMesh.GetBlendShapeIndex("vrc.v_"+suffix);
                if (index<0) throw new InvalidDataException("Falta visema "+suffix);
                morphMesh.GetBlendShapeFrameVertices(index,0,deltaVertices,null,null);
                if (suffix!="sil" && !deltaVertices.Any(v=>v.sqrMagnitude>1e-12f))
                    throw new InvalidDataException("Visema sin deformación: "+suffix);
            }
            for(int i=0;i<morphMesh.blendShapeCount;i++) {
                string shape=morphMesh.GetBlendShapeName(i);
                morphMesh.GetBlendShapeFrameVertices(i,0,deltaVertices,null,null);
                Debug.Log($"NIKI_SHAPE {shape} moved={deltaVertices.Count(v=>v.sqrMagnitude>1e-12f)}");
                if (shape=="Blink" || shape=="Smile" || shape=="Sad") {
                    var previewClip=new AnimationClip { name="Niki-"+shape };
                    string path=AnimationUtility.CalculateTransformPath(faceMesh.transform,root.transform);
                    previewClip.SetCurve(path,typeof(SkinnedMeshRenderer),"blendShape."+shape,
                        new AnimationCurve(new Keyframe(0,0),new Keyframe(.2f,100),new Keyframe(.42f,0)));
                    AssetDatabase.CreateAsset(previewClip,folder+"/Niki-"+shape+".anim");
                }
            }
            foreach(var name in new [] {"Blink","Smile","Sad","vrc.v_aa"})
            {
                var index=faceMesh.sharedMesh.GetBlendShapeIndex(name);
                faceMesh.SetBlendShapeWeight(index,100);
                var baked=new Mesh();
                faceMesh.BakeMesh(baked);
                var preview=new GameObject("Expression proof");
                preview.transform.SetParent(faceMesh.transform,false);
                preview.AddComponent<MeshFilter>().sharedMesh=baked;
                preview.AddComponent<MeshRenderer>().sharedMaterials=faceMesh.sharedMaterials;
                faceMesh.enabled=false;
                Capture(name,Vector3.back,true);
                faceMesh.enabled=true;
                faceMesh.SetBlendShapeWeight(index,0);
                UnityEngine.Object.DestroyImmediate(preview);
                UnityEngine.Object.DestroyImmediate(baked);
            }
            foreach(var chain in root.GetComponentsInChildren<Transform>()
                .Where(t=>t.name.StartsWith("cabello-largo-") && t.name.EndsWith("-junta-0")))
                if (mobile) PrepareMobileChain(chain,renderers);
                else AethryxVrchat.PrepareHairChain(chain);
            Debug.Log($"NIKI_FORGE morphs={faceMesh.sharedMesh.blendShapeCount} renderers={renderers.Length} bones={body.bones.Length}");
            Capture("Hands",Vector3.back);
            Capture("OtherHand",Vector3.back);
            GL.wireframe=true;
            try { Capture("Topology",Vector3.back); } finally { GL.wireframe=false; }
        }
        Capture("Back", Vector3.forward);
        Capture("Side", Vector3.right);
        if (folder.Contains("/NikiRebirth/")) Capture("Left",Vector3.left);
        Capture("Face", Vector3.back,true);
        arm.localRotation *= Quaternion.Euler(0,0,20);
        // Batch mode can reuse the first skinned frame. Render the explicitly baked pose.
        var pose = new GameObject("Baked pose");
        pose.transform.SetParent(body.transform, false);
        pose.AddComponent<MeshFilter>().sharedMesh = after;
        pose.AddComponent<MeshRenderer>().sharedMaterials = body.sharedMaterials;
        body.enabled = false;
        var extras = new System.Collections.Generic.List<GameObject>();
        if (folder.Contains("/NikiRebirth/"))
        {
            foreach(var r in renderers.Where(r=>r!=body)){
                var temp = new GameObject("Pose accessory");
                extras.Add(temp);
                temp.transform.SetParent(r.transform,false);
                var m = new Mesh();
                r.BakeMesh(m);
                temp.AddComponent<MeshFilter>().sharedMesh=m;
                temp.AddComponent<MeshRenderer>().sharedMaterials=r.sharedMaterials;
                r.enabled=false;
            }
        }
        Capture("Arm", Vector3.back);
        foreach(var temp in extras){
            UnityEngine.Object.DestroyImmediate(temp.GetComponent<MeshFilter>().sharedMesh);
            UnityEngine.Object.DestroyImmediate(temp);
        }
        foreach(var r in renderers) r.enabled=true;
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
        if (folder.Contains("/NikiRebirth/"))
        {
            var descriptor=root.GetComponents<Component>().FirstOrDefault(c=>c.GetType().Name=="VRCAvatarDescriptor");
            if (!descriptor) throw new InvalidDataException("No VRChat descriptor");
            var data=new SerializedObject(descriptor);
            var face=renderers.Single(r=>r.sharedMesh.GetBlendShapeIndex("Blink")>=0);
            var eyes=data.FindProperty("customEyeLookSettings.eyelidsSkinnedMesh");
            var ids=data.FindProperty("customEyeLookSettings.eyelidsBlendshapes");
            var kind=data.FindProperty("customEyeLookSettings.eyelidType");
            if (eyes!=null && ids!=null && ids.isArray && kind!=null &&
                kind.propertyType==SerializedPropertyType.Enum && Array.IndexOf(kind.enumNames,"Blendshapes")>=0) {
                kind.enumValueIndex=Array.IndexOf(kind.enumNames,"Blendshapes");
                eyes.objectReferenceValue=face;
                ids.arraySize=3;
                for(int i=0;i<3;i++) ids.GetArrayElementAtIndex(i).intValue=i==0?face.sharedMesh.GetBlendShapeIndex("Blink"):-1;
                data.ApplyModifiedPropertiesWithoutUndo();
            }
            Debug.Log($"NIKI_DESCRIPTOR visemes={data.FindProperty("VisemeBlendShapes")?.arraySize} eyeLook={data.FindProperty("enableEyeLook")?.boolValue} lids={eyes?.objectReferenceValue!=null} physics={root.GetComponentsInChildren<Component>().Count(c=>c && c.GetType().Name=="VRCPhysBone")}");
            foreach(var id in new[]{ HumanBodyBones.LeftEye, HumanBodyBones.RightEye,HumanBodyBones.LeftIndexProximal,
                   HumanBodyBones.RightIndexProximal,HumanBodyBones.RightUpperArm,HumanBodyBones.LeftLowerLeg,
                   HumanBodyBones.RightLowerLeg,HumanBodyBones.Spine,HumanBodyBones.Head }) {
                var bone=animator.GetBoneTransform(id);
                if(!bone) throw new InvalidDataException("Falta articulación: "+id);
                var rotation=bone.localRotation;
                var mesh=new Mesh();
                float maximum=0;
                foreach(var r in renderers) {
                    r.BakeMesh(mesh);
                    var initial=mesh.vertices;
                    bone.localRotation=rotation*Quaternion.Euler(0,10,0);
                    r.BakeMesh(mesh);
                    bone.localRotation=rotation;
                    var final=mesh.vertices;
                    for(int i=0;i<initial.Length;i++) maximum=Mathf.Max(maximum,Vector3.Distance(initial[i],final[i]));
                }
                UnityEngine.Object.DestroyImmediate(mesh);
                Debug.Log($"NIKI_JOINT {id} delta={maximum}");
                if (!(maximum>1e-6f) || float.IsInfinity(maximum))
                    throw new InvalidDataException("Deformación inválida: "+id);
            }
        }
        Debug.Log(AethryxVrchat.ReportPerformance(root));
        if (!PrefabUtility.SaveAsPrefabAsset(root,folder + "/Review.prefab") ||
            !EditorSceneManager.SaveScene(scene, folder + "/Review.unity"))
            throw new IOException("No se pudo guardar la revisión");
        AssetDatabase.SaveAssets();
        Debug.Log($"AETHRYX_REVIEW_OK arm={displacement} poi={usePoi} materials={materials.Length} clip={clip != null} textures={materials.Count(m => m.mainTexture)}");
    }
}
