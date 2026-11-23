# Flipbook / video: play finished frames

Some motion is finished art: hand-drawn frame-by-frame loops, pixel art, 3D or AI-rendered sequences, photographic or particle-heavy clips that would be expensive to simulate. Don't rebuild these in code. Play the frames.

## Flipbook or video?

| Content | Choose | Why |
|---|---|---|
| Short loop (≤ ~2 s), small (≤ ~200 pt), ≤ ~48 frames, needs crisp pixels | **Flipbook** (image frames) | exact frames, easy to pause on any frame |
| Longer, larger, photographic, or more than ~60 frames | **Video** (HEVC, with alpha if needed) | hardware decode, tiny memory, small files |
| Vector illustration with states | Rive or Lottie (`designer-assets.md`) | resolution independent and interactive |

**Memory check.** Decoded frames cost `width × height × 4` bytes each, in pixels. A 300 × 300 pt loop at @3x is 900 × 900 × 4 ≈ 3.2 MB per frame, so 48 frames ≈ 155 MB. That is a video.

## Flipbook

```swift
TimelineView(.animation(minimumInterval: 1 / fps, paused: !isPlaying)) { timeline in
    let frame = max(0, Int(timeline.date.timeIntervalSince(start) * fps)) % frameNames.count
    Image(frameNames[frame]).resizable().scaledToFit()
}
```

- Derive the frame from **elapsed time**, not a counter, so playback stays at the right speed even when frames are dropped.
- Name frames `walk_0 … walk_23` in an asset catalog. Use a sprite atlas or a single sprite sheet (offset plus clip) for many frames.
- Use `minimumInterval: 1/fps` so a 12 fps loop doesn't redraw at 120 Hz.
- For non-looping playback, hold the last frame and stop the timeline when done.
- Choose a **poster frame** to show when playback isn't allowed.

## Video loops

SwiftUI's `VideoPlayer` always shows playback controls, so for decorative loops wrap `AVPlayerLayer` (the one UIKit bridge in this skill):

```swift
let player = AVQueuePlayer()
player.isMuted = true
player.preventsDisplaySleepDuringVideoPlayback = false
let looper = AVPlayerLooper(player: player, templateItem: AVPlayerItem(url: url))  // keep a strong reference
playerLayer.player = player
```

- **Transparency:** export HEVC with alpha (`.mov`) from After Effects, Motion or Compressor. Set the layer and view backgrounds to clear. H.264 has no alpha.
- **Audio session:** decorative video must not stop the user's music. If the app plays any, call `try? AVAudioSession.sharedInstance().setCategory(.ambient)` at launch and keep players muted.
- **Seamless loops:** `AVPlayerLooper` queues copies of the item, so there is no gap. Cut the clip on a matching frame.
- **Lifecycle:** pause on `onDisappear`, when `scenePhase != .active`, and when scrolled off-screen (`onScrollVisibilityChange`).
- **Size:** encode at the displayed pixel size. A 4K background clip on a phone wastes battery.

## Accessibility

- `@Environment(\.accessibilityPlayAnimatedImages)`: when false, show the poster frame. Autoplaying animated content is exactly what this setting controls.
- `accessibilityReduceMotion`: pause loops that move a lot (camera moves, zooms).
- `accessibilityDimFlashingLights`: avoid or dim flashing sequences.
- Decorative loops get `.accessibilityHidden(true)`. Meaningful ones get a label.

## Template

`templates/Flipbook.swift`: `FlipbookView` (time-based frames, poster frame, loop or play-once, honours accessibility and scene phase) and `LoopingVideoView` (muted `AVPlayerLooper` with alpha-friendly clear backgrounds).
