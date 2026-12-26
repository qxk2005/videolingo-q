import SwiftUI

struct StageDubbingView: View {
    @Environment(RelayClient.self) private var client
    @State private var drafts: [String: SpeakerEditDraft] = [:]
    @State private var showDeleteConfirm = false

    var body: some View {
        let stageC = client.snapshot.stageC
        let busy = client.snapshot.task.running || !client.macOnline

        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text("Stage C · 多角色配音与音色确认")
                    .font(.headline)
                Spacer()
                if stageC.waitingConfirm {
                    Text("待确认")
                        .font(.caption2.weight(.bold))
                        .padding(.horizontal, 8)
                        .padding(.vertical, 3)
                        .background(Color.orange.opacity(0.2), in: Capsule())
                        .foregroundStyle(.orange)
                }
            }

            VStack(spacing: 8) {
                ForEach(stageC.steps) { step in
                    HStack(spacing: 10) {
                        if step.waiting == true {
                            Image(systemName: "pause.circle.fill")
                                .foregroundStyle(.orange)
                        } else {
                            Image(systemName: step.done ? "checkmark.circle.fill" : "circle")
                                .foregroundStyle(step.done ? .green : .secondary)
                        }
                        Text(step.name)
                            .font(.subheadline)
                        Spacer()
                    }
                    .padding(.vertical, 2)
                }
            }

            if let cost = client.snapshot.task.dubbingCostEstimate, !cost.isEmpty {
                Text(cost)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .padding(10)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(Color.blue.opacity(0.08), in: RoundedRectangle(cornerRadius: 10, style: .continuous))
            }

            if let review = stageC.speakerReview, review.available, !review.speakers.isEmpty {
                Divider()
                Text("说话人音色设置（共 \(review.speakers.count) 位）")
                    .font(.subheadline.weight(.semibold))

                let voiceOptions = review.sortedVoiceOptions
                ForEach(review.speakers) { spk in
                    speakerCard(spk, voiceOptions: voiceOptions)
                }

                HStack(spacing: 10) {
                    Button {
                        Task { await saveSpeakers(andContinue: false) }
                    } label: {
                        Label("仅保存音色", systemImage: "square.and.arrow.down")
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered)
                    .disabled(busy)

                    Button {
                        Task { await saveSpeakers(andContinue: true) }
                    } label: {
                        Label("确认并继续配音", systemImage: "play.fill")
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.borderedProminent)
                    .tint(stageC.waitingConfirm ? .orange : .blue)
                    .disabled(busy)
                }
            }

            VStack(spacing: 10) {
                Button {
                    Task {
                        await client.sendCommand(.startDubbing, payload: ["force_continue": .bool(false)])
                    }
                } label: {
                    Label("启动配音流水线", systemImage: "waveform.and.mic")
                        .frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent)
                .disabled(busy || !client.snapshot.stageB.srcSrtExists)

                if stageC.dubVideoExists || stageC.speakerReview?.available == true {
                    Button(role: .destructive) {
                        showDeleteConfirm = true
                    } label: {
                        Label("删除配音产物重做", systemImage: "trash")
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.bordered)
                    .controlSize(.small)
                    .disabled(busy)
                }
            }
        }
        .padding(14)
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 16, style: .continuous))
        .onAppear(perform: syncDraftsFromSnapshot)
        .onChange(of: client.snapshot.stageC.speakerReview?.speakers) { _, _ in
            syncDraftsFromSnapshot()
        }
        .confirmationDialog("删除配音产物？", isPresented: $showDeleteConfirm, titleVisibility: .visible) {
            Button("确认删除", role: .destructive) {
                Task { await client.sendCommand(.deleteDubbing) }
            }
            Button("取消", role: .cancel) {}
        }
    }

    private func speakerCard(_ spk: SpeakerItem, voiceOptions: [VoiceOption]) -> some View {
        let draftBinding = Binding<SpeakerEditDraft>(
            get: {
                drafts[spk.speakerID] ?? SpeakerEditDraft(speakerID: spk.speakerID, gender: spk.gender, voice: spk.voice)
            },
            set: { drafts[spk.speakerID] = $0 }
        )
        let isPlayingThis = client.audioPlayer.playingSpeakerID == spk.speakerID && client.audioPlayer.isPlaying
        let isLoadingThis = client.loadingSpeakerClipID == spk.speakerID

        return VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text(spk.speakerID)
                    .font(.subheadline.weight(.bold))
                Text("\(spk.count) 句")
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                if let tc = spk.sampleTimecode, !tc.isEmpty {
                    Text(tc)
                        .font(.caption2.monospacedDigit())
                        .foregroundStyle(.secondary)
                }
                Spacer()
                if spk.clipURL != nil {
                    Button {
                        Task { await client.fetchAndPlaySpeakerClip(speakerID: spk.speakerID) }
                    } label: {
                        if isLoadingThis {
                            ProgressView().controlSize(.mini)
                        } else {
                            Label(isPlayingThis ? "停止" : "试听", systemImage: isPlayingThis ? "stop.fill" : "play.circle.fill")
                                .font(.caption.weight(.semibold))
                        }
                    }
                    .buttonStyle(.bordered)
                    .controlSize(.mini)
                }
            }

            if let text = spk.sampleText, !text.isEmpty {
                Text(text)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(2)
            }

            HStack(spacing: 10) {
                Picker("性别", selection: Binding(
                    get: { draftBinding.wrappedValue.gender },
                    set: { draftBinding.wrappedValue.gender = $0 }
                )) {
                    Text("男").tag("male")
                    Text("女").tag("female")
                }
                .pickerStyle(.segmented)
                .frame(width: 110)

                Picker("音色", selection: Binding(
                    get: { draftBinding.wrappedValue.voice },
                    set: { draftBinding.wrappedValue.voice = $0 }
                )) {
                    ForEach(voiceOptions) { opt in
                        Text(opt.label).tag(opt.voiceID)
                    }
                }
                .pickerStyle(.menu)
                .frame(maxWidth: .infinity, alignment: .trailing)
            }
        }
        .padding(10)
        .background(Color(.tertiarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 12, style: .continuous))
    }

    private func syncDraftsFromSnapshot() {
        guard let speakers = client.snapshot.stageC.speakerReview?.speakers else { return }
        for spk in speakers where drafts[spk.speakerID] == nil {
            drafts[spk.speakerID] = SpeakerEditDraft(speakerID: spk.speakerID, gender: spk.gender, voice: spk.voice)
        }
    }

    private func saveSpeakers(andContinue: Bool) async {
        guard let speakers = client.snapshot.stageC.speakerReview?.speakers else { return }
        let items: [JSONValue] = speakers.map { spk in
            let d = drafts[spk.speakerID] ?? SpeakerEditDraft(speakerID: spk.speakerID, gender: spk.gender, voice: spk.voice)
            return .object([
                "speaker_id": .string(d.speakerID),
                "gender": .string(d.gender),
                "voice": .string(d.voice),
            ])
        }
        await client.sendCommand(
            .saveSpeakers,
            payload: [
                "speakers": .array(items),
                "and_continue": .bool(andContinue),
            ]
        )
    }
}
