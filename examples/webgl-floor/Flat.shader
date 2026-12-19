Shader "Qin/SinglePass"
{
    Properties { _Color("Tint",Color)=(1,1,1,1) }
    SubShader
    {
        Tags { "RenderType"="Opaque" "Queue"="Geometry" }
        Pass
        {
            Cull Off
            HLSLPROGRAM
            #pragma vertex VS
            #pragma fragment PS
            #include "UnityCG.cginc"
            float4 _Color;
            float4 VS(float4 vertex:POSITION) : SV_POSITION { return UnityObjectToClipPos(vertex); }
            half4 PS() : SV_Target { return _Color; }
            ENDHLSL
        }
    }
    Fallback Off
}
