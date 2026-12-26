import SwiftUI
import UIKit

struct OneShotSheetView: View {
    @Environment(RelayClient.self) private var client
    @Environment(\.dismiss) private var dismiss

    @State private var urlInput: String = ""
    @State private var mode: String = "dub_video"
    @State private var resolution: String = "1080"
    @State private var preferOfficialSub: Bool = true
    @State private var pauseBeforeDub: Bool = true

    var body: some View {
        NavigationStack {
            Form {
                Section("视频来源（留空则直接处理工作台现有视频）") {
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
                }

                Section("处理模式") {
                    Picker("目标产物", selection: $mode) {
                        Text("字幕 + 配音成片").tag("dub_video")
                        Text("仅双语字幕视频").tag("sub_video")
                        Text("仅生成字幕文件").tag("sub_only")
                    }
                    Picker("下载画质", selection: $resolution) {
                        Text("360p").tag("360")
                        Text("720p").tag("720")
                        Text("1080p").tag("1080")
                        Text("最高画质").tag("best")
                    }
                }

                Section("自动化选项") {
                    Toggle("优先使用官方字幕", isOn: $preferOfficialSub)
                    if mode == "dub_video" {
                        Toggle("配音前暂停等待确认说话人音色", isOn: $pauseBeforeDub)
                    }
                }
            }
            .navigationTitle("一键全流程")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("取消") { dismiss() }
                }
                ToolbarItem(placement: .confirmationAction) {
                    Button("启动") {
                        Task {
                            var payload: [String: JSONValue] = [
                                "mode": .string(mode),
                                "resolution": .string(resolution),
                                "prefer_official_sub": .bool(preferOfficialSub),
                                "pause_before_dub": .bool(pauseBeforeDub),
                            ]
                            let trimmed = urlInput.trimmingCharacters(in: .whitespacesAndNewlines)
                            if !trimmed.isEmpty {
                                payload["url"] = .string(trimmed)
                            }
                            await client.sendCommand(.startOneShot, payload: payload)
                            dismiss()
                        }
                    }
                    .disabled(!client.macOnline || client.snapshot.task.running)
                }
            }
        }
    }
}
