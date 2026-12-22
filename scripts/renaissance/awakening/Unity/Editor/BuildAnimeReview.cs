using UnityEngine;
using UnityEditor;
using UnityEditor.SceneManagement;
using System;
using System.IO;
using System.Linq;

public static class BuildAnimeReview
{
    const string ScenePath = "Assets/Review016.unity";
    const string Pending = "Aethryx016.Testing";
    static readonly string[] Views = { "Front","Side","Back","Angle","Face","Eyes","Close","Profile" };
    static readonly string[] Colored = { "HD_Skin", "HD_Silk", "HD_Pearl", "HD_Smile" };

    static void Check(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }

    static Texture2D Texture(string name, int size = 2048)
    {
        var path = (size == 2048 ? "Assets/Textures_HD/" : "Assets/Lite/")+name+".png";
        var settings = (TextureImporter)AssetImporter.GetAtPath(path);
        settings.sRGBTexture = false;
        settings.maxTextureSize = size;
        settings.textureCompression = TextureImporterCompression.Uncompressed;
        settings.SaveAndReimport();
        var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(path);
        Check(tex && tex.width == size && tex.height == size, path);
        return tex;
    }

    static Material Remap(Material original, Shader shader)
    {
        var name = original.name;
        Check(name.StartsWith("N16_"),name);
        string role = name.Substring(4);
        string path = "Assets/Look/"+name+".mat";
        var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
        if (!mat)
        {
            mat = new Material(shader);
            AssetDatabase.CreateAsset(mat,path);
        }
        bool painted = Colored.Contains(role);
        bool eye = role == "HD_Rose" || role == "HD_Azure";
        bool skin = role == "HD_Skin" || role == "HD_Peach";
        if (role == "HD_Peach" || eye)
        {
            mat.mainTexture = Texture(role.Substring(3));
            if (eye) mat.SetTexture("_BaseIris",Texture(role.Substring(3)+"Base"));
            else mat.SetTexture("_Rough",Texture("SilkRough"));
        }
        mat.color = eye || painted || role=="HD_Peach" ? Color.white : original.color;
        mat.SetVector("_Flags",new Vector4(painted ? 1:0,skin ? 1:0,role=="HD_Silk" ? 1:0,eye ? 1:0));
        EditorUtility.SetDirty(mat);
        return mat;
    }

