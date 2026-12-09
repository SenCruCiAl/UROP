// Backdrop.shader - neutral clinical backdrop (gradient + soft key glow + vignette + faint grid), drawn first.
// Gives the anatomy a calm, low-glare surround like a surgical monitor instead of a flat game background.
Shader "SurgiFlow/Backdrop"
{
    Properties
    {
        _Top ("Top", Color) = (0.11, 0.15, 0.19, 1)
        _Bottom ("Bottom", Color) = (0.025, 0.035, 0.05, 1)
        _Glow ("Centre glow", Color) = (0.16, 0.24, 0.30, 1)
        _Grid ("Grid strength", Range(0, 0.2)) = 0.035
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Background" }
        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }
            Cull Off
            ZWrite Off

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float4 _Top, _Bottom, _Glow;
                float _Grid;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; float2 uv : TEXCOORD0; };
            struct Varyings { float4 positionCS : SV_POSITION; float2 uv : TEXCOORD0; };

            Varyings vert(Attributes i)
            {
                Varyings o;
                o.positionCS = TransformObjectToHClip(i.positionOS.xyz);
                o.uv = i.uv;
                return o;
            }

            half4 frag(Varyings i) : SV_Target
            {
                float2 c = i.uv - float2(0.5, 0.55);
                float r = length(c * float2(1.6, 1.0));
                float3 col = lerp(_Bottom.rgb, _Top.rgb, saturate(i.uv.y * 1.1));
                col += _Glow.rgb * exp(-r * r * 6.0) * 0.6;
                col *= lerp(1.0, 0.55, smoothstep(0.35, 0.95, r));                    // vignette
                float2 g = abs(frac(i.uv * float2(48.0, 27.0)) - 0.5);
                float lineDist = min(0.5 - g.x, 0.5 - g.y);                              // 0 on a grid line
                col += _Grid * (1.0 - smoothstep(0.0, 0.03, lineDist)) * (1.0 - smoothstep(0.2, 0.8, r));
                col += (frac(sin(dot(i.uv, float2(12.9898, 78.233))) * 43758.5453) - 0.5) / 255.0;   // dither: no banding
                return half4(col, 1.0);
            }
            ENDHLSL
        }
    }
    FallBack Off
}
