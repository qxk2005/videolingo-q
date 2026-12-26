import AVFoundation
import Foundation
import Observation

@MainActor
@Observable
final class AudioClipPlayer: NSObject, AVAudioPlayerDelegate {
    private var player: AVAudioPlayer?
    var playingSpeakerID: String?
    var isPlaying: Bool = false
    var lastError: String?

    func play(data: Data, speakerID: String) {
        stop()
        lastError = nil
        do {
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playback, mode: .default)
            try session.setActive(true)
            let p = try AVAudioPlayer(data: data)
            p.delegate = self
            p.prepareToPlay()
            if p.play() {
                player = p
                playingSpeakerID = speakerID
                isPlaying = true
            } else {
                lastError = "音频播放启动失败"
            }
        } catch {
            lastError = "无法播放样本音频：\(error.localizedDescription)"
        }
    }

    func stop() {
        player?.stop()
        player = nil
        playingSpeakerID = nil
        isPlaying = false
    }

    nonisolated func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
        Task { @MainActor in
            self.playingSpeakerID = nil
            self.isPlaying = false
        }
    }
}
