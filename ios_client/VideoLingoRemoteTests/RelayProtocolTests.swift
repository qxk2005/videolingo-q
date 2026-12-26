import XCTest
@testable import VideoLingoRemote

final class RelayProtocolTests: XCTestCase {
    func testParsePairingURI() {
        let raw = "videolingoremote://pair?url=https%3A%2F%2Frelay.example.workers.dev%2F&token=tok_abc123&room=studio"
        let cfg = RelayConfig.parsePairingPayload(raw)
        XCTAssertNotNil(cfg)
        XCTAssertEqual(cfg?.normalizedWorkerURL, "https://relay.example.workers.dev")
        XCTAssertEqual(cfg?.accessToken, "tok_abc123")
        XCTAssertEqual(cfg?.normalizedRoomID, "studio")
        XCTAssertEqual(
            cfg?.webSocketURL()?.absoluteString,
            "wss://relay.example.workers.dev/api/ws?role=ios&room=studio"
        )
    }

    func testParsePairingJSON() {
        let raw = #"{"url":"https://relay.example.workers.dev","token":"secret_xyz","room":"mac1"}"#
        let cfg = RelayConfig.parsePairingPayload(raw)
        XCTAssertNotNil(cfg)
        XCTAssertEqual(cfg?.normalizedRoomID, "mac1")
        XCTAssertEqual(
            cfg?.restURL(path: "/api/state")?.absoluteString,
            "https://relay.example.workers.dev/api/state?room=mac1"
        )
    }

    func testInvalidPairingRejected() {
        XCTAssertNil(RelayConfig.parsePairingPayload("https://example.com"))
        XCTAssertNil(RelayConfig.parsePairingPayload("videolingoremote://pair?url=ftp://bad&token=abc"))
    }

    func testWorkspaceSnapshotDecoding() throws {
        let json = #"""
        {
          "video": {
            "exists": true,
            "file_name": "demo.mp4",
            "title": "Demo Video",
            "cover_url": "/api/media/video_cover.jpg",
            "youtube_url": "https://youtu.be/xyz"
          },
          "stage_b": {
            "steps": [{"id": 1, "name": "1. WhisperX", "done": true}],
            "src_srt_exists": true,
            "sub_video_exists": false,
            "suspicious_terms": ["Pyannote"]
          },
          "stage_c": {
            "steps": [{"id": 2, "name": "2. 说话人确认", "done": false, "waiting": true}],
            "waiting_confirm": true,
            "dub_video_exists": false,
            "speaker_review": {
              "available": true,
              "speakers": [{
                "speaker_id": "SPEAKER_00",
                "count": 12,
                "gender": "male",
                "voice": "zh-CN-YunxiNeural",
                "sample_text": "你好世界",
                "clip_url": "/api/media/audio/sample_0.wav"
              }],
              "voices": {
                "(跟随默认男/女音色)": "",
                "👨 云希": "zh-CN-YunxiNeural"
              }
            }
          },
          "task": {
            "running": true,
            "stage": "dubbing",
            "step_name": "3. 生成配音",
            "percent": 65.5
          },
          "logs": ["[12:00:00] ok"],
          "cover_version": "abc123"
        }
        """#
        let data = Data(json.utf8)
        let snap = try JSONDecoder().decode(WorkspaceSnapshot.self, from: data)
        XCTAssertTrue(snap.video.exists)
        XCTAssertTrue(snap.stageC.waitingConfirm)
        XCTAssertEqual(snap.stageC.speakerReview?.speakers.first?.speakerID, "SPEAKER_00")
        XCTAssertEqual(snap.stageC.speakerReview?.sortedVoiceOptions.first?.voiceID, "")
        XCTAssertEqual(snap.task.percent, 65.5)
    }

    func testWorkspaceSnapshotDecodingWithBackendDictTermsAndElapsedSec() throws {
        let json = #"""
        {
          "video": {
            "exists": true,
            "file_name": "demo.mp4",
            "title": "Demo Video"
          },
          "stage_b": {
            "steps": [{"id": 1, "name": "1. WhisperX", "done": true}],
            "src_srt_exists": true,
            "sub_video_exists": false,
            "suspicious_terms": [
              {"term": "Pyannote", "category": "proper_noun", "count": 3, "example": "Use Pyannote"}
            ]
          },
          "stage_c": {
            "steps": [],
            "waiting_confirm": false,
            "dub_video_exists": false
          },
          "task": {
            "running": true,
            "stage": "download",
            "step_name": "正在下载",
            "percent": 16.9,
            "elapsed_sec": 153
          },
          "encoding": [
            {"Stage": "Original", "VideoCodec": "h264", "AudioCodec": "aac", "Resolution": "1920x1080", "Size": "10.0 MB", "Duration": "01:00"}
          ],
          "logs": ["[01:06:33] [download] 16.9%"],
          "cover_version": "abc123"
        }
        """#
        let snap = try JSONDecoder().decode(WorkspaceSnapshot.self, from: Data(json.utf8))
        XCTAssertEqual(snap.stageB.suspiciousTerms?.first?.term, "Pyannote")
        XCTAssertEqual(snap.stageB.suspiciousTerms?.first?.count, 3)
        XCTAssertEqual(snap.stageB.suspiciousTerms?.first?.category, "proper_noun")
        XCTAssertEqual(snap.task.elapsed, 153)
        XCTAssertEqual(snap.encoding?.first?.videoCodec, "h264")
        XCTAssertEqual(snap.logs?.first, "[01:06:33] [download] 16.9%")
    }

    func testOutgoingCommandEncoding() throws {
        let env = OutgoingCommandEnvelope(
            id: "cmd-1",
            action: RelayAction.downloadVideo.rawValue,
            payload: ["url": .string("https://youtu.be/abc"), "resolution": .string("1080"), "subtitle_only": .bool(false)]
        )
        let data = try JSONEncoder().encode(env)
        let obj = try JSONSerialization.jsonObject(with: data) as? [String: Any]
        XCTAssertEqual(obj?["type"] as? String, "command")
        XCTAssertEqual(obj?["action"] as? String, "download_video")
    }
}
