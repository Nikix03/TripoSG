using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.Animations;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace AethryxGenesis
{
    public static class GenesisImport
    {
        static string Output => Environment.GetEnvironmentVariable("DG_OUTPUT");
        static string Folder => Environment.GetEnvironmentVariable("DG_ASSETS");
        static string Name => Environment.GetEnvironmentVariable("DG_NAME");
        static string Asset(string file) => Folder+"/"+file;
        static string ScenePath => Asset(Name+"_Review_027.unity");

        static Material Surface(Material src)
        {
            var id = src.name.Split(new[]{"DG_"},StringSplitOptions.None).Last().Split(' ')[0];
            var shader = Shader.Find("AETHRYX/Genesis027");
            if (!shader || !shader.isSupported || ShaderUtil.ShaderHasError(shader))
                throw new Exception("Shader Genesis no disponible");
            var material = new Material(shader);
            var path = Asset("Textures/"+id+".png");
            if (File.Exists(path)) {
                var importer = (TextureImporter)AssetImporter.GetAtPath(path);
                importer.maxTextureSize = 4096;
                importer.textureCompression = TextureImporterCompression.Uncompressed;
                importer.SaveAndReimport();
                material.mainTexture = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
                material.color = Color.white;
            } else material.color = src.color;
            material.SetFloat("_Gloss",id=="Gold"?.66f:id=="Silk"?.11f:.035f);
            AssetDatabase.CreateAsset(material,Asset("DG_"+id+".mat"));
            return material;
        }

        static void Capture(Camera camera,string label)
        {
            // Sample only after the live scene has updated the skinned meshes.
            var previous = RenderTexture.active;
            var rt = RenderTexture.GetTemporary(900,1200,24,RenderTextureFormat.ARGB32,RenderTextureReadWrite.Default,4);
            var pixels = new Texture2D(rt.width,rt.height,TextureFormat.RGB24,false);
            try {
                camera.aspect=rt.width/(float)rt.height;
                camera.targetTexture=rt;
                camera.Render();
                RenderTexture.active=rt;
                pixels.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0);
                pixels.Apply();
                var first = pixels.GetPixel(0,0);
                if (!pixels.GetPixels32().Any(c=>Mathf.Abs(c.r/255f-first.r)>.1f))
                    throw new Exception("Captura vacía "+label);
                File.WriteAllBytes(Path.Combine(Output,label+".png"),pixels.EncodeToPNG());
            } finally {
                camera.ResetAspect();
                camera.targetTexture=null;
                RenderTexture.active=previous;
                RenderTexture.ReleaseTemporary(rt);
                UnityEngine.Object.DestroyImmediate(pixels);
            }
        }

        static bool ConfigureVRChat(GameObject root,SkinnedMeshRenderer[] skins)
        {
            var sdk=AppDomain.CurrentDomain.GetAssemblies()
                .Select(a=>a.GetType("VRC.SDK3.Avatars.Components.VRCAvatarDescriptor")).FirstOrDefault(t=>t!=null);
            if (sdk==null) return false;
            var lips=skins.Single(s=>s.sharedMesh.GetBlendShapeIndex("vrc.v_aa")>=0);
            var descriptor=root.AddComponent(sdk);
            using (var data=new SerializedObject(descriptor)) {
                var mode=data.FindProperty("lipSync");
                int index=Array.IndexOf(mode.enumNames,"VisemeBlendShape");
                if (index<0) throw new Exception("SDK sin sincronización labial por BlendShapes");
                mode.enumValueIndex=index;
                data.FindProperty("VisemeSkinnedMesh").objectReferenceValue=lips;
                var keys=data.FindProperty("VisemeBlendShapes");
                keys.arraySize=15;
                for (int i=0; i<15; ++i)
                    keys.GetArrayElementAtIndex(i).stringValue="vrc.v_"+GenesisReview.Speech[i];
                data.FindProperty("ViewPosition").vector3Value=new Vector3(0,1.528f,.08f);
                data.ApplyModifiedPropertiesWithoutUndo();
            }
            return true;
        }

        static void Expressions(AnimatorController controller,Transform root,SkinnedMeshRenderer[] skins)
        {
            var machine=controller.layers[0].stateMachine;
            controller.AddParameter("Expression", AnimatorControllerParameterType.Int);
            var names=new[]{"Neutral","Smile","Frown","Surprise","Blink","LookLeft","LookRight","LookUp","LookDown"};
            for (int id=0;id<names.Length;id++) {
                var clip=new AnimationClip {name=names[id]};
                foreach(var skin in skins) {
                    var path=AnimationUtility.CalculateTransformPath(skin.transform,root);
                    for(int i=0;i<skin.sharedMesh.blendShapeCount;i++) {
                        string key=skin.sharedMesh.GetBlendShapeName(i);
                        if (key.Contains("vrc.v_")) continue;
                        float weight=key.EndsWith(names[id])?100:0;
                        AnimationUtility.SetEditorCurve(clip,
                            EditorCurveBinding.FloatCurve(path,typeof(SkinnedMeshRenderer),"blendShape."+key),
                            AnimationCurve.Constant(0,1,weight));
                    }
                }
                AssetDatabase.CreateAsset(clip,Asset(names[id]+".anim"));
                var state=machine.AddState(names[id],new Vector3(280,30+id*60,0));
                state.motion=clip;
                state.writeDefaultValues=false;
                if (id==0) machine.defaultState=state;
                var change=machine.AddAnyStateTransition(state);
                change.canTransitionToSelf=false;
                change.hasExitTime=false;
                change.duration=.1f;
                change.AddCondition(AnimatorConditionMode.Equals,id,"Expression");
            }
        }

        public static void Build()
        {
            var path = Asset(Name+"_Final_027.fbx");
            var importer = (ModelImporter)AssetImporter.GetAtPath(path);
            importer.importBlendShapes=true;
            importer.importAnimation=false;
            importer.animationType=ModelImporterAnimationType.Human;
            importer.avatarSetup=ModelImporterAvatarSetup.CreateFromThisModel;
            importer.meshCompression=ModelImporterMeshCompression.Off;
            importer.isReadable=true;
            importer.SaveAndReimport();
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            var model=AssetDatabase.LoadAssetAtPath<GameObject>(path);
            var avatar=UnityEngine.Object.Instantiate(model);
            avatar.name=Name+"_027";
            var animator=avatar.GetComponent<Animator>();
            if (!animator || !animator.avatar || !animator.avatar.isValid || !animator.isHuman)
                throw new Exception("El FBX no produjo un Avatar Humanoid válido");
            var controller=AnimatorController.CreateAnimatorControllerAtPath(Asset("Genesis.controller"));
            animator.runtimeAnimatorController=controller;
            animator.cullingMode=AnimatorCullingMode.AlwaysAnimate;
            var skins=avatar.GetComponentsInChildren<SkinnedMeshRenderer>();
            Expressions(controller,avatar.transform,skins);
            var materials=new Dictionary<string,Material>();
            foreach (var skin in skins) {
                for (int i=0;i<skin.sharedMesh.blendShapeCount;i++) skin.SetBlendShapeWeight(i,0);
                var original=skin.sharedMaterial;
                if (!materials.ContainsKey(original.name)) materials[original.name]=Surface(original);
                skin.sharedMaterial=materials[original.name];
                skin.updateWhenOffscreen=true;
            }
            int textured=materials.Values.Count(m=>m.mainTexture);
            int digits=Enumerable.Range((int)HumanBodyBones.LeftThumbProximal,30)
                .Count(i=>animator.GetBoneTransform((HumanBodyBones)i)!=null);
            var keys=skins.SelectMany(s=>Enumerable.Range(0,s.sharedMesh.blendShapeCount)
                          .Select(i=>s.sharedMesh.GetBlendShapeName(i))).ToArray();
            int visemes=GenesisReview.Speech.Count(v=>keys.Any(k=>k.EndsWith("vrc.v_"+v)));
            string summary=$"Humanoid={animator.isHuman} fingers={digits} skins={skins.Length} shapes={keys.Length} visemes={visemes} textures={textured}";
            summary+=" VRChat="+ConfigureVRChat(avatar,skins);
            Debug.Log("GENESIS "+summary+" "+string.Join(",",materials.Keys));
            Debug.Log("DG_KEYS "+string.Join(",",keys.Distinct()));
            if (visemes!=15 || !keys.Any(k=>k.EndsWith("Blink")) || textured!=6 || digits!=30)
                throw new Exception("Validación incompleta "+summary);
            var prefab = PrefabUtility.SaveAsPrefabAssetAndConnect(avatar,Asset(Name+"_027.prefab"),InteractionMode.AutomatedAction);
            if (!prefab) throw new Exception("No se pudo crear el prefab");
            // Review an instance without the descriptor so VPM play-mode processors
            // do not replace the Animator referenced by the inspection controls.
            var descriptor=avatar.GetComponents<Component>().FirstOrDefault(c=>c && c.GetType().Name=="VRCAvatarDescriptor");
            if (descriptor) UnityEngine.Object.DestroyImmediate(descriptor);
            // The empty Humanoid controller otherwise writes its default muscle pose
            // before LateUpdate can read the original bind transforms.
            animator.enabled=false;
            var light=new GameObject("Portrait key").AddComponent<Light>();
            light.type=LightType.Directional;
            light.transform.rotation=Quaternion.Euler(32,209,0);
            var camera=new GameObject("Orbit").AddComponent<Camera>();
            camera.tag="MainCamera";
            camera.orthographic=true;
            camera.clearFlags=CameraClearFlags.SolidColor;
            camera.backgroundColor=new Color(.103f,.074f,.165f);
            var review=camera.gameObject.AddComponent<GenesisReview>();
            review.lens=camera;
            review.avatar=animator;
            review.Sample(0);
            if (!EditorSceneManager.SaveScene(scene,ScenePath)) throw new Exception("Guardado de escena fallido");
            AssetDatabase.SaveAssets();
            Debug.Log("GENESIS scene saved");
            File.WriteAllText(Path.Combine(Output,"Unity.txt"),summary);
        }

        // Reload the saved scene in Play mode to exercise the runtime component.
        public static void Play()
        {
            EditorSceneManager.OpenScene(ScenePath);
            SessionState.SetBool("AethryxGenesis.Run",true);
            Monitor();
            EditorApplication.EnterPlaymode();
        }

        [InitializeOnLoadMethod]
        static void Monitor()
        {
            EditorApplication.update-=ValidatePlay;
            if (SessionState.GetBool("AethryxGenesis.Run",false))
                EditorApplication.update+=ValidatePlay;
        }

        static int current=-1, waitUntil;
        static readonly (string label,float angle,bool close,int motion,int expression)[] Shots={
            ("Front",0,false,0,0),("Face",0,true,0,0),("Blink",0,true,0,4),
            ("Walk",28,false,1,1),("Wave",0,false,2,1),("Back",180,false,0,0),
            ("Side",90,false,0,0),("Play",0,false,3,6),("Speech",0,true,0,5),
            ("Knees",45,false,4,0),("Locks",160,false,5,0)
        };
        static void ValidatePlay()
        {
            if (!EditorApplication.isPlaying || Time.timeSinceLevelLoad<1 || Time.frameCount<waitUntil) return;
            try {
                var review=UnityEngine.Object.FindObjectOfType<GenesisReview>();
                if (!review || !review.avatar.avatar.isHuman || review.ShapeCount==0)
                    throw new Exception("No se inicializó la revisión");
                if (current>=0) Capture(review.lens,"Unity_"+Shots[current].label);
                if (++current<Shots.Length) {
                    var shot=Shots[current];
                    review.motion=shot.motion;
                    review.expression=shot.expression;
                    review.yaw=shot.angle;
                    review.portrait=shot.close;
                    review.previewTime=shot.label=="Speech"?3.42f:.39f;
                    waitUntil=Time.frameCount+4;
                    return;
                }
                EditorApplication.update-=ValidatePlay;
                SessionState.SetBool("AethryxGenesis.Run",false);
                File.WriteAllText(Path.Combine(Output,"Play.txt"),"Play Humanoid "+review.ShapeCount);
                EditorApplication.Exit(0);
            } catch (Exception ex) {
                EditorApplication.update-=ValidatePlay;
                SessionState.SetBool("AethryxGenesis.Run",false);
                Debug.LogException(ex);
                EditorApplication.Exit(1);
            }
        }
    }
}
