using System;
using System.Linq;
using UnityEditor;
using UnityEditor.Animations;
using UnityEngine;
using UnityEngine.Animations;
using UnityEngine.Playables;
using Nikix.Aethryx;
public static class AethryxBridgeSmoke {
    public static void TestAscensionX2()
    {
        try
        {
            var source = AethryxImporter.Import(Environment.GetEnvironmentVariable("AETHRYX_UNITY_FIXTURE"));
            var edition = AethryxNikiEdition.PreparePrefab(source);
            var authoring = edition.GetComponentsInChildren<MonoBehaviour>(true).Where(c => c != null).ToArray();
            int toggles = authoring.Count(c => c.GetType().FullName == "VF.Model.VRCFury");
            if (toggles != 2 || !authoring.Any(c => c.GetType().FullName ==
                "Anatawa12.AvatarOptimizer.MergeSkinnedMesh"))
                throw new InvalidOperationException("Niki Edition authoring components are incomplete.");
            Debug.Log("AETHRYX_X2_PROFILE toggles=" + toggles + " prefab=" + AssetDatabase.GetAssetPath(edition));
            AethryxVrchat.Configure(source);
            Capture(source, "fixture-original.png", new Vector3(-.45f, .08f, -1));
            ReportX2("Original", source);
            var ascension = UnityEngine.Object.Instantiate(source);
            AethryxHairCombine.Consolidate(ascension, true);
            ReportX2("Ascension", ascension);
            UnityEngine.Object.DestroyImmediate(ascension);
            var expected = FacialShapes(source);
            var optimized = AethryxNikiEdition.ProcessOptimizerPreview(source);
            ReportX2("AAO", optimized);
            if (!expected.SetEquals(FacialShapes(optimized)))
                throw new InvalidOperationException("AAO changed the fixture's facial shapes.");
            if (source.GetComponentsInChildren<SkinnedMeshRenderer>().Length != 36)
                throw new InvalidOperationException("The editable source was altered.");
            UnityEngine.Object.DestroyImmediate(source);
            Capture(optimized, "fixture-aao.png", new Vector3(-.45f, .08f, -1));
            UnityEngine.Object.DestroyImmediate(optimized);
            TestNikiEditionBuild(edition);
            EditorApplication.Exit(0);
        }
        catch (Exception exc) { Debug.LogException(exc); EditorApplication.Exit(1); }
    }

    static void TestNikiEditionBuild(GameObject edition)
    {
        var copy = UnityEngine.Object.Instantiate(edition);
        try
        {
            var api = AppDomain.CurrentDomain.GetAssemblies()
                .Select(assembly => assembly.GetType("VRC.SDKBase.Editor.BuildPipeline.VRCBuildPipelineCallbacks"))
                .FirstOrDefault(type => type != null);
            var preprocess = api?.GetMethod("OnPreprocessAvatar", new[] { typeof(GameObject) });
            if (preprocess == null || !true.Equals(preprocess.Invoke(null, new object[] { copy })))
                throw new InvalidOperationException("The SDK's offline preprocess rejected Niki Edition.");
            var descriptor = copy.GetComponents<MonoBehaviour>().Single(c => c != null &&
                c.GetType().FullName == "VRC.SDK3.Avatars.Components.VRCAvatarDescriptor");
            using (var data = new SerializedObject(descriptor))
            {
                var menu = data.FindProperty("expressionsMenu").objectReferenceValue;
                var parameters = data.FindProperty("expressionParameters").objectReferenceValue;
                var layers = data.FindProperty("baseAnimationLayers");
                var controllers = Enumerable.Range(0, layers.arraySize)
                    .Select(i => layers.GetArrayElementAtIndex(i).FindPropertyRelative("animatorController").objectReferenceValue)
                    .OfType<RuntimeAnimatorController>().ToArray();
                if (menu == null || parameters == null ||
                    !controllers.Any(controller => controller.animationClips.Any(clip => clip != null &&
                        AnimationUtility.GetCurveBindings(clip).Any(binding => binding.propertyName == "m_IsActive"))))
                    throw new InvalidOperationException("The offline preprocess did not produce the expected FX toggle assets.");
            }
            var shapes = FacialShapes(copy);
            if (shapes.Count != 23 || shapes.Count(name => name.StartsWith("vrc.v_", StringComparison.Ordinal)) != 15)
                throw new InvalidOperationException("The processed Niki Edition lost facial expressions.");
            Debug.Log("AETHRYX_X2_BUILD fx=True menu=True parameters=True visemes=15 morphs=23");
        }
        finally { UnityEngine.Object.DestroyImmediate(copy); }
    }

    static System.Collections.Generic.HashSet<string> FacialShapes(GameObject root) =>
        root.GetComponentsInChildren<SkinnedMeshRenderer>()
            .Where(renderer => renderer.sharedMesh != null)
            .SelectMany(renderer => Enumerable.Range(0, renderer.sharedMesh.blendShapeCount)
                .Select(renderer.sharedMesh.GetBlendShapeName)).ToHashSet();

    static void ReportX2(string variant, GameObject root)
    {
        var api = AppDomain.CurrentDomain.GetAssemblies()
            .Select(assembly => assembly.GetType("VRC.SDKBase.Validation.Performance.AvatarPerformance"))
            .First(type => type != null);
        var calculate = api.GetMethods().First(m => m.Name == "CalculatePerformanceStats" &&
            m.GetParameters().Length == 4);
        var statsType = calculate.GetParameters()[2].ParameterType;
        var stats = Activator.CreateInstance(statsType, new object[] { false });
        calculate.Invoke(null, new[] { (object)root.name, root, stats, false });
        object Read(object instance, string name) => instance == null ? null :
            (instance.GetType().GetField(name)?.GetValue(instance) ??
             instance.GetType().GetProperty(name)?.GetValue(instance));
        var shapes = FacialShapes(root);
        int visemes = shapes.Count(name => name.StartsWith("vrc.v_", StringComparison.Ordinal));
        Debug.Log($"AETHRYX_X2_STATS variant={variant} triangles={Read(stats, "polyCount")} " +
            $"skinned={Read(stats, "skinnedMeshCount")} materials={Read(stats, "materialCount")} " +
            $"textureMB={Read(stats, "textureMegabytes")} bones={Read(stats, "boneCount")} " +
            $"physbones={Read(Read(stats, "physBone"), "componentCount")} visemes={visemes} " +
            $"morphs={shapes.Count} {AethryxVrchat.ReportPerformance(root)}");
    }

