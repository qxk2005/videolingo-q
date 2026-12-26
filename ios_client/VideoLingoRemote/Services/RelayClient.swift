import Foundation
import Observation
import UIKit

@MainActor
@Observable
final class RelayClient {
    enum ConnectionState: Equatable {
        case unconfigured
        case disconnected
        case connecting
        case connected
        case error(String)

        var label: String {
            switch self {
            case .unconfigured: return "未配对"
            case .disconnected: return "未连接"
            case .connecting: return "连接中..."
            case .connected: return "已连接中继"
            case .error(let msg): return msg
            }
        }
    }

    var config: RelayConfig?
    var connectionState: ConnectionState = .unconfigured
    var macOnline: Bool = false
    var lastSeenAt: Date?
    var snapshot: WorkspaceSnapshot = .empty
    var logs: [String] = []
    var coverImage: UIImage?
    var toastMessage: String?
    var lastDecodeError: String?
    var isSendingCommand: Bool = false
    var loadingSpeakerClipID: String?

    let audioPlayer = AudioClipPlayer()

    // 导航 / 深链状态
    var selectedTab: Int = 0
    var selectedStage: Int = 0 // 0=A下载 1=B字幕 2=C配音
    var pendingPairingConfig: RelayConfig?

    private var wsTask: URLSessionWebSocketTask?
    private var receiveTask: Task<Void, Never>?
    private var pingTask: Task<Void, Never>?
    private var reconnectTask: Task<Void, Never>?
    private var reconnectDelay: Double = 2.0
    private var manuallyDisconnected: Bool = false
    private var lastLoadedCoverVersion: String = ""
    private var pendingClipWaiters: [String: CheckedContinuation<RelayCommandResult, Never>] = [:]
    private let session: URLSession

    init() {
        let conf = URLSessionConfiguration.default
        conf.timeoutIntervalForRequest = 15
        conf.timeoutIntervalForResource = 30
        self.session = URLSession(configuration: conf)
        if let saved = KeychainStore.load(), saved.isValid {
            self.config = saved
            self.connectionState = .disconnected
        }
    }

    func start() {
        guard let config, config.isValid else {
            connectionState = .unconfigured
            return
        }
        manuallyDisconnected = false
        reconnectDelay = 2.0
        connectWebSocket()
        Task { await refreshStateViaHTTP() }
    }

    func disconnect() {
        manuallyDisconnected = true
        reconnectTask?.cancel()
        reconnectTask = nil
        pingTask?.cancel()
        pingTask = nil
        receiveTask?.cancel()
        receiveTask = nil
        wsTask?.cancel(with: .goingAway, reason: nil)
        wsTask = nil
        connectionState = (config?.isValid == true) ? .disconnected : .unconfigured
    }

    func applyAndSaveConfig(_ newConfig: RelayConfig) throws {
        let normalized = RelayConfig(
            workerURL: newConfig.normalizedWorkerURL,
            accessToken: newConfig.accessToken.trimmingCharacters(in: .whitespacesAndNewlines),
            roomID: newConfig.normalizedRoomID
        )
        guard normalized.isValid else {
            throw NSError(domain: "RelayConfig", code: 400, userInfo: [
                NSLocalizedDescriptionKey: "Worker URL 或访问令牌格式无效",
            ])
        }
        try KeychainStore.save(normalized)
        disconnect()
        self.config = normalized
        self.lastLoadedCoverVersion = ""
        self.coverImage = nil
        self.toastMessage = "已保存配对配置，正在连接..."
        start()
    }

    func unpair() {
        disconnect()
        KeychainStore.clear()
        config = nil
        macOnline = false
        lastSeenAt = nil
        snapshot = .empty
        logs = []
        coverImage = nil
        lastLoadedCoverVersion = ""
        lastDecodeError = nil
        connectionState = .unconfigured
        toastMessage = "已解除配对并清除本地令牌"
    }

    func handleSceneBecameActive() {
        guard config?.isValid == true else { return }
        if connectionState != .connected {
            start()
        } else {
            sendRaw(["type": "request_state"])
            Task { await refreshStateViaHTTP() }
        }
    }

