import Foundation

// MARK: - L10n: every user-facing string, typed
//
// One nested enum per feature/screen. Each member returns a LocalizedStringResource built from:
//   key           "<feature>.<element>[.<qualifier>]" - stable, never reworded once shipped
//   defaultValue  the English copy (development language). Reword freely; the key stays.
//   comment       where it appears + what each placeholder is. Translators only see this.
//
// Xcode extracts every entry into Localizable.xcstrings at build time
// (Build Settings > "Use Compiler to Extract Swift Strings" = Yes). Translations go into the
// catalog (scripts/l10n.py import <lang> <file>); this file never changes for a new language.
// If a language is only partly translated, the English defaultValue shows - never the raw key.
//
// Use:
//   Text(L10n.Home.title)                                  views take Text(...)
//   Button { start() } label: { Text(L10n.Home.start) }
//   .navigationTitle(Text(L10n.Home.title))
//   .accessibilityLabel(Text(L10n.Common.close))
//   String(localized: L10n.Common.errorTitle)              outside views (alerts built in code, notifications)
//
// Rules: whole sentences with placeholders, never concatenate pieces; numbers go in as Int/Double
// interpolations (the catalog can then vary by plural); format dates/money with FormatStyle *before*
// passing them in, or better, pass the value and format in the view. Keep members `static var` so
// they're computed on access (no global state, Swift 6 safe).

enum L10n {
    enum Common {
        static var cancel: LocalizedStringResource {
            LocalizedStringResource("common.cancel", defaultValue: "Cancel",
                                    comment: "Button that closes a sheet or dialog without saving.")
        }
        static var done: LocalizedStringResource {
            LocalizedStringResource("common.done", defaultValue: "Done",
                                    comment: "Button that confirms and closes a sheet.")
        }
        static var close: LocalizedStringResource {
            LocalizedStringResource("common.close", defaultValue: "Close",
                                    comment: "Accessibility label for an X button that closes the current screen.")
        }
        static var retry: LocalizedStringResource {
            LocalizedStringResource("common.retry", defaultValue: "Try Again",
                                    comment: "Button on an error state that repeats the failed request.")
        }
        static var loading: LocalizedStringResource {
            LocalizedStringResource("common.loading", defaultValue: "Loading…",
                                    comment: "Shown while content is loading.")
        }
        static var errorTitle: LocalizedStringResource {
            LocalizedStringResource("common.error.title", defaultValue: "Something went wrong",
                                    comment: "Title of a generic error state.")
        }
        static var errorOffline: LocalizedStringResource {
            LocalizedStringResource("common.error.offline", defaultValue: "You're offline. Check your connection and try again.",
                                    comment: "Message when a request fails because there is no internet connection.")
        }
    }

    // MARK: Examples - copy the patterns, then delete this enum.
    enum Example {
        /// Plain string.
        static var title: LocalizedStringResource {
            LocalizedStringResource("example.title", defaultValue: "Your trips",
                                    comment: "Large navigation title on the trips list.")
        }

        /// String placeholder: becomes %@ in the catalog.
        static func greeting(name: String) -> LocalizedStringResource {
            LocalizedStringResource("example.greeting", defaultValue: "Good morning, \(name)",
                                    comment: "Greeting at the top of Home. %@ is the user's first name.")
        }

        /// Number placeholder: becomes %lld. In the catalog, right-click the English value >
        /// Vary by Plural, and fill "one" ("%lld night") and "other" ("%lld nights").
        static func nights(_ count: Int) -> LocalizedStringResource {
            LocalizedStringResource("example.nights", defaultValue: "\(count) nights",
                                    comment: "Length of a stay. %lld is the number of nights.")
        }

        /// Two placeholders: translators may reorder them (%1$@ / %2$@).
        static func route(from origin: String, to destination: String) -> LocalizedStringResource {
            LocalizedStringResource("example.route", defaultValue: "\(origin) to \(destination)",
                                    comment: "Flight route. %1$@ is the departure city, %2$@ the arrival city.")
        }

        /// Pre-formatted value: format with FormatStyle first, pass the result as a String.
        static func total(_ formattedPrice: String) -> LocalizedStringResource {
            LocalizedStringResource("example.total", defaultValue: "Total: \(formattedPrice)",
                                    comment: "Order total. %@ is a formatted price including currency, e.g. €120.00.")
        }
    }
}
