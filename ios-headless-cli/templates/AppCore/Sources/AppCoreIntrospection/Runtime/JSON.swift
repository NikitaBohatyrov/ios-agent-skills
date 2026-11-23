import Foundation

/// JSON helpers shared by the Driver, the CLI and tests. Keys are sorted so output is stable
/// and diffable between runs.
public enum JSON {
    public static func encoder(pretty: Bool) -> JSONEncoder {
        let encoder = JSONEncoder()
        encoder.outputFormatting = pretty
            ? [.sortedKeys, .prettyPrinted, .withoutEscapingSlashes]
            : [.sortedKeys, .withoutEscapingSlashes]
        encoder.dateEncodingStrategy = .iso8601
        return encoder
    }

    /// Encodes any value as JSON text. Falls back to a description if encoding fails.
    public static func text(_ value: some Encodable, pretty: Bool) -> String {
        guard let data = try? encoder(pretty: pretty).encode(value) else { return "\(value)" }
        return String(decoding: data, as: UTF8.self)
    }

    /// Parses JSON text (objects, arrays or fragments like `3`, `"a"`, `true`).
    public static func parse(_ text: String) throws -> Any {
        try JSONSerialization.jsonObject(with: Data(text.utf8), options: [.fragmentsAllowed])
    }

    /// Serializes a JSONSerialization value (dictionaries, arrays, fragments).
    public static func serialize(_ value: Any, pretty: Bool) -> String {
        var options: JSONSerialization.WritingOptions = [.sortedKeys, .fragmentsAllowed, .withoutEscapingSlashes]
        if pretty { options.insert(.prettyPrinted) }
        guard let data = try? JSONSerialization.data(withJSONObject: value, options: options) else {
            return "\(value)"
        }
        return String(decoding: data, as: UTF8.self)
    }

    /// Follows a JSON pointer ("/rows/0/title", "" for the whole value).
    /// A trailing "#count" returns the number of elements of an array or object.
    public static func value(at pointer: String, in root: Any) -> Any? {
        var path = pointer
        var wantsCount = false
        if path.hasSuffix("#count") {
            wantsCount = true
            path.removeLast("#count".count)
        }
        var current: Any? = root
        for raw in path.split(separator: "/", omittingEmptySubsequences: true) {
            let key = raw.replacingOccurrences(of: "~1", with: "/").replacingOccurrences(of: "~0", with: "~")
            if let dictionary = current as? [String: Any] {
                current = dictionary[key]
            } else if let array = current as? [Any], let index = Int(key), array.indices.contains(index) {
                current = array[index]
            } else {
                return nil
            }
        }
        guard wantsCount else { return current }
        if let array = current as? [Any] { return array.count }
        if let dictionary = current as? [String: Any] { return dictionary.count }
        return nil
    }

    /// Compares two JSONSerialization values structurally.
    public static func equal(_ lhs: Any?, _ rhs: Any?) -> Bool {
        switch (lhs, rhs) {
        case (nil, nil): true
        case (nil, _), (_, nil): false
        case let (lhs as NSObject, rhs as NSObject): lhs.isEqual(rhs)
        default: false
        }
    }

    /// A short, agent-readable reason for a decoding failure.
    public static func describe(_ error: any Error) -> String {
        switch error as? DecodingError {
        case .keyNotFound(let key, _)?:
            "missing key '\(key.stringValue)'"
        case .typeMismatch(let type, let context)?:
            "wrong type at '\(path(context))', expected \(type)"
        case .valueNotFound(let type, let context)?:
            "null at '\(path(context))', expected \(type)"
        case .dataCorrupted(let context)?:
            context.debugDescription
        default:
            "\(error)"
        }
    }

    private static func path(_ context: DecodingError.Context) -> String {
        context.codingPath.map(\.stringValue).joined(separator: ".")
    }
}
