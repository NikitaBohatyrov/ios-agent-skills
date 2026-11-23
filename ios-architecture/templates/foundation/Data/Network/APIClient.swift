import Foundation

/// One HTTP call, described as data. Repositories build these; only `APIClient` turns them into requests.
nonisolated struct Endpoint: Sendable {
    var path: String
    var method: String = "GET"
    var query: [String: String] = [:]
    var headers: [String: String] = [:]
    var body: Data?
}

/// The seam between the app and the network, so tests can answer requests without a server.
nonisolated protocol HTTPTransport: Sendable {
    func data(for request: URLRequest) async throws -> (Data, URLResponse)
}

nonisolated struct URLSessionTransport: HTTPTransport {
    private let session: URLSession

    init(session: URLSession) {
        self.session = session
    }

    func data(for request: URLRequest) async throws -> (Data, URLResponse) {
        try await session.data(for: request)
    }
}

/// Transport-level failures. Repositories map them to `DomainError` (see `ErrorMapping.swift`).
nonisolated enum APIError: Error, Equatable, Sendable {
    case invalidURL
    case invalidResponse
    case status(Int)
}

/// Sends endpoints and decodes JSON responses.
///
/// `send` is `@concurrent`, so building the request, waiting and decoding never run on the
/// main actor, even when the caller is a main-actor view model in a default-`MainActor` target.
nonisolated struct APIClient: Sendable {
    let baseURL: URL
    let transport: any HTTPTransport

    @concurrent
    func send<Response: Decodable & Sendable>(
        _ endpoint: Endpoint,
        as type: Response.Type = Response.self
    ) async throws -> Response {
        let request = try makeRequest(for: endpoint)
        let (data, response) = try await transport.data(for: request)
        guard let http = response as? HTTPURLResponse else {
            throw APIError.invalidResponse
        }
        guard (200..<300).contains(http.statusCode) else {
            throw APIError.status(http.statusCode)
        }
        let decoder = JSONDecoder()
        decoder.dateDecodingStrategy = .iso8601
        return try decoder.decode(Response.self, from: data)
    }

    func makeRequest(for endpoint: Endpoint) throws -> URLRequest {
        guard var components = URLComponents(
            url: baseURL.appending(path: endpoint.path),
            resolvingAgainstBaseURL: false
        ) else {
            throw APIError.invalidURL
        }
        if !endpoint.query.isEmpty {
            components.queryItems = endpoint.query
                .sorted { $0.key < $1.key }
                .map { URLQueryItem(name: $0.key, value: $0.value) }
        }
        guard let url = components.url else {
            throw APIError.invalidURL
        }
        var request = URLRequest(url: url)
        request.httpMethod = endpoint.method
        request.httpBody = endpoint.body
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        for (field, value) in endpoint.headers {
            request.setValue(value, forHTTPHeaderField: field)
        }
        return request
    }
}