    public static void TestAscensionExport()
    {
        try
        {
            var editable = AethryxImporter.Import(Environment.GetEnvironmentVariable("AETHRYX_UNITY_FIXTURE"));
            var original = editable.GetComponentsInChildren<SkinnedMeshRenderer>();
            AethryxVrchat.Configure(editable);
            var before = AethryxVrchat.ReportPerformance(editable);
            var export = UnityEngine.Object.Instantiate(editable);
            int removed = AethryxHairCombine.Consolidate(export, true);
            var renderers = export.GetComponentsInChildren<SkinnedMeshRenderer>();
            if (removed <= 0 || renderers.Length != original.Length - removed ||
                editable.GetComponentsInChildren<SkinnedMeshRenderer>().Length != original.Length ||
                renderers.Sum(r => r.sharedMesh.triangles.Length) != original.Sum(r => r.sharedMesh.triangles.Length) ||
                renderers.Single(r => r.name == "cuerpo-base").sharedMesh.blendShapeCount != 23)
                throw new InvalidOperationException("The export consolidation changed source geometry or expressions.");
            var after = AethryxVrchat.ReportPerformance(export);
            PrefabUtility.SaveAsPrefabAsset(export, "Assets/AETHRYX/GenesisExport.prefab");
            Debug.Log($"AETHRYX_ASCENSION_OPTIMIZE renderers={original.Length}->{renderers.Length} before={before} after={after}");
            UnityEngine.Object.DestroyImmediate(export);
            var poi = AethryxPoiyomi.ConvertCopy(editable);
            UnityEngine.Object.DestroyImmediate(editable);
            ValidatePoiyomi(poi);
            Capture(poi, "fixture-poiyomi.png", new Vector3(-.45f, .08f, -1));
            EditorApplication.Exit(0);
        }
        catch (Exception exc) { Debug.LogException(exc); EditorApplication.Exit(1); }
    }

