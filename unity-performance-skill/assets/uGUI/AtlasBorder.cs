using UnityEngine;
using UnityEngine.UI;

// Optional for a magnified, axis-aligned Simple Image with a rectangular, unrotated sprite.
// Extend each edge texel to the quad boundary, like the original Clamp sampler.
[RequireComponent(typeof(Image)), DisallowMultipleComponent]
public sealed class AtlasBorder : BaseMeshEffect
{
    public override void ModifyMesh(VertexHelper vertices)
    {
        if (!IsActive() || vertices.currentVertCount != 4 || !(graphic is Image image)
            || image.type != Image.Type.Simple || image.useSpriteMesh || !image.overrideSprite) return;
        Sprite sprite = image.overrideSprite;
        if (!sprite.packed || sprite.packingRotation != SpritePackingRotation.None
            || sprite.packingMode != SpritePackingMode.Rectangle) return;
        UIVertex lo = default, hi = default;
        vertices.PopulateUIVertex(ref lo, 0);
        vertices.PopulateUIVertex(ref hi, 2);
        var texture = image.mainTexture;
        if (texture.filterMode != FilterMode.Bilinear || texture.mipmapCount != 1) return;
        float width = (hi.uv0.x - lo.uv0.x) * texture.width;
        float height = (hi.uv0.y - lo.uv0.y) * texture.height;
        if (width < 2 || height < 2) return;
        float dx = .5f / width, dy = .5f / height;
        vertices.Clear();
        for (int y = 0; y < 4; y++)
        for (int x = 0; x < 4; x++)
        {
            float u = Position(x, dx);
            float v = Position(y, dy);
            var vertex = lo;
            vertex.position.x = Mathf.Lerp(lo.position.x, hi.position.x, u);
            vertex.position.y = Mathf.Lerp(lo.position.y, hi.position.y, v);
            vertex.uv0.x = Mathf.Lerp(lo.uv0.x, hi.uv0.x, Mathf.Clamp(u, dx, 1 - dx));
            vertex.uv0.y = Mathf.Lerp(lo.uv0.y, hi.uv0.y, Mathf.Clamp(v, dy, 1 - dy));
            vertices.AddVert(vertex);
            if (x == 0 || y == 0) continue;
            int n = y * 4 + x;
            vertices.AddTriangle(n - 5, n - 1, n);
            vertices.AddTriangle(n, n - 4, n - 5);
        }
    }

    static float Position(int i, float inset) => i == 0 ? 0 : i == 1 ? inset : i == 2 ? 1 - inset : 1;
}
