import AVFoundation
import SwiftUI

struct AmbientSessionView: View {
    let apply: ([AmbientProposal]) -> Bool

    let ledgerRevision: () -> UUID?
    let saveDirect: (AmbientProposal, String) -> CaptureResult
    @State private var startingRevision: UUID?
    @State private var reviewRevision: UUID?
    @AppStorage(CapturePolicy.key) private var capturePolicy: CapturePolicy = .auto
    @AppStorage(CapturePolicy.generationKey) private var policyGeneration = ""
    @State private var grant = CaptureGrant()
    @State private var outcome: String?
    @Environment(\.dismiss) private var dismiss
    @Environment(\.scenePhase) private var scenePhase
    @StateObject private var capture = AmbientCapture()
    @State private var endpoint = ""
    @State private var token = ""
    @State private var proposals: [AmbientProposal]?
    @State private var sending: Task<Void, Never>?
    @State private var error: String?
    @State private var settingsStatus: String?

    var body: some View {
        NavigationStack {
            Group {
                if let outcome {
                    Text(outcome)
                } else if let proposals {
                    AmbientReview(proposals: proposals) { selected in
                        guard grant.permitsReview(in: capturePolicy, generation: policyGeneration),
                              reviewRevision == ledgerRevision(), AmbientProposal.validSelection(selected) else { return false }
                        return apply(selected)
                    }
                } else {
                    Form {
                        Section {
                            sessionControls
                            policyPicker
                            if let error { Text(error).foregroundStyle(.secondary) }
                        }
                        if sending == nil && (capture.phase == .idle || capture.phase == .recorded) {
                            settings
                        }
                    }
                    .navigationTitle("Ambient Listening")
                }
            }
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button(outcome == nil ? "Cancel" : "Done") { dismiss() }
                }
            }
        }
        .onAppear(perform: loadCredentials)
        .onChange(of: scenePhase) { _, phase in
            if phase == .background { capture.stop() }
            if phase == .active { capture.reconcile() }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.interruptionNotification)) { notice in
            if let type = notice.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt,
               type == AVAudioSession.InterruptionType.began.rawValue,
               capture.phase == .listening || capture.phase == .requestingPermission {
                capture.stop()
                error = "The audio session was interrupted."
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.mediaServicesWereLostNotification)) { _ in
            capture.stop()
        }
        .onDisappear {
            cancelProcessing()
            capture.discard()
        }
    }

    @ViewBuilder
    private var sessionControls: some View {
        if sending != nil {
            ProgressView("Finding tasks…")
            Button("Cancel upload", action: cancelProcessing)
        } else {
            switch capture.phase {
            case .idle, .failed:
                Label("Microphone off", systemImage: "mic.slash")
                if case .failed(let reason) = capture.phase {
                    Text(reason).foregroundStyle(.secondary)
                }
                Text("Record for up to five minutes while Cronicle is open.")
                    .foregroundStyle(.secondary)
                Button("Start recording", systemImage: "mic") {
                    error = nil
                    startingRevision = ledgerRevision()
                    grant.start(in: capturePolicy, generation: policyGeneration)
                    capture.start()
                }
                .disabled(scenePhase != .active)
                .accessibilityIdentifier("ambient-start")
            case .requestingPermission:
                ProgressView("Opening microphone…")
                Button("Stop recording") { capture.stop() }
            case .listening:
                Label("Listening…", systemImage: "waveform").foregroundStyle(.red)
                if let startedAt = capture.startedAt {
                    Text(startedAt, style: .timer)
                        .monospacedDigit()
                        .accessibilityLabel("Recording time")
                }
                Button("Stop recording", systemImage: "stop.circle") { capture.stop() }
                    .accessibilityIdentifier("ambient-stop")
                discardButton
            case .recorded:
                Label("Recording ready · microphone off", systemImage: "mic.slash")
                if let host = AmbientProcessor.destination(endpoint)?.host {
                    Text("Send this recording to \(host) for task suggestions.")
                        .foregroundStyle(.secondary)
                }
                Button("Send clip", systemImage: "arrow.up.circle", action: process)
                    .accessibilityIdentifier("ambient-send")
                discardButton
            }
        }
    }

    private var discardButton: some View {
        Button("Discard recording", role: .destructive) {
            capture.discard()
            error = nil
        }
    }

    private var settings: some View {
        Section("Processing gateway") {
            TextField("HTTPS service URL", text: Binding(
                get: { endpoint },
                set: { address in
                    if endpoint != address {
                        endpoint = address
                        token = ""
                    }
                }
            ))
                .keyboardType(.URL)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
            SecureField("Access token", text: $token)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
            Button("Save gateway settings", action: saveCredentials)
            if let settingsStatus { Text(settingsStatus).foregroundStyle(.secondary) }
        }
        .onChange(of: endpoint) { _, _ in settingsStatus = nil }
        .onChange(of: token) { _, _ in settingsStatus = nil }
    }

    private func loadCredentials() {
        do {
            if let credentials = try AmbientCredentials.read() {
                endpoint = credentials.endpoint
                token = credentials.token
            }
        } catch {
            settingsStatus = "Couldn’t read gateway settings from Keychain."
        }
    }

    private func saveCredentials() {
        guard let url = AmbientProcessor.destination(endpoint) else {
            settingsStatus = AmbientProcessorError.invalidURL.localizedDescription
            return
        }
        guard AmbientProcessor.validToken(token) else {
            settingsStatus = AmbientProcessorError.invalidToken.localizedDescription
            return
        }
        do {
            try AmbientCredentials(endpoint: url.absoluteString, token: token).save()
            settingsStatus = "Gateway settings saved."
        } catch {
            settingsStatus = "Couldn’t save gateway settings to Keychain."
        }
    }

    private var policyPicker: some View {
        CapturePolicyPicker(policy: Binding(get: { capturePolicy }, set: { selected in
            if selected != capturePolicy { policyGeneration = UUID().uuidString }
            grant.restrict(to: selected, generation: policyGeneration)
            capturePolicy = selected
        }))
    }

    private func receive(_ response: AmbientBatch, file: URL) -> Bool {
        switch grant.receive(response, current: capturePolicy, generation: policyGeneration,
                             baseMatches: startingRevision == ledgerRevision(),
                             eventID: file.lastPathComponent, save: saveDirect) {
        case .finished(let message):
            outcome = message
        case .review(let items):
            reviewRevision = ledgerRevision()
            proposals = items
        case .retry:
            error = "Couldn’t queue this update. Your recording is ready to retry."
            return false
        }
        return true
    }

    private func process() {
        guard sending == nil, let file = capture.recordedFile else { return }
        #if DEBUG
        if ProcessInfo.processInfo.environment["CRONICLE_TEST_AUDIO"] != nil,
           let url = AmbientProcessor.destination("https://cronicle-test.invalid/ambient") {
            send(file, to: url, token: "simulator-access")
            return
        }
        #endif
        guard let url = AmbientProcessor.destination(endpoint) else {
            error = AmbientProcessorError.invalidURL.localizedDescription
            return
        }
        guard AmbientProcessor.validToken(token) else {
            error = AmbientProcessorError.invalidToken.localizedDescription
            return
        }
        send(file, to: url, token: token)
    }

    private func send(_ file: URL, to url: URL, token: String) {
        error = nil
        sending = Task { @MainActor in
            do {
                let result = try await AmbientProcessor.propose(file: file, endpoint: url, token: token)
                guard !Task.isCancelled else { return }
                if receive(result, file: file) { capture.discard() }
            } catch {
                guard !Task.isCancelled else { return }
                self.error = (error as? AmbientProcessorError)?.localizedDescription
                    ?? "Couldn’t send the recording. Try again."
            }
            sending = nil
        }
    }

    private func cancelProcessing() {
        sending?.cancel()
        sending = nil
    }
}

