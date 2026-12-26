import SwiftUI

struct StageSubtitleView: View {
    @Environment(RelayClient.self) private var client
    @State private var showResetConfirm = false

    var body: some View {
        let stageB = client.snapshot.stageB
        let busy = client.snapshot.task.running || !client.macOnline

        VStack(alignment: .leading, spacing: 14) {
            Text("Stage B · 字幕翻译与烧录")
                .font(.headline)

            VStack(spacing: 8) {
                ForEach(stageB.steps) { step in
                    HStack(spacing: 10) {
                        Image(systemName: step.done ? "checkmark.circle.fill" : "circle")
                            .foregroundStyle(step.done ? .green : .secondary)
                        Text(step.name)
                            .font(.subheadline)
                        Spacer()
                    }
                    .padding(.vertical, 2)
                }
            }

            if let terms = stageB.suspiciousTerms, !terms.isEmpty {
                VStack(alignment: .leading, spacing: 6) {
                    Text("检测到的可疑术语（\(terms.count)）")
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(.orange)
                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 6) {
                            ForEach(terms.prefix(12)) { item in
                                let label = (item.count ?? 0) > 1 ? "\(item.term) ×\(item.count!)" : item.term
                                Text(label)
                                    .font(.caption2)
                                    .padding(.horizontal, 8)
                                    .padding(.vertical, 4)
                                    .background(Color.orange.opacity(0.14), in: Capsule())
                            }
                        }
                    }
                }
            }

            VStack(spacing: 10) {
                Button {
                    Task {
                        await client.sendCommand(.startSubtitle, payload: ["burn_only": .bool(false)])
                    }
                } label: {
                    Label("启动字幕翻译流水线", systemImage: "captions.bubble.fill")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .disabled(busy || !client.snapshot.video.exists)

                HStack(spacing: 10) {
                    Button {
                        Task {
                            await client.sendCommand(.startSubtitle, payload: ["burn_only": .bool(true)])
                        }
                    } label: {
                        Label("仅烧录字幕", systemImage: "flame")
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered)
                    .disabled(busy || !stageB.srcSrtExists)

                    Button {
                        Task { await client.sendCommand(.reapplyTerms) }
                    } label: {
                        Label("重应用术语", systemImage: "text.badge.checkmark")
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered)
                    .disabled(busy)
                }

                Button(role: .destructive) {
                    showResetConfirm = true
                } label: {
                    Label("清空字幕缓存并重做", systemImage: "arrow.counterclockwise")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.bordered)
                .controlSize(.small)
                .disabled(busy)
            }
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .confirmationDialog("清空字幕缓存？", isPresented: $showResetConfirm, titleVisibility: .visible) {
            Button("确认清空", role: .destructive) {
                Task { await client.sendCommand(.resetSubtitles) }
            }
            Button("取消", role: .cancel) {}
        } message: {
            Text("将删除字幕翻译中间结果和已烧录的 output_sub.mp4。")
        }
    }
}