    public static void Run()
    {
        // Invoke only on a dedicated project through batchmode, without -quit.
        Check(Application.isBatchMode,"Run in batchmode");
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene);
        var model = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Niki_Anime_Final.fbx");
        var root = (GameObject)PrefabUtility.InstantiatePrefab(model);
        root.transform.rotation = Quaternion.Euler(0,180,0)*root.transform.rotation;
        PrefabUtility.RecordPrefabInstancePropertyModifications(root.transform);
        var shader = Shader.Find("Aethryx/Anime HD");
        Check(shader && !ShaderUtil.ShaderHasError(shader),"Shader compilation");
        if (!AssetDatabase.IsValidFolder("Assets/Look")) AssetDatabase.CreateFolder("Assets","Look");
        var renderers = root.GetComponentsInChildren<MeshRenderer>();
        var bounds = renderers[0].bounds;
        int vc = 0;
        foreach (var renderer in renderers)
        {
            var mesh = renderer.GetComponent<MeshFilter>().sharedMesh;
            Check(mesh && mesh.vertexCount>0 && renderer.sharedMaterial,renderer.name);
            var mat = Remap(renderer.sharedMaterial,shader);
            if (mat.GetVector("_Flags").x>0)
            {
                Check(mesh.HasVertexAttribute(UnityEngine.Rendering.VertexAttribute.Color),renderer.name);
                vc++;
            }
            renderer.sharedMaterial = mat;
            PrefabUtility.RecordPrefabInstancePropertyModifications(renderer);
            bounds.Encapsulate(renderer.bounds);
        }
        Debug.Log($"REVIEW_GEOMETRY {renderers.Length} VC {vc} bounds {bounds}");
        Check(renderers.Length==162 && vc==74 && Mathf.Abs(bounds.size.y-1.79434f)<.002f,"Geometry");
        var camera = new GameObject("Review camera").AddComponent<Camera>();
        camera.tag = "MainCamera";
        camera.orthographic = true;
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(.14f,.115f,.16f);
        var orbit = camera.gameObject.AddComponent<AnimeReview>();
        orbit.center = bounds.center;
        orbit.height = bounds.size.y;
        orbit.profiles = JsonUtility.FromJson<AnimeReview.Preset>(File.ReadAllText("Assets/Niki_Anime_Preset.json")).profiles;
        Check(orbit.profiles.Length==4,"Profiles");
        string[] names = {"Peach","Rose","Azure"};
        orbit.irisAndFace = names.Select(n=>Texture(n)).ToArray();
        orbit.lite = names.Select(n=>Texture(n,1024)).ToArray();
        orbit.View(0);
        if (SceneView.lastActiveSceneView)
            SceneView.lastActiveSceneView.LookAt(bounds.center,Quaternion.identity,bounds.extents.y*1.2f,true,true);
        AssetDatabase.SaveAssets();
        Check(EditorSceneManager.SaveScene(scene,ScenePath),"Save");
        EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath,true) };
        EditorSceneManager.OpenScene(ScenePath);
        SessionState.SetBool(Pending,true);
        EditorApplication.EnterPlaymode();
    }

    [InitializeOnLoadMethod]
    static void Register()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state==PlayModeStateChange.EnteredEditMode && SessionState.GetBool(Pending+".Done",false))
            {
                SessionState.SetBool(Pending+".Done",false);
                EditorApplication.delayCall += () => EditorApplication.Exit(0);
            }
            if (state==PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Pending,false))
                EditorApplication.delayCall += Test;
        };
    }

    static void Test()
    {
        SessionState.SetBool(Pending,false);
        try
        {
            Check(Application.isPlaying,"Play mode");
            var orbit = UnityEngine.Object.FindObjectOfType<AnimeReview>();
            var cam = orbit.GetComponent<Camera>();
            var mats = UnityEngine.Object.FindObjectsOfType<MeshRenderer>().Select(m=>m.sharedMaterial).Distinct().ToArray();
            Check(mats.Length==22 && mats.All(m=>m && m.shader.name=="Aethryx/Anime HD"),"Assignment");
            Check(new[]{"Rose","Azure","Peach"}.All(n=>mats.Any(m=>m.mainTexture && m.mainTexture.name==n)),"Missing texture");
            var rt = new RenderTexture(800,1000,24);
            cam.targetTexture = rt;
            var tex = new Texture2D(rt.width,rt.height,TextureFormat.RGB24,false);
            for (int i=0;i<Views.Length+5;i++)
            {
                orbit.SelectStyle(i<Views.Length || i==12 ? 1 : i-Views.Length);
                if (i==12) orbit.Gaze(.95f,-.5f,0);
                orbit.View(i<Views.Length ? i : 4);
                cam.Render();
                RenderTexture.active = rt;
                tex.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0);
                tex.Apply();
                var label = i==12 ? "Gaze" : i<Views.Length ? Views[i] : "Style"+(i-Views.Length+1);
                var pixels = tex.GetPixels32();
                Check(pixels.Count(p=>p.r>140 && p.g>60 && p.b>35)>10000,label);
                File.WriteAllBytes("../Unity_"+label+".png",tex.EncodeToPNG());
            }
            orbit.View(0);
            float original = cam.orthographicSize;
            orbit.Orbit(23,5,2);
            Check(cam.orthographicSize<original && orbit.yaw==23 && orbit.pitch==-5,"Orbit");
            Debug.Log("REVIEW_PLAY_OK 8 views, 4 styles, gaze, orbit and zoom");
            SessionState.SetBool(Pending+".Done",true);
            EditorApplication.ExitPlaymode();
        }
        catch (Exception ex)
        {
            Debug.LogException(ex);
            EditorApplication.Exit(1);
        }
    }
}
