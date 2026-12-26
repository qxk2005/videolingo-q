import AVFoundation
import SwiftUI
import UIKit

private enum CameraAuthState {
    case checking
    case authorized
    case denied
}

struct QRScannerView: View {
    @Environment(\.dismiss) private var dismiss
    /// 返回 true 表示配对码有效并可结束扫描；返回 false 表示内容无效，扫码页将原地提示并自动恢复扫描。
    let onCodeScanned: (String) -> Bool

    @State private var authState: CameraAuthState = .checking
    @State private var torchEnabled = false
    @State private var scanErrorBanner: String?

    var body: some View {
        NavigationStack {
            ZStack {
                Color.black.ignoresSafeArea()

                switch authState {
                case .checking:
                    VStack(spacing: 12) {
                        ProgressView()
                            .tint(.white)
                        Text("正在检查相机权限…")
                            .font(.subheadline)
                            .foregroundStyle(.white.opacity(0.85))
                    }

                case .denied:
                    VStack(spacing: 14) {
                        Image(systemName: "camera.fill")
                            .font(.largeTitle)
                            .foregroundStyle(.secondary)
                        Text("未获得相机权限")
                            .font(.headline)
                            .foregroundStyle(.white)
                        Text("请在系统设置中允许 VideoLingo Remote 使用相机，或返回使用剪贴板导入。")
                            .font(.subheadline)
                            .foregroundStyle(.white.opacity(0.75))
                            .multilineTextAlignment(.center)
                            .padding(.horizontal, 28)
                        Button {
                            if let settingsURL = URL(string: UIApplication.openSettingsURLString) {
                                UIApplication.shared.open(settingsURL)
                            }
                        } label: {
                            Label("前往系统设置", systemImage: "gear")
                        }
                        .buttonStyle(.borderedProminent)
                        .padding(.top, 4)
                    }

                case .authorized:
                    #if targetEnvironment(simulator)
                    VStack(spacing: 12) {
                        Image(systemName: "qrcode")
                            .font(.system(size: 56))
                            .foregroundStyle(.secondary)
                        Text("模拟器不支持实时扫码")
                            .font(.headline)
                            .foregroundStyle(.white)
                        Text("请返回设置页使用「从剪贴板导入」或手动填写配置。")
                            .font(.subheadline)
                            .foregroundStyle(.white.opacity(0.75))
                            .multilineTextAlignment(.center)
                            .padding(.horizontal, 24)
                    }
                    #else
                    CameraPreviewRepresentable(
                        torchEnabled: torchEnabled,
                        onCodeScanned: handleScannedCode
                    )
                    .ignoresSafeArea()

                    VStack(spacing: 20) {
                        if let banner = scanErrorBanner {
                            Text(banner)
                                .font(.subheadline.weight(.medium))
                                .foregroundStyle(.white)
                                .padding(.horizontal, 14)
                                .padding(.vertical, 8)
                                .background(Color.red.opacity(0.9), in: Capsule())
                                .transition(.opacity.combined(with: .move(edge: .top)))
                        } else {
                            Color.clear.frame(height: 36)
                        }

                        Spacer()

                        RoundedRectangle(cornerRadius: 22, style: .continuous)
                            .stroke(Color.white.opacity(0.9), lineWidth: 3)
                            .frame(width: 240, height: 240)
                            .shadow(color: .black.opacity(0.45), radius: 8)
                            .allowsHitTesting(false)

                        Spacer()

                        VStack(spacing: 12) {
                            Text("将 Mac 设置中的配对二维码对准取景框，轻点画面可重新对焦")
                                .font(.footnote)
                                .foregroundStyle(.white.opacity(0.9))
                                .multilineTextAlignment(.center)
                                .padding(.horizontal, 24)

                            Button {
                                torchEnabled.toggle()
                            } label: {
                                Label(
                                    torchEnabled ? "关闭手电筒" : "打开手电筒",
                                    systemImage: torchEnabled ? "flashlight.on.fill" : "flashlight.off.fill"
                                )
                                .font(.subheadline.weight(.medium))
                                .padding(.horizontal, 16)
                                .padding(.vertical, 9)
                                .background(.ultraThinMaterial, in: Capsule())
                                .foregroundStyle(.white)
                            }
                        }
                        .padding(.bottom, 28)
                    }
                    .padding(.top, 16)
                    #endif
                }
            }
            .navigationTitle("扫描配对二维码")
            .navigationBarTitleDisplayMode(.inline)
            .toolbarColorScheme(.dark, for: .navigationBar)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("关闭") { dismiss() }
                }
            }
            .task {
                let status = AVCaptureDevice.authorizationStatus(for: .video)
                switch status {
                case .authorized:
                    authState = .authorized
                case .denied, .restricted:
                    authState = .denied
                case .notDetermined:
                    let granted = await AVCaptureDevice.requestAccess(for: .video)
                    authState = granted ? .authorized : .denied
                @unknown default:
                    authState = .denied
                }
            }
        }
    }

    private func handleScannedCode(_ value: String) -> Bool {
        let accepted = onCodeScanned(value)
        if !accepted {
            withAnimation {
                scanErrorBanner = "不是有效的 VideoLingo 配对二维码，请重新对准"
            }
            Task { @MainActor in
                try? await Task.sleep(nanoseconds: 1_800_000_000)
                withAnimation {
                    scanErrorBanner = nil
                }
            }
        }
        return accepted
    }
}

