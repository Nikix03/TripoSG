using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;

// Scene-only inspection controls. The VRChat prefab keeps its own Animator.
public class AethryxShowcase : MonoBehaviour
{
    public Animator avatar;
    public Camera fullBody, portrait;
    public int motion, expression;
    public float orbit;
    public bool closeUp;
    public static readonly string[] Motions = { "Respirar", "Caminar", "Brazos", "Rodillas", "Dedos", "Cabeza", "Cabello" };
    public static readonly string[] Faces = { "Neutral", "Blink", "Smile", "Sad", "vrc.v_aa", "Visemas" };
    readonly Dictionary<HumanBodyBones, Transform> joints = new Dictionary<HumanBodyBones, Transform>();
    readonly Dictionary<Transform, Quaternion> rest = new Dictionary<Transform, Quaternion>();
    SkinnedMeshRenderer face;
    Transform[] hair;
    Vector3 center;
    SkinnedMeshRenderer[] skins;
    Mesh sample;
    float sampleTime, height;
    float elapsed;
    int lastMotion = -1;
    public bool IsReady { get; private set; }
    public string ActiveViseme { get; private set; }
    static readonly string[] Visemes = "sil pp ff th dd kk ch ss nn rr aa e ih oh ou".Split(' ');

    void Start()
    {
        for (int i = 0; i < (int)HumanBodyBones.LastBone; i++) {
            var bone = (HumanBodyBones)i;
            var t = avatar.GetBoneTransform(bone);
            if (t) { joints[bone] = t; rest[t] = t.localRotation; }
        }
        hair = avatar.GetComponentsInChildren<Transform>().Where(t => t.name.StartsWith("cabello-largo-")).ToArray();
        foreach (var t in hair) rest[t] = t.localRotation;
        face = avatar.GetComponentsInChildren<SkinnedMeshRenderer>().First(s => s.sharedMesh.GetBlendShapeIndex("Blink") >= 0);
        skins = avatar.GetComponentsInChildren<SkinnedMeshRenderer>();
        sample = new Mesh();
        IsReady = true;
    }

    void Turn(HumanBodyBones bone, Vector3 axis, float degrees)
    {
        if (joints.TryGetValue(bone, out var t))
            t.rotation = Quaternion.AngleAxis(degrees, axis) * t.rotation;
    }

    void LateUpdate()
    {
        if (lastMotion != motion) { elapsed = 0; lastMotion = motion; }
        elapsed += Time.deltaTime;
        float wave = Mathf.Sin(elapsed * 3.2f);
        foreach (var pair in rest) pair.Key.localRotation = pair.Value;
        Turn(HumanBodyBones.Chest, Vector3.right, 1.6f * Mathf.Sin(elapsed * 2));
        if (motion == 1 || motion == 3) {
            float left = motion == 1 ? 28 * wave : 28 * (1 + wave);
            float right = motion == 1 ? -left : left;
            Turn(HumanBodyBones.LeftUpperLeg, Vector3.right, left);
            Turn(HumanBodyBones.RightUpperLeg, Vector3.right, right);
            Turn(HumanBodyBones.LeftLowerLeg, Vector3.right, -Mathf.Max(0, left) * 1.3f);
            Turn(HumanBodyBones.RightLowerLeg, Vector3.right, -Mathf.Max(0, right) * 1.3f);
            if (motion == 1) {
                Turn(HumanBodyBones.LeftUpperArm, Vector3.right, -left * .55f);
                Turn(HumanBodyBones.RightUpperArm, Vector3.right, left * .55f);
            }
        }
        if (motion == 2) {
            Turn(HumanBodyBones.LeftUpperArm, Vector3.forward, 32 * (1 + wave));
            Turn(HumanBodyBones.RightUpperArm, Vector3.forward, -32 * (1 + wave));
        }
        if (motion == 4) {
            foreach (var pair in joints)
                if ((int)pair.Key >= (int)HumanBodyBones.LeftThumbProximal && (int)pair.Key <= (int)HumanBodyBones.RightLittleDistal)
                    pair.Value.localRotation *= Quaternion.Euler(24 * (1 + wave), 0, 0);
        }
        if (motion == 5) Turn(HumanBodyBones.Head, Vector3.up, wave * 27);
        if (motion == 6) foreach (var t in hair) t.localRotation *= Quaternion.Euler(2.5f * wave, 0, 0);
        ActiveViseme = expression == 5 ? "vrc.v_" + Visemes[(int)(elapsed * 2) % Visemes.Length] : Faces[expression];
        for (int i = 0; i < face.sharedMesh.blendShapeCount; i++) {
            string key = face.sharedMesh.GetBlendShapeName(i);
            face.SetBlendShapeWeight(i, key == ActiveViseme ? 85 : 0);
        }
        if (Time.unscaledTime >= sampleTime) {
            // Animator and emulator transforms can change the mesh location on the first frame.
            // Measure posed vertices in world coordinates before framing the cameras.
            Bounds visible = default;
            bool first = true;
            foreach (var skin in skins) {
                skin.BakeMesh(sample);
                var bounds = sample.bounds;
                for (int i = 0; i < 8; i++) {
                    var corner = new Vector3((i & 1) == 0 ? bounds.min.x : bounds.max.x,
                        (i & 2) == 0 ? bounds.min.y : bounds.max.y,(i & 4) == 0 ? bounds.min.z : bounds.max.z);
                    var world = skin.transform.TransformPoint(corner);
                    if (first) { visible = new Bounds(world,Vector3.zero); first = false; }
                    else visible.Encapsulate(world);
                }
            }
            center = visible.center;
            height = Mathf.Max(.01f,visible.size.y);
            fullBody.orthographicSize = Mathf.Max(height * .59f, visible.size.x * .76f);
            portrait.orthographicSize = height * .16f;
            sampleTime = Time.unscaledTime + .2f;
        }
        var rotation = Quaternion.Euler(0, orbit, 0);
        Vector3 offset = rotation * Vector3.back * height * 2.6f;
        fullBody.transform.SetPositionAndRotation(center + offset,rotation);
        var eyeLine = center + Vector3.up * height * .385f;
        portrait.transform.SetPositionAndRotation(eyeLine + offset,rotation);
        fullBody.enabled = !closeUp; portrait.enabled = closeUp;
    }

    void OnDestroy() { if (sample) Destroy(sample); }

    void OnGUI()
    {
        GUILayout.BeginArea(new Rect(12, 12, 192, expression == 5 ? 195 : 172), GUI.skin.box);
        GUILayout.Label("Niki / Apotheosis X");
        if (GUILayout.Button(Motions[motion] + "  >")) motion = (motion + 1) % Motions.Length;
        if (GUILayout.Button(Faces[expression] + "  >")) expression = (expression + 1) % Faces.Length;
        if (GUILayout.Button(closeUp ? "Ver cuerpo" : "Ver rostro")) closeUp = !closeUp;
        GUILayout.Label("Girar personaje");
        orbit = GUILayout.HorizontalSlider(orbit, -180, 180);
        if (GUILayout.Button("Restablecer")) { motion = expression = 0; orbit = 0; closeUp = false; }
        if (expression == 5) GUILayout.Label(ActiveViseme);
        GUILayout.EndArea();
    }
}

