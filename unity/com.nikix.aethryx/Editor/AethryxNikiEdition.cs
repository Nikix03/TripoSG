using System;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;

namespace Nikix.Aethryx
{
    public static class AethryxNikiEdition
    {
        const string OptimizerType = "Anatawa12.AvatarOptimizer.MergeSkinnedMesh";
        const string TraceType = "Anatawa12.AvatarOptimizer.TraceAndOptimize";
        const string ProcessorType = "nadena.dev.ndmf.AvatarProcessor";
        const string FuryType = "com.vrcfury.api.FuryComponents";
        const string DescriptorType = "VRC.SDK3.Avatars.Components.VRCAvatarDescriptor";

        [MenuItem("Tools/AETHRYX/VRChat — Niki Edition")]
        static void PrepareSelection()
        {
            if (Selection.activeGameObject == null) return;
            try { Selection.activeObject = PreparePrefab(Selection.activeGameObject); }
            catch (Exception error) { Debug.LogError("AETHRYX: " + (error.InnerException ?? error).Message); }
        }

        public static GameObject PreparePrefab(GameObject source)
        {
            var animator = source.GetComponent<Animator>();
            if (animator == null || animator.avatar == null || !animator.avatar.isValid || !animator.avatar.isHuman)
                throw new InvalidOperationException("Niki Edition necesita un prefab Humanoid validado.");
            var descriptor = FindType(DescriptorType);
            if (descriptor == null) throw new NotSupportedException("Instala VRChat SDK Avatars.");
            if (!AssetDatabase.IsValidFolder("Assets/AETHRYX")) AssetDatabase.CreateFolder("Assets", "AETHRYX");
            var folder = AssetDatabase.GenerateUniqueAssetPath("Assets/AETHRYX/NikiEdition");
            AssetDatabase.CreateFolder("Assets/AETHRYX", Path.GetFileName(folder));
            var copy = UnityEngine.Object.Instantiate(source);
            try
            {
                if (copy.GetComponent(descriptor) == null) AethryxVrchat.Configure(copy);
                if (Shader.Find(".poiyomi/Poiyomi Toon") != null)
                    AethryxPoiyomi.ConvertMaterials(copy, folder);
                copy.name = source.name + " Niki Edition";

                var fury = FindType(FuryType);
                if (fury != null)
                    AddToggles(copy, fury);
                else
                    Debug.Log("AETHRYX: instala VRCFury para generar toggles.");

                if (FindType(OptimizerType) != null && FindType(ProcessorType) != null)
                    AddOptimizer(copy);
                else
                    Debug.Log("AETHRYX: instala NDMF y Avatar Optimizer para habilitar la optimización.");

                var prefab = PrefabUtility.SaveAsPrefabAsset(copy, folder + "/GenesisNikiEdition.prefab");
                if (prefab == null) throw new InvalidOperationException("Unity no pudo guardar Niki Edition.");
                AssetDatabase.SaveAssets();
                return prefab;
            }
            catch
            {
                AssetDatabase.DeleteAsset(folder);
                throw;
            }
            finally { UnityEngine.Object.DestroyImmediate(copy); }
        }

        public static GameObject ProcessOptimizerPreview(GameObject source, bool traceDefaults = false)
        {
            var processor = FindType(ProcessorType);
            var method = processor?.GetMethods(BindingFlags.Public | BindingFlags.Static)
                .SingleOrDefault(m => m.Name == "ManualProcessAvatar" && m.GetParameters().Length == 2 &&
                    m.GetParameters()[0].ParameterType == typeof(GameObject));
            if (method == null) throw new NotSupportedException("La API pública ManualProcessAvatar de NDMF no está disponible.");
            var copy = UnityEngine.Object.Instantiate(source);
            try
            {
                if (traceDefaults)
                {
                    var trace = FindType(TraceType);
                    if (trace == null) throw new NotSupportedException("AAO Trace and Optimize no está disponible.");
                    copy.AddComponent(trace);
                }
                else AddOptimizer(copy);
                return (GameObject)method.Invoke(null, new object[] { copy, null });
            }
            finally { UnityEngine.Object.DestroyImmediate(copy); }
        }

