# Shaders: transform the pixels

Metal shaders let SwiftUI change every pixel of a view on the GPU: dissolve it into noise, ripple it from a touch, wave it like a flag, glow its edges. They are the most striking tool in the kit, and the easiest to overuse. A good shader moment is **brief** (a transition, a touch response) or **slow and ambient** (a gradient breathing behind content).

## The three modifiers

| Modifier | The shader gets | Returns | Use for |
|---|---|---|---|
| `.colorEffect(shader)` | pixel position + its color | a new color | tint, dissolve, noise, glow masks, gradients |
| `.distortionEffect(shader, maxSampleOffset:)` | pixel position | the position to sample from | waves, wobble, bulge, flag |
| `.layerEffect(shader, maxSampleOffset:)` | pixel position + the whole rendered layer | a color, sampled anywhere | ripple, blur, chromatic aberration, pixelate |

`maxSampleOffset` is the furthest (in points) the shader moves pixels. SwiftUI pads the layer by that much. Too small clips, too large wastes memory.

## Metal signatures

Put shaders in a `.metal` file in the app target. SwiftUI loads them from the default library.

```metal
#include <metal_stdlib>
#include <SwiftUI/SwiftUI_Metal.h>
using namespace metal;

[[ stitchable ]] half4 tint(float2 position, half4 color, half4 overlay) { ... }            // colorEffect
[[ stitchable ]] float2 wave(float2 position, float time, float amplitude) { ... }          // distortionEffect
[[ stitchable ]] half4 ripple(float2 position, SwiftUI::Layer layer, float2 origin) { ... } // layerEffect
```

The first parameters are fixed by the modifier. Your own arguments follow, in the order you pass them from Swift:

```swift
.colorEffect(ShaderLibrary.tint(.color(.orange)))
.distortionEffect(ShaderLibrary.wave(.float(t), .float(6)), maxSampleOffset: CGSize(width: 0, height: 6))
.layerEffect(ShaderLibrary.ripple(.float2(origin)), maxSampleOffset: CGSize(width: 12, height: 12))
```

Argument kinds: `.float`, `.float2`, `.float3`, `.float4`, `.color` (arrives as premultiplied `half4`), `.image`, `.floatArray`, `.data`, and `.boundingRect` (the view's bounds as `float4`). In a Swift package, use `ShaderLibrary.bundle(.module)`.

Colors in SwiftUI shaders are **premultiplied alpha**. Multiply any color you invent by the source alpha so transparent pixels stay transparent.

## Animating a shader

**With springs and transitions:** wrap the shader in an `@Animatable` modifier. The parameter then animates with any `withAnimation`, and the modifier can serve as a transition.

```swift
@Animatable
struct DissolveEffect: ViewModifier {
    var progress: Double                                  // 0 visible → 1 gone
    @AnimatableIgnored var edgeColor: Color = .orange
    func body(content: Content) -> some View {
        content.colorEffect(ShaderLibrary.dissolve(.float(progress), .float(18), .color(edgeColor)),
                            isEnabled: progress > 0)
    }
}
```

**With time (ambient or continuous):** feed elapsed seconds from `TimelineView`. Use time since a start date, not `timeIntervalSinceReferenceDate`. Shaders compute in 32-bit float, and huge values jitter.

**With touch:** a one-shot `keyframeAnimator` from 0 to the duration gives the shader an elapsed time per tap (see `RippleOnTap` in the template).

**With geometry:** `.visualEffect { content, proxy in content.distortionEffect(ShaderLibrary.x(.float2(proxy.size)), maxSampleOffset: .zero) }` passes the size without a `GeometryReader`. Capture other values with a capture list, because the closure is `@Sendable`.

## Mesh gradients

`MeshGradient(width:height:points:colors:)` (iOS 18) gives organic, aurora-like backgrounds without writing Metal. Animate the inner points slowly from a `TimelineView` (30 fps is plenty) and keep edge points on their edges.

## Performance and limits

- Shaders run per pixel per frame. A full-screen continuous shader on a ProMotion display is costly, so throttle ambient work with `TimelineView(.animation(minimumInterval: 1/30))`.
- Precompile to avoid a first-use hitch: `try await shader.compile(as: .colorEffect)` (iOS 18) early, for example in a launch `.task`.
- `layerEffect` rasterizes the view. Platform-backed views (text fields, maps, web views, video players) can't be sampled by shaders.
- **Never put shaders on Liquid Glass.** Glass is already a system-rendered material. Apply effects to the content beneath it or beside it.
- Pause ambient shaders off-screen and when `scenePhase != .active`.

## Accessibility

- Reduce Motion: no distortion or ripple movement. A static color effect, or a plain cross-fade in place of a dissolve, is fine.
- `accessibilityDimFlashingLights`: no flashing or strobing effects. In general, avoid luminance flicker faster than three times per second.
- `accessibilityReduceTransparency`: avoid see-through glow and blur effects over content.

## Template

`templates/Shaders.metal` + `templates/Shaders.swift`: `dissolve` (noise dissolve with a glowing edge, usable as a transition), `wave` (time-driven distortion), `ripple` (layer effect from the tap point), and `AuroraBackground` (animated `MeshGradient`), all with Reduce Motion handling.
