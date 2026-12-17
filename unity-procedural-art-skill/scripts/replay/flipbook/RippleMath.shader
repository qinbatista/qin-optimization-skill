Shader "Hidden/Qin/RippleMath"
{
    SubShader
    {
        Cull Off ZWrite Off ZTest Always
        Pass
        {
            CGPROGRAM
            #pragma vertex vert_img
            #pragma fragment frag
            #include "UnityCG.cginc"
            float _Frame;
            float3 _Backdrop;

            float4 frag(v2f_img input) : SV_Target
            {
                float2 p = floor(input.uv * 128) * 2 - 127;
                float radius = 14 + 6 * _Frame;
                float distanceSquared = dot(p, p);
                float gap = abs(distanceSquared - radius * radius);
                float edge = max(0, 255 - floor(gap / 8));
                float coverage = min(edge, 255 - 12 * _Frame) / 255.0;
                return float4(lerp(_Backdrop, float3(0.25, 0.85, 1), coverage), 1);
            }
            ENDCG
        }
    }
}
