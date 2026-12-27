using System;
using System.Collections.Generic;
using UnityEngine;

namespace AethryxGenesis
{
    // Scene-only controls. The prefab stays independent of the review scene.
    public sealed class GenesisReview : MonoBehaviour
    {
        public Animator avatar;
        public Camera lens;
        public float yaw, pitch, zoom = 1;
        public bool portrait;
        [NonSerialized] public float previewTime=-1;
        public int motion, expression;
        public static readonly string[] Poses = {"Reposo","Caminar","Saludo","Manos","Rodillas","Cabello"};
        public static readonly string[] Faces = {"Natural","Smile","Frown","Surprise","Blink","Visemas","Mirada"};
        public static readonly string[] Speech = "sil pp ff th dd kk ch ss nn rr aa e ih oh ou".Split(' ');
        readonly Dictionary<Transform,Quaternion> rest = new Dictionary<Transform,Quaternion>();
        readonly Dictionary<string,Transform> bones = new Dictionary<string,Transform>();
        readonly List<(SkinnedMeshRenderer skin,int index,string name)> shapes =
            new List<(SkinnedMeshRenderer,int,string)>();
        public int ShapeCount => shapes.Count;
        Vector3 bindHips;
        float ground;

        void Setup()
        {
            foreach (var t in avatar.GetComponentsInChildren<Transform>()) {
                bones[t.name] = t;
                rest[t] = t.localRotation;
            }
            foreach (var skin in avatar.GetComponentsInChildren<SkinnedMeshRenderer>()) {
                var mesh = skin.sharedMesh;
                for (int i=0; i<mesh.blendShapeCount; ++i) {
                    var key = mesh.GetBlendShapeName(i);
                    int prefix = key.IndexOf("vrc.v_", StringComparison.Ordinal);
                    shapes.Add((skin,i,prefix<0 ? key.Substring(key.LastIndexOf('.')+1) : key.Substring(prefix)));
                }
            }
            bindHips=bones["Hips"].localPosition;
            ground=Mathf.Min(bones["LeftFoot"].position.y,bones["RightFoot"].position.y);
        }

        void Rotate(string bone,Vector3 axis,float angle)
        {
            if (bones.TryGetValue(bone,out var t))
                t.Rotate(axis,angle,Space.World);
        }

        public void Sample(float time)
        {
            if (rest.Count==0) Setup();
            foreach (var pair in rest) pair.Key.localRotation = pair.Value;
            bones["Hips"].localPosition=bindHips;
            float wave = Mathf.Sin(time*4);
            for (int s=-1; s<=1; s+=2) {
                string side = s>0 ? "Left":"Right";
                if (motion==1) {
                    Rotate(side+"UpperLeg", Vector3.right, 19*wave*s);
                    Rotate(side+"LowerLeg", Vector3.right, -24*Mathf.Max(0,wave*s));
                    Rotate(side+"UpperArm", Vector3.right, -12*wave*s);
                }
                if (motion==2 && s>0) {
                    Rotate(side+"Shoulder", Vector3.forward, -14);
                    Rotate(side+"UpperArm", Vector3.forward, -47);
                    Rotate(side+"LowerArm", Vector3.forward, -66);
                    Rotate(side+"Hand", Vector3.forward, 19*wave);
                }
                if (motion==3 || motion==2) {
                    foreach (var digit in new[]{"Thumb","Index","Middle","Ring","Little"})
                        foreach (var joint in new[]{"Proximal","Intermediate","Distal"})
                            Rotate(side+digit+joint, Vector3.right, -(wave+1)*16);
                }
                if (motion==4) {
                    Rotate(side+"UpperLeg",Vector3.right,28+wave*12);
                    Rotate(side+"LowerLeg",Vector3.right,-54-24*wave);
                    Rotate(side+"Foot",Vector3.right,26+wave*12);
                }
                if (motion==5) {
                    Rotate(side+"Locks",Vector3.forward,s*wave*8);
                    Rotate(side+"Tips",Vector3.forward,s*wave*14);
                    Rotate(side+"Earring",Vector3.forward,wave*15);
                }
            }
            if (motion==1 || motion==4) {
                float h=Mathf.Min(bones["LeftFoot"].position.y,bones["RightFoot"].position.y);
                bones["Hips"].position+=Vector3.up*(ground-h);
            }
            float blink = Mathf.Clamp01(1-Mathf.Abs(time%3.4f-2.9f)*9);
            string pose = expression==5 ? "vrc.v_"+Speech[(int)(time*3)%15] : Faces[expression];
            foreach (var slot in shapes) {
                float w = slot.name==pose ? 1 : slot.name=="Blink" ? blink : 0;
                if (expression==6 && slot.name==(wave>0?"LookRight":"LookLeft"))
                    w = Mathf.Abs(wave)*(1-blink);
                slot.skin.SetBlendShapeWeight(slot.index,w*100);
            }
            Vector3 center = avatar.transform.position+Vector3.up*(portrait?1.513f:.846f);
            lens.transform.position = center+Quaternion.Euler(pitch,yaw,0)*Vector3.forward*3;
            lens.transform.LookAt(center);
            lens.orthographicSize = (portrait?.217f:.926f)*zoom;
        }

        void LateUpdate()
        {
            if (Input.GetMouseButton(1)) {
                yaw += Input.GetAxis("Mouse X")*4;
                pitch = Mathf.Clamp(pitch-Input.GetAxis("Mouse Y")*3,-70,70);
            }
            zoom = Mathf.Clamp(zoom-Input.mouseScrollDelta.y*.07f,.38f,2.2f);
            if (Input.GetKeyDown(KeyCode.F)) portrait=!portrait;
            Sample(previewTime>=0?previewTime:Time.timeSinceLevelLoad);
        }

        void OnGUI()
        {
            GUILayout.BeginArea(new Rect(14,14,350,230), GUI.skin.box);
            GUILayout.Label("AETHRYX    /    GENESIS 027");
            motion = GUILayout.SelectionGrid(motion,Poses,3);
            expression = GUILayout.SelectionGrid(expression,Faces,4);
            if (GUILayout.Button(portrait?"Cuerpo completo   F":"Retrato   F")) portrait=!portrait;
            GUILayout.Label("Botón derecho para orbitar  ·  Rueda para zoom");
            yaw = GUILayout.HorizontalSlider(yaw,-180,180);
            GUILayout.EndArea();
        }
    }
}
