import SwiftUI

struct StudioDashboardView: View {
    @Environment(RelayClient.self) private var client
    @State private var showOneShotSheet = false
    @State private var showArchiveConfirm = false

    var body: some View {
        @Bindable var bindableClient = client

        NavigationStack {
            ScrollView {
                VStack(spacing: 14) {
                    statusHeaderCard

                    if client.config == nil {
                        unpairedPromptCard
                    }

                    if let err = client.snapshot.task.error, !err.isEmpty {
                        errorBanner(err)
                    }

                    if client.snapshot.task.running {
                        activeTaskCard(client.snapshot.task)
                    }

                    if client.snapshot.stageC.waitingConfirm {
                        waitingConfirmBanner
                    }

                    videoSummaryCard

                    Picker("阶段", selection: $bindableClient.selectedStage) {
                        Text("1. 下载").tag(0)
                        Text("2. 字幕").tag(1)
                        Text("3. 配音").tag(2)
                    }
                    .pickerStyle(.segmented)

                    switch client.selectedStage {
                    case 0:
                        StageDownloadView()
                    case 1:
                        StageSubtitleView()
                    default:
                        StageDubbingView()
                    }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 12)
            }
            .background(Color(.systemGroupedBackground))
            .navigationTitle("VideoLingo Remote")
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button {
                        showOneShotSheet = true
                    } label: {
                        Label("一键全流程", systemImage: "bolt.fill")
                    }
                    .disabled(client.config == nil || !client.macOnline || client.snapshot.task.running)
                }
                ToolbarItemGroup(placement: .topBarTrailing) {
                    Button {
                        client.requestStateRefresh()
                    } label: {
                        Image(systemName: "arrow.clockwise")
                    }
                    Menu {
                        Button {
                            showArchiveConfirm = true
                        } label: {
                            Label("归档当前工作台到历史", systemImage: "archivebox")
                        }
                        .disabled(!client.macOnline || client.snapshot.task.running)

                        if client.snapshot.task.running {
                            Button(role: .destructive) {
                                Task { await client.sendCommand(.stopTask) }
                            } label: {
                                Label("停止当前任务", systemImage: "stop.circle")
                            }
                        }
                    } label: {
                        Image(systemName: "ellipsis.circle")
                    }
                }
            }
            .refreshable {
                client.requestStateRefresh()
            }
            .sheet(isPresented: $showOneShotSheet) {
                OneShotSheetView()
            }
            .confirmationDialog("归档当前工作台？", isPresented: $showArchiveConfirm, titleVisibility: .visible) {
                Button("归档并清空工作台", role: .destructive) {
                    Task { await client.sendCommand(.archiveHistory) }
                }
                Button("取消", role: .cancel) {}
            } message: {
                Text("当前视频与字幕产物将被归档到 Mac 的 history 目录。")
            }
        }
    }

    private var statusHeaderCard: some View {
        HStack(spacing: 12) {
            Circle()
                .fill(statusDotColor)
                .frame(width: 10, height: 10)
            VStack(alignment: .leading, spacing: 2) {
                Text(statusTitle)
                    .font(.subheadline.weight(.semibold))
                if let last = client.lastSeenAt {
                    Text("最近心跳：\(last.formatted(date: .omitted, time: .standard))")
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                } else {
                    Text(client.connectionState.label)
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                }
            }
            Spacer()
            if client.isSendingCommand {
                ProgressView()
                    .controlSize(.small)
            } else {
                Text(client.snapshot.task.running ? client.snapshot.task.stageDisplayName : "空闲")
                    .font(.caption.weight(.medium))
                    .padding(.horizontal, 10)
                    .padding(.vertical, 4)
                    .background(
                        client.snapshot.task.running ? Color.blue.opacity(0.15) : Color.secondary.opacity(0.12),
                        in: Capsule()
                    )
                    .foregroundStyle(client.snapshot.task.running ? .blue : .secondary)
            }
        }
        .padding(12)
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
    }

    private var unpairedPromptCard: some View {
        VStack(alignment: .leading, spacing: 10) {
            Label("尚未配对 Mac 端 VideoLingo Q", systemImage: "qrcode.viewfinder")
                .font(.headline)
            Text("前往「连接设置」扫描 Mac 上生成的配对二维码，或直接粘贴配对链接即可远程控制。")
                .font(.subheadline)
                .foregroundStyle(.secondary)
            Button {
                client.selectedTab = 2
            } label: {
                Text("前往配对")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.borderedProminent)
        }
        .padding(16)
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private func errorBanner(_ error: String) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Label("任务执行异常", systemImage: "exclamationmark.triangle.fill")
                    .font(.subheadline.weight(.semibold))
                    .foregroundStyle(.red)
                Spacer()
                Button("清除") {
                    Task { await client.sendCommand(.clearError) }
                }
                .font(.caption.weight(.semibold))
            }
            Text(error)
                .font(.caption)
                .foregroundStyle(.primary)
                .lineLimit(5)
            Button {
                client.selectedTab = 1
            } label: {
                Text("查看实时日志排查")
                    .font(.caption.weight(.medium))
            }
        }
        .padding(12)
        .background(Color.red.opacity(0.1), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .stroke(Color.red.opacity(0.35), lineWidth: 1)
        )
    }

    private var waitingConfirmBanner: some View {
        HStack(spacing: 12) {
            Image(systemName: "person.wave.2.fill")
                .font(.title3)
                .foregroundStyle(.orange)
            VStack(alignment: .leading, spacing: 2) {
                Text("等待说话人音色确认")
                    .font(.subheadline.weight(.semibold))
                Text("点击前往配音页试听样本并继续合成")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            Spacer()
            Button("去确认") {
                client.selectedStage = 2
            }
            .buttonStyle(.borderedProminent)
            .tint(.orange)
            .controlSize(.small)
        }
        .padding(12)
        .background(Color.orange.opacity(0.12), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
    }

    private func activeTaskCard(_ task: TaskProgressInfo) -> some View {
        let pct = min(100, max(0, task.percent ?? 0))
        return VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text(task.stepName ?? "正在处理...")
                    .font(.subheadline.weight(.semibold))
                    .lineLimit(2)
                Spacer()
                Text(String(format: "%.1f%%", pct))
                    .font(.subheadline.monospacedDigit().weight(.bold))
                    .foregroundStyle(.blue)
            }
            ProgressView(value: pct, total: 100)
                .tint(.blue)
            if let sub = task.subStep, !sub.isEmpty {
                Text(sub)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(2)
            }
            HStack(spacing: 12) {
                if let speed = task.speed, !speed.isEmpty {
                    Label(speed, systemImage: "speedometer")
                }
                if let eta = task.eta, !eta.isEmpty {
                    Label("剩余 \(eta)", systemImage: "clock")
                }
                if let elapsed = task.elapsed, elapsed > 0 {
                    Label("\(elapsed)s", systemImage: "timer")
                }
                Spacer()
                Button(role: .destructive) {
                    Task { await client.sendCommand(.stopTask) }
                } label: {
                    Label("停止", systemImage: "stop.fill")
                        .font(.caption.weight(.semibold))
                }
                .buttonStyle(.bordered)
                .controlSize(.small)
            }
            .font(.caption2)
            .foregroundStyle(.secondary)
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private var videoSummaryCard: some View {
        let video = client.snapshot.video
        return HStack(spacing: 12) {
            Group {
                if let img = client.coverImage {
                    Image(uiImage: img)
                        .resizable()
                        .scaledToFill()
                } else {
                    ZStack {
                        Color.secondary.opacity(0.15)
                        Image(systemName: video.exists ? "video.fill" : "film")
                            .font(.title2)
                            .foregroundStyle(.secondary)
                    }
                }
            }
            .frame(width: 112, height: 64)
            .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))

            VStack(alignment: .leading, spacing: 4) {
                Text((video.title?.isEmpty == false ? video.title : nil) ?? "暂未加载视频")
                    .font(.subheadline.weight(.semibold))
                    .lineLimit(2)
                if let file = video.fileName, !file.isEmpty {
                    Text(file)
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                }
                HStack(spacing: 6) {
                    statusChip("原片", active: video.exists)
                    statusChip("字幕", active: client.snapshot.stageB.srcSrtExists)
                    statusChip("烧录", active: client.snapshot.stageB.subVideoExists)
                    statusChip("配音", active: client.snapshot.stageC.dubVideoExists)
                }
            }
            Spacer(minLength: 0)
        }
        .padding(12)
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
    }

    private func statusChip(_ label: String, active: Bool) -> some View {
        Text(label)
            .font(.system(size: 10, weight: .semibold))
            .padding(.horizontal, 6)
            .padding(.vertical, 2)
            .background(active ? Color.green.opacity(0.16) : Color.secondary.opacity(0.12), in: Capsule())
            .foregroundStyle(active ? .green : .secondary)
    }

    private var statusDotColor: Color {
        if client.config == nil { return .gray }
        if client.connectionState != .connected { return .orange }
        return client.macOnline ? .green : .red
    }

    private var statusTitle: String {
        if client.config == nil { return "未配对" }
        if client.connectionState != .connected { return client.connectionState.label }
        return client.macOnline ? "Mac 在线 · 实时同步" : "中继已连 · Mac 离线"
    }
}
