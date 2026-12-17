Shader "Hidden/Qin/Crystal"
{
    Properties { _MainTex ("Frames", 2D) = "black" {} }
    SubShader
    {
        Cull Off ZWrite Off ZTest Always
        Pass
        {
            CGPROGRAM
            #pragma vertex vert_img
            #pragma fragment frag
            #include "UnityCG.cginc"

            sampler2D _MainTex;
            float4 _MainTex_TexelSize;
            float _Frame;
            float3 _Backdrop;

            float4 frag(v2f_img input) : SV_Target
            {
                float rows = _MainTex_TexelSize.w / 128;
                float slot = rows == 2 ? min(_Frame, 15 - _Frame) : _Frame;
                float2 tile = float2(fmod(slot, 4), floor(slot / 4));
                float4 color = tex2D(_MainTex, (tile + input.uv) / float2(4, rows));
                return float4(lerp(_Backdrop, color.rgb, color.a), 1);
            }
            ENDCG
        }
    }
}
