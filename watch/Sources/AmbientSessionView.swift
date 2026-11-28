import AVFoundation
import SwiftUI

struct AmbientSessionView: View {
    let save: (AmbientProposal) -> Bool
    @Environment(\.dismiss) private var dismiss
    @Environment(\.scenePhase) private var scenePhase
    @AppStorage("cronicle.ambient.endpoint") private var endpoint = ""
    @StateObject private var capture = AmbientCapture()
    @State private var code = ""
    @State private var storedCode: String?
    @State private var rememberCode = true
    @State private var batch: [AmbientProposal]?
    @State private var sending: Task<Void, Never>?
    @State private var error: String?

    var body: some View {
        NavigationStack {
            if let batch {
                AmbientReview(proposals: batch, save: save) { dismiss() }
                    .navigationTitle("Review")
                    .alert("Access code wasn’t saved", isPresented: Binding(
                        get: { error != nil },
                        set: { if !$0 { error = nil } }
                    )) { Button("OK", role: .cancel) {} }
            } else {
                List {
                    if let error { Text(error).foregroundStyle(.secondary) }
                    if sending != nil {
                        ProgressView("Finding tasks")
                        Button("Cancel", role: .cancel) { cancelProcessing() }
                    } else {
                        controls
                    }
                }
                .navigationTitle("Ambient Assistant")
            }
        }
        .onAppear { loadSavedCode() }
        .onChange(of: endpoint) { _, _ in
            code = ""
            loadSavedCode()
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active { capture.reconcile() }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.interruptionNotification)) { notice in
            if let type = notice.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt,
               type == AVAudioSession.InterruptionType.began.rawValue, capture.phase == .listening {
                capture.stop()
                error = "The audio session was interrupted."
            }
        }
        .onDisappear {
            cancelProcessing()
            capture.discard()
        }
        #if DEBUG
        .task {
            if let fixture = ProcessInfo.processInfo.environment["CRONICLE_AMBIENT_TEST_BATCH"] {
                batch = try? AmbientBatch.decode(Data(fixture.utf8))
            }
        }
        #endif
    }

    @ViewBuilder
    private var controls: some View {
        switch capture.phase {
        case .idle, .failed:
            if case .failed(let reason) = capture.phase { Text(reason) }
            Button("Start listening", systemImage: "mic") {
                error = nil
                capture.start()
            }
            .accessibilityIdentifier("ambient-start")
            Text("Watch microphone · up to 5 min")
                .font(.caption2)
        case .requestingPermission:
            ProgressView("Waiting for microphone")
            Button("Cancel", role: .cancel) { capture.stop() }
        case .listening:
            Label("Listening on Watch", systemImage: "waveform")
                .accessibilityIdentifier("ambient-listening")
            if let startedAt = capture.startedAt {
                Text(startedAt, style: .timer)
                    .monospacedDigit()
                    .accessibilityLabel("Recording time")
            }
            Button("Stop listening", systemImage: "stop.fill") { capture.stop() }
        case .recorded:
            Label("Recording ready", systemImage: "mic.slash")
            Section("Process recording") {
                TextField("HTTPS service URL", text: $endpoint)
                if storedCode != nil {
                    Button("Forget saved code", role: .destructive) {
                        if let address = AmbientProcessor.destination(endpoint) {
                            AmbientCredentials.remove(for: address)
                            loadSavedCode()
                        }
                    }
                } else {
                    SecureField("Access code", text: $code)
                    Toggle("Remember code", isOn: $rememberCode)
                }
                if let host = AmbientProcessor.destination(endpoint)?.host {
                    Text("Send this clip to \(host) for task suggestions.")
                        .font(.caption2)
                }
                Button("Send for review", systemImage: "arrow.up.circle", action: process)
                Button("Discard recording", role: .destructive) { capture.discard() }
            }
        }
    }

    private func loadSavedCode() {
        storedCode = AmbientProcessor.destination(endpoint).flatMap { AmbientCredentials.read(for: $0) }
    }

    private func process() {
        guard sending == nil, let file = capture.recordedFile else { return }
        guard let url = AmbientProcessor.destination(endpoint) else {
            error = AmbientProcessorError.invalidURL.localizedDescription
            return
        }
        let token = storedCode ?? code
        let shouldRemember = storedCode == nil && rememberCode
        error = nil
        sending = Task { @MainActor in
            do {
                let proposals = try await AmbientProcessor.propose(file: file, endpoint: url, token: token)
                guard !Task.isCancelled else { return }
                let rememberFailed = shouldRemember && !AmbientCredentials.save(token, for: url)
                code = ""
                capture.discard()
                if rememberFailed {
                    error = "The Watch couldn’t remember the access code."
                }
                batch = proposals
            } catch {
                guard !Task.isCancelled else { return }
                self.error = error.localizedDescription
            }
            sending = nil
        }
    }

    private func cancelProcessing() {
        sending?.cancel()
        sending = nil
    }
}
