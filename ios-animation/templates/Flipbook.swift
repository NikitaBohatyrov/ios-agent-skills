import AVFoundation
import SwiftUI
import UIKit

// Flipbook / video: play finished frames.

// MARK: - Flipbook

/// Plays a sequence of frames, e.g. numbered images from the asset catalog ("walk_0", "walk_1", ...).
/// Frames come from elapsed time, so playback keeps the right speed even when frames drop.
/// Shows `posterIndex` when playback isn't allowed (accessibility settings, inactive scene).
struct FlipbookView: View {
    let frames: [Image]
    var fps: Double = 24
    var loops = true
    var isPlaying = true
    var posterIndex = 0

    @State private var start = Date.now
    @State private var finished = false
    @Environment(\.accessibilityPlayAnimatedImages) private var playAnimatedImages
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scenePhase

    init(frames: [Image], fps: Double = 24, loops: Bool = true, isPlaying: Bool = true, posterIndex: Int = 0) {
        precondition(!frames.isEmpty, "FlipbookView needs at least one frame")
        self.frames = frames
        self.fps = fps
        self.loops = loops
        self.isPlaying = isPlaying
        self.posterIndex = posterIndex
    }

    /// Frames named `<prefix><index>` in the asset catalog, starting at 0.
    init(prefix: String, count: Int, fps: Double = 24, loops: Bool = true, isPlaying: Bool = true, posterIndex: Int = 0) {
        self.init(
            frames: (0..<max(count, 1)).map { Image("\(prefix)\($0)") },
            fps: fps, loops: loops, isPlaying: isPlaying, posterIndex: posterIndex
        )
    }

    private var canAnimate: Bool {
        isPlaying && playAnimatedImages && !reduceMotion && scenePhase == .active
    }

    var body: some View {
        TimelineView(.animation(minimumInterval: 1 / fps, paused: !canAnimate || finished)) { timeline in
            frames[frameIndex(at: timeline.date)]
                .resizable()
                .scaledToFit()
        }
        .onChange(of: canAnimate) { _, nowAnimating in
            if nowAnimating { restart() }
        }
        .task(id: start) {
            // Play-once: stop the timeline after the last frame.
            guard !loops else { return }
            do {
                try await Task.sleep(for: .seconds(Double(frames.count) / fps))
                finished = true
            } catch {
                return
            }
        }
    }

    private func restart() {
        finished = false
        start = .now
    }

    private func frameIndex(at date: Date) -> Int {
        guard canAnimate else { return min(max(posterIndex, 0), frames.count - 1) }
        if finished { return frames.count - 1 }
        let frame = max(0, Int(date.timeIntervalSince(start) * fps))   // never negative after a restart
        return loops ? frame % frames.count : min(frame, frames.count - 1)
    }
}

// MARK: - Looping video

/// Muted, chrome-less looping video, for example HEVC with alpha exported from After Effects.
/// This is the one UIKit bridge in the skill: SwiftUI's VideoPlayer always shows controls.
/// Pass `isPlaying: false` for accessibility settings, off-screen, or inactive scenes;
/// the first frame then acts as the poster.
struct LoopingVideoView: UIViewRepresentable {
    let url: URL
    var isPlaying = true
    var videoGravity: AVLayerVideoGravity = .resizeAspect

    func makeUIView(context: Context) -> PlayerView {
        let view = PlayerView()
        view.configure(url: url, videoGravity: videoGravity)
        return view
    }

    func updateUIView(_ view: PlayerView, context: Context) {
        if isPlaying { view.player?.play() } else { view.player?.pause() }
    }

    static func dismantleUIView(_ view: PlayerView, coordinator: ()) {
        view.player?.pause()
    }

    final class PlayerView: UIView {
        override class var layerClass: AnyClass { AVPlayerLayer.self }

        private var playerLayer: AVPlayerLayer { layer as! AVPlayerLayer }
        private var looper: AVPlayerLooper?   // must be retained for looping to continue

        var player: AVQueuePlayer? { playerLayer.player as? AVQueuePlayer }

        func configure(url: URL, videoGravity: AVLayerVideoGravity) {
            backgroundColor = .clear          // lets HEVC-with-alpha show what's behind it
            isOpaque = false
            playerLayer.backgroundColor = UIColor.clear.cgColor
            playerLayer.videoGravity = videoGravity

            let player = AVQueuePlayer()
            player.isMuted = true
            player.preventsDisplaySleepDuringVideoPlayback = false
            looper = AVPlayerLooper(player: player, templateItem: AVPlayerItem(url: url))
            playerLayer.player = player
        }
    }
}

/// Decorative video wrapper that applies the accessibility and lifecycle rules for you.
struct DecorativeVideo: View {
    let url: URL

    @State private var isVisible = true
    @Environment(\.accessibilityPlayAnimatedImages) private var playAnimatedImages
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scenePhase

    var body: some View {
        LoopingVideoView(
            url: url,
            isPlaying: isVisible && playAnimatedImages && !reduceMotion && scenePhase == .active
        )
        .onScrollVisibilityChange(threshold: 0.2) { isVisible = $0 }
        .onDisappear { isVisible = false }
        .onAppear { isVisible = true }
        .accessibilityHidden(true)
    }
}

// MARK: - Preview

#Preview("Flipbook") {
    // With assets: FlipbookView(prefix: "walk_", count: 24, fps: 12)
    let moonPhases = [
        "moonphase.new.moon", "moonphase.waxing.crescent", "moonphase.first.quarter",
        "moonphase.waxing.gibbous", "moonphase.full.moon", "moonphase.waning.gibbous",
        "moonphase.last.quarter", "moonphase.waning.crescent",
    ]
    FlipbookView(frames: moonPhases.map { Image(systemName: $0) }, fps: 6, posterIndex: 4)
        .frame(width: 120, height: 120)
        .foregroundStyle(.yellow)
}