    func handleDeepLink(_ url: URL) {
        guard url.scheme?.lowercased() == "videolingoremote" else { return }
        let host = (url.host ?? "").lowercased()
        let comps = URLComponents(url: url, resolvingAgainstBaseURL: false)
        let items = comps?.queryItems ?? []

        if host == "pair" {
            if let parsed = RelayConfig.parsePairingPayload(url.absoluteString) {
                pendingPairingConfig = parsed
            } else {
                toastMessage = "配对链接无效，请重新扫码或检查参数"
            }
            return
        }

        if host == "open" {
            let tab = items.first(where: { $0.name == "tab" })?.value?.lowercased()
            let stage = items.first(where: { $0.name == "stage" })?.value?.lowercased()
            if tab == "logs" {
                selectedTab = 1
            } else if tab == "settings" {
                selectedTab = 2
            } else {
                selectedTab = 0
                if stage == "download" { selectedStage = 0 }
                else if stage == "subtitle" { selectedStage = 1 }
                else if stage == "dubbing" { selectedStage = 2 }
            }
            handleSceneBecameActive()
        }
    }

    func testConnection(_ candidate: RelayConfig) async -> (Bool, String) {
        guard candidate.isValid, let url = candidate.restURL(path: "/api/state") else {
            return (false, "请填写有效的 Worker URL 和访问令牌")
        }
        var req = URLRequest(url: url)
        req.setValue("Bearer \(candidate.accessToken.trimmingCharacters(in: .whitespacesAndNewlines))", forHTTPHeaderField: "Authorization")
        req.timeoutInterval = 10
        do {
            let (data, resp) = try await session.data(for: req)
            guard let http = resp as? HTTPURLResponse else {
                return (false, "响应格式异常")
            }
            if http.statusCode == 401 {
                return (false, "鉴权失败：访问令牌不匹配 (401)")
            }
            guard (200..<300).contains(http.statusCode) else {
                return (false, "中继返回异常 HTTP \(http.statusCode)")
            }
            let state = try JSONDecoder().decode(RelayStateResponse.self, from: data)
            return (true, state.macOnline ? "连通成功，Mac 端在线 ✅" : "中继连通成功（Mac 端当前离线）")
        } catch {
            return (false, "连接失败：\(error.localizedDescription)")
        }
    }

    func refreshStateViaHTTP() async {
        guard let config, config.isValid, let url = config.restURL(path: "/api/state") else { return }
        var req = URLRequest(url: url)
        req.setValue("Bearer \(config.accessToken)", forHTTPHeaderField: "Authorization")
        do {
            let (data, resp) = try await session.data(for: req)
            guard let http = resp as? HTTPURLResponse, (200..<300).contains(http.statusCode) else { return }
            let state = try JSONDecoder().decode(RelayStateResponse.self, from: data)
            macOnline = state.macOnline
            if let ms = state.lastSeenAt {
                lastSeenAt = Date(timeIntervalSince1970: ms / 1000.0)
            }
            lastDecodeError = nil
            if let snap = state.snapshot {
                applySnapshot(snap)
            }
        } catch let decErr as DecodingError {
            lastDecodeError = "状态快照解码失败：\(decErr.localizedDescription)"
        } catch {
            // 忽略后台刷新错误，交由 WS 重连状态提示
        }
    }

    func requestStateRefresh() {
        sendRaw(["type": "request_state"])
        Task { await refreshStateViaHTTP() }
    }

    func sendCommand(_ action: RelayAction, payload: [String: JSONValue] = [:]) async {
        guard let config, config.isValid else {
            toastMessage = "请先在设置页完成配对"
            return
        }
        isSendingCommand = true
        defer { isSendingCommand = false }

        let cmdID = UUID().uuidString
        let envelope = OutgoingCommandEnvelope(id: cmdID, action: action.rawValue, payload: payload)

        if connectionState == .connected, let wsTask,
           let data = try? JSONEncoder().encode(envelope),
           let text = String(data: data, encoding: .utf8) {
            do {
                try await wsTask.send(.string(text))
                return
            } catch {
                // 回退到 HTTP REST
            }
        }

        // HTTP REST 兜底
        guard let url = config.restURL(path: "/api/command") else { return }
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("Bearer \(config.accessToken)", forHTTPHeaderField: "Authorization")
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        req.httpBody = try? JSONEncoder().encode(envelope)
        do {
            let (data, resp) = try await session.data(for: req)
            guard let http = resp as? HTTPURLResponse else { return }
            if !(200..<300).contains(http.statusCode) {
                let msg = (try? JSONSerialization.jsonObject(with: data) as? [String: Any])?["error"] as? String
                toastMessage = "❌ \(msg ?? "指令失败 (HTTP \(http.statusCode))")"
            } else {
                toastMessage = "✅ 指令已下发"
            }
        } catch {
            toastMessage = "❌ 指令发送失败：\(error.localizedDescription)"
        }
    }

