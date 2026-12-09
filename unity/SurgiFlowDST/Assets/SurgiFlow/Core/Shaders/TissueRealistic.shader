// TissueRealistic.shader - procedural, texture-free tissue shading for SurgiFlow anatomy meshes (URP forward).
// Vertex colour (sRGB) = base albedo.  UV0.x = tissue id (table below), UV0.y = baked ambient occlusion (0..1).
// Per tissue: gloss (wet vs. dry), translucency (wrap lighting + back-scatter), micro-relief (derivative bump of
// object-space noise, so the pattern sticks to the anatomy when it moves) and an optional growth-line pattern.
// Lighting: URP main light (key) + fixed view-space fill and rim + sky/ground ambient; ACES-fit tonemap.
// Cost: one pass, no textures, no realtime shadows -> suitable for the laptop / future mobile-XR budget.
//
// Tissue ids (extend the tables for new body-part modules, keep ids stable):
//   0 enamel   1 dentin   2 cementum   3 pulp / wet soft tissue   4 bone   5 periodontal ligament
//   6 gutta-percha   7 debris / dentin chips
// CLINICIAN-REVIEW: optical values are visual approximations, not measured tissue optics.
Shader "SurgiFlow/TissueRealistic"
{
    Properties
    {
        _Ambient ("Ambient", Range(0, 1)) = 0.32
        _Bump ("Micro-relief strength", Range(0, 0.04)) = 0.008
        _DetailScale ("Detail frequency (per Unity unit = 10 mm)", Range(5, 120)) = 28
        _Exposure ("Exposure", Range(0.3, 3)) = 0.95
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
                float _Ambient;
                float _Bump;
                float _DetailScale;
                float _Exposure;
            CBUFFER_END

            //                                enamel dentin cement  pulp   bone   PDL    gutta  debris
            static const float  kGloss[8]  = { 0.82,  0.38,  0.30,  0.90,  0.18,  0.60,  0.55,  0.12 };
            static const float  kSss[8]    = { 0.55,  0.30,  0.20,  0.60,  0.10,  0.35,  0.30,  0.00 };
            static const float  kRelief[8] = { 0.35,  1.00,  0.80,  0.55,  1.50,  0.40,  0.45,  1.40 };
            static const float  kScale[8]  = { 0.60,  1.00,  0.70,  0.35,  0.80,  0.50,  0.40,  1.30 };
            static const float  kLines[8]  = { 0.35,  0.00,  0.15,  0.00,  0.00,  0.00,  0.00,  0.00 };
            // anisotropy: dentin is stretched along x so the relief reads as tubules running from pulp to enamel
            static const float3 kAniso[8]  = { float3(1, 1, 1), float3(0.12, 1, 1), float3(1, 0.4, 1), float3(1, 1, 1),
                                               float3(1, 1, 1), float3(1, 0.3, 1), float3(1, 1, 1), float3(1, 1, 1) };

            struct Attributes { float4 positionOS : POSITION; float3 normalOS : NORMAL; float4 color : COLOR; float2 uv : TEXCOORD0; };
            struct Varyings
            {
                float4 positionCS : SV_POSITION;
                float3 normalWS   : TEXCOORD0;
                float3 positionWS : TEXCOORD1;
                float3 positionOS : TEXCOORD2;
                float2 uv         : TEXCOORD3;
                half4  color      : COLOR;
            };

            Varyings vert(Attributes i)
            {
                Varyings o;
                VertexPositionInputs p = GetVertexPositionInputs(i.positionOS.xyz);
                o.positionCS = p.positionCS;
                o.positionWS = p.positionWS;
                o.positionOS = i.positionOS.xyz;
                o.normalWS = TransformObjectToWorldNormal(i.normalOS);
                o.uv = i.uv;
                o.color = i.color;
                return o;
            }

            half4 frag(Varyings i) : SV_Target
            {
                int id = clamp((int)(i.uv.x + 0.5), 0, 7);
                float ao = saturate(i.uv.y);
                float3 V = GetWorldSpaceNormalizeViewDir(i.positionWS);
                float3 N = normalize(i.normalWS);
                if (dot(N, V) < 0) N = -N;                                   // two-sided

                // micro-relief
                float3 q = i.positionOS * (_DetailScale * kScale[id]) * kAniso[id];
                float h = SF_Fbm(q);
                h += kLines[id] * sin(i.positionOS.y * 160.0 + h * 5.0);    // enamel growth lines (perikymata-like)
                N = SF_PerturbNormal(i.positionWS, N, h, _Bump * kRelief[id]);

                float3 albedo = SRGBToLinear(i.color.rgb) * lerp(0.88, 1.10, saturate(h));
                float gloss = kGloss[id], sss = kSss[id];

                Light key = GetMainLight();
                float3 fillDir, rimDir;
                SF_StudioDirs(fillDir, rimDir);

                float wrap = sss * 0.6;
                float ndlK = saturate((dot(N, key.direction) + wrap) / (1.0 + wrap));
                float ndlF = saturate((dot(N, fillDir) + wrap) / (1.0 + wrap));
                float ndv = saturate(dot(N, V));

                // normalised Blinn-Phong, F0 ~ 0.05 (enamel / wet tissue are dielectrics)
                float specPow = lerp(10.0, 180.0, gloss);
                float norm = (specPow + 8.0) / 25.13;
                float fres = 0.05 + 0.95 * pow(1.0 - ndv, 5.0);
                float specK = pow(saturate(dot(N, normalize(key.direction + V))), specPow) * norm * fres * ndlK;
                float specF = pow(saturate(dot(N, normalize(fillDir + V))), specPow) * norm * fres * ndlF * 0.35;

                float3 hemi = lerp(float3(0.16, 0.15, 0.15), float3(0.36, 0.40, 0.46), N.y * 0.5 + 0.5);
                float3 diffuse = albedo * (hemi * (_Ambient * 2.2) * ao
                                         + key.color * ndlK * (0.55 + 0.45 * ao)
                                         + float3(0.55, 0.62, 0.72) * ndlF * 0.35 * ao);

                // back-scatter: light passing through thin enamel / pulp picks up the tissue colour
                float trans = pow(saturate(dot(V, -key.direction)), 4.0) * sss * 0.35;
                float3 scatter = trans * albedo * albedo * key.color * 2.0;

                // environment reflection (wet surfaces) + rim separation from the background
                float3 R = reflect(-V, N);
                float3 env = lerp(float3(0.05, 0.06, 0.07), float3(0.55, 0.62, 0.70), saturate(R.y * 0.5 + 0.5)) * fres * gloss * ao;
                float rim = pow(1.0 - ndv, 3.0) * saturate(dot(N, rimDir) + 0.3) * 0.45;

                float3 col = diffuse + (specK * key.color + specF) * (0.4 + gloss) + scatter + env
                           + rim * float3(0.60, 0.75, 0.90) * (0.4 + 0.6 * gloss);
                return half4(SF_Tonemap(col * _Exposure), 1.0);
            }
            ENDHLSL
        }
    }
    FallBack Off
}
