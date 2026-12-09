using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace RPG.EditorTools
{
    // Throwaway look-test for Hunyuan3D models: opens Combat.unity in memory (never saved), swaps every
    // unit panel's 2D portrait for the 3D Mage and writes a phone-sized screenshot.
    // Batch: Unity -batchmode -projectPath . -executeMethod RPG.EditorTools.ModelTestPreview.Render -quit
    public static class ModelTestPreview
    {
        const string ScenePath = "Assets/Scenes/Combat.unity";
        const string ModelPath = "Assets/_ModelTest/Mage/Mage.obj";
        const string AlbedoPath = "Assets/_ModelTest/Mage/Mage_albedo_face.png";
        const string OutPath = "Tools/Hunyuan3D-2/output/_debug/ingame_test.png";

        [MenuItem("RPG/Model Test Preview (no save)")]
        public static void Render()
        {
            var scene = EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            var cam = Camera.main;
            var canvas = Object.FindObjectOfType<Canvas>();
            var model = AssetDatabase.LoadAssetAtPath<GameObject>(ModelPath);
            var albedo = AssetDatabase.LoadAssetAtPath<Texture2D>(AlbedoPath);
            if (cam == null || canvas == null || model == null || albedo == null)
            {
                Debug.LogError($"[ModelTest] missing: cam={cam} canvas={canvas} model={model} albedo={albedo}");
                return;
            }

            var rt = new RenderTexture(1080, 1920, 24) { antiAliasing = 4 };
            cam.targetTexture = rt;
            // Camera-space canvas so 3D models can sit in front of the UI background.
            canvas.renderMode = RenderMode.ScreenSpaceCamera;
            canvas.worldCamera = cam;
            canvas.planeDistance = 10f;
            Canvas.ForceUpdateCanvases();

            var mat = new Material(Shader.Find("Standard"));
            mat.mainTexture = albedo;
            mat.SetFloat("_Glossiness", 0.25f);

            RenderSettings.ambientMode = UnityEngine.Rendering.AmbientMode.Flat;
            RenderSettings.ambientLight = new Color(0.55f, 0.50f, 0.62f);
            AddLight("KeyLight", new Vector3(35f, -35f, 0f), new Color(1f, 0.95f, 0.88f), 1.0f);
            AddLight("RimLight", new Vector3(20f, 160f, 0f), new Color(0.6f, 0.45f, 1f), 0.6f);

            int placed = 0;
            foreach (var visual in Object.FindObjectsOfType<Combat.UnitVisual>())
            {
                var panel = (RectTransform)visual.transform;
                foreach (var hide in new[] { "Portrait", "CharacterArea" })
                {
                    var t = panel.Find(hide);
                    if (t != null) t.gameObject.SetActive(false);
                }

                var corners = new Vector3[4];
                panel.GetWorldCorners(corners); // 0=bottom-left, 2=top-right
                float panelH = corners[1].y - corners[0].y;
                bool isPlayer = panel.name.StartsWith("Player");

                var go = (GameObject)Object.Instantiate(model);
                go.name = "Model3D_" + panel.name;
                foreach (var r in go.GetComponentsInChildren<Renderer>()) r.sharedMaterial = mat;
                // Hunyuan meshes face +Z; 180 faces the camera, then turn 3/4 toward the opponent.
                go.transform.rotation = Quaternion.Euler(0f, isPlayer ? 140f : 220f, 0f);

                var b = GetBounds(go);
                // Stay below the HP bar (top 13% of the panel).
                float scale = panelH * 0.80f / b.size.y;
                go.transform.localScale *= scale;
                b = GetBounds(go);
                float cx = (corners[0].x + corners[2].x) * 0.5f;
                // Lower on screen = nearer the camera, so front-row units overlap the ones behind.
                float z = -3f + corners[0].y * 0.5f;
                go.transform.position += new Vector3(cx - b.center.x, corners[0].y + panelH * 0.04f - b.min.y, z - b.center.z);
                placed++;
            }

            cam.Render();
            RenderTexture.active = rt;
            var shot = new Texture2D(rt.width, rt.height, TextureFormat.RGB24, false);
            shot.ReadPixels(new Rect(0, 0, rt.width, rt.height), 0, 0);
            shot.Apply();
            RenderTexture.active = null;
            cam.targetTexture = null;

            Directory.CreateDirectory(Path.GetDirectoryName(OutPath));
            File.WriteAllBytes(OutPath, shot.EncodeToPNG());            Debug.Log($"[ModelTest] placed {placed} models -> {Path.GetFullPath(OutPath)}");

            // Leave Combat.unity untouched on disk: reload it, discarding the in-memory changes.
            EditorSceneManager.OpenScene(ScenePath, OpenSceneMode.Single);
            if (System.Environment.CommandLine.Contains("-modelTestExit")) EditorApplication.Exit(0);
        }

        static void AddLight(string name, Vector3 euler, Color color, float intensity)
        {
            var l = new GameObject(name).AddComponent<Light>();
            l.type = LightType.Directional;
            l.transform.rotation = Quaternion.Euler(euler);
            l.color = color;
            l.intensity = intensity;
        }

        static Bounds GetBounds(GameObject go)
        {
            var rs = go.GetComponentsInChildren<Renderer>();
            var b = rs[0].bounds;
            foreach (var r in rs) b.Encapsulate(r.bounds);
            return b;
        }
    }
}