    func fetchAndPlaySpeakerClip(speakerID: String) async {
        guard let config, config.isValid else { return }
        if audioPlayer.playingSpeakerID == speakerID && audioPlayer.isPlaying {
            audioPlayer.stop()
            return
        }

        loadingSpeakerClipID = speakerID
        defer { loadingSpeakerClipID = nil }

        let cmdID = UUID().uuidString
        let envelope = OutgoingCommandEnvelope(
            id: cmdID,
            action: RelayAction.fetchAsset.rawValue,
            payload: ["kind": .string("speaker_clip"), "speaker_id": .string(speakerID)]
        )

        if connectionState == .connected, let wsTask,
           let data = try? JSONEncoder().encode(envelope),
           let text = String(data: data, encoding: .utf8) {
            let result = await withCheckedContinuation { (cont: CheckedContinuation<RelayCommandResult, Never>) in
                pendingClipWaiters[cmdID] = cont
                Task {
                    try? await wsTask.send(.string(text))
                    try? await Task.sleep(nanoseconds: 12_000_000_000)
                    if let waiter = self.pendingClipWaiters.removeValue(forKey: cmdID) {
                        waiter.resume(returning: RelayCommandResult(id: cmdID, action: "fetch_asset", ok: false, status: 504, error: "拉取样本音频超时", key: nil))
                    }
                }
            }
            guard result.ok else {
                toastMessage = "❌ \(result.error ?? "样本音频获取失败")"
                return
            }
        } else {
            toastMessage = "⚠️ 当前未连接实时通道，无法请求原声切片"
            return
        }

        let assetKey = "clip_\(speakerID)"
        guard let assetData = await downloadAsset(key: assetKey, config: config) else {
            toastMessage = "❌ 下载样本音频失败"
            return
        }
        audioPlayer.play(data: assetData, speakerID: speakerID)
        if let err = audioPlayer.lastError {
            toastMessage = "❌ \(err)"
        }
    }

    private func connectWebSocket() {
        guard let config, let wsURL = config.webSocketURL() else {
            connectionState = .unconfigured
            return
        }
        receiveTask?.cancel()
        pingTask?.cancel()
        wsTask?.cancel(with: .goingAway, reason: nil)

        connectionState = .connecting
        var req = URLRequest(url: wsURL)
        req.setValue("Bearer \(config.accessToken)", forHTTPHeaderField: "Authorization")
        let task = session.webSocketTask(with: req)
        wsTask = task
        task.resume()

        receiveTask = Task { [weak self] in
            await self?.receiveLoop(task: task)
        }
        pingTask = Task { [weak self] in
            await self?.pingLoop(task: task)
        }
    }

    private func pingLoop(task: URLSessionWebSocketTask) async {
        while !Task.isCancelled && task === wsTask {
            try? await Task.sleep(nanoseconds: 25_000_000_000)
            guard !Task.isCancelled && task === wsTask else { break }
            sendRaw(["type": "ping", "ts": Int(Date().timeIntervalSince1970 * 1000)])
        }
    }

    private func receiveLoop(task: URLSessionWebSocketTask) async {
        while !Task.isCancelled && task === wsTask {
            do {
                let message = try await task.receive()
                reconnectDelay = 2.0
                if connectionState != .connected {
                    connectionState = .connected
                }
                switch message {
                case .string(let text):
                    handleIncomingJSON(text)
                case .data(let data):
                    if let text = String(data: data, encoding: .utf8) {
                        handleIncomingJSON(text)
                    }
                @unknown default:
                    break
                }
            } catch {
                guard !manuallyDisconnected && task === wsTask else { return }
                connectionState = .error("连接已断开，重连中...")
                scheduleReconnect()
                return
            }
        }
    }

    private func scheduleReconnect() {
        reconnectTask?.cancel()
        let delay = reconnectDelay
        reconnectDelay = min(30.0, reconnectDelay * 2.0)
        reconnectTask = Task { [weak self] in
            try? await Task.sleep(nanoseconds: UInt64(delay * 1_000_000_000))
            guard !Task.isCancelled, let self, !self.manuallyDisconnected else { return }
            self.connectWebSocket()
        }
    }

    private func sendRaw(_ dict: [String: Any]) {
        guard let wsTask,
              let data = try? JSONSerialization.data(withJSONObject: dict),
              let text = String(data: data, encoding: .utf8) else { return }
        wsTask.send(.string(text)) { _ in }
    }

