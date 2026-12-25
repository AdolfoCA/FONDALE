// The bed: its colours, light from above, the water in between, the map that the robot draws, and the live fan of the sonar laid on the ground.
Shader "Fondale/Seabed"
{
    Properties { _Colour ("Colour", 2D) = "white" {} _Bump ("Slopes", 2D) = "gray" {} _Map ("Map", 2D) = "black" {} _Fan ("Fan", 2D) = "black" {} _Ramp ("Ramp", 2D) = "white" {}
        _Live ("Live", Float) = 0 _ShowMap ("Show the map", Float) = 0 _SonarX ("Ahead", Vector) = (1, 0, 0, 0) _SonarY ("Left", Vector) = (0, 0, 1, 0) _SonarZ ("Up", Vector) = (0, 1, 0, 0) _SonarAt ("Place", Vector) = (0, 0, 0, 0) _SonarFan ("Fan", Vector) = (1, 1, 10, 0.2) }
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
            sampler2D _Colour, _Bump, _Map, _Fan, _Ramp;
            float4 _Water, _SonarX, _SonarY, _SonarZ, _SonarAt, _SonarFan;   // rows of the turn into the sonar's frame; where it is; half its view, nearest, farthest, half its height
            float _Fog, _Live, _ShowMap, _Sun;
            struct V { float4 vertex : POSITION; float2 uv : TEXCOORD0; };
            struct F { float4 pos : SV_POSITION; float2 uv : TEXCOORD0; float3 w : TEXCOORD1; };
            F vert (V v) { F o; o.pos = UnityObjectToClipPos(v.vertex); o.uv = v.uv; o.w = mul(unity_ObjectToWorld, v.vertex).xyz; return o; }
            float ridge (float2 p, float t) { float2 q = p + 0.35 * float2(sin(p.y * 1.7 + t), cos(p.x * 1.5 - 0.8 * t)); return 0.5 * abs(sin(1.3 * q.x + 0.6 * sin(1.1 * q.y + 0.7 * t)) + sin(1.4 * q.y + 0.7 * sin(0.9 * q.x - 0.6 * t))); }
            fixed4 frag (F i) : SV_Target
            {
                float3 n = tex2D(_Bump, i.uv).xyz * 2 - 1; n = normalize(float3(n.x, n.z, n.y));
                float2 p = i.w.xz * 1.1; float light = pow(saturate(1 - ridge(p, _Time.y * 0.9)), 7) + 0.6 * pow(saturate(1 - ridge(p.yx * 1.63 + 4, -_Time.y * 0.7)), 7);
                float sun = saturate(dot(n, normalize(float3(-0.42, 0.8, 0.38))));
                float3 c = tex2D(_Colour, i.uv).rgb * (0.42 + sun * (0.86 + _Sun * light)) * float3(0.80, 1.0, 0.98);
                float4 m = tex2D(_Map, i.uv); float a = m.a * _ShowMap; c = lerp(c, tex2D(_Ramp, float2(m.r, 0.5)).rgb * (0.62 + 0.5 * sun), a);
                float3 d = i.w - _SonarAt.xyz; float3 q = float3(dot(_SonarX.xyz, d), dot(_SonarY.xyz, d), dot(_SonarZ.xyz, d)); float r = length(q), b = atan2(q.y, max(q.x, 1e-4)), e = asin(clamp(q.z / max(r, 1e-4), -1, 1));
                if (_Live > 0 && q.x > 0 && r > _SonarFan.y && r < _SonarFan.z && abs(b) < _SonarFan.x && abs(e) < _SonarFan.w * 2) { float v = tex2D(_Fan, float2((r - _SonarFan.y) / (_SonarFan.z - _SonarFan.y), (b + _SonarFan.x) / (2 * _SonarFan.x))).r; c = lerp(c, tex2D(_Ramp, float2(v, 0.5)).rgb * 1.12 + float3(0.02, 0.05, 0.06), _Live * smoothstep(_SonarFan.w * 2, _SonarFan.w * 1.3, abs(e))); }
                float f = exp(-max(length(i.w - _WorldSpaceCameraPos) - 1.5, 0) * _Fog); return fixed4(lerp(_Water.rgb, c, f), 1);
            }
            ENDCG
        }
    }
}
