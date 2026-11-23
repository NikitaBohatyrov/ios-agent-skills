// Shaders: transform the pixels.
// Add this file to the app target; SwiftUI finds the functions via ShaderLibrary.default.
// Colors in SwiftUI shaders are premultiplied alpha.

#include <metal_stdlib>
#include <SwiftUI/SwiftUI_Metal.h>
using namespace metal;

// MARK: - Noise helpers (namespaced so they can't clash with other .metal files)

namespace motion_skill {

inline float hash21(float2 p) {
    p = fract(p * float2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

inline float valueNoise(float2 p) {
    float2 i = floor(p);
    float2 f = fract(p);
    float a = hash21(i);
    float b = hash21(i + float2(1.0, 0.0));
    float c = hash21(i + float2(0.0, 1.0));
    float d = hash21(i + float2(1.0, 1.0));
    float2 u = f * f * (3.0 - 2.0 * f);          // smoothstep interpolation
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

} // namespace motion_skill

// MARK: - colorEffect: dissolve
// progress 0 = fully visible, 1 = fully gone. `grain` is the noise cell size in points.
// Pixels near the dissolving front glow with `edgeColor`.

[[ stitchable ]] half4 dissolve(float2 position, half4 color, float progress, float grain, half4 edgeColor) {
    float noise = motion_skill::valueNoise(position / max(grain, 1.0));
    const float edge = 0.08;
    float threshold = progress * (1.0 + edge);   // so progress 1 removes every pixel

    if (noise < threshold - edge) {
        return half4(0.0);                         // already dissolved
    }
    if (noise < threshold) {
        return edgeColor * color.a;                // glowing front, keeps the source shape
    }
    return color;
}

// MARK: - distortionEffect: wave
// Returns the position to sample from. Pass maxSampleOffset >= amplitude on the Swift side.

[[ stitchable ]] float2 wave(float2 position, float time, float amplitude, float wavelength) {
    float offset = sin(position.x / max(wavelength, 1.0) + time * 3.0) * amplitude;
    return float2(position.x, position.y + offset);
}

// MARK: - layerEffect: ripple
// A damped ring expanding from `origin`. `elapsed` is seconds since the touch.

[[ stitchable ]] half4 ripple(float2 position,
                              SwiftUI::Layer layer,
                              float2 origin,
                              float elapsed,
                              float amplitude,
                              float frequency,
                              float decay,
                              float speed) {
    float distance = length(position - origin);
    float t = max(0.0, elapsed - distance / max(speed, 1.0));   // the ring reaches far pixels later
    float displacement = amplitude * sin(frequency * t) * exp(-decay * t);

    float2 direction = distance > 0.0 ? (position - origin) / distance : float2(0.0);
    half4 color = layer.sample(position + displacement * direction);

    // Brighten the crests slightly so the ring reads on flat colors.
    half highlight = half(0.25 * displacement / max(amplitude, 0.0001));
    color.rgb = clamp(color.rgb + highlight * color.a, half3(0.0h), half3(color.a));   // stay premultiplied-valid
    return color;
}
