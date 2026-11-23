import Foundation

// MARK: - Locale-aware formatting
//
// Never build display strings for numbers, dates, money, distances or lists by hand: digits,
// separators, word order and units differ per locale. In views prefer the FormatStyle overloads
// directly - they also follow the view's locale environment:
//
//   Text(trip.start, format: .dateTime.day().month(.abbreviated))
//   Text(trip.price, format: .currency(code: trip.currencyCode))
//   Text(distance, format: .measurement(width: .abbreviated, usage: .road))
//
// Use these helpers where a String is required (accessibility values, share text, L10n arguments).
// Always pass an explicit currency code: the user's locale is not the currency of the price.
// Members are `nonisolated` so services and background code can use them too.

enum DisplayFormat {
    nonisolated static func price(_ amount: Decimal, currencyCode: String) -> String {
        amount.formatted(.currency(code: currencyCode))
    }

    nonisolated static func day(_ date: Date) -> String {
        date.formatted(.dateTime.weekday(.abbreviated).day().month(.abbreviated))
    }

    nonisolated static func dayAndYear(_ date: Date) -> String {
        date.formatted(.dateTime.day().month(.abbreviated).year())
    }

    nonisolated static func time(_ date: Date) -> String {
        date.formatted(date: .omitted, time: .shortened)
    }

    /// "in 3 days", "yesterday"
    nonisolated static func relative(_ date: Date) -> String {
        date.formatted(.relative(presentation: .named))
    }

    nonisolated static func distance(meters: Double) -> String {
        Measurement(value: meters, unit: UnitLength.meters)
            .formatted(.measurement(width: .abbreviated, usage: .road))
    }

    nonisolated static func temperature(celsius: Double) -> String {
        Measurement(value: celsius, unit: UnitTemperature.celsius)
            .formatted(.measurement(width: .abbreviated, usage: .weather))
    }

    nonisolated static func duration(seconds: Int) -> String {
        Duration.seconds(seconds).formatted(.units(allowed: [.hours, .minutes], width: .abbreviated))
    }

    nonisolated static func percent(_ fraction: Double) -> String {
        fraction.formatted(.percent.precision(.fractionLength(0)))
    }

    /// "Anna, Ben and Chris" with the locale's conjunction and punctuation.
    nonisolated static func list(_ items: [String]) -> String {
        items.formatted(.list(type: .and))
    }

    nonisolated static func count(_ value: Int) -> String {
        value.formatted(.number)
    }
}

// Sorting and searching user-visible text:
//   names.sorted { $0.localizedStandardCompare($1) == .orderedAscending }
//   title.localizedStandardContains(query)
