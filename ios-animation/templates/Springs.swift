import SwiftUI

// Springs: make UI feel responsive.
// Requires MotionTokens.swift.

// MARK: - Pressable button

/// Spring press feedback for custom-drawn buttons.
/// System styles (`.glass`, `.glassProminent`, `.borderedProminent`) already do this; prefer them.
struct PressableButtonStyle: ButtonStyle {
    var pressedScale: CGFloat = 0.96
    /// Light impact on touch-down. Off by default; most buttons don't need a haptic.
    var hapticOnPress = false

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed && !reduceMotion ? pressedScale : 1)
            .opacity(configuration.isPressed ? 0.85 : 1)
            .animation(Motion.press.reduced(reduceMotion), value: configuration.isPressed)
            .sensoryFeedback(trigger: configuration.isPressed) { [hapticOnPress] wasPressed, isPressed in
                hapticOnPress && isPressed && !wasPressed ? .impact(weight: .light) : nil
            }
    }
}

extension ButtonStyle where Self == PressableButtonStyle {
    static var pressable: PressableButtonStyle { PressableButtonStyle() }
}

// MARK: - Spring switch (the toggle from the cheat sheet)

/// A custom switch whose knob travels on a spring and ticks with a selection haptic.
/// Use only when the design calls for a custom switch; the system Toggle already animates.
struct SpringSwitchToggleStyle: ToggleStyle {
    var onColor: Color = .accentColor

    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    func makeBody(configuration: Configuration) -> some View {
        Button {
            configuration.isOn.toggle()
        } label: {
            HStack {
                configuration.label
                Spacer()
                Capsule()
                    .fill(configuration.isOn ? onColor : Color(.systemFill))
                    .frame(width: 52, height: 32)
                    .overlay(alignment: configuration.isOn ? .trailing : .leading) {
                        Circle()
                            .fill(.white)
                            .frame(width: 26, height: 26)   // fixed size so the alignment change moves it
                            .shadow(color: .black.opacity(0.15), radius: 2, y: 1)
                            .padding(3)
                    }
                    .animation(Motion.toggle.reduced(reduceMotion), value: configuration.isOn)
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .sensoryFeedback(.selection, trigger: configuration.isOn)
    }
}

// MARK: - Preview

#Preview("Springs") {
    @Previewable @State var isOn = false
    @Previewable @State var count = 0

    VStack(spacing: 32) {
        Toggle("Notifications", isOn: $isOn)
            .toggleStyle(SpringSwitchToggleStyle())

        Button {
            count += 1
        } label: {
            Text("Tapped \(count)")
                .contentTransition(.numericText(value: Double(count)))
                .font(.headline)
                .padding(.horizontal, 24)
                .padding(.vertical, 14)
                .background(.tint, in: .capsule)
                .foregroundStyle(.white)
        }
        .buttonStyle(PressableButtonStyle(hapticOnPress: true))
        .animation(Motion.toggle, value: count)
    }
    .padding(32)
}
