import SwiftUI

// Combine them: move + react + celebrate.
// Requires MotionTokens.swift, Paths.swift (DrawOnCheckmark) and Particles.swift (ConfettiBurst).
//
// Completing a task:
//   React     – the checkbox squashes and pops, the checkmark draws on, a soft haptic ticks.
//   Move      – the row slides to "Done", the progress ring fills, the counter rolls.
//   Celebrate – only when the last task lands: confetti from the ring, a success haptic,
//               and a VoiceOver announcement. Triggered in the move's completion, so it
//               follows the move instead of racing it.

struct TodoItem: Identifiable {
    let id = UUID()
    var title: String
    var isDone = false
}

struct CompletionMomentDemo: View {
    @State private var items: [TodoItem] = [
        TodoItem(title: "Book flights"),
        TodoItem(title: "Reserve a table"),
        TodoItem(title: "Pack the charger"),
    ]
    @State private var celebrateTrigger = 0
    @State private var ringCenter: CGPoint?
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    private var doneCount: Int { items.filter(\.isDone).count }
    private var progress: Double { items.isEmpty ? 0 : Double(doneCount) / Double(items.count) }

    var body: some View {
        ZStack {
            VStack(spacing: 0) {
                // The ring sits outside the List so its frame resolves in the named space.
                ProgressRing(progress: progress, done: doneCount, total: items.count)
                    .padding(.vertical, 16)
                    .onGeometryChange(for: CGPoint.self) { proxy in
                        let frame = proxy.frame(in: .named("moment"))
                        return CGPoint(x: frame.midX, y: frame.midY)
                    } action: { center in
                        ringCenter = center
                    }

                List {
                    Section("To do") {
                        ForEach(items.filter { !$0.isDone }) { row(for: $0) }
                    }
                    Section("Done") {
                        ForEach(items.filter(\.isDone)) { row(for: $0) }
                    }
                }
            }

            ConfettiBurst(trigger: celebrateTrigger, emitter: ringCenter)
        }
        .coordinateSpace(.named("moment"))
        // One haptic per beat: the soft tick for each completion except the last,
        // which gets .success instead.
        .sensoryFeedback(trigger: doneCount) { [total = items.count] old, new in
            new > old && new < total ? .impact(flexibility: .soft, intensity: 0.8) : nil
        }
        .sensoryFeedback(.success, trigger: celebrateTrigger)
    }

    private func row(for item: TodoItem) -> some View {
        HStack(spacing: 14) {
            CheckButton(isOn: item.isDone) { toggle(item) }
            Text(item.title)
                .strikethrough(item.isDone)
                .foregroundStyle(item.isDone ? .secondary : .primary)
        }
    }

    private func toggle(_ item: TodoItem) {
        guard let index = items.firstIndex(where: { $0.id == item.id }) else { return }
        withAnimation(Motion.layout.reduced(reduceMotion)) {
            items[index].isDone.toggle()                     // Move: row changes section, ring fills
        } completion: {
            guard items.allSatisfy(\.isDone) else { return }
            celebrateTrigger += 1                            // Celebrate after the move lands
            AccessibilityNotification.Announcement("All tasks done").post()
        }
    }
}

// MARK: - React: the checkbox

private struct CheckButton: View {
    var isOn: Bool
    var action: () -> Void

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        Button(action: action) {
            ZStack {
                Circle()
                    .strokeBorder(isOn ? Color.green : Color.secondary, lineWidth: 2)
                Circle()
                    .fill(isOn ? Color.green : Color.clear)
                    .padding(4)
                DrawOnCheckmark(isComplete: isOn, lineWidth: 2.5)
                    .foregroundStyle(.white)
                    .padding(7)
            }
            .frame(width: 28, height: 28)
            // Squash and pop on each change; a constant trigger under Reduce Motion disables it.
            // Phases return to the first value (1.0) on their own after the run.
            .phaseAnimator([1.0, 0.82, 1.12], trigger: reduceMotion ? false : isOn) { content, scale in
                content.scaleEffect(scale)
            } animation: { _ in
                .snappy(duration: 0.12)
            }
            .animation(Motion.toggle.reduced(reduceMotion), value: isOn)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(isOn ? "Mark as not done" : "Mark as done")
    }
}

// MARK: - Move: the progress ring

private struct ProgressRing: View {
    var progress: Double
    var done: Int
    var total: Int

    var body: some View {
        ZStack {
            Circle()
                .stroke(.quaternary, lineWidth: 10)
            Circle()
                .trim(from: 0, to: progress)
                .stroke(.green.gradient, style: StrokeStyle(lineWidth: 10, lineCap: .round))
                .rotationEffect(.degrees(-90))
            Text("\(done)/\(total)")
                .font(.title2.bold())
                .monospacedDigit()
                .contentTransition(.numericText(value: Double(done)))
        }
        .frame(width: 96, height: 96)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(done) of \(total) tasks done")
    }
}

// MARK: - Preview

#Preview("Move + react + celebrate") {
    CompletionMomentDemo()
}
