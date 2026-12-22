using UnityEngine;
using UnityEditor;
using UnityEditor.SceneManagement;
using System.IO;

public static class BuildReview
{
    public static void Run()
    {
        var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene);
        var model = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Niki_Final.fbx");
        var root = (GameObject)PrefabUtility.InstantiatePrefab(model);
        root.transform.rotation = Quaternion.Euler(0,180,0) * root.transform.rotation;
        var shader = Shader.Find("Aethryx/Review");
        if (!shader || ShaderUtil.ShaderHasError(shader)) throw new System.Exception("Shader");
        var renderers = root.GetComponentsInChildren<MeshRenderer>();
        var bounds = renderers[0].bounds;
        int vc = 0;
        foreach (var renderer in renderers)
        {
            bounds.Encapsulate(renderer.bounds);
            var mesh = renderer.GetComponent<MeshFilter>().sharedMesh;
            var src = renderer.sharedMaterial;
            if (!src || !mesh || mesh.vertexCount == 0) throw new System.Exception(renderer.name);
            bool painted = src.name.StartsWith("VC ") && mesh.HasVertexAttribute(UnityEngine.Rendering.VertexAttribute.Color);
            if (painted) vc++;
            string path = "Assets/" + src.name + ".mat";
            var mat = AssetDatabase.LoadAssetAtPath<Material>(path);
            if (!mat)
            {
                mat = new Material(shader);
                AssetDatabase.CreateAsset(mat,path);
            }
            mat.color = painted ? Color.white : src.color;
            EditorUtility.SetDirty(mat);
            renderer.sharedMaterial = mat;
            PrefabUtility.RecordPrefabInstancePropertyModifications(renderer);
        }
        Debug.Log($"REVIEW {renderers.Length} VC {vc} bounds {bounds}");
        if (renderers.Length < 106 || vc < 60 || bounds.size.y < 1.6 || bounds.size.y > 2)
            throw new System.Exception("Geometry");
        var cam = new GameObject("Orbit").AddComponent<Camera>();
        cam.orthographic = true;
        cam.clearFlags = CameraClearFlags.SolidColor;
        cam.backgroundColor = new Color(.12f,.1f,.15f);
        var orbit = cam.gameObject.AddComponent<ReviewOrbit>();
        orbit.center = bounds.center;
        orbit.height = bounds.size.y;
        orbit.View(0,1);
        AssetDatabase.SaveAssets();
        if (!EditorSceneManager.SaveScene(scene,"Assets/Review.unity")) throw new System.Exception("Save");
        EditorSceneManager.OpenScene("Assets/Review.unity");
        orbit = Object.FindObjectOfType<ReviewOrbit>();
        cam = orbit.GetComponent<Camera>();
        var rt = new RenderTexture(640,800,24);
        cam.targetTexture = rt;
        foreach (int angle in new[]{0,90,180,360})
        {
            orbit.View(angle,angle==360 ? .17f : 1);
            cam.Render();
            RenderTexture.active = rt;
            var tex = new Texture2D(640,800,TextureFormat.RGB24,false);
            tex.ReadPixels(new Rect(0,0,640,800),0,0);
            tex.Apply();
            File.WriteAllBytes("../Unity"+angle+".png",tex.EncodeToPNG());
        }
        Debug.Log("REVIEW_OK");
    }
}
