import SwiftUI
import UIKit

struct SettingsView: View {
    @Environment(RelayClient.self) private var client
    @State private var workerURL: String = ""
    @State private var accessToken: String = ""
    @State private var roomID: String = "default"
    @State private var showScanner = false
    @State private var isTesting = false
    @State private var testFeedback: String?
    @State private var testSucceeded = false
    @State private var showUnpairConfirm = false

    var body: some View {
        NavigationStack {
            Form {
                Section("连接状态") {
                    LabeledContent("中继通道", value: client.connectionState.label)
                    LabeledContent("Mac 状态") {
                        Text(client.macOnline ? "在线" : "离线")
                            .foregroundStyle(client.macOnline ? .green : .secondary)
                    }
                    if let current = client.config {
                        LabeledContent("当前房间", value: current.normalizedRoomID)
                    }
                }

                Section("快捷配对") {
                    Button {
                        showScanner = true
                    } label: {
                        Label("扫描 Mac 配对二维码", systemImage: "qrcode.viewfinder")
                    }

                    Button {
                        importFromClipboard()
                    } label: {
                        Label("从剪贴板导入配对链接", systemImage: "doc.on.clipboard")
                    }
                }

                Section("手动配置 Cloudflare Worker") {
                    TextField("Worker URL（https://...workers.dev）", text: $workerURL)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .keyboardType(.URL)
                    SecureField("访问令牌（RELAY_TOKEN）", text: $accessToken)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    TextField("房间 ID（默认 default）", text: $roomID)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()

                    Button {
                        Task { await runTest() }
                    } label: {
                        HStack {
                            Label("测试连接", systemImage: "bolt.horizontal.circle")
                            Spacer()
                            if isTesting {
                                ProgressView().controlSize(.small)
                            }
                        }
                    }
                    .disabled(isTesting)

                    if let feedback = testFeedback {
                        Text(feedback)
                            .font(.caption)
                            .foregroundStyle(testSucceeded ? .green : .red)
                    }

                    Button {
                        saveConfig()
                    } label: {
                        Text("保存到 Keychain 并连接")
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.borderedProminent)
                }

                if client.config != nil {
                    Section {
                        Button(role: .destructive) {
                            showUnpairConfirm = true
                        } label: {
                            Label("解除配对并清除令牌", systemImage: "trash")
                        }
                    }
                }
            }
            .navigationTitle("连接设置")
            .onAppear(perform: loadDraft)
            .sheet(isPresented: $showScanner) {
                QRScannerView { scanned in
                    if let cfg = RelayConfig.parsePairingPayload(scanned) {
                        workerURL = cfg.normalizedWorkerURL
                        accessToken = cfg.accessToken
                        roomID = cfg.normalizedRoomID
                        saveConfig()
                        showScanner = false
                        return true
                    }
                    return false
                }
            }
            .confirmationDialog("确认解除配对？", isPresented: $showUnpairConfirm, titleVisibility: .visible) {
                Button("解除配对", role: .destructive) {
                    client.unpair()
                    workerURL = ""
                    accessToken = ""
                    roomID = "default"
                    testFeedback = nil
                }
                Button("取消", role: .cancel) {}
            }
        }
    }

    private func loadDraft() {
        if let cfg = client.config {
            workerURL = cfg.workerURL
            accessToken = cfg.accessToken
            roomID = cfg.roomID
        }
    }

    private func importFromClipboard() {
        guard let raw = UIPasteboard.general.string,
              let cfg = RelayConfig.parsePairingPayload(raw) else {
            client.toastMessage = "⚠️ 剪贴板中没有有效的配对链接或 JSON"
            return
        }
        workerURL = cfg.normalizedWorkerURL
        accessToken = cfg.accessToken
        roomID = cfg.normalizedRoomID
        saveConfig()
    }

    private func runTest() async {
        isTesting = true
        defer { isTesting = false }
        let candidate = RelayConfig(workerURL: workerURL, accessToken: accessToken, roomID: roomID)
        let (ok, msg) = await client.testConnection(candidate)
        testSucceeded = ok
        testFeedback = msg
    }

    private func saveConfig() {
        let candidate = RelayConfig(workerURL: workerURL, accessToken: accessToken, roomID: roomID)
        do {
            try client.applyAndSaveConfig(candidate)
            testSucceeded = true
            testFeedback = "已保存并开始建立实时连接"
        } catch {
            testSucceeded = false
            testFeedback = error.localizedDescription
        }
    }
}
