using System;
using System.Linq;
using UnityEditor;
using UnityEngine;

// Supplemental round-trip on versioned FBX copies, isolated from the GLB prefabs.
public static class NikiFbxValidation
{
    public static void Run()
    {
        var folder = Environment.GetEnvironmentVariable("AETHRYX_FBX_BATCH");
        if (!System.Text.RegularExpressions.Regex.IsMatch(folder, @"^Assets/AETHRYX/Production/NikiRebirth/FBX-[a-f0-9]{12}$"))
            throw new ArgumentException("Unexpected FBX folder");
        foreach (var profile in new[]{"PC","Showcase"})
        {
            var path = folder + "/" + profile + "/Niki_Final.fbx";
            var importer = (ModelImporter)AssetImporter.GetAtPath(path);
            importer.importBlendShapes = true;
            importer.animationType = ModelImporterAnimationType.Human;
            importer.avatarSetup = ModelImporterAvatarSetup.CreateFromThisModel;
            importer.SaveAndReimport();
            var asset = AssetDatabase.LoadAssetAtPath<GameObject>(path);
            var avatar = asset.GetComponent<Animator>()?.avatar;
            var root = (GameObject)UnityEngine.Object.Instantiate(asset);
            var skins = root.GetComponentsInChildren<SkinnedMeshRenderer>();
            Debug.Log($"NIKI_FBX {profile} human={avatar && avatar.isValid && avatar.isHuman} skins={skins.Length} shapes={skins.Sum(s=>s.sharedMesh.blendShapeCount)} triangles={skins.Sum(s=>s.sharedMesh.triangles.Length)/3}");
            if (!avatar || !avatar.isValid || !avatar.isHuman || skins.Length == 0)
                throw new InvalidOperationException("FBX sin Humanoid válido o sin malla articulada: " + profile);
            foreach (var bone in new[]{"LeftUpperArm","RightLowerArm","LeftIndexProximal","RightThumbDistal","LeftEye","RightEye","LeftUpperLeg","RightLowerLeg","RightFoot","Head","cabello-largo-L-junta-0"})
            {
                var joint = root.GetComponentsInChildren<Transform>().Single(t=>t.name==bone);
                var saved = joint.localRotation;
                float peak = 0;
                var m = new Mesh();
                foreach (var s in skins)
                {
                    s.BakeMesh(m);
                    var original = m.vertices;
                    joint.localRotation *= Quaternion.Euler(0,0,15);
                    s.BakeMesh(m);
                    joint.localRotation = saved;
                    peak = Mathf.Max(peak,original.Zip(m.vertices,Vector3.Distance).Max());
                }
                UnityEngine.Object.DestroyImmediate(m);
                Debug.Log($"NIKI_JOINT {profile} {bone} delta={peak}");
                if (!(peak > 1e-6f) || float.IsInfinity(peak))
                    throw new InvalidOperationException("Deformación FBX inválida: " + profile + "/" + bone);
            }
            UnityEngine.Object.DestroyImmediate(root);
        }
    }
}
