# SVG paths: draw, morph, follow a line

Three jobs share one primitive, `Path`:

- **Draw:** a stroke appears as if a pen traced it (checkmarks, signatures, route lines, progress outlines).
- **Morph:** one shape becomes another (play → pause, circle → star, blob breathing).
- **Follow:** something travels along a curve (a plane on a route, a dot on a progress track).

## Symbols first

For icons, SF Symbols 7 (iOS 26) already draw themselves:

```swift
// Draw on when inserted, using the symbol's own stroke data
if isDone {
    Image(systemName: "checkmark.circle")
        .transition(.symbolEffect(.drawOn))
}

// Draw off while `isHidden` is true
Image(systemName: "signature")
    .symbolEffect(.drawOff, isActive: isHidden)

// Playback: .byLayer (default, staggered), .wholeSymbol, .individually
.transition(.symbolEffect(.drawOn.individually))

// Variable Draw: the symbol's stroke fills with a value (0...1).
// Only symbols with draw data support it; check in the SF Symbols 7 app.
Image(systemName: symbolName, variableValue: level)
    .symbolVariableValueMode(.draw)
```

Magic Replace between symbols (`.contentTransition(.symbolEffect(.replace))`) also uses draw off and draw on where the symbols support it. Only reach for custom paths when no symbol fits or the brand needs its own mark.

## Draw a custom path

```swift
CheckmarkShape()
    .trim(from: 0, to: isComplete ? 1 : 0)
    .stroke(style: StrokeStyle(lineWidth: 4, lineCap: .round, lineJoin: .round))
    .animation(.easeOut(duration: 0.35), value: isComplete)
```

- `trim(from:to:)` is animatable. Drawing is the one place an eased curve beats a spring, because a pen accelerates and then decelerates, with no overshoot.
- Trim follows path order. Reverse the path to draw from the other end, and split it into several shapes to draw strokes in sequence (keyframes or staggered delays).
- `lineCap: .round` hides the hard start of the stroke.
- Trimmed length is proportional to path length, so long and short segments draw at the same speed.

## Morph between shapes

Interpolation needs both shapes to have **the same number of points in a corresponding order**. Morphing two arbitrary SVGs directly gives tangled results.

Make the shape a function of a single progress value. Let `@Animatable` (a macro from the Xcode 26 SDK; it back-deploys) synthesize `animatableData` for the progress and ignore the point arrays:

```swift
@Animatable
struct MorphingPolygon: Shape {
    var progress: CGFloat                 // 0 = from, 1 = to
    @AnimatableIgnored var from: [CGPoint]
    @AnimatableIgnored var to: [CGPoint]  // same count as `from`

    func path(in rect: CGRect) -> Path { /* lerp each point, addLines, close */ }
}

MorphingPolygon(progress: isStar ? 1 : 0, from: circle, to: star)
    .animation(Motion.emphasize, value: isStar)
```

To get matching point sets:
- Sample both outlines with the same number of points, starting at the same angle and running in the same direction. `scripts/svg_to_swiftui.py --sample 120` does this for an SVG.
- For radial shapes (circle ↔ star, blob), sample the target, then place the circle's points at the **same angles**, so every point travels outward in a straight line.
- For parametric shapes (rounded rect ↔ circle, wave amplitude), animate the parameters (corner radius, amplitude, phase) instead of points. `@Animatable` handles several properties at once.

Hand-write `animatableData` with `AnimatableValues` (iOS 26) only when you need clamping or a derived value. The macro covers the rest.

## Follow a path

`Path.trimmedPath(from: 0, to: f).currentPoint` is the point at fraction `f` of the length. Wrap it in an animatable modifier so `progress` animates with any spring or keyframe:

```swift
@Animatable
struct FollowPath: ViewModifier {
    var progress: CGFloat
    @AnimatableIgnored var path: Path
    func body(content: Content) -> some View {
        content.position(path.point(at: progress))    // plus a tangent rotation
    }
}
```

The path coordinates must be in the same space as the container that positions the view. Draw the path and the follower inside one fixed-size `ZStack`. For long routes, precompute a lookup table of points (for example 200 samples) once, rather than trimming each frame.

## Bringing in SVG from a designer

Xcode asset catalogs accept SVG, but as a static image you can't trim or morph. To animate it, convert it to a `Shape`:

```bash
python3 scripts/svg_to_swiftui.py logo.svg --name LogoShape > LogoShape.swift
python3 scripts/svg_to_swiftui.py blob.svg --sample 120 --name blobPoints > BlobPoints.swift
```

The script handles every path command (relative and absolute, smooth curves, and arcs converted to cubics) plus `polygon`, `polyline`, `line`, `rect`, `circle` and `ellipse`. It scales the result aspect-fit into the shape's rect. It doesn't apply `transform` attributes. Ask the designer to flatten transforms ("Outline stroke" and "Flatten" in Figma) before export.

Ask designers to:
- Export each animated stroke as its own path, in drawing order.
- Keep strokes as strokes (not outlined fills) if they should draw on.
- For morphs, give both states the same anchor-point count and starting point.

## Reduce Motion

- Draw-on: shorten to about 0.15 s, or fade the finished stroke in.
- Morph: crossfade between the two shapes (`.transition(.opacity)` on two views).
- Follow: jump to the end point, or fade between start and end.

## Template

`templates/Paths.swift`: `DrawOnCheckmark`, `MorphingPolygon` with circle/star point generators, the `FollowPath` modifier with `Path.point(at:)`, and a demo preview.
