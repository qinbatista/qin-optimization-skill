using UnityEngine;
using UnityEngine.UIElements;

// Put only in the disposable fixture, outside its Editor folder.
public static class AssetUseFixtureUI
{
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    private static void Create()
    {
        var surface = GameObject.Find("Quad").GetComponent<MeshRenderer>();
        var block = new MaterialPropertyBlock();
        block.SetTexture("_MainTex", GameObject.Find("Floor").GetComponent<SpriteRenderer>().sprite.texture);
        surface.SetPropertyBlock(block);
        var host = new GameObject("FixturePanel");
        host.SetActive(false);
        var document = host.AddComponent<UIDocument>();
        document.panelSettings = ScriptableObject.CreateInstance<PanelSettings>();
        host.SetActive(true);
        var image = new Image { name = "FixtureIcon", image = surface.sharedMaterial.mainTexture };
        image.style.width = 72;
        image.style.height = 40;
        document.rootVisualElement.Add(image);
    }
}
