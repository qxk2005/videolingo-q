import SwiftUI
import UIKit

struct LiveLogsView: View {
    @Environment(RelayClient.self) private var client
    @State private var keyword: String = ""
    @State private var autoScroll: Bool = true

    private var filteredLogs: [String] {
        let q = keyword.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        guard !q.isEmpty else { return client.logs }
        return client.logs.filter { $0.lowercased().contains(q) }
    }

    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                HStack(spacing: 8) {
                    Image(systemName: "magnifyingglass")
                        .foregroundStyle(.secondary)
                    TextField("过滤日志关键词...", text: $keyword)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    if !keyword.isEmpty {
                        Button {
                            keyword = ""
                        } label: {
                            Image(systemName: "xmark.circle.fill")
                                .foregroundStyle(.secondary)
                        }
                    }
                }
                .padding(10)
                .background(Color(.secondarySystemGroupedBackground))

                ScrollViewReader { proxy in
                    ScrollView {
                        LazyVStack(alignment: .leading, spacing: 4) {
                            if filteredLogs.isEmpty {
                                Text(emptyStateText)
                                    .font(.caption)
                                    .foregroundStyle(client.lastDecodeError != nil ? Color(red: 1.0, green: 0.45, blue: 0.45) : .gray)
                                    .padding()
                            } else {
                                ForEach(Array(filteredLogs.enumerated()), id: \.offset) { idx, line in
                                    Text(line)
                                        .font(.system(size: 11, design: .monospaced))
                                        .foregroundStyle(colorForLogLine(line))
                                        .textSelection(.enabled)
                                        .frame(maxWidth: .infinity, alignment: .leading)
                                        .id(idx)
                                }
                            }
                        }
                        .padding(12)
                    }
                    .background(Color(red: 0.06, green: 0.09, blue: 0.14))
                    .onChange(of: filteredLogs.count) { _, newCount in
                        if autoScroll && newCount > 0 {
                            withAnimation(.easeOut(duration: 0.2)) {
                                proxy.scrollTo(newCount - 1, anchor: .bottom)
                            }
                        }
                    }
                }
            }
            .navigationTitle("实时日志")
            .navigationBarTitleDisplayMode(.inline)
            .onAppear {
                if client.logs.isEmpty && client.config != nil {
                    client.requestStateRefresh()
                }
            }
            .toolbar {
                ToolbarItemGroup(placement: .topBarTrailing) {
                    Button {
                        client.requestStateRefresh()
                    } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                    .disabled(client.config == nil)
                    Toggle("自动滚底", isOn: $autoScroll)
                        .toggleStyle(.button)
                        .font(.caption)
                    Button {
                        UIPasteboard.general.string = filteredLogs.joined(separator: "\n")
                        client.toastMessage = "已复制 \(filteredLogs.count) 行日志"
                    } label: {
                        Image(systemName: "doc.on.doc")
                    }
                    .disabled(filteredLogs.isEmpty)
                    Button {
                        client.logs.removeAll()
                    } label: {
                        Image(systemName: "trash")
                    }
                    .disabled(client.logs.isEmpty)
                }
            }
        }
    }

    private var emptyStateText: String {
        if !client.logs.isEmpty {
            return "没有匹配「\(keyword)」的日志行"
        }
        if let err = client.lastDecodeError, !err.isEmpty {
            return err
        }
        if client.config == nil {
            return "尚未配对 Mac，请前往「连接设置」扫码配对。"
        }
        if client.connectionState != .connected {
            return "中继状态：\(client.connectionState.label)，连接成功后将自动同步日志。"
        }
        if !client.macOnline {
            return "中继已连接，等待 Mac 上线同步日志。"
        }
        return "Mac 已在线，当前暂无输出日志（启动任务或点击右上角刷新按钮同步）。"
    }

    private func colorForLogLine(_ line: String) -> Color {
        if line.contains("ERROR") || line.contains("Traceback") || line.contains("❌") || line.contains("异常") {
            return Color(red: 1.0, green: 0.45, blue: 0.45)
        }
        if line.contains("WARNING") || line.contains("⚠️") {
            return Color(red: 1.0, green: 0.8, blue: 0.35)
        }
        if line.contains("✅") || line.contains("🎉") || line.contains("完成") {
            return Color(red: 0.35, green: 0.9, blue: 0.65)
        }
        return Color(white: 0.88)
    }
}
