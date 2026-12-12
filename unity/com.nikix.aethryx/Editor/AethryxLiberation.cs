using System;
using System.Linq;
using UnityEditor;
using UnityEngine;

namespace Nikix.Aethryx
{
    public static class AethryxLiberation
    {
        [MenuItem("AETHRYX/Research/617 - Create Poiyomi and dynamics copy")]
        public static void ConvertSelection()
        {
            var selected = Selection.activeGameObject;
            if (selected == null || !selected.GetComponentsInChildren<Transform>(true)
                    .Any(t => t.name == "cabello-largo-617-junta-0"))
                throw new InvalidOperationException("Selecciona la raíz del rig experimental 617 con cadena.");
            var copy = AethryxPoiyomi.ConvertCopy(selected);
            try
            {
                AethryxVrchat.Configure(copy);
                SaveResearchCopy(copy);
                Debug.Log(AethryxVrchat.ReportPerformance(copy));
            }
            finally { UnityEngine.Object.DestroyImmediate(copy); }
        }

        // Invoke on a transient converted instance. Keep all generated assets separate.
        public static void SaveResearchCopy(GameObject instance)
        {
            var chain = instance.GetComponentsInChildren<Transform>(true)
                .Single(t => t.name == "cabello-largo-617-junta-0");
            var skirt = instance.GetComponentsInChildren<SkinnedMeshRenderer>(true)
                .Single(r => r.name == "falda-candidata");
            var animator = instance.GetComponent<Animator>();
            var chest = animator.GetBoneTransform(HumanBodyBones.Chest);
            var type = AppDomain.CurrentDomain.GetAssemblies()
                .Select(a => a.GetType("VRC.SDK3.Dynamics.PhysBone.Components.VRCPhysBoneCollider"))
                .First(t => t != null);
            var bone = AethryxVrchat.PrepareHairChain(chain);
            var collider = Undo.AddComponent(chest.gameObject, type);
            using (var data = new SerializedObject(collider))
            {
                data.FindProperty("radius").floatValue = .07f;
                data.ApplyModifiedProperties();
            }
            using (var data = new SerializedObject(bone))
            {
                var array = data.FindProperty("colliders");
                array.arraySize = 1;
                array.GetArrayElementAtIndex(0).objectReferenceValue = collider;
                data.ApplyModifiedProperties();
            }
            var folder = AssetDatabase.GenerateUniqueAssetPath("Assets/AETHRYX/Liberation617");
            AssetDatabase.CreateFolder("Assets/AETHRYX", System.IO.Path.GetFileName(folder));
            var path = AnimationUtility.CalculateTransformPath(skirt.transform, instance.transform);
            foreach (bool visible in new[] { false, true })
            {
                var clip = new AnimationClip();
                clip.SetCurve(path, typeof(SkinnedMeshRenderer), "m_Enabled",
                    AnimationCurve.Constant(0, 1, visible ? 1 : 0));
                AssetDatabase.CreateAsset(clip, folder + (visible ? "/Show.anim" : "/Hide.anim"));
                clip.SampleAnimation(instance, .5f);
                if (skirt.enabled != visible)
                    throw new InvalidOperationException("El clip no cambió la visibilidad de falda.");
            }
            var prefab = PrefabUtility.SaveAsPrefabAsset(instance, folder + "/Research.prefab");
            if (prefab == null || prefab.GetComponentInChildren(type) == null ||
                prefab.GetComponentInChildren(bone.GetType()) == null)
                throw new InvalidOperationException("Falta la dinámica capilar en el prefab.");
            Debug.Log("LX_RESEARCH collider=1 skirtClips=2 " + folder);
        }
    }
}
