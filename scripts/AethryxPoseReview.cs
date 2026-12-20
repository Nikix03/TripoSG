using System;
using System.IO;
using System.Linq;
using System.Globalization;
using System.Collections.Generic;
using UnityEngine;
using UnityEditor;
using UnityEditor.SceneManagement;

// Run on an unsaved instance of an existing review scene.
public static class AethryxPoseReview
{
    static string Region(string bone)
    {
        if (bone.StartsWith("cabello-")) return "hair";
        if (bone.Contains("Hand") || new[]{"Thumb","Index","Middle","Ring","Little"}.Any(bone.Contains)) return "hands";
        if (bone.Contains("Leg") || bone.Contains("Foot") || bone.Contains("Toes")) return "legs";
        if (bone.Contains("Arm") || bone.Contains("Shoulder")) return "arms";
        if (bone.Contains("Eye") || bone=="Head") return "head";
        return "trunk";
    }

    public static void Run()
    {
        var target=Environment.GetEnvironmentVariable("AETHRYX_POSE_OUTPUT");
        foreach (var asset in Environment.GetEnvironmentVariable("AETHRYX_POSE_SCENES").Split('|')) {
            EditorSceneManager.OpenScene(asset);
            var output=Path.Combine(target,Path.GetFileName(Path.GetDirectoryName(asset)));
            Directory.CreateDirectory(output);
            var animator=UnityEngine.Object.FindObjectsOfType<Animator>().Single(a=>a.isHuman);
            animator.enabled=false;
            var skins=animator.GetComponentsInChildren<SkinnedMeshRenderer>();
            var rotations=animator.GetComponentsInChildren<Transform>().ToDictionary(t=>t,t=>t.localRotation);
            Vector3[] Sample(SkinnedMeshRenderer skin) {
                var mesh=new Mesh();
                skin.BakeMesh(mesh);
                var v=mesh.vertices;
                UnityEngine.Object.DestroyImmediate(mesh);
                return v;
            }
            var rest=skins.Select(Sample).ToArray();
            var regions=skins.Select(s=>s.sharedMesh.boneWeights.Select(w=>Region(s.bones[w.boneIndex0].name)).ToArray()).ToArray();
            var face=skins.Single(r=>r.sharedMesh.GetBlendShapeIndex("Blink")>=0);
            var bounds=skins[0].bounds;
            foreach(var s in skins) bounds.Encapsulate(s.bounds);
            var camera=Camera.main;
            camera.transform.position=bounds.center+Vector3.back*bounds.size.magnitude*2;
            camera.transform.LookAt(bounds.center);
            camera.orthographicSize=bounds.extents.y*1.15f;
            var rt=new RenderTexture(540,720,24);
            camera.targetTexture=rt;
            var png=new Texture2D(540,720,TextureFormat.RGB24,false);
            using(var csv=new StreamWriter(Path.Combine(output,"regional.csv"))) {
                csv.WriteLine("pose,region,vertices,moved,max_local");
                foreach(var pose in new[]{"rest","stride","sit","crouch","arms","fist","expression"}) {
                    foreach(var pair in rotations) pair.Key.localRotation=pair.Value;
                    for(int i=0;i<face.sharedMesh.blendShapeCount;i++) face.SetBlendShapeWeight(i,0);
                    void Turn(HumanBodyBones bone,float x,float z=0) {
                        var t=animator.GetBoneTransform(bone);
                        if(!t) throw new InvalidDataException("Missing "+bone);
                        t.rotation=Quaternion.Euler(x,0,z)*t.rotation;
                    }
                    if(pose=="stride" || pose=="sit" || pose=="crouch") {
                        float bend=pose=="stride"?28:pose=="sit"?75:51;
                        Turn(HumanBodyBones.LeftUpperLeg,bend);
                        Turn(HumanBodyBones.RightUpperLeg,pose=="stride"?-20:bend);
                        Turn(HumanBodyBones.LeftLowerLeg,-bend*.9f);
                        Turn(HumanBodyBones.RightLowerLeg,pose=="stride"?-15:-bend*.9f);
                        if(pose=="crouch") Turn(HumanBodyBones.Spine,-16);
                    }
                    if(pose=="arms") { Turn(HumanBodyBones.LeftUpperArm,0,70); Turn(HumanBodyBones.RightUpperArm,0,-70); }
                    if(pose=="fist") foreach(var pair in rotations)
                        if(new[]{"Thumb","Index","Middle","Ring","Little"}.Any(pair.Key.name.Contains))
                            pair.Key.localRotation*=Quaternion.Euler(46,0,0);
                    if(pose=="expression") {
                        foreach(var shape in new[]{"Smile","Blink","vrc.v_aa"}) {
                            int index=face.sharedMesh.GetBlendShapeIndex(shape);
                            if(index<0) throw new InvalidDataException(shape);
                            face.SetBlendShapeWeight(index,shape=="Blink"?66:40);
                        }
                        Turn(HumanBodyBones.LeftEye,9); Turn(HumanBodyBones.RightEye,9);
                    }
                    var distances=new Dictionary<string,List<float>>();
                    var previews=new List<GameObject>();
                    for(int k=0;k<skins.Length;k++) {
                        var s=skins[k]; var mesh=new Mesh();s.BakeMesh(mesh);
                        var v=mesh.vertices;
                        for(int j=0;j<v.Length;j++) {
                            var group=regions[k][j];
                            if(!distances.ContainsKey(group)) distances[group]=new List<float>();
                            var delta=Vector3.Distance(rest[k][j],v[j]);
                            if(float.IsNaN(delta)||float.IsInfinity(delta)) throw new InvalidDataException("Nonfinite vertex");
                            distances[group].Add(delta);
                        }
                        var preview=new GameObject("Pose preview");
                        preview.transform.SetParent(s.transform,false);
                        preview.AddComponent<MeshFilter>().sharedMesh=mesh;
                        preview.AddComponent<MeshRenderer>().sharedMaterials=s.sharedMaterials;
                        s.enabled=false;previews.Add(preview);
                    }
                    foreach(var pair in distances)
                        csv.WriteLine(string.Join(",",pose,pair.Key,pair.Value.Count,pair.Value.Count(v=>v>1e-5f),
                            pair.Value.Max().ToString("R",CultureInfo.InvariantCulture)));
                    camera.Render();
                    RenderTexture.active=rt;
                    png.ReadPixels(new Rect(0,0,540,720),0,0);png.Apply();
                    File.WriteAllBytes(Path.Combine(output,pose+".png"),png.EncodeToPNG());
                    RenderTexture.active=null;
                    foreach(var p in previews) {
                        UnityEngine.Object.DestroyImmediate(p.GetComponent<MeshFilter>().sharedMesh);
                        UnityEngine.Object.DestroyImmediate(p);
                    }
                    foreach(var s in skins) s.enabled=true;
                }
            }
            camera.targetTexture=null;rt.Release();
            UnityEngine.Object.DestroyImmediate(rt);UnityEngine.Object.DestroyImmediate(png);
            Debug.Log("AETHRYX_POSE_OK "+asset);
        }
    }
}