#if !targetEnvironment(simulator)
private struct CameraPreviewRepresentable: UIViewControllerRepresentable {
    let torchEnabled: Bool
    let onCodeScanned: (String) -> Bool

    func makeUIViewController(context: Context) -> ScannerVC {
        let vc = ScannerVC()
        vc.onCodeScanned = onCodeScanned
        return vc
    }

    func updateUIViewController(_ uiViewController: ScannerVC, context: Context) {
        uiViewController.onCodeScanned = onCodeScanned
        uiViewController.setTorch(enabled: torchEnabled)
    }

    final class ScannerVC: UIViewController, AVCaptureMetadataOutputObjectsDelegate {
        var onCodeScanned: ((String) -> Bool)?

        private let session = AVCaptureSession()
        private let sessionQueue = DispatchQueue(label: "com.qxk2005.videolingo.qr.session")
        private var previewLayer: AVCaptureVideoPreviewLayer?
        private var captureDevice: AVCaptureDevice?
        private var isConfigured = false
        private var isHandlingCode = false
        private var didFinishScan = false
        private var desiredTorchEnabled = false

        override func viewDidLoad() {
            super.viewDidLoad()
            view.backgroundColor = .black

            let preview = AVCaptureVideoPreviewLayer(session: session)
            preview.videoGravity = .resizeAspectFill
            preview.frame = view.bounds
            view.layer.addSublayer(preview)
            self.previewLayer = preview

            let tapGesture = UITapGestureRecognizer(target: self, action: #selector(handleTapToFocus(_:)))
            view.addGestureRecognizer(tapGesture)

            configureAndStartSession()
        }

        override func viewDidLayoutSubviews() {
            super.viewDidLayoutSubviews()
            previewLayer?.frame = view.bounds
        }

        override func viewWillAppear(_ animated: Bool) {
            super.viewWillAppear(animated)
            sessionQueue.async { [weak self] in
                guard let self, self.isConfigured, !self.didFinishScan, !self.session.isRunning else { return }
                self.session.startRunning()
                self.applyTorchLocked(self.desiredTorchEnabled)
            }
        }

        override func viewWillDisappear(_ animated: Bool) {
            super.viewWillDisappear(animated)
            sessionQueue.async { [weak self] in
                guard let self else { return }
                self.applyTorchLocked(false)
                if self.session.isRunning {
                    self.session.stopRunning()
                }
            }
        }

        func setTorch(enabled: Bool) {
            desiredTorchEnabled = enabled
            sessionQueue.async { [weak self] in
                self?.applyTorchLocked(enabled)
            }
        }

        private func applyTorchLocked(_ enabled: Bool) {
            guard let device = captureDevice,
                  device.hasTorch,
                  device.isTorchAvailable else { return }
            do {
                try device.lockForConfiguration()
                device.torchMode = enabled ? .on : .off
                device.unlockForConfiguration()
            } catch {
                // 忽略设备暂不支持切换手电筒的情况
            }
        }

        private func configureAndStartSession() {
            sessionQueue.async { [weak self] in
                guard let self, !self.isConfigured else { return }

                let discovery = AVCaptureDevice.DiscoverySession(
                    deviceTypes: [
                        .builtInTripleCamera,
                        .builtInDualWideCamera,
                        .builtInDualCamera,
                        .builtInWideAngleCamera,
                    ],
                    mediaType: .video,
                    position: .back
                )
                guard let device = discovery.devices.first ?? AVCaptureDevice.default(for: .video),
                      let input = try? AVCaptureDeviceInput(device: device) else {
                    return
                }

                self.captureDevice = device
                self.session.beginConfiguration()
                if self.session.canSetSessionPreset(.high) {
                    self.session.sessionPreset = .high
                }

                guard self.session.canAddInput(input) else {
                    self.session.commitConfiguration()
                    return
                }
                self.session.addInput(input)

                let output = AVCaptureMetadataOutput()
                guard self.session.canAddOutput(output) else {
                    self.session.commitConfiguration()
                    return
                }
                self.session.addOutput(output)
                output.setMetadataObjectsDelegate(self, queue: .main)
                if output.availableMetadataObjectTypes.contains(.qr) {
                    output.metadataObjectTypes = [.qr]
                }

                self.session.commitConfiguration()

                do {
                    try device.lockForConfiguration()
                    if device.isFocusModeSupported(.continuousAutoFocus) {
                        device.focusMode = .continuousAutoFocus
                    }
                    if device.isExposureModeSupported(.continuousAutoExposure) {
                        device.exposureMode = .continuousAutoExposure
                    }
                    if device.isAutoFocusRangeRestrictionSupported {
                        device.autoFocusRangeRestriction = .near
                    }
                    device.isSubjectAreaChangeMonitoringEnabled = true
                    device.unlockForConfiguration()
                } catch {
                    // 设备配置失败时回退默认自动对焦
                }

                self.isConfigured = true
                if !self.didFinishScan {
                    self.session.startRunning()
                    self.applyTorchLocked(self.desiredTorchEnabled)
                }
            }
        }

        @objc private func handleTapToFocus(_ recognizer: UITapGestureRecognizer) {
            guard let previewLayer else { return }
            let location = recognizer.location(in: view)
            let devicePoint = previewLayer.captureDevicePointConverted(fromLayerPoint: location)

            sessionQueue.async { [weak self] in
                guard let self, let device = self.captureDevice else { return }
                do {
                    try device.lockForConfiguration()
                    if device.isFocusPointOfInterestSupported {
                        device.focusPointOfInterest = devicePoint
                    }
                    if device.isFocusModeSupported(.autoFocus) {
                        device.focusMode = .autoFocus
                    }
                    if device.isExposurePointOfInterestSupported {
                        device.exposurePointOfInterest = devicePoint
                    }
                    if device.isExposureModeSupported(.autoExpose) {
                        device.exposureMode = .autoExpose
                    }
                    device.unlockForConfiguration()
                } catch {
                    return
                }

                self.sessionQueue.asyncAfter(deadline: .now() + 1.2) { [weak self] in
                    guard let self, let device = self.captureDevice else { return }
                    do {
                        try device.lockForConfiguration()
                        if device.isFocusModeSupported(.continuousAutoFocus) {
                            device.focusMode = .continuousAutoFocus
                        }
                        if device.isExposureModeSupported(.continuousAutoExposure) {
                            device.exposureMode = .continuousAutoExposure
                        }
                        device.unlockForConfiguration()
                    } catch {
                        // 忽略恢复自动对焦时的并发异常
                    }
                }
            }
        }

        func metadataOutput(
            _ output: AVCaptureMetadataOutput,
            didOutput metadataObjects: [AVMetadataObject],
            from connection: AVCaptureConnection
        ) {
            guard !isHandlingCode,
                  !didFinishScan,
                  let obj = metadataObjects.first as? AVMetadataMachineReadableCodeObject,
                  let value = obj.stringValue else { return }

            isHandlingCode = true
            let accepted = onCodeScanned?(value) ?? false
            let feedback = UINotificationFeedbackGenerator()
            if accepted {
                didFinishScan = true
                feedback.notificationOccurred(.success)
                sessionQueue.async { [weak self] in
                    guard let self else { return }
                    self.applyTorchLocked(false)
                    if self.session.isRunning {
                        self.session.stopRunning()
                    }
                }
            } else {
                feedback.notificationOccurred(.warning)
                DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) { [weak self] in
                    self?.isHandlingCode = false
                }
            }
        }
    }
}
#endif