    private func handleIncomingJSON(_ text: String) {
        guard let data = text.data(using: .utf8),
              let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let type = obj["type"] as? String else { return }

        if type == "hello" || type == "presence" {
            connectionState = .connected
            if let online = obj["mac_online"] as? Bool {
                macOnline = online
            }
            if let ms = obj["last_seen_at"] as? Double {
                lastSeenAt = Date(timeIntervalSince1970: ms / 1000.0)
            }
            return
        }

        if type == "state_snapshot", let snapObj = obj["snapshot"] {
            do {
                let snapData = try JSONSerialization.data(withJSONObject: snapObj)
                let decoded = try JSONDecoder().decode(WorkspaceSnapshot.self, from: snapData)
                lastDecodeError = nil
                applySnapshot(decoded)
            } catch {
                lastDecodeError = "状态快照解码失败：\(error.localizedDescription)"
                toastMessage = "⚠️ 状态解码失败，请检查客户端版本"
            }
            return
        }

        if type == "log_batch", let newLines = obj["lines"] as? [String] {
            appendLogs(newLines)
            return
        }

        if type == "asset_ready", let key = obj["key"] as? String, key == "cover" {
            Task { await refreshCoverImage() }
            return
        }

        if type == "command_result" {
            let id = (obj["id"] as? String) ?? ""
            let action = (obj["action"] as? String) ?? ""
            let ok = (obj["ok"] as? Bool) ?? false
            let status = obj["status"] as? Int
            let err = obj["error"] as? String
            let resultKey = (obj["data"] as? [String: Any])?["key"] as? String
            let res = RelayCommandResult(id: id, action: action, ok: ok, status: status, error: err, key: resultKey)

            if let waiter = pendingClipWaiters.removeValue(forKey: id) {
                waiter.resume(returning: res)
                return
            }

            if !ok {
                toastMessage = "❌ \(err ?? "操作失败")"
            } else if action == RelayAction.downloadVideo.rawValue {
                toastMessage = "✅ 已开始在 Mac 上下载"
            } else if action == RelayAction.startSubtitle.rawValue {
                toastMessage = "✅ 字幕流水线已启动"
            } else if action == RelayAction.startDubbing.rawValue {
                toastMessage = "✅ 配音流水线已启动"
            } else if action == RelayAction.saveSpeakers.rawValue {
                toastMessage = "✅ 说话人配置已保存"
            } else if action == RelayAction.startOneShot.rawValue {
                toastMessage = "✅ 一键全流程已启动"
            } else if action == RelayAction.stopTask.rawValue {
                toastMessage = "⏹️ 已发送停止指令"
            }
        }
    }

    private func applySnapshot(_ newSnap: WorkspaceSnapshot) {
        snapshot = newSnap
        if let incomingLogs = newSnap.logs, !incomingLogs.isEmpty {
            if logs.isEmpty {
                logs = incomingLogs
            } else {
                appendLogs(incomingLogs)
            }
        }
        let ver = newSnap.coverVersion ?? ""
        if !ver.isEmpty && ver != lastLoadedCoverVersion {
            lastLoadedCoverVersion = ver
            Task { await refreshCoverImage() }
        } else if ver.isEmpty && newSnap.video.coverURL == nil {
            lastLoadedCoverVersion = ""
            coverImage = nil
        }
    }

    private func appendLogs(_ incoming: [String]) {
        guard !incoming.isEmpty else { return }
        if logs.isEmpty {
            logs = Array(incoming.suffix(300))
            return
        }
        let maxOverlap = min(logs.count, incoming.count)
        var overlap = 0
        for k in stride(from: maxOverlap, through: 1, by: -1) {
            if Array(logs.suffix(k)) == Array(incoming.prefix(k)) {
                overlap = k
                break
            }
        }
        let additions = incoming.dropFirst(overlap)
        if !additions.isEmpty {
            logs.append(contentsOf: additions)
            if logs.count > 300 {
                logs.removeFirst(logs.count - 300)
            }
        }
    }

    private func refreshCoverImage() async {
        guard let config, config.isValid else { return }
        guard let data = await downloadAsset(key: "cover", config: config),
              let img = UIImage(data: data) else { return }
        coverImage = img
    }

    private func downloadAsset(key: String, config: RelayConfig) async -> Data? {
        guard let url = config.restURL(path: "/api/asset", extraQuery: [URLQueryItem(name: "key", value: key)]) else {
            return nil
        }
        var req = URLRequest(url: url)
        req.setValue("Bearer \(config.accessToken)", forHTTPHeaderField: "Authorization")
        req.timeoutInterval = 15
        do {
            let (data, resp) = try await session.data(for: req)
            guard let http = resp as? HTTPURLResponse, (200..<300).contains(http.statusCode) else {
                return nil
            }
            return data
        } catch {
            return nil
        }
    }
}