    public static void TestReopenedPoiyomi()
    {
        try
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/AETHRYX/Poiyomi/GenesisPoiyomi.prefab");
            ValidatePoiyomi(prefab);
            if (Environment.GetEnvironmentVariable("AETHRYX_UNITY_VERIFY_ALPHA") == "1")
            {
                var materials = AssetDatabase.FindAssets("t:Material", new[]{"Assets/AETHRYX"})
                    .Select(AssetDatabase.GUIDToAssetPath)
                    .Select(AssetDatabase.LoadAssetAtPath<Material>)
                    .Where(material => material.shader.name == ".poiyomi/Poiyomi Toon" && material.mainTexture != null)
                    .ToArray();
                if (!materials.Any(m => m.renderQueue == 2450 && Mathf.Abs(m.GetFloat("_Cutoff") - .42f) < .0001f) ||
                    !materials.Any(m => m.renderQueue == 3000 && m.GetInt("_ZWrite") == 0))
                    throw new InvalidOperationException("Reopening lost the converted Poiyomi alpha settings.");
                Debug.Log("AETHRYX_POIYOMI_REOPEN alphaCutout=True alphaBlend=True");
            }
            EditorApplication.Exit(0);
        }
        catch (Exception exc) { Debug.LogException(exc); EditorApplication.Exit(1); }
    }

    public static void TestAscensionExportMenu()
    {
        try
        {
            var source = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/AETHRYX/Genesis/GenesisAvatar.prefab");
            var prefab = AethryxVrchat.CreateOptimizedPrefab(source);
            if (prefab.GetComponentsInChildren<SkinnedMeshRenderer>().Length != 21 ||
                source.GetComponentsInChildren<SkinnedMeshRenderer>().Length != 36)
                throw new InvalidOperationException("The optimized export did not preserve the editable prefab.");

            var sample = GameObject.CreatePrimitive(PrimitiveType.Quad);
            var sourceMaterial = new Material(Shader.Find("Standard"));
            var texture = new Texture2D(2, 2, TextureFormat.RGBA32, false);
            texture.SetPixels(new[] { Color.clear, Color.white, Color.white, Color.clear });
            texture.Apply();
            AssetDatabase.CreateAsset(texture, AssetDatabase.GenerateUniqueAssetPath("Assets/AETHRYX/AlphaFixture.asset"));
            sourceMaterial.mainTexture = texture;
            sourceMaterial.SetFloat("_Mode", 1);
            sourceMaterial.SetFloat("_Cutoff", .42f);
            sourceMaterial.EnableKeyword("_ALPHATEST_ON");
            sourceMaterial.SetOverrideTag("RenderType", "TransparentCutout");
            sourceMaterial.renderQueue = 2450;
            sample.GetComponent<MeshRenderer>().sharedMaterial = sourceMaterial;
            var masked = AethryxPoiyomi.ConvertCopy(sample);
            var cutout = masked.GetComponent<MeshRenderer>().sharedMaterial;
            if (cutout.mainTexture != texture || Mathf.Abs(cutout.GetFloat("_Cutoff") - .42f) > .0001f ||
                cutout.renderQueue != 2450 || cutout.GetTag("RenderType", false) != "TransparentCutout")
                throw new InvalidOperationException($"Poiyomi cutout mismatch: source queue={sourceMaterial.renderQueue} " +
                    $"converted queue={cutout.renderQueue} cutoff={cutout.GetFloat("_Cutoff")} " +
                    $"tag={cutout.GetTag("RenderType", false)} sameTexture={cutout.mainTexture == texture}.");
            sourceMaterial.DisableKeyword("_ALPHATEST_ON");
            sourceMaterial.EnableKeyword("_ALPHABLEND_ON");
            sourceMaterial.SetFloat("_Mode", 2);
            sourceMaterial.SetOverrideTag("RenderType", "Transparent");
            sourceMaterial.renderQueue = 3000;
            var blended = AethryxPoiyomi.ConvertCopy(sample).GetComponent<MeshRenderer>().sharedMaterial;
            if (blended.GetInt("_ZWrite") != 0 || blended.renderQueue != 3000 ||
                blended.GetTag("RenderType", false) != "Transparent")
                throw new InvalidOperationException("Poiyomi conversion lost the alpha blend mode.");
            Debug.Log("AETHRYX_ASCENSION_MENU renderers=36->21 alphaCutout=True alphaBlend=True");
            EditorApplication.Exit(0);
        }
        catch (Exception exc) { Debug.LogException(exc); EditorApplication.Exit(1); }
    }

    static void ValidatePoiyomi(GameObject root)
    {
        var renderers = root.GetComponentsInChildren<SkinnedMeshRenderer>();
        var materials = renderers.SelectMany(r => r.sharedMaterials).Distinct().ToArray();
        if (materials.Length == 0 || materials.Any(m => m.shader.name != ".poiyomi/Poiyomi Toon") ||
            !renderers.Any(r => r.name.StartsWith("ojo-") && r.sharedMaterial.mainTexture != null) ||
            !renderers.Any(r => r.name.StartsWith("cabello-")) ||
            !renderers.Any(r => r.name.StartsWith("ropa-")) ||
            !materials.Any(m => m.GetFloat("_EnableEmission") > .5f))
            throw new InvalidOperationException("The Poiyomi fixture lost an eye texture or an expected material.");
        Debug.Log($"AETHRYX_POIYOMI materials={materials.Length} baseColor={materials.Count(m => m.mainTexture != null)} " +
            $"normal={materials.Count(m => m.GetTexture("_BumpMap") != null)} " +
            $"emission={materials.Count(m => m.GetFloat("_EnableEmission") > .5f)} " +
            $"cutout={materials.Count(m => m.GetFloat("_Cutoff") > 0)} blend={materials.Count(m => m.renderQueue >= 3000)}");
    }

    public static void TestHumanoidController()
    {
        try
        {
            var source = AethryxImporter.Import(Environment.GetEnvironmentVariable("AETHRYX_UNITY_FIXTURE"));
            const string folder = "Assets/AETHRYX";
            var clip = new AnimationClip { name = "Genesis Humanoid Review" };
            var requested = new[] { "Left Arm Down-Up", "Left Upper Leg Front-Back", "Head Turn Left-Right", "Left Index 1 Stretched" };
            foreach (var muscle in requested)
            {
                if (!HumanTrait.MuscleName.Contains(muscle))
                    throw new InvalidOperationException("Unknown Humanoid muscle: " + muscle);
                var property = muscle == "Left Index 1 Stretched" ? "LeftHand.Index.1 Stretched" : muscle;
                AnimationUtility.SetEditorCurve(clip, EditorCurveBinding.FloatCurve("", typeof(Animator), property),
                    AnimationCurve.Linear(0, 0, 1, .45f));
            }
            AssetDatabase.CreateAsset(clip, folder + "/HumanoidReview.anim");
            var controller = AnimatorController.CreateAnimatorControllerAtPathWithClip(folder + "/HumanoidReview.controller", clip);
            var animator = source.GetComponent<Animator>();
            if (!animator.isHuman || !clip.humanMotion)
                throw new InvalidOperationException("Unity did not bind the review clip as Humanoid.");
            animator.runtimeAnimatorController = controller;
            var prefab = PrefabUtility.SaveAsPrefabAsset(source, folder + "/HumanoidReview.prefab");
            UnityEngine.Object.DestroyImmediate(source);
            AssetDatabase.SaveAssets();
            prefab = AssetDatabase.LoadAssetAtPath<GameObject>(AssetDatabase.GetAssetPath(prefab));
            TestControllerPrefab(prefab, "fixture-controlador-humanoid.png");
            EditorApplication.Exit(0);
        }
        catch (Exception exc) { Debug.LogException(exc); EditorApplication.Exit(1); }
    }

    public static void TestReloadHumanoidController()
    {
        try
        {
            const string folder = "Assets/AETHRYX";
            var saved = AssetDatabase.LoadAssetAtPath<GameObject>(folder + "/HumanoidReview.prefab");
            TestControllerPrefab(saved, "fixture-controlador-reabierto.png");
            var target = AethryxImporter.Import(Environment.GetEnvironmentVariable("AETHRYX_UNITY_RETARGET"));
            var targetAnimator = target.GetComponent<Animator>();
            var sourceAnimator = saved.GetComponent<Animator>();
            if (targetAnimator.avatar == sourceAnimator.avatar)
                throw new InvalidOperationException("Retargeting must use a separately generated Avatar.");
            targetAnimator.runtimeAnimatorController = sourceAnimator.runtimeAnimatorController;
            var prefab = PrefabUtility.SaveAsPrefabAsset(target, folder + "/HumanoidRetarget.prefab");
            UnityEngine.Object.DestroyImmediate(target);
            TestControllerPrefab(prefab, "fixture-retarget-humanoid.png");
            EditorApplication.Exit(0);
        }
        catch (Exception exc) { Debug.LogException(exc); EditorApplication.Exit(1); }
    }

    static void TestControllerPrefab(GameObject prefab, string captureName)
    {
        var root = (GameObject)PrefabUtility.InstantiatePrefab(prefab);
        var animator = root.GetComponent<Animator>();
        var body = root.GetComponentsInChildren<SkinnedMeshRenderer>().Single(r => r.name == "cuerpo-base");
        var bones = new[] { HumanBodyBones.LeftUpperArm, HumanBodyBones.LeftUpperLeg, HumanBodyBones.Head,
                           HumanBodyBones.LeftIndexProximal }.Select(animator.GetBoneTransform).ToArray();
        if (bones.Any(bone => bone == null) || animator.runtimeAnimatorController == null ||
            body.sharedMesh.blendShapeCount != 23)
            throw new InvalidOperationException("The reloaded prefab lost its controller, bones or expressions.");
        var graph = PlayableGraph.Create("Genesis Humanoid Controller");
        var baked = new Mesh();
        try
        {
            graph.SetTimeUpdateMode(DirectorUpdateMode.Manual);
            var playable = AnimatorControllerPlayable.Create(graph, animator.runtimeAnimatorController);
            AnimationPlayableOutput.Create(graph, "Humanoid", animator).SetSourcePlayable(playable);
            graph.Play();
            graph.Evaluate(0);
            body.BakeMesh(baked);
            var baseline = baked.vertices;
            var rotations = bones.Select(bone => bone.localRotation).ToArray();
            graph.Evaluate(.75f);
            body.BakeMesh(baked);
            var posed = baked.vertices;
            var angles = bones.Select((bone, i) => Quaternion.Angle(rotations[i], bone.localRotation)).ToArray();
            float delta = baseline.Select((vertex, i) => Vector3.Distance(vertex, posed[i])).Max();
            if (angles.Any(angle => angle < .1f) || delta < .0001f)
                throw new InvalidOperationException("Humanoid controller did not drive all test joints: " +
                    string.Join(", ", angles.Select(angle => angle.ToString("F3"))));
            Capture(root, captureName, new Vector3(-.5f, .08f, -1));
            Debug.Log(FormattableString.Invariant($"AETHRYX_HUMANOID_CONTROLLER arm={angles[0]:F3} leg={angles[1]:F3} head={angles[2]:F3} finger={angles[3]:F3} displacement={delta:F6} morphs={body.sharedMesh.blendShapeCount}"));
        }
        finally
        {
            graph.Destroy();
            UnityEngine.Object.DestroyImmediate(baked);
            UnityEngine.Object.DestroyImmediate(root);
        }
    }

    public static void TestDirectBridgeReview()
    {
        try
        {
            int staticParts = CaptureStaticCandidate();
            var root = AethryxImporter.Import(Environment.GetEnvironmentVariable("AETHRYX_UNITY_FIXTURE"));
            var body = root.GetComponentsInChildren<SkinnedMeshRenderer>().Single(r => r.name == "cuerpo-base");
            var animator = root.GetComponent<Animator>();
            var mesh = body.sharedMesh;
            if (animator == null || !animator.avatar.isValid || !animator.avatar.isHuman ||
                body.bones.Length != 53 || mesh.bindposes.Length != 53 ||
                mesh.boneWeights.Any(w => Mathf.Abs(w.weight0 + w.weight1 + w.weight2 + w.weight3 - 1) > .00001f))
                throw new InvalidOperationException("Fixture skin or Humanoid validation failed.");
            int visemes = Enumerable.Range(0, mesh.blendShapeCount)
                .Count(i => mesh.GetBlendShapeName(i).StartsWith("vrc.v_", StringComparison.Ordinal));
            var texture = body.sharedMaterial.mainTexture;
            if (visemes != 15 || texture == null || mesh.uv.Length != mesh.vertexCount)
                throw new InvalidOperationException("Fixture visemes, texture or UVs are missing.");
            Capture(root, "fixture-frontal.png", new Vector3(0, .08f, -1));
            var clipPath = AssetDatabase.FindAssets("t:AnimationClip", new[]{"Assets/AETHRYX"})
                .Select(AssetDatabase.GUIDToAssetPath).Single();
            var clip = AssetDatabase.LoadAssetAtPath<AnimationClip>(clipPath);
            // Imported curves target the source skeleton by path. Sample that skeleton
            // without Humanoid retargeting taking ownership of the same transforms.
            var preview = UnityEngine.Object.Instantiate(root);
            UnityEngine.Object.DestroyImmediate(root);
            root = preview;
            UnityEngine.Object.DestroyImmediate(root.GetComponent<Animator>());
            body = root.GetComponentsInChildren<SkinnedMeshRenderer>().Single(r => r.name == "cuerpo-base");
            var sourceClip = UnityEngine.Object.Instantiate(clip);
            sourceClip.legacy = true;
            var animation = root.AddComponent<Animation>();
            animation.playAutomatically = false;
            animation.AddClip(sourceClip, "Review");
            var state = animation["Review"];
            state.enabled = true;
            state.weight = 1;
            state.wrapMode = WrapMode.ClampForever;
            var baked = new Mesh();
            float movement = 0, sampledTime = 0;
            var bindings = AnimationUtility.GetCurveBindings(clip);
            if (bindings.Length == 0 || bindings.Any(binding => root.transform.Find(binding.path) == null))
                throw new InvalidOperationException("Embedded animation bindings do not resolve in the imported skeleton.");
            try
            {
                state.time = 0;
                animation.Sample();
                body.BakeMesh(baked);
                var rest = baked.vertices;
                for (int i = 1; i <= 8; i++)
                {
                    float time = clip.length * i / 8;
                    state.time = time;
                    animation.Sample();
                    body.BakeMesh(baked);
                    var posed = baked.vertices;
                    float delta = rest.Select((v, j) => Vector3.Distance(v, posed[j])).Max();
                    if (delta > movement) { movement = delta; sampledTime = time; }
                }
                if (movement < .0001f) throw new InvalidOperationException("Embedded clip did not deform the fixture.");
                state.time = sampledTime;
                animation.Sample();
                Capture(root, "fixture-animado.png", new Vector3(-.48f, .08f, -1));
                state.time = 0;
                animation.Sample();
            }
            finally
            {
                UnityEngine.Object.DestroyImmediate(animation);
                UnityEngine.Object.DestroyImmediate(sourceClip);
            }
            body.BakeMesh(baked);
            var baseline = baked.vertices;
            int shape = mesh.GetBlendShapeIndex("vrc.v_aa");
            body.SetBlendShapeWeight(shape, 100);
            body.BakeMesh(baked);
            var mouth = baked.vertices;
            float visemeDelta = baseline.Select((v, i) => Vector3.Distance(v, mouth[i])).Max();
            if (visemeDelta < .0001f) throw new InvalidOperationException("The aa viseme did not deform the fixture.");
            body.SetBlendShapeWeight(shape, 0);
            UnityEngine.Object.DestroyImmediate(root);
            UnityEngine.Object.DestroyImmediate(baked);

            Debug.Log(FormattableString.Invariant($"AETHRYX_DIRECT fixtureJoints=53 visemes={visemes} morphs={mesh.blendShapeCount} texture={texture.width}x{texture.height} clipSeconds={clip.length:F3} clipDelta={movement:F6} visemeDelta={visemeDelta:F6} staticTriangles=49364 staticParts={staticParts}"));
            EditorApplication.Exit(0);
        }
        catch (Exception exc) { Debug.LogException(exc); EditorApplication.Exit(1); }
    }

    public static void TestStaticReview()
    {
        try
        {
            var path = Environment.GetEnvironmentVariable("AETHRYX_UNITY_STATIC");
            if (string.IsNullOrWhiteSpace(path))
                throw new InvalidOperationException("AETHRYX_UNITY_STATIC is required.");
            var before = AssetDatabase.FindAssets("GenesisStaticReview t:Prefab").ToHashSet();
            var instance = AethryxImporter.ImportStatic(path);
            try
            {
                var guid = AssetDatabase.FindAssets("GenesisStaticReview t:Prefab").Single(id => !before.Contains(id));
                var asset = AssetDatabase.GUIDToAssetPath(guid);
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(asset);
                var meshes = prefab.GetComponentsInChildren<MeshFilter>();
                int faces = meshes.Sum(filter => filter.sharedMesh.triangles.Length / 3);
                if (faces == 0 || prefab.GetComponent<Animator>() != null ||
                    prefab.GetComponentsInChildren<SkinnedMeshRenderer>().Length != 0)
                    throw new InvalidOperationException("The static prefab has an unexpected geometry or rig.");
                if (int.TryParse(Environment.GetEnvironmentVariable("AETHRYX_UNITY_STATIC_TRIANGLES"), out var expected)
                    && faces != expected)
                    throw new InvalidOperationException($"Expected {expected} triangles, imported {faces}.");
                Debug.Log($"AETHRYX_STATIC_REVIEW triangles={faces} meshes={meshes.Length} prefab={asset}");
            }
            finally { UnityEngine.Object.DestroyImmediate(instance); }
            EditorApplication.Exit(0);
        }
        catch (Exception exc) { Debug.LogException(exc); EditorApplication.Exit(1); }
    }

    static int CaptureStaticCandidate()
    {
        var candidate = AethryxImporter.ImportStatic(Environment.GetEnvironmentVariable("AETHRYX_UNITY_STATIC"));
        try
        {
            var parts = candidate.GetComponentsInChildren<MeshRenderer>();
            var atlas = parts.Single(part => part.name == "geometry_0");
            var floor = parts.Single(part => part.name == "floor-extension");
            var floorMesh = floor.GetComponent<MeshFilter>().sharedMesh;
            if (candidate.GetComponent<Animator>() != null || atlas.sharedMaterial.mainTexture == null ||
                floorMesh.colors.Length != floorMesh.vertexCount || floorMesh.colors.Distinct().Count() < 2 ||
                floor.sharedMaterial.GetFloat("_UseVertexColor") != 1 ||
                parts.Sum(part => part.GetComponent<MeshFilter>().sharedMesh.triangles.Length / 3) != 49364)
                throw new InvalidOperationException("Static atlas, vertex colors or triangle count did not survive import.");
            Capture(candidate, "niki-frontal.png", new Vector3(0, .08f, -1));
            Capture(candidate, "niki-tres-cuartos.png", new Vector3(-.55f, .12f, -1));
            Debug.Log("AETHRYX_STATIC triangles=49364 atlas=True vertexColors=True");
            return parts.Length;
        }
        finally { UnityEngine.Object.DestroyImmediate(candidate); }
    }

    static void Capture(GameObject root, string name, Vector3 direction)
    {
        var renderers = root.GetComponentsInChildren<Renderer>();
        var bounds = renderers[0].bounds;
        foreach (var renderer in renderers) bounds.Encapsulate(renderer.bounds);
        var camera = new GameObject("Review Camera").AddComponent<Camera>();
        var light = new GameObject("Review Light").AddComponent<Light>();
        light.type = LightType.Directional;
        light.intensity = 1.2f;
        light.transform.rotation = Quaternion.Euler(32, -25, 0);
        var ambientMode = RenderSettings.ambientMode;
        var ambientColor = RenderSettings.ambientLight;
        camera.transform.position = bounds.center + direction.normalized * (bounds.size.magnitude + 1);
        camera.transform.LookAt(bounds.center);
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(.08f, .10f, .15f);
        camera.orthographic = true;
        camera.orthographicSize = Mathf.Max(bounds.extents.y, bounds.extents.x, bounds.extents.z) * 1.2f;
        var target = RenderTexture.GetTemporary(900, 900, 24);
        var previous = RenderTexture.active;
        var image = new Texture2D(900, 900, TextureFormat.RGB24, false);
        try
        {
            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(.42f, .42f, .42f);
            camera.targetTexture = target;
            camera.Render();
            RenderTexture.active = target;
            image.ReadPixels(new Rect(0, 0, 900, 900), 0, 0);
            var pixels = image.GetPixels32();
            if (!pixels.Any(pixel => !pixel.Equals(pixels[0])))
                throw new InvalidOperationException("Unity produced an empty capture.");
            var folder = Environment.GetEnvironmentVariable("AETHRYX_UNITY_CAPTURES");
            System.IO.File.WriteAllBytes(System.IO.Path.Combine(folder, name), image.EncodeToPNG());
        }
        finally
        {
            RenderSettings.ambientMode = ambientMode;
            RenderSettings.ambientLight = ambientColor;
            RenderTexture.active = previous;
            camera.targetTexture = null;
            RenderTexture.ReleaseTemporary(target);
            UnityEngine.Object.DestroyImmediate(image);
            UnityEngine.Object.DestroyImmediate(camera.gameObject);
            UnityEngine.Object.DestroyImmediate(light.gameObject);
        }
    }

    public static void TestGeneratedAvatar()
    {
        try
        {
            string path = Environment.GetEnvironmentVariable("AETHRYX_UNITY_FIXTURE");
            if (string.IsNullOrEmpty(path))
                throw new InvalidOperationException("AETHRYX_UNITY_FIXTURE is required.");
            var root = AethryxImporter.Import(path);
            var animator = root.GetComponent<Animator>();
            if (animator == null || animator.avatar == null || !animator.avatar.isValid || !animator.avatar.isHuman)
                throw new InvalidOperationException("Unity did not validate the imported Humanoid.");
            var renderers = root.GetComponentsInChildren<SkinnedMeshRenderer>();
            var body = renderers.Single(renderer => renderer.name == "cuerpo-base");
            var arm = animator.GetBoneTransform(HumanBodyBones.LeftUpperArm);
            if (arm == null || !body.bones.Contains(arm))
                throw new InvalidOperationException("The Humanoid upper arm is not bound to the body.");
            var originalRotation = arm.localRotation;
            var baseline = new Mesh();
            var flexed = new Mesh();
            float displacement;
            try
            {
                body.BakeMesh(baseline);
                arm.localRotation = originalRotation * Quaternion.Euler(0, 0, 30);
                body.BakeMesh(flexed);
                var before = baseline.vertices;
                var after = flexed.vertices;
                displacement = Enumerable.Range(0, before.Length).Max(i => Vector3.Distance(before[i], after[i]));
            }
            finally
            {
                arm.localRotation = originalRotation;
                UnityEngine.Object.DestroyImmediate(baseline);
                UnityEngine.Object.DestroyImmediate(flexed);
            }
            if (float.IsNaN(displacement) || float.IsInfinity(displacement) || displacement <= 0.0001f)
                throw new InvalidOperationException("The imported body did not deform after rotating the upper arm.");
            Debug.Log("AETHRYX_GENERATED_IMPORT renderers=" + renderers.Length
                + " humanoid=True upperArmDisplacement=" + displacement);
            if (Environment.GetEnvironmentVariable("AETHRYX_UNITY_RESEARCH_SDK") == "1")
                ReportX2("NeuralResearch", root);
            EditorApplication.Exit(0);
        }
        catch (Exception error)
        {
            Debug.LogException(error);
            EditorApplication.Exit(1);
        }
    }

    public static void Run() {
        try {
            var root = AethryxImporter.Import(Environment.GetEnvironmentVariable("AETHRYX_UNITY_FIXTURE"));
            var renderers = root.GetComponentsInChildren<SkinnedMeshRenderer>();
            var body = renderers.First(r => r.name == "cuerpo-base");
            bool full = Environment.GetEnvironmentVariable("AETHRYX_UNITY_FULL") == "1";
            if ((!full && renderers.Length != 2) || body.bones.Length != 53 || body.sharedMesh.blendShapeCount != 23)
                throw new InvalidOperationException("Counts unexpected.");
            if (Enumerable.Range(0, body.sharedMesh.blendShapeCount)
                    .Count(i => body.sharedMesh.GetBlendShapeName(i).StartsWith("vrc.v_")) != 15)
                throw new InvalidOperationException("Missing visemes.");
            if (full) {
                var required = new[]{"ojo-derecho", "cabello-largo-01", "ropa-vestido",
                                     "accesorio-collar-arbol", "accesorio-hamsa-izquierdo",
                                     "accesorio-hamsa-derecho", "prenda-zapato-derecho"};
                if (required.Any(name => !renderers.Any(r => r.name == name)) ||
                    renderers.Any(r => r.bones.Length != 53 || r.sharedMaterial.shader.name != "Standard"))
                    throw new InvalidOperationException("Incomplete modular PBR avatar.");
            }
            var arm = body.bones.First(t => t.name == "LeftUpperArm");
            var before = new Mesh(); body.BakeMesh(before);
            arm.localRotation = Quaternion.Euler(0, 0, 30);
            var after = new Mesh(); body.BakeMesh(after);
            var a = before.vertices; var b = after.vertices;
            float displacement = Enumerable.Range(0, a.Length).Max(i => Vector3.Distance(a[i], b[i]));
            if (displacement < .03f) throw new InvalidOperationException("Skin did not deform.");
            var animator = root.GetComponent<Animator>();
            if (animator == null || animator.avatar == null || !animator.avatar.isValid || !animator.avatar.isHuman)
                throw new InvalidOperationException("Invalid Humanoid.");
            var leftEye = renderers.First(r => r.name == "ojo-izquierdo");
            var texture = leftEye.sharedMaterial.mainTexture;
            if (texture == null) throw new InvalidOperationException("Missing eye texture.");
            if (full) {
                var rightEye = renderers.First(r => r.name == "ojo-derecho");
                if (rightEye.sharedMaterial.mainTexture == null || rightEye.sharedMaterial.mainTexture == texture)
                    throw new InvalidOperationException("Missing independent iris texture.");
                var eyeBone = body.bones.First(t => t.name == "LeftEye");
                leftEye.BakeMesh(before); rightEye.BakeMesh(after);
                var leftRest = before.vertices; var rightRest = after.vertices;
                eyeBone.localRotation = Quaternion.Euler(0, 18, 0);
                leftEye.BakeMesh(before); rightEye.BakeMesh(after);
                if (Enumerable.Range(0, leftRest.Length).Max(i => Vector3.Distance(leftRest[i], before.vertices[i])) < .001f ||
                    Enumerable.Range(0, rightRest.Length).Max(i => Vector3.Distance(rightRest[i], after.vertices[i])) > .0001f)
                    throw new InvalidOperationException("Eye rotation is not independent.");
                body.BakeMesh(before);
                body.SetBlendShapeWeight(body.sharedMesh.GetBlendShapeIndex("vrc.v_aa"), 100);
                body.BakeMesh(after);
                a = before.vertices; b = after.vertices;
                if (Enumerable.Range(0, a.Length).Max(i => Vector3.Distance(a[i], b[i])) < .001f)
                    throw new InvalidOperationException("Viseme did not deform.");
                eyeBone.localRotation = Quaternion.identity;
                body.SetBlendShapeWeight(body.sharedMesh.GetBlendShapeIndex("vrc.v_aa"), 0);
            }
            arm.localRotation = Quaternion.identity;
            var clips = AssetDatabase.FindAssets("t:AnimationClip", new[]{"Assets/AETHRYX"}).Length;
            if (clips < 1) throw new InvalidOperationException("Missing animation clip.");
            var trim = renderers.FirstOrDefault(r => r.name == "ropa-ribete-emisivo");
            if (trim != null && (!trim.sharedMaterial.IsKeywordEnabled("_EMISSION") ||
                                 trim.sharedMaterial.GetColor("_EmissionColor").maxColorComponent < .1f))
                throw new InvalidOperationException("Missing PBR emission: " + trim.sharedMaterial.GetColor("_EmissionColor")
                    + " keyword=" + trim.sharedMaterial.IsKeywordEnabled("_EMISSION"));
            Selection.activeGameObject = root;
            AethryxImporter.ApplyToonToSelection();
            if (renderers.Any(r => r.sharedMaterial.shader.name != "AETHRYX/Toon"))
                throw new InvalidOperationException("Missing Toon.");
            if (trim != null && trim.sharedMaterial.GetColor("_EmissionColor").maxColorComponent < .1f)
                throw new InvalidOperationException("Missing toon emission.");
            if (Environment.GetEnvironmentVariable("AETHRYX_UNITY_FBX") == "1")
                TestFbx(root);
            if (Environment.GetEnvironmentVariable("AETHRYX_UNITY_VRCHAT") == "1")
            {
                var descriptor = AethryxVrchat.Configure(root);
                using (var data = new SerializedObject(descriptor))
                {
                    var lips = data.FindProperty("VisemeBlendShapes");
                    if (lips.arraySize != 15 || lips.GetArrayElementAtIndex(11).stringValue != "vrc.v_e" ||
                        data.FindProperty("VisemeSkinnedMesh").objectReferenceValue != body ||
                        !data.FindProperty("enableEyeLook").boolValue ||
                        data.FindProperty("customEyeLookSettings.leftEye").objectReferenceValue == null ||
                        data.FindProperty("customEyeLookSettings.rightEye").objectReferenceValue == null)
                        throw new InvalidOperationException("Avatar Descriptor mapping incomplete.");
                }
                Debug.Log("AETHRYX_VRCHAT descriptor=" + descriptor.GetType().FullName + " visemes=15 eyes=2");
                AethryxImporter.DiagnoseSelection();
                AethryxVrchat.ReportPerformance(root);
                var earring = renderers.Single(renderer => renderer.name == "accesorio-hamsa-izquierdo");
                earring.BakeMesh(before);
                var rest = before.vertices;
                var phys = AethryxVrchat.PreparePhysBone(earring);
                earring.BakeMesh(after);
                if (Enumerable.Range(0, rest.Length).Max(i => Vector3.Distance(rest[i], after.vertices[i])) > .0001f)
                    throw new InvalidOperationException("PhysBone shifted the bind pose.");
                phys.transform.localRotation = Quaternion.Euler(0, 0, 20);
                earring.BakeMesh(after);
                if (Enumerable.Range(0, rest.Length).Max(i => Vector3.Distance(rest[i], after.vertices[i])) < .002f)
                    throw new InvalidOperationException("The accessory did not follow the PhysBone pivot.");
                Debug.Log("AETHRYX_VRCHAT_PHYSBONE " + phys.GetType().FullName + " bind and deformation passed");
            }
            Debug.Log("AETHRYX_SMOKE renderer=" + renderers.Length + " bones=" + body.bones.Length +
                " morphs=" + body.sharedMesh.blendShapeCount + " delta=" + displacement +
                " human=" + (animator != null && animator.avatar.isHuman) + " clips=" + clips + " toon=True");
            EditorApplication.Exit(0);
        } catch (Exception exc) {
            Debug.LogException(exc);
            EditorApplication.Exit(1);
        }
    }

    public static void TestProfiles()
    {
        try
        {
            var folder = Environment.GetEnvironmentVariable("AETHRYX_UNITY_PROFILES");
            var files = System.IO.Directory.GetFiles(folder, "ascension-profile-*.glb");
            if (files.Length != 4) throw new InvalidOperationException("Expected four profile fixtures.");
            foreach (var path in files.OrderBy(file => file))
            {
                var root = AethryxImporter.Import(path);
                var body = root.GetComponentsInChildren<SkinnedMeshRenderer>().First(r => r.name == "cuerpo-base");
                var animator = root.GetComponent<Animator>();
                if (body.sharedMesh.blendShapeCount != 23 || body.bones.Length != 53 ||
                    animator == null || !animator.avatar.isValid || !animator.avatar.isHuman)
                    throw new InvalidOperationException("The profile lost the rig or facial expressions.");
                AethryxVrchat.Configure(root);
                Debug.Log("AETHRYX_PROFILE " + System.IO.Path.GetFileName(path) + " " +
                          AethryxVrchat.ReportPerformance(root));
            }
            EditorApplication.Exit(0);
        }
        catch (Exception exc)
        {
            Debug.LogException(exc);
            EditorApplication.Exit(1);
        }
    }

    public static void TestHairConsolidation()
    {
        try
        {
            var source = AethryxImporter.Import(Environment.GetEnvironmentVariable("AETHRYX_UNITY_FIXTURE"));
            var copy = UnityEngine.Object.Instantiate(source);
            var hair = copy.GetComponentsInChildren<SkinnedMeshRenderer>()
                .First(renderer => renderer.name == "cabello-largo-01");
            var phys = AethryxVrchat.PreparePhysBone(hair);
            var original = new Mesh();
            hair.BakeMesh(original);
            int before = source.GetComponentsInChildren<SkinnedMeshRenderer>().Length;
            int removed = AethryxHairCombine.Consolidate(copy);
            var merged = copy.GetComponentsInChildren<SkinnedMeshRenderer>()
                .Single(renderer => renderer.bones.Contains(phys.transform));
            var rest = new Mesh();
            merged.BakeMesh(rest);
            var restVertices = rest.vertices;
            var spatial = new System.Collections.Generic.HashSet<Vector3>(restVertices);
            if (removed < 1 || !original.vertices.All(vertex => spatial.Contains(vertex) ||
                    restVertices.Any(other => (vertex - other).sqrMagnitude < 1e-8f)))
                throw new InvalidOperationException("Consolidation shifted the source silhouette.");
            phys.transform.localRotation = Quaternion.Euler(0, 0, 18);
            var moved = new Mesh();
            merged.BakeMesh(moved);
            var posed = moved.vertices;
            float delta = restVertices.Select((vertex, index) => (vertex - posed[index]).magnitude).Max();
            if (delta < .002f || before != source.GetComponentsInChildren<SkinnedMeshRenderer>().Length)
                throw new InvalidOperationException("Consolidation lost the PhysBone pivot or changed the original.");
            int after = copy.GetComponentsInChildren<SkinnedMeshRenderer>().Length;
            Debug.Log("AETHRYX_ORIGIN_HAIR renderers=" + before + "->" + after + " delta=" + delta);
            AethryxVrchat.ReportPerformance(copy);
            EditorApplication.Exit(0);
        }
        catch (Exception exc)
        {
            Debug.LogException(exc);
            EditorApplication.Exit(1);
        }
    }

    static void TestFbx(GameObject root)
    {
        var path = AssetDatabase.GenerateUniqueAssetPath("Assets/AETHRYX/nikix-roundtrip.fbx");
        AethryxFbx.Export(root, System.IO.Path.GetFullPath(path));
        AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceSynchronousImport);
        var importer = (ModelImporter)AssetImporter.GetAtPath(path);
        importer.importBlendShapes = true;
        importer.optimizeGameObjects = false;
        importer.SaveAndReimport();
        var imported = AssetDatabase.LoadAssetAtPath<GameObject>(path);
        var mesh = imported.GetComponentsInChildren<SkinnedMeshRenderer>()
            .Single(r => r.name.Replace('_', '-') == "cuerpo-base");
        var source = root.GetComponentsInChildren<SkinnedMeshRenderer>().Single(r => r.name == "cuerpo-base");
        var joints = imported.GetComponentsInChildren<Transform>().Select(t => t.name).ToHashSet();
        var body = mesh.sharedMesh;
        using (var weights = body.GetAllBoneWeights())
        using (var original = source.sharedMesh.GetAllBoneWeights()) {
            int visemes = Enumerable.Range(0, body.blendShapeCount)
                .Count(i => body.GetBlendShapeName(i).Contains("vrc.v_"));
            var originalWeighted = original.ToArray().Where(w => w.weight > .001f)
                .Select(w => source.bones[w.boneIndex].name).ToHashSet();
            var reimportedWeighted = weights.ToArray().Where(w => w.weight > .001f)
                .Select(w => mesh.bones[w.boneIndex].name).ToHashSet();
            int skeletonCount = source.bones.Count(bone => joints.Contains(bone.name));
            Debug.Log("AETHRYX_FBX skeleton=" + skeletonCount + " weighted=" + reimportedWeighted.Count
                + " weights=" + weights.Length + " morphs=" + body.blendShapeCount + " visemes=" + visemes);
            if (skeletonCount != 53 || !originalWeighted.SetEquals(reimportedWeighted) ||
                body.blendShapeCount != 23 || visemes != 15)
                throw new InvalidOperationException("FBX round-trip lost a binding or blendshape.");
        }
    }
}
