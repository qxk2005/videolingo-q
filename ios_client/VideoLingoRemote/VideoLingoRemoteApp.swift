import SwiftUI

@main
struct VideoLingoRemoteApp: App {
    @State private var client = RelayClient()
    @Environment(\.scenePhase) private var scenePhase

    var body: some Scene {
        WindowGroup {
            RootTabView()
                .environment(client)
                .onAppear {
                    client.start()
                }
                .onOpenURL { url in
                    client.handleDeepLink(url)
                }
                .onChange(of: scenePhase) { _, newPhase in
                    if newPhase == .active {
                        client.handleSceneBecameActive()
                    }
                }
        }
    }
}
