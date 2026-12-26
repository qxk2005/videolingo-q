import Foundation

enum RelayAction: String, Codable {
    case refreshState = "refresh_state"
    case downloadVideo = "download_video"
    case deleteVideo = "delete_video"
    case startSubtitle = "start_subtitle"
    case reapplyTerms = "reapply_terms"
    case resetSubtitles = "reset_subtitles"
    case archiveHistory = "archive_history"
    case startDubbing = "start_dubbing"
    case saveSpeakers = "save_speakers"
    case deleteDubbing = "delete_dubbing"
    case startOneShot = "start_one_shot"
    case stopTask = "stop_task"
    case clearError = "clear_error"
    case fetchAsset = "fetch_asset"
}

struct RelayStateResponse: Codable {
    let ok: Bool
    let macOnline: Bool
    let lastSeenAt: Double?
    let snapshot: WorkspaceSnapshot?

    enum CodingKeys: String, CodingKey {
        case ok
        case macOnline = "mac_online"
        case lastSeenAt = "last_seen_at"
        case snapshot
    }
}

struct RelayCommandResult: Identifiable, Equatable {
    let id: String
    let action: String
    let ok: Bool
    let status: Int?
    let error: String?
    let key: String?
}

struct OutgoingCommandEnvelope: Encodable {
    let type = "command"
    let id: String
    let action: String
    let payload: [String: JSONValue]
}

enum JSONValue: Codable, Equatable {
    case string(String)
    case int(Int)
    case double(Double)
    case bool(Bool)
    case array([JSONValue])
    case object([String: JSONValue])
    case null

    init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()
        if container.decodeNil() {
            self = .null
        } else if let b = try? container.decode(Bool.self) {
            self = .bool(b)
        } else if let i = try? container.decode(Int.self) {
            self = .int(i)
        } else if let d = try? container.decode(Double.self) {
            self = .double(d)
        } else if let s = try? container.decode(String.self) {
            self = .string(s)
        } else if let arr = try? container.decode([JSONValue].self) {
            self = .array(arr)
        } else if let dict = try? container.decode([String: JSONValue].self) {
            self = .object(dict)
        } else {
            throw DecodingError.dataCorruptedError(in: container, debugDescription: "不支持的 JSON 值类型")
        }
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        switch self {
        case .string(let s): try container.encode(s)
        case .int(let i): try container.encode(i)
        case .double(let d): try container.encode(d)
        case .bool(let b): try container.encode(b)
        case .array(let arr): try container.encode(arr)
        case .object(let dict): try container.encode(dict)
        case .null: try container.encodeNil()
        }
    }
}
