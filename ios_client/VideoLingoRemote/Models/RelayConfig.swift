import Foundation

struct RelayConfig: Codable, Equatable {
    var workerURL: String
    var accessToken: String
    var roomID: String

    var normalizedWorkerURL: String {
        var trimmed = workerURL.trimmingCharacters(in: .whitespacesAndNewlines)
        while trimmed.hasSuffix("/") {
            trimmed.removeLast()
        }
        return trimmed
    }

    var normalizedRoomID: String {
        let trimmed = roomID.trimmingCharacters(in: .whitespacesAndNewlines)
        return trimmed.isEmpty ? "default" : trimmed
    }

    var isValid: Bool {
        let urlStr = normalizedWorkerURL
        guard let url = URL(string: urlStr),
              let scheme = url.scheme?.lowercased(),
              scheme == "https" || scheme == "http",
              url.host != nil else {
            return false
        }
        return !accessToken.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    }

    func webSocketURL() -> URL? {
        guard var components = URLComponents(string: normalizedWorkerURL) else {
            return nil
        }
        let scheme = components.scheme?.lowercased() ?? ""
        if scheme == "https" {
            components.scheme = "wss"
        } else if scheme == "http" {
            components.scheme = "ws"
        } else {
            return nil
        }
        let basePath = components.path.hasSuffix("/") ? String(components.path.dropLast()) : components.path
        components.path = "\(basePath)/api/ws"
        components.queryItems = [
            URLQueryItem(name: "role", value: "ios"),
            URLQueryItem(name: "room", value: normalizedRoomID),
        ]
        return components.url
    }

    func restURL(path: String, extraQuery: [URLQueryItem] = []) -> URL? {
        guard var components = URLComponents(string: normalizedWorkerURL) else {
            return nil
        }
        let basePath = components.path.hasSuffix("/") ? String(components.path.dropLast()) : components.path
        let normalizedPath = path.hasPrefix("/") ? path : "/\(path)"
        components.path = "\(basePath)\(normalizedPath)"
        var items = [URLQueryItem(name: "room", value: normalizedRoomID)]
        items.append(contentsOf: extraQuery)
        components.queryItems = items
        return components.url
    }

    static func parsePairingPayload(_ raw: String) -> RelayConfig? {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return nil }

        // 支持 videolingoremote://pair?url=...&token=...&room=...
        if let components = URLComponents(string: trimmed),
           components.scheme?.lowercased() == "videolingoremote",
           components.host?.lowercased() == "pair" {
            let items = components.queryItems ?? []
            let url = items.first(where: { $0.name == "url" })?.value ?? ""
            let token = items.first(where: { $0.name == "token" })?.value ?? ""
            let room = items.first(where: { $0.name == "room" })?.value ?? "default"
            let cfg = RelayConfig(workerURL: url, accessToken: token, roomID: room)
            return cfg.isValid ? cfg : nil
        }

        // 支持 JSON {"url":"...","token":"...","room":"..."}
        if let data = trimmed.data(using: .utf8),
           let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
            let url = (obj["url"] as? String) ?? (obj["worker_url"] as? String) ?? ""
            let token = (obj["token"] as? String) ?? (obj["access_token"] as? String) ?? ""
            let room = (obj["room"] as? String) ?? (obj["room_id"] as? String) ?? "default"
            let cfg = RelayConfig(workerURL: url, accessToken: token, roomID: room)
            return cfg.isValid ? cfg : nil
        }

        return nil
    }
}
