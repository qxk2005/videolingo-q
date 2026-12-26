import Foundation

struct WorkspaceSnapshot: Codable, Equatable {
    var video: VideoInfo
    var stageB: StageBInfo
    var stageC: StageCInfo
    var task: TaskProgressInfo
    var encoding: [EncodingRow]?
    var logs: [String]?
    var coverVersion: String?
    var serverTime: Int?

    enum CodingKeys: String, CodingKey {
        case video
        case stageB = "stage_b"
        case stageC = "stage_c"
        case task
        case encoding
        case logs
        case coverVersion = "cover_version"
        case serverTime = "server_time"
    }

    static let empty = WorkspaceSnapshot(
        video: VideoInfo(exists: false, fileName: nil, origURL: nil, vttURL: nil, subURL: nil, dubURL: nil, title: "暂未加载视频", coverURL: nil, youtubeURL: nil),
        stageB: StageBInfo(steps: [], srcSrtExists: false, subVideoExists: false, suspiciousTerms: []),
        stageC: StageCInfo(steps: [], waitingConfirm: false, dubVideoExists: false, speakerReview: nil),
        task: .idle,
        encoding: [],
        logs: [],
        coverVersion: nil,
        serverTime: nil
    )
}

struct VideoInfo: Codable, Equatable {
    var exists: Bool
    var fileName: String?
    var origURL: String?
    var vttURL: String?
    var subURL: String?
    var dubURL: String?
    var title: String?
    var coverURL: String?
    var youtubeURL: String?

    enum CodingKeys: String, CodingKey {
        case exists
        case fileName = "file_name"
        case origURL = "orig_url"
        case vttURL = "vtt_url"
        case subURL = "sub_url"
        case dubURL = "dub_url"
        case title
        case coverURL = "cover_url"
        case youtubeURL = "youtube_url"
    }
}

struct PipelineStep: Codable, Identifiable, Equatable {
    var id: Int
    var name: String
    var done: Bool
    var waiting: Bool?
}

struct SuspiciousTermItem: Codable, Equatable, Hashable, Identifiable {
    var term: String
    var category: String?
    var count: Int?
    var example: String?

    var id: String { "\(term)|\(category ?? "")|\(count ?? 0)" }

    enum CodingKeys: String, CodingKey {
        case term
        case category
        case count
        case example
    }

    init(term: String, category: String? = nil, count: Int? = nil, example: String? = nil) {
        self.term = term
        self.category = category
        self.count = count
        self.example = example
    }

    init(from decoder: Decoder) throws {
        if let single = try? decoder.singleValueContainer(),
           let str = try? single.decode(String.self) {
            self.term = str
            self.category = nil
            self.count = nil
            self.example = nil
            return
        }
        let container = try decoder.container(keyedBy: CodingKeys.self)
        self.term = (try? container.decode(String.self, forKey: .term)) ?? ""
        self.category = try? container.decodeIfPresent(String.self, forKey: .category)
        self.count = try? container.decodeIfPresent(Int.self, forKey: .count)
        self.example = try? container.decodeIfPresent(String.self, forKey: .example)
    }
}

struct StageBInfo: Codable, Equatable {
    var steps: [PipelineStep]
    var srcSrtExists: Bool
    var subVideoExists: Bool
    var suspiciousTerms: [SuspiciousTermItem]?

    enum CodingKeys: String, CodingKey {
        case steps
        case srcSrtExists = "src_srt_exists"
        case subVideoExists = "sub_video_exists"
        case suspiciousTerms = "suspicious_terms"
    }
}

struct StageCInfo: Codable, Equatable {
    var steps: [PipelineStep]
    var waitingConfirm: Bool
    var dubVideoExists: Bool
    var speakerReview: SpeakerReviewInfo?

    enum CodingKeys: String, CodingKey {
        case steps
        case waitingConfirm = "waiting_confirm"
        case dubVideoExists = "dub_video_exists"
        case speakerReview = "speaker_review"
    }
}

struct SpeakerReviewInfo: Codable, Equatable {
    var available: Bool
    var speakers: [SpeakerItem]
    var voices: [String: String]?
    var totalLines: Int?

    enum CodingKeys: String, CodingKey {
        case available
        case speakers
        case voices
        case totalLines = "total_lines"
    }

    var sortedVoiceOptions: [VoiceOption] {
        guard let voices else { return [VoiceOption(label: "(跟随默认男/女音色)", voiceID: "")] }
        var list = voices.map { VoiceOption(label: $0.key, voiceID: $0.value) }
        list.sort { a, b in
            if a.voiceID.isEmpty != b.voiceID.isEmpty {
                return a.voiceID.isEmpty
            }
            return a.label < b.label
        }
        return list
    }
}

struct VoiceOption: Identifiable, Hashable {
    var id: String { "\(label)|\(voiceID)" }
    let label: String
    let voiceID: String
}

struct SpeakerItem: Codable, Identifiable, Equatable {
    var id: String { speakerID }
    var speakerID: String
    var count: Int
    var gender: String
    var voice: String
    var sampleText: String?
    var sampleOrigin: String?
    var sampleStart: Double?
    var sampleTimecode: String?
    var clipURL: String?

    enum CodingKeys: String, CodingKey {
        case speakerID = "speaker_id"
        case count
        case gender
        case voice
        case sampleText = "sample_text"
        case sampleOrigin = "sample_origin"
        case sampleStart = "sample_start"
        case sampleTimecode = "sample_timecode"
        case clipURL = "clip_url"
    }
}

struct TaskProgressInfo: Codable, Equatable {
    var running: Bool
    var stopping: Bool?
    var stage: String?
    var stepIndex: Int?
    var totalSteps: Int?
    var stepName: String?
    var subStep: String?
    var dubbingCostEstimate: String?
    var percent: Double?
    var speed: String?
    var eta: String?
    var totalSize: String?
    var elapsed: Int?
    var error: String?
    var toast: String?

    enum CodingKeys: String, CodingKey {
        case running
        case stopping
        case stage
        case stepIndex = "step_index"
        case totalSteps = "total_steps"
        case stepName = "step_name"
        case subStep = "sub_step"
        case dubbingCostEstimate = "dubbing_cost_estimate"
        case percent
        case speed
        case eta
        case totalSize = "total_size"
        case elapsed = "elapsed_sec"
        case error
        case toast
    }

    static let idle = TaskProgressInfo(
        running: false,
        stopping: false,
        stage: nil,
        stepIndex: 0,
        totalSteps: 0,
        stepName: "",
        subStep: "",
        dubbingCostEstimate: nil,
        percent: 0,
        speed: "",
        eta: "",
        totalSize: "",
        elapsed: 0,
        error: nil,
        toast: nil
    )

    var stageDisplayName: String {
        switch stage {
        case "download": return "下载媒体"
        case "subtitle": return "字幕处理"
        case "dubbing": return "配音合成"
        case "one_shot": return "一键全流程"
        case "batch": return "批量队列"
        default: return "空闲"
        }
    }
}

struct EncodingRow: Codable, Identifiable, Equatable {
    var id: String { stage ?? UUID().uuidString }
    var stage: String?
    var codec: String?
    var videoCodec: String?
    var audioCodec: String?
    var resolution: String?
    var size: String?
    var duration: String?

    enum CodingKeys: String, CodingKey {
        case stage = "Stage"
        case codec = "Codec"
        case videoCodec = "VideoCodec"
        case audioCodec = "AudioCodec"
        case resolution = "Resolution"
        case size = "Size"
        case duration = "Duration"
    }
}

struct SpeakerEditDraft: Equatable {
    var speakerID: String
    var gender: String
    var voice: String
}
