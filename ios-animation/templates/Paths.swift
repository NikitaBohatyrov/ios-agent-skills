import SwiftUI

// SVG paths: draw, morph, follow a line.
// Requires MotionTokens.swift. For SF Symbols, prefer .transition(.symbolEffect(.drawOn)).

// MARK: - Draw: trim a stroke

struct CheckmarkShape: Shape {
    func path(in rect: CGRect) -> Path {
        var path = Path()
        path.move(to: CGPoint(x: rect.minX + rect.width * 0.18, y: rect.midY + rect.height * 0.02))
        path.addLine(to: CGPoint(x: rect.minX + rect.width * 0.42, y: rect.maxY - rect.height * 0.24))
        path.addLine(to: CGPoint(x: rect.maxX - rect.width * 0.16, y: rect.minY + rect.height * 0.26))
        return path
    }
}

/// A checkmark that draws itself like a pen stroke when `isComplete` becomes true.
struct DrawOnCheckmark: View {
    var isComplete: Bool
    var lineWidth: CGFloat = 4

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        CheckmarkShape()
            .trim(from: 0, to: isComplete ? 1 : 0)
            .stroke(style: StrokeStyle(lineWidth: lineWidth, lineCap: .round, lineJoin: .round))
            .animation(Motion.draw.reduced(reduceMotion), value: isComplete)
            .accessibilityHidden(true)
    }
}

// MARK: - Morph: matched point sets + @Animatable progress

/// Interpolates between two outlines with the same point count.
/// Only `progress` animates; the point arrays are ignored by the macro.
@Animatable
struct MorphingPolygon: Shape {
    /// 0 = `from`, 1 = `to`.
    var progress: CGFloat
    /// Unit coordinates (0...1), same count and order as `to`.
    @AnimatableIgnored var from: [CGPoint]
    @AnimatableIgnored var to: [CGPoint]

    func path(in rect: CGRect) -> Path {
        guard from.count == to.count, !from.isEmpty else { return Path() }
        let points = zip(from, to).map { a, b in
            CGPoint(
                x: rect.minX + (a.x + (b.x - a.x) * progress) * rect.width,
                y: rect.minY + (a.y + (b.y - a.y) * progress) * rect.height
            )
        }
        var path = Path()
        path.addLines(points)
        path.closeSubpath()
        return path
    }
}

enum MorphPoints {
    /// Points evenly spaced along a star's outline, in unit coordinates, starting at the top.
    static func star(points: Int = 5, innerRatio: CGFloat = 0.45, samplesPerEdge: Int = 12) -> [CGPoint] {
        let vertices: [CGPoint] = (0..<(points * 2)).map { index in
            let angle = CGFloat(index) * .pi / CGFloat(points) - .pi / 2
            let radius: CGFloat = index.isMultiple(of: 2) ? 0.5 : 0.5 * innerRatio
            return CGPoint(x: 0.5 + radius * cos(angle), y: 0.5 + radius * sin(angle))
        }
        var result: [CGPoint] = []
        for index in vertices.indices {
            let a = vertices[index]
            let b = vertices[(index + 1) % vertices.count]
            for step in 0..<samplesPerEdge {
                let t = CGFloat(step) / CGFloat(samplesPerEdge)
                result.append(CGPoint(x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t))
            }
        }
        return result
    }

    /// A circle sampled at the same angles as `reference`, so every point travels radially
    /// during the morph instead of sliding around the outline.
    static func circle(matching reference: [CGPoint], radius: CGFloat = 0.5) -> [CGPoint] {
        reference.map { point in
            let angle = atan2(point.y - 0.5, point.x - 0.5)
            return CGPoint(x: 0.5 + radius * cos(angle), y: 0.5 + radius * sin(angle))
        }
    }
}

// MARK: - Follow: move a view along a path

extension Path {
    /// The point at `fraction` (0...1) of the path's length.
    func point(at fraction: CGFloat) -> CGPoint {
        let clamped = min(max(fraction, 0.0001), 1)
        return trimmedPath(from: 0, to: clamped).currentPoint ?? .zero
    }

    /// Direction of travel at `fraction`, for orienting the follower.
    func tangentAngle(at fraction: CGFloat, delta: CGFloat = 0.005) -> Angle {
        let ahead = point(at: min(fraction + delta, 1))
        let behind = point(at: max(fraction - delta, 0))
        return .radians(atan2(ahead.y - behind.y, ahead.x - behind.x))
    }
}

/// Positions the content at `progress` along `path`. `progress` animates with any spring
/// or keyframe. The path must be in the coordinate space of the container doing the layout.
@Animatable
struct FollowPath: ViewModifier {
    var progress: CGFloat
    @AnimatableIgnored var path: Path
    @AnimatableIgnored var orientsAlongPath: Bool

    func body(content: Content) -> some View {
        content
            .rotationEffect(orientsAlongPath ? path.tangentAngle(at: progress) : .zero)
            .position(path.point(at: progress))
    }
}

extension View {
    func follow(_ path: Path, progress: CGFloat, orientsAlongPath: Bool = true) -> some View {
        modifier(FollowPath(progress: progress, path: path, orientsAlongPath: orientsAlongPath))
    }
}

// MARK: - Preview

#Preview("Paths") {
    @Previewable @State var isComplete = false
    @Previewable @State var isStar = false
    @Previewable @State var hasArrived = false

    let star = MorphPoints.star()
    let circle = MorphPoints.circle(matching: star)
    let route = Path { path in
        path.move(to: CGPoint(x: 20, y: 140))
        path.addCurve(to: CGPoint(x: 300, y: 30), control1: CGPoint(x: 120, y: 200), control2: CGPoint(x: 180, y: -40))
    }

    VStack(spacing: 36) {
        DrawOnCheckmark(isComplete: isComplete, lineWidth: 6)
            .foregroundStyle(.green)
            .frame(width: 80, height: 80)
            .onTapGesture { isComplete.toggle() }

        MorphingPolygon(progress: isStar ? 1 : 0, from: circle, to: star)
            .fill(.orange.gradient)
            .frame(width: 120, height: 120)
            .animation(Motion.emphasize, value: isStar)
            .onTapGesture { isStar.toggle() }

        ZStack {
            route.stroke(.secondary, style: StrokeStyle(lineWidth: 2, dash: [6, 6]))
            Image(systemName: "airplane")
                .font(.title)
                .follow(route, progress: hasArrived ? 1 : 0)
        }
        .frame(width: 320, height: 170)
        .animation(.smooth(duration: 1.6), value: hasArrived)
        .onTapGesture { hasArrived.toggle() }
    }
    .padding()
}
