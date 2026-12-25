// Everything that stands on the bed, hangs above it or floats: its own colours, light from above, and the water in between.
Shader "Fondale/Thing"
{
    SubShader
    {
        Tags { "RenderType" = "Opaque" "Queue" = "Geometry" }
        Pass
        {
            Cull Off
            CGPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"
            float4 _Water; float _Fog, _Sun;
            struct V { float4 vertex : POSITION; float3 normal : NORMAL; fixed4 colour : COLOR; };
            struct F { float4 pos : SV_POSITION; float3 n : TEXCOORD0; float3 w : TEXCOORD1; fixed4 c : COLOR; };
            F vert (V v) { F o; o.pos = UnityObjectToClipPos(v.vertex); o.w = mul(unity_ObjectToWorld, v.vertex).xyz; o.n = mul((float3x3)unity_ObjectToWorld, v.normal); o.c = v.colour; return o; }
            float ridge (float2 p, float t) { float2 q = p + 0.35 * float2(sin(p.y * 1.7 + t), cos(p.x * 1.5 - 0.8 * t)); return 0.5 * abs(sin(1.3 * q.x + 0.6 * sin(1.1 * q.y + 0.7 * t)) + sin(1.4 * q.y + 0.7 * sin(0.9 * q.x - 0.6 * t))); }
            fixed4 frag (F i) : SV_Target
            {
                float3 n = normalize(i.n), eye = _WorldSpaceCameraPos - i.w; float light = pow(saturate(1 - ridge(i.w.xz * 1.1, _Time.y * 0.9)), 7);
                float sun = saturate(dot(n, normalize(float3(-0.42, 0.8, 0.38)))), sky = 0.5 + 0.5 * n.y, rim = pow(1 - saturate(abs(dot(n, normalize(eye)))), 3);
                float3 c = i.c.rgb * (0.26 + 0.26 * sky + sun * (0.86 + _Sun * light)) * float3(0.82, 1.0, 0.98) + rim * 0.07 * float3(0.5, 0.9, 1.0);
                float f = exp(-max(length(eye) - 1.5, 0) * _Fog); return fixed4(lerp(_Water.rgb, c, f), 1);
            }
            ENDCG
        }
    }
}
