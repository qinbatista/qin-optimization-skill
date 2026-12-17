Shader "Qin/ProceduralArt/Surface"
{
    Properties
    {
        _Tint ("Tint and opacity", Color) = (1,1,1,1)
        _Exposure ("Exposure (stops)", Range(-4, 4)) = 0
        _Mirror ("Mirror horizontally", Range(0, 1)) = 0
        _Case ("Surface", Range(0, 23)) = 11
        _Phase ("Normalized phase", Range(0, 1)) = 0
        _Opacity ("Lifecycle weight", Range(0, 1)) = 1
    }
    SubShader
    {
        Tags { "Queue"="Transparent" "RenderType"="Transparent" "IgnoreProjector"="True" }
        Cull Off
        ZWrite Off
        Blend One OneMinusSrcAlpha
        Pass
        {
            CGPROGRAM
            #pragma target 3.0
            #pragma vertex Vertex
            #pragma fragment Fragment
            #include "UnityCG.cginc"
            #include "FlowSky2D.cginc"

            float4 _Tint;
            float _Exposure, _Mirror, _Case, _Phase, _Opacity;
            struct VertexInput { float4 vertex : POSITION; float2 uv : TEXCOORD0; };
            struct Varying { float4 vertex : SV_POSITION; float2 uv : TEXCOORD0; };

            Varying Vertex(VertexInput v)
            {
                Varying result;
                result.vertex = UnityObjectToClipPos(v.vertex);
                result.uv = v.uv;
                if (_Mirror > .5) result.uv.x = 1 - result.uv.x;
                return result;
            }

            float4 Fragment(Varying input) : SV_Target
            {
                float3 rgb;
                float coverage;
                FlowSky2D_float(input.uv, _Case, _Phase, rgb, coverage);
                coverage *= saturate(_Opacity);
                rgb *= _Tint.rgb * exp2(_Exposure);
                coverage *= saturate(_Tint.a);
                return float4(rgb * coverage, coverage);
            }
            ENDCG
        }
    }
    FallBack Off
}
