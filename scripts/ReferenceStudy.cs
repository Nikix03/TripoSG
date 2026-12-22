using System.Linq;
using UnityEngine;

// Scene-only controls for Genesis exports. No dependency on the VRChat SDK.
public class ReferenceStudy : MonoBehaviour
{
    public Transform arm;
    public Camera lens;
    public bool pose, face;
    public int expression;
    public string[] names;
    SkinnedMeshRenderer[] skins;
    Bounds bounds;
    Quaternion rest;
    float angle, zoom = 1;

    void Start()
    {
        skins = GetComponentsInChildren<SkinnedMeshRenderer>();
        rest = arm.localRotation;
        var mesh = new Mesh();
        bool first = true;
        foreach (var skin in skins)
        {
            skin.BakeMesh(mesh, true);
            foreach (var p in mesh.vertices)
            {
                var world = skin.transform.TransformPoint(p);
                if (first) bounds = new Bounds(world, Vector3.zero);
                bounds.Encapsulate(world);
                first = false;
            }
        }
        Destroy(mesh);
        names = new[]{"Neutral"}.Concat(skins.SelectMany(s =>
            Enumerable.Range(0,s.sharedMesh.blendShapeCount).Select(s.sharedMesh.GetBlendShapeName))
            .Distinct()).ToArray();
        Debug.Log("Genesis skins=" + skins.Length + " bounds=" + bounds + " shapes=" + string.Join(",",names));
    }

    void LateUpdate()
    {
        arm.localRotation = rest * Quaternion.Euler(0,0,pose ? 30*Mathf.Sin(Time.time*3) : 0);
        foreach (var skin in skins)
            for (int i=0; i<skin.sharedMesh.blendShapeCount; i++)
                skin.SetBlendShapeWeight(i,skin.sharedMesh.GetBlendShapeName(i)==names[expression] ? 85 : 0);
        var q = Quaternion.Euler(0,180+angle,0);
        var center = bounds.center + Vector3.up * (face ? bounds.size.y*.39f : 0);
        lens.orthographicSize = bounds.size.y * (face ? .16f : .65f) / zoom;
        lens.transform.SetPositionAndRotation(center+q*Vector3.back*bounds.size.y*3,q);
    }

    void OnGUI()
    {
        if (names==null || names.Length==0) return;
        GUILayout.BeginArea(new Rect(12,12,205,245),GUI.skin.box);
        GUILayout.Label("AETHRYX · Genesis");
        pose = GUILayout.Toggle(pose,"Mover brazo");
        face = GUILayout.Toggle(face,"Rostro");
        if (GUILayout.Button(names[expression]+"  >")) expression = (expression+1)%names.Length;
        GUILayout.Label("Rotación");
        angle = GUILayout.HorizontalSlider(angle,-180,180);
        GUILayout.Label("Zoom");
        zoom = GUILayout.HorizontalSlider(zoom,.5f,3);
        if (GUILayout.Button("Restablecer")) { angle=0; zoom=1; pose=face=false; expression=0; }
        GUILayout.EndArea();
    }
}
