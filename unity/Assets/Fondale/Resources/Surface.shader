// The surface of the water, seen from below or above.
Shader "Fondale/Surface"
{
    SubShader
    {
        Tags { "RenderType" = "Transparent" "Queue" = "Transparent-10" }
        Pass
        {
            Cull Off ZWrite Off Blend SrcAlpha OneMinusSrcAlpha
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"
            float4 _Water; float _Fog;
            struct F { float4 pos : SV_POSITION; float3 w : TEXCOORD0; };
            F vert (float4 v : POSITION) { F o; o.pos = UnityObjectToClipPos(v); o.w = mul(unity_ObjectToWorld, v).xyz; return o; }
            fixed4 frag (F i) : SV_Target
            {
                float2 p = i.w.xz; float t = _Time.y; float2 g = float2(cos(p.x * 1.9 + p.y * 0.7 + t * 1.3) + 0.6 * cos(p.x * 4.1 - p.y * 2.2 - t * 2.1), cos(p.y * 2.1 - p.x * 0.6 - t * 1.1) + 0.6 * cos(p.y * 3.7 + p.x * 2.6 + t * 1.8)) * 0.09; float3 n = normalize(float3(g.x, 1, g.y)), e = normalize(_WorldSpaceCameraPos - i.w);
                float d = abs(dot(n, e)), rim = pow(1 - d, 4), f = exp(-length(_WorldSpaceCameraPos - i.w) * _Fog * 0.8); return fixed4(lerp(_Water.rgb, float3(0.62, 0.90, 0.92), 0.25 + 0.5 * rim), saturate(0.05 + 0.35 * rim) * f);
            }
            ENDCG
        }
    }
}
