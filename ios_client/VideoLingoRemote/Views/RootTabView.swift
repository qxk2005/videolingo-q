import SwiftUI

struct RootTabView: View {
    @Environment(RelayClient.self) private var client

    var body: some View {
        @Bindable var bindableClient = client

        ZStack(alignment: .top) {
            TabView(selection: $bindableClient.selectedTab) {
                StudioDashboardView()
                    .tabItem {
                        Label("工作台", systemImage: "film.stack")
                    }
                    .tag(0)

                LiveLogsView()
                    .tabItem {
                        Label("实时日志", systemImage: "terminal")
                    }
                    .tag(1)

                SettingsView()
                    .tabItem {
                        Label("连接设置", systemImage: "antenna.radiowaves.left.and.right")
                    }
                    .tag(2)
            }

            if let toast = client.toastMessage {
                ToastBanner(message: toast) {
                    client.toastMessage = nil
                }
                .padding(.top, 8)
                .padding(.horizontal, 16)
                .transition(.move(edge: .top).combined(with: .opacity))
                .zIndex(99)
                .task(id: toast) {
                    try? await Task.sleep(nanoseconds: 3_200_000_000)
                    if client.toastMessage == toast {
                        withAnimation {
                            client.toastMessage = nil
                        }
                    }
                }
            }
        }
        .alert(
            "确认导入配对配置？",
            isPresented: Binding(
                get: { client.pendingPairingConfig != nil },
                set: { if !$0 { client.pendingPairingConfig = nil } }
            )
        ) {
            Button("取消", role: .cancel) {
                client.pendingPairingConfig = nil
            }
            Button("保存并连接") {
                if let pending = client.pendingPairingConfig {
                    do {
                        try client.applyAndSaveConfig(pending)
                    } catch {
                        client.toastMessage = "❌ \(error.localizedDescription)"
                    }
                }
                client.pendingPairingConfig = nil
            }
        } message: {
            if let pending = client.pendingPairingConfig {
                Text("将连接到：\(pending.normalizedWorkerURL)\n房间：\(pending.normalizedRoomID)")
            }
        }
    }
}

private struct ToastBanner: View {
    let message: String
    let onDismiss: () -> Void

    var body: some View {
        HStack(spacing: 10) {
            Text(message)
                .font(.subheadline.weight(.medium))
                .foregroundStyle(.white)
                .lineLimit(2)
            Spacer(minLength: 4)
            Button(action: onDismiss) {
                Image(systemName: "xmark.circle.fill")
                    .foregroundStyle(.white.opacity(0.75))
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 10)
        .background(.black.opacity(0.84), in: RoundedRectangle(cornerRadius: 14, style: .continuous))
        .shadow(radius: 10, y: 4)
    }
}
