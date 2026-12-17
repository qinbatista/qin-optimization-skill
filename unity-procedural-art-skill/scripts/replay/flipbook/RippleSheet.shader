Shader "Hidden/Qin/RippleSheet"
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
            float _Frame;
            float3 _Backdrop;

            float4 frag(v2f_img input) : SV_Target
            {
                float2 tile = float2(fmod(_Frame, 4), floor(_Frame / 4));
                float coverage = tex2D(_MainTex, (tile + input.uv) / 4).a;
                return float4(lerp(_Backdrop, float3(0.25, 0.85, 1), coverage), 1);
            }
            ENDCG
        }
    }
}
