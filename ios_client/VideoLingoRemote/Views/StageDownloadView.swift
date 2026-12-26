import SwiftUI
import UIKit

struct StageDownloadView: View {
    @Environment(RelayClient.self) private var client
    @State private var urlInput: String = ""
    @State private var resolution: String = "1080"
    @State private var subtitleOnly: Bool = false
    @State private var showDeleteConfirm = false
    @State private var clipboardHasURL = false

    private let resolutions = ["360", "720", "1080", "best"]

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            if clipboardHasURL {
                Button {
                    if let text = UIPasteboard.general.string {
                        urlInput = text.trimmingCharacters(in: .whitespacesAndNewlines)
                    }
                } label: {
                    HStack {
                        Image(systemName: "doc.on.clipboard.fill")
                        Text("检测到剪贴板链接，点击一键填入")
                            .font(.subheadline.weight(.medium))
                        Spacer()
                        Image(systemName: "arrow.down.circle")
                    }
                    .padding(10)
                    .background(Color.blue.opacity(0.12), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
                }
            }

            VStack(alignment: .leading, spacing: 8) {
                Text("视频链接 (YouTube / 在线地址)")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.secondary)
                HStack {
                    TextField("https://www.youtube.com/watch?v=...", text: $urlInput)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .keyboardType(.URL)
                    Button {
                        if let text = UIPasteboard.general.string {
                            urlInput = text.trimmingCharacters(in: .whitespacesAndNewlines)
                        }
                    } label: {
                        Image(systemName: "doc.on.clipboard")
                    }
                }
                .padding(10)
                .background(Color(.tertiarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
            }

            VStack(alignment: .leading, spacing: 8) {
                Text("目标画质")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.secondary)
                Picker("画质", selection: $resolution) {
                    ForEach(resolutions, id: \.self) { res in
                        Text(res == "best" ? "最高" : "\(res)p").tag(res)
                    }
                }
                .pickerStyle(.segmented)
            }

            Toggle("仅下载官方字幕（不下载视频流）", isOn: $subtitleOnly)
                .font(.subheadline)

            HStack(spacing: 10) {
                Button {
                    let target = urlInput.trimmingCharacters(in: .whitespacesAndNewlines)
                    guard !target.isEmpty else {
                        client.toastMessage = "请输入或粘贴视频链接"
                        return
                    }
                    Task {
                        await client.sendCommand(
                            .downloadVideo,
                            payload: [
                                "url": .string(target),
                                "resolution": .string(resolution),
                                "subtitle_only": .bool(subtitleOnly),
                            ]
                        )
                    }
                } label: {
                    Label(subtitleOnly ? "开始下载字幕" : "发送到 Mac 下载", systemImage: "arrow.down.circle.fill")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .disabled(!client.macOnline || client.snapshot.task.running || urlInput.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)

                if client.snapshot.video.exists {
                    Button(role: .destructive) {
                        showDeleteConfirm = true
                    } label: {
                        Image(systemName: "trash")
                    }
                    .buttonStyle(.bordered)
                    .disabled(!client.macOnline || client.snapshot.task.running)
                }
            }
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .onAppear {
            clipboardHasURL = UIPasteboard.general.hasURLs
            if urlInput.isEmpty, let existing = client.snapshot.video.youtubeURL, !existing.isEmpty {
                urlInput = existing
            }
        }
        .confirmationDialog("删除当前原视频？", isPresented: $showDeleteConfirm, titleVisibility: .visible) {
            Button("删除", role: .destructive) {
                Task { await client.sendCommand(.deleteVideo) }
            }
            Button("取消", role: .cancel) {}
        }
    }
}
