using System;
using UnityEngine;

[RequireComponent(typeof(Camera))]
public class AnimeReview : MonoBehaviour
{
    [Serializable] public class Profile
    {
        public string name;
        public float roughness, specular, scatter, fill, glint, rim;
    }
    [Serializable] public class Preset { public Profile[] profiles; }

    public Profile[] profiles;
    public Vector3 center;
    public float height;
    public int style = 1;
    public int framing;
    public bool showGuide = true;
    public float yaw, pitch, zoom = 1;
    float focus;
    [Range(-1,1)] public float lookX, lookY;
    [Range(0,1)] public float highlights = 1;
    public Texture2D[] irisAndFace;
    public Texture2D[] lite;
    MaterialPropertyBlock block;
    MeshRenderer[] surfaces;
    static readonly float[] Angles = {0, 90, 180, 39, 0, 0, 37, 90};

    void Start()
    {
        SelectStyle(style);
        View(framing);
    }

    public void SelectStyle(int index)
    {
        var profile = profiles[index];
        style = index;
        if (surfaces == null) surfaces = FindObjectsOfType<MeshRenderer>();
        if (block == null) block = new MaterialPropertyBlock();
        block.Clear();
        block.SetVector("_Surface",new Vector4(profile.roughness, profile.specular, profile.scatter, profile.fill));
        block.SetVector("_Accent",new Vector4(profile.glint, profile.rim, index == 3 ? 1 : 0, 0));
        foreach (var surface in surfaces)
            if (surface.sharedMaterial.shader.name == "Aethryx/Anime HD")
                surface.SetPropertyBlock(block);
        Gaze(lookX,lookY,highlights);
    }

    public void Gaze(float x, float y, float reflection)
    {
        lookX = Mathf.Clamp(x,-1,1);
        lookY = Mathf.Clamp(y,-1,1);
        highlights = Mathf.Clamp01(reflection);
        block.SetVector("_Gaze",new Vector4(lookX*.076f,lookY*.057f,highlights,0));
        foreach (var surface in surfaces)
        {
            if (surface.sharedMaterial.shader.name!="Aethryx/Anime HD") continue;
            var flags = surface.sharedMaterial.GetVector("_Flags");
            if (flags.w<.5f && (flags.y<.5f || flags.x>.5f)) continue;
            var maps = style==3 ? lite : irisAndFace;
            int id = flags.w<.5f ? 0 : surface.sharedMaterial.name.Contains("Rose") ? 1 : 2;
            block.SetTexture("_MainTex",maps[id]);
            surface.SetPropertyBlock(block);
        }
    }

    public void View(int index)
    {
        framing = index;
        yaw = Angles[index];
        pitch = 0;
        zoom = index == 5 ? .108f : index >= 4 ? .187f : 1;
        focus = index == 5 ? .407f : index >= 4 ? .413f : 0;
        Place();
    }

    public void Orbit(float dx, float dy, float scroll)
    {
        yaw += dx;
        pitch = Mathf.Clamp(pitch - dy,-70,70);
        zoom = Mathf.Clamp(zoom * Mathf.Exp(-.12f*scroll),.075f,1.25f);
        Place();
    }

    void Place()
    {
        var cam = GetComponent<Camera>();
        cam.orthographicSize = height * .55f * zoom * Mathf.Max(1, (framing == 5 ? 1.04f : .71f) / cam.aspect);
        var target = new Vector3(center.x, center.y + focus*height, 0);
        var rotation = Quaternion.Euler(pitch,yaw,0);
        transform.SetPositionAndRotation(target - rotation * Vector3.forward * height * 3, rotation);
    }

    void Update()
    {
        for (int i=0; i<Angles.Length; i++)
            if (Input.GetKeyDown((KeyCode)((int)KeyCode.Alpha1+i))) View(i);
        if (Input.GetKeyDown(KeyCode.F)) View(4);
        if (Input.GetKeyDown(KeyCode.M)) SelectStyle((style+1)%profiles.Length);
        if (Input.GetKeyDown(KeyCode.H)) showGuide = !showGuide;
        if (Input.GetKeyDown(KeyCode.R)) Gaze(0,0,1);
        if (Input.GetKeyDown(KeyCode.G)) Gaze(lookX,lookY,1-highlights);
        float x = Input.GetAxisRaw("Horizontal"), y = Input.GetAxisRaw("Vertical");
        if (x!=0 || y!=0) Gaze(lookX+x*Time.deltaTime*2,lookY+y*Time.deltaTime*2,highlights);
        bool drag = Input.GetMouseButton(0);
        Orbit(drag ? Input.GetAxis("Mouse X")*4 : 0,drag ? Input.GetAxis("Mouse Y")*3 : 0,Input.mouseScrollDelta.y);
    }

    void OnGUI()
    {
        if (!showGuide) return;
        GUI.Box(new Rect(12,12,222,136), "AETHRYX    /    016");
        GUI.Label(new Rect(24,36,200,116), "1–4   Cuerpo     5–8   Rostro\nM     "+profiles[style].name+
            "\nRatón    Órbita y zoom\nFlechas   Ojos    G   Brillo\nR   Centrar    H   Ocultar");
    }
}
