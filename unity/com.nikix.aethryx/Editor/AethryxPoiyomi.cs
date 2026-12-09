using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;

namespace Nikix.Aethryx
{
    public static class AethryxPoiyomi
    {
        [MenuItem("Tools/AETHRYX/Crear copia con materiales Poiyomi")]
        static void ConvertSelection()
        {
            var source = Selection.activeGameObject;
            if (source == null) return;
            try { Selection.activeGameObject = ConvertCopy(source); }
            catch (InvalidOperationException error) { Debug.LogError(error.Message); }
        }

        public static GameObject ConvertCopy(GameObject source)
        {
            if (!AssetDatabase.IsValidFolder("Assets/AETHRYX")) AssetDatabase.CreateFolder("Assets", "AETHRYX");
            var folder = AssetDatabase.GenerateUniqueAssetPath("Assets/AETHRYX/Poiyomi");
            AssetDatabase.CreateFolder("Assets/AETHRYX", Path.GetFileName(folder));
            var copy = UnityEngine.Object.Instantiate(source);
            copy.name = source.name + " Poiyomi";
            try
            {
                ConvertMaterials(copy, folder);
                PrefabUtility.SaveAsPrefabAsset(copy, folder + "/GenesisPoiyomi.prefab");
                AssetDatabase.SaveAssets();
                Undo.RegisterCreatedObjectUndo(copy, "Crear copia Poiyomi");
                return copy;
            }
            catch
            {
                UnityEngine.Object.DestroyImmediate(copy);
                AssetDatabase.DeleteAsset(folder);
                throw;
            }
        }

        internal static void ConvertMaterials(GameObject copy, string folder)
        {
            var shader = Shader.Find(".poiyomi/Poiyomi Toon");
            if (shader == null || ShaderUtil.ShaderHasError(shader))
                throw new InvalidOperationException("Instala Poiyomi Toon y comprueba que el shader compile.");
            var converted = new Dictionary<Material, Material>();
            foreach (var renderer in copy.GetComponentsInChildren<Renderer>(true))
                renderer.sharedMaterials = renderer.sharedMaterials.Select(previous =>
                {
                    if (previous == null) return null;
                    if (converted.TryGetValue(previous, out var existing)) return existing;
                    bool alreadyPoiyomi = previous.shader == shader;
                    var material = new Material(shader) { name = previous.name + " Poiyomi" };
                    AssetDatabase.CreateAsset(material, $"{folder}/material-{converted.Count}.mat");
                    if (alreadyPoiyomi) material.CopyPropertiesFromMaterial(previous);
                    else CopyProperties(previous, material);
                    EditorUtility.SetDirty(material);
                    converted.Add(previous, material);
                    return material;
                }).ToArray();
        }

        static void CopyProperties(Material source, Material material)
        {
            foreach (var field in new[] { "_MainTex", "_BumpMap", "_EmissionMap", "_AlphaMask" })
            {
                if (!source.HasProperty(field) || !material.HasProperty(field)) continue;
                material.SetTexture(field, source.GetTexture(field));
                material.SetTextureOffset(field, source.GetTextureOffset(field));
                material.SetTextureScale(field, source.GetTextureScale(field));
            }
            if (source.HasProperty("_Color")) material.color = source.color;
            if (source.HasProperty("_BumpScale")) material.SetFloat("_BumpScale", source.GetFloat("_BumpScale"));
            if (source.HasProperty("_EmissionColor"))
            {
                var emission = source.GetColor("_EmissionColor");
                if (emission.maxColorComponent > 0)
                {
                    material.SetColor("_EmissionColor", emission);
                    material.SetFloat("_EnableEmission", 1);
                    material.SetFloat("_EmissionStrength", 1);
                    material.EnableKeyword("_EMISSION");
                }
            }
            string renderType = source.GetTag("RenderType", false);
            int queue = source.renderQueue;
            float sourceMode = source.HasProperty("_Mode") ? source.GetFloat("_Mode") : 0;
            bool cutout = renderType == "TransparentCutout" || source.IsKeywordEnabled("_ALPHATEST_ON") ||
                queue == (int)RenderQueue.AlphaTest || Mathf.Approximately(sourceMode, 1);
            bool blend = renderType == "Transparent" || source.IsKeywordEnabled("_ALPHABLEND_ON") ||
                queue == (int)RenderQueue.Transparent || Mathf.Approximately(sourceMode, 2);
            material.SetFloat("_Mode", cutout ? 1 : blend ? 2 : 0);
            material.SetFloat("_AlphaForceOpaque", cutout || blend ? 0 : 1);
            material.SetFloat("_Cutoff", cutout ? source.GetFloat("_Cutoff") : 0);
            if (cutout || blend)
            {
                material.renderQueue = cutout
                    ? (queue >= 2450 && queue < 3000 ? queue : (int)RenderQueue.AlphaTest)
                    : (queue >= 3000 ? queue : (int)RenderQueue.Transparent);
                material.SetOverrideTag("RenderType", cutout ? "TransparentCutout" : "Transparent");
            }
            if (blend)
            {
                material.SetInt("_SrcBlend", (int)BlendMode.SrcAlpha);
                material.SetInt("_DstBlend", (int)BlendMode.OneMinusSrcAlpha);
                material.SetInt("_ZWrite", 0);
            }
        }
    }
}