private struct AmbientReview: View {
    let proposals: [AmbientProposal]
    let apply: ([AmbientProposal]) -> Bool

    @Environment(\.dismiss) private var dismiss
    @State private var accepted: Set<Int> = []
    @State private var edits: [Int: AmbientProposal] = [:]
    @State private var saveFailed = false

    var body: some View {
        Form {
            if proposals.isEmpty {
                Text("No task changes found.")
                Button("Done") { dismiss() }
            } else {
                Section {
                    ForEach(proposals.indices, id: \.self) { index in
                        let proposal = edits[index] ?? proposals[index]
                        Toggle(isOn: Binding(
                            get: { accepted.contains(index) },
                            set: { included in
                                if included { accepted.insert(index) }
                                else { accepted.remove(index) }
                            }
                        )) {
                            VStack(alignment: .leading) {
                                Text(proposal.title)
                                Text(proposal.action.label).font(.caption).foregroundStyle(.secondary)
                            }
                        }
                        .accessibilityIdentifier("ambient-proposal-\(index)")
                        NavigationLink {
                            AmbientProposalEditor(proposal: proposal) { corrected in
                                edits[index] = corrected
                                accepted.remove(index)
                            }
                        } label: {
                            Label("Edit proposal", systemImage: "pencil")
                        }
                        .accessibilityLabel("Edit " + proposal.title)
                        .accessibilityIdentifier("edit-proposal-\(index)")
                    }
                } footer: {
                    Text("Edit any proposal, then select the changes to apply. Select each task title once.")
                }
                Button("Apply selected changes") {
                    let selection = proposals.indices.filter { accepted.contains($0) }.map { edits[$0] ?? proposals[$0] }
                    if apply(selection) { dismiss() }
                    else { saveFailed = true }
                }
                .disabled(accepted.isEmpty)
                .accessibilityIdentifier("ambient-apply")
            }
        }
        .navigationTitle("Review proposals")
        .alert("Couldn’t save changes", isPresented: $saveFailed) {
            Button("OK", role: .cancel) {}
        } message: {
            Text("Check for duplicate titles. If the ledger or capture policy changed, close review and record again.")
        }
    }
}