        static void AddOptimizer(GameObject copy)
        {
            var optimizer = FindType(OptimizerType);
            if (optimizer == null) throw new NotSupportedException("Avatar Optimizer no está disponible.");
            if (copy.GetComponentsInChildren<Transform>(true).Any(t => t.name == "cabello-consolidado"))
                throw new InvalidOperationException("Usa el prefab editable como entrada para Avatar Optimizer.");
            var trace = FindType(TraceType);
            if (trace != null && copy.GetComponent(trace) != null)
                throw new InvalidOperationException("Desactiva Trace and Optimize antes de preparar la consolidación explícita.");
            if (copy.GetComponentsInChildren(optimizer, true).Length > 0) return;

            // Keep animated expressions, eyes and toggle targets addressable by their existing paths.
            var renderers = copy.GetComponentsInChildren<SkinnedMeshRenderer>()
                .Where(r => r.enabled && r.transform.childCount == 0 && r.sharedMesh != null &&
                    r.sharedMesh.blendShapeCount == 0 && r.rootBone != null &&
                    (r.name.StartsWith("cabello-", StringComparison.Ordinal) ||
                     r.name.StartsWith("oreja-", StringComparison.Ordinal) ||
                     r.name.StartsWith("prenda-zapato-", StringComparison.Ordinal)))
                .GroupBy(r => (r.rootBone, r.shadowCastingMode, r.receiveShadows, r.quality, r.gameObject.layer));
            foreach (var group in renderers.Where(group => group.Count() > 1))
            {
                var target = new GameObject("AETHRYX AAO");
                target.transform.SetParent(copy.transform, false);
                target.layer = group.Key.layer;
                var operation = target.AddComponent(optimizer);
                var merged = target.GetComponent<SkinnedMeshRenderer>();
                merged.rootBone = group.Key.rootBone;
                merged.shadowCastingMode = group.Key.shadowCastingMode;
                merged.receiveShadows = group.Key.receiveShadows;
                merged.quality = group.Key.quality;
                optimizer.GetMethod("Initialize").Invoke(operation, new object[] { 2 });
                optimizer.GetProperty("RemoveEmptyRendererObject").SetValue(operation, false);
                var set = optimizer.GetProperty("SourceSkinnedMeshRenderers").GetValue(operation);
                var add = set.GetType().GetMethod("Add", new[] { typeof(SkinnedMeshRenderer) });
                foreach (var renderer in group) add.Invoke(set, new object[] { renderer });
            }
        }

        static void AddToggles(GameObject root, Type fury)
        {
            // Existing authoring controls retain responsibility for their targets.
            if (root.GetComponentsInChildren<MonoBehaviour>(true).Any(component => component != null &&
                component.GetType().FullName == "VF.Model.VRCFury"))
                return;
            var create = fury.GetMethod("CreateToggle", new[] { typeof(GameObject) });
            if (create == null) throw new NotSupportedException("La API pública de toggles de VRCFury no está disponible.");
            var renderers = root.GetComponentsInChildren<SkinnedMeshRenderer>()
                .Where(renderer => renderer.sharedMesh != null && renderer.sharedMesh.blendShapeCount == 0 &&
                    renderer.transform.childCount == 0).ToArray();
            foreach (var group in new[] { (Prefix: "ropa-", Label: "Ropa"), (Prefix: "accesorio-", Label: "Accesorios") })
            {
                var parts = renderers.Where(renderer => renderer.name.StartsWith(group.Prefix, StringComparison.Ordinal)).ToArray();
                if (parts.Length == 0) continue;
                var holder = new GameObject("Niki Edition " + group.Label);
                holder.transform.SetParent(root.transform, false);
                var toggle = create.Invoke(null, new object[] { holder });
                var type = toggle.GetType();
                type.GetMethod("SetMenuPath").Invoke(toggle, new object[] { "Niki Edition/" + group.Label });
                type.GetMethod("SetDefaultOn").Invoke(toggle, null);
                var actions = type.GetMethod("GetActions").Invoke(toggle, null);
                var turnOn = actions.GetType().GetMethod("AddTurnOn", new[] { typeof(GameObject) });
                foreach (var part in parts) turnOn.Invoke(actions, new object[] { part.gameObject });
            }
        }

        static Type FindType(string name) => AppDomain.CurrentDomain.GetAssemblies()
            .Select(assembly => assembly.GetType(name)).FirstOrDefault(type => type != null);
    }
}
