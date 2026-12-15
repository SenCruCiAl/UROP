// InstrumentMetal.shader - procedural surgical-instrument shading (URP forward, no textures).
// Mesh contract (see TubeMesh): UV0.x = angle around the shaft (0..1), UV0.y = distance from the tip in mm,
// vertex colour = tint, vertex alpha = 1 for metal / 0 for non-metal parts (silicone handle, rubber stop).
// _Kind: 0 = bur (straight blades), 1 = hand file (helical cutting flutes on the last 16 mm), 2 = gutta-percha (waxy).
// Metal look = fake studio environment reflection (sky/ground + soft-box streak) so it reads as polished steel
// without a reflection probe.
Shader "SurgiFlow/InstrumentMetal"
{
    Properties
    {
        _Kind ("Kind (0 bur, 1 file, 2 gutta-percha)", Float) = 1
        _FluteTurnsPerMm ("Flute pitch (turns per mm)", Float) = 0.6
        _FluteLengthMm ("Fluted length (mm)", Float) = 16
        _Bump ("Flute relief", Range(0, 0.1)) = 0.02
    }
    SubShader
    {
        Tags { "RenderType" = "Opaque" "RenderPipeline" = "UniversalPipeline" "Queue" = "Geometry" }
        Pass
        {
            Name "Forward"
            Tags { "LightMode" = "UniversalForward" }
            Cull Off
            ZWrite On

            HLSLPROGRAM
            #pragma vertex vert
            #pragma fragment frag
            #pragma target 3.5
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Core.hlsl"
            #include "Packages/com.unity.render-pipelines.universal/ShaderLibrary/Lighting.hlsl"
            #include "SurgiFlowCommon.hlsl"

            CBUFFER_START(UnityPerMaterial)
                float _Kind;
                float _FluteTurnsPerMm;
                float _FluteLengthMm;
                float _Bump;
            CBUFFER_END

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float4 color : COLOR; float2 uv : TEXCOORD0; };
            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 normalWS   : TEXCOORD0;
                float3 positionWS : TEXCOORD1;
                float2 uv         : TEXCOORD2;
                half4  color      : COLOR;
            };

            Varyings vert(Attributes i)
            {
                Varyings o;
                VertexPositionInputs p = GetVertexPositionInputs(i.positionOS.xyz);
                o.positionCS = p.positionCS;
                o.positionWS = p.positionWS;
                o.normalWS = TransformObjectToWorldNormal(i.normalOS);
                o.uv = i.uv;
                o.color = i.color;
                return o;
            }

            half4 frag(Varyings i) : SV_Target
            {
                float3 V = GetWorldSpaceNormalizeViewDir(i.positionWS);
                float3 N = normalize(i.normalWS);
                if (dot(N, V) < 0) N = -N;

                float metal = (_Kind < 1.5) ? i.color.a : 0.0;
                float s = i.uv.y;                                    // mm from the tip
                float h = 0.0;
                if (_Kind < 0.5)
                {
                    // bur: 8 blades with a slight twist on the cutting head (last 4 mm)
                    float ph = i.uv.x * 8.0 + s * 0.15;
                    h = pow(abs(sin(3.14159 * ph)), 0.5) * (1.0 - smoothstep(3.5, 4.5, s));
                }
                else if (_Kind < 1.5)
                {
                    // hand file: helical cutting edges over the fluted length
                    float ph = i.uv.x * 3.0 + s * _FluteTurnsPerMm * 3.0;
                    h = pow(abs(sin(3.14159 * ph)), 0.6) * (1.0 - smoothstep(_FluteLengthMm - 0.5, _FluteLengthMm + 0.5, s));
                }
                h *= metal;
                N = SF_PerturbNormal(i.positionWS, N, h, _Bump);

                float3 tint = SRGBToLinear(i.color.rgb);
                Light key = GetMainLight();
                float3 fillDir, rimDir;
                SF_StudioDirs(fillDir, rimDir);
                float ndl = saturate(dot(N, key.direction));
                float ndv = saturate(dot(N, V));
                float3 R = reflect(-V, N);

                // polished steel: environment + soft-box streak, darkened in the flute grooves
                float3 env = lerp(float3(0.04, 0.05, 0.06), float3(0.80, 0.86, 0.95), pow(saturate(R.y * 0.5 + 0.5), 1.5));
                env += smoothstep(0.80, 0.97, dot(R, key.direction)) * key.color * 1.6;
                env += smoothstep(0.85, 0.98, dot(R, fillDir)) * 0.5;
                float3 metalCol = env * lerp(float3(0.62, 0.64, 0.68), tint, 0.5) * lerp(0.55, 1.0, 1.0 - h * 0.6)
                                + tint * ndl * 0.06;

                // dielectric (handle silicone / gutta-percha): wrapped diffuse + soft spec
                float wrap = (_Kind > 1.5) ? 0.45 : 0.15;
                float ndlW = saturate((dot(N, key.direction) + wrap) / (1.0 + wrap));
                float ndlF = saturate((dot(N, fillDir) + wrap) / (1.0 + wrap));
                float spec = pow(saturate(dot(N, normalize(key.direction + V))), 48.0) * 0.35;
                float3 diel = tint * (0.22 + key.color * ndlW * 0.85 + ndlF * 0.25) + spec * key.color;

                float3 col = lerp(diel, metalCol, metal);
                col += pow(1.0 - ndv, 3.0) * saturate(dot(N, rimDir) + 0.3) * 0.35 * float3(0.6, 0.75, 0.9);
                return half4(SF_Tonemap(col), 1.0);
            }
            ENDHLSL
        }
    }
    FallBack Off
}
