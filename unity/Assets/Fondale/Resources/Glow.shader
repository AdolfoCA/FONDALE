// Lines, tracks and the beam of the sonar: their own colour and nothing else.
Shader "Fondale/Glow"
{
    Properties { _Source ("Source", Float) = 5 _Target ("Target", Float) = 10 _Test ("Depth test", Float) = 4 }
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent" }
        Pass
        {
            Cull Off ZWrite Off ZTest [_Test] Blend [_Source] [_Target]
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "UnityCG.cginc"
            struct V { float4 vertex : POSITION; fixed4 colour : COLOR; };
            struct F { float4 pos : SV_POSITION; fixed4 c : COLOR; };
            F vert (V v) { F o; o.pos = UnityObjectToClipPos(v.vertex); o.c = v.colour; return o; }
            fixed4 frag (F i) : SV_Target { return i.c; }
            ENDCG
        }
    }
}
