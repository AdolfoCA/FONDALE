// The sonar picture: beams and ranges bent into the fan that they come from.
Shader "Fondale/Fan"
{
    Properties { _MainTex ("Fan", 2D) = "black" {} _Ramp ("Ramp", 2D) = "white" {} _Geo ("Fan", Vector) = (1, 1, 10, 1.6) _Back ("Behind", Color) = (0, 0, 0, 1) }
    SubShader
    {
        Pass
        {
            Cull Off ZWrite Off ZTest Always
            CGPROGRAM
            #pragma vertex vert_img
            #pragma fragment frag
            #pragma target 3.0
            #include "UnityCG.cginc"
            sampler2D _MainTex, _Ramp; float4 _Geo, _Back;   // half the view, nearest, farthest, width of the picture over its height
            fixed4 frag (v2f_img i) : SV_Target
            {
                float x = (i.uv.x - 0.5) * _Geo.w, y = i.uv.y, wide = sin(min(_Geo.x, 1.5708)), s = max(1.0, 2 * wide / _Geo.w) * 1.04, r = length(float2(x, y)) * s, b = atan2(-x, max(y, 1e-4)), close = _Geo.y / _Geo.z;
                float edge = 0.0025 * s; float in_ = smoothstep(1, 1 - edge, r) * smoothstep(close - edge, close, r) * smoothstep(_Geo.x, _Geo.x - 0.006, abs(b)); float v = tex2D(_MainTex, float2((r - close) / (1 - close), (b + _Geo.x) / (2 * _Geo.x))).r;
                float3 c = tex2D(_Ramp, float2(v, 0.5)).rgb; float rings = r * _Geo.z / 2, line_ = smoothstep(0.012 * s, 0.0, abs(frac(rings + 0.5) - 0.5) * 2 / _Geo.z * 2); c += line_ * 0.10 * float3(1, 0.85, 0.6) * step(0.5, rings); return fixed4(lerp(_Back.rgb, c, in_), 1);
            }
            ENDCG
        }
    }
}
