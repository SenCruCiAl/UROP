// SurgiFlowCommon.hlsl - shared helpers for SurgiFlow tissue / instrument shaders (URP, no textures needed).
#ifndef SURGIFLOW_COMMON_INCLUDED
#define SURGIFLOW_COMMON_INCLUDED

float SF_Hash13(float3 p)
{
    p = frac(p * 0.1031);
    p += dot(p, p.zyx + 31.32);
    return frac((p.x + p.y) * p.z);
}

float SF_ValueNoise(float3 x)
{
    float3 i = floor(x), f = frac(x);
    f = f * f * (3.0 - 2.0 * f);
    float a = SF_Hash13(i),                   b = SF_Hash13(i + float3(1, 0, 0));
    float c = SF_Hash13(i + float3(0, 1, 0)), d = SF_Hash13(i + float3(1, 1, 0));
    float e = SF_Hash13(i + float3(0, 0, 1)), g = SF_Hash13(i + float3(1, 0, 1));
    float h = SF_Hash13(i + float3(0, 1, 1)), k = SF_Hash13(i + float3(1, 1, 1));
    return lerp(lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y), lerp(lerp(e, g, f.x), lerp(h, k, f.x), f.y), f.z);
}

float SF_Fbm(float3 p)
{
    float s = 0.0, a = 0.5;
    [unroll] for (int o = 0; o < 3; o++) { s += a * SF_ValueNoise(p); p = p * 2.03 + 17.1; a *= 0.5; }
    return s / 0.875;
}

// Derivative bump mapping (Mikkelsen 2010): perturbs n by the screen-space gradient of a height field h.
float3 SF_PerturbNormal(float3 posWS, float3 n, float h, float strength)
{
    float3 dpdx = ddx(posWS), dpdy = ddy(posWS);
    float dhdx = ddx(h), dhdy = ddy(h);
    float3 r1 = cross(dpdy, n), r2 = cross(n, dpdx);
    float det = dot(dpdx, r1);
    float3 grad = sign(det) * (dhdx * r1 + dhdy * r2);
    return normalize(abs(det) * n - strength * grad);
}

// Narkowicz ACES fit: soft highlight roll-off so wet / glossy highlights do not clip.
float3 SF_Tonemap(float3 c)
{
    return saturate((c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14));
}

// Fixed studio rig in VIEW space (key = URP main light; these add fill + rim so the model reads the same from any orbit).
void SF_StudioDirs(out float3 fillDir, out float3 rimDir)
{
    float3 right = UNITY_MATRIX_V[0].xyz, up = UNITY_MATRIX_V[1].xyz, fwd = -UNITY_MATRIX_V[2].xyz;
    fillDir = normalize(-right * 0.75 + up * 0.15 - fwd * 0.65);
    rimDir  = normalize( right * 0.45 + up * 0.55 + fwd * 0.70);
}

#endif
