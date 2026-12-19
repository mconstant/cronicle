import AVFoundation
import SwiftUI
import WatchKit

struct AmbientSessionView: View {
    let save: (AmbientProposal) -> Bool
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
    @AppStorage("cronicle.ambient.endpoint") private var endpoint = ""
    @AppStorage("cronicle.watch.modeGesture") private var modeGesture = false
    @StateObject private var capture = AmbientCapture()
    @State private var mode = 0.0
    @FocusState private var modeFocused: Bool
    @GestureState private var holdingMic = false
    @State private var code = ""
    @State private var storedCode: String?
    @State private var manualClipSetup = false
    @State private var rememberCode = true
    @State private var batch: [AmbientProposal]?
    @State private var sending: Task<Void, Never>?
    @State private var error: String?

    var body: some View {
        NavigationStack {
            if let outcome {
                VStack {
                    Text(outcome)
                    if let error { Text(error) }
                    Button("Done") { dismiss() }
                }
            } else if let batch {
                AmbientReview(proposals: batch, save: { selected in
                    guard grant.permitsReview(in: capturePolicy, generation: policyGeneration),
                          reviewRevision == ledgerRevision(), AmbientProposal.validSelection([selected]),
                          save(selected) else { return false }
                    reviewRevision = ledgerRevision()
                    return true
                }) { dismiss() }
                    .navigationTitle("Review")
                    .alert("Access code wasn’t saved", isPresented: Binding(
                        get: { error != nil },
                        set: { if !$0 { error = nil } }
                    )) { Button("OK", role: .cancel) {} }
            } else if capture.phase == .recorded || sending != nil {
                List {
                    if let error { Text(error).foregroundStyle(.secondary) }
                    if sending != nil {
                        ProgressView("Finding tasks")
                        Button("Cancel", role: .cancel) { cancelProcessing() }
                    } else {
                        clipControls
                    }
                    policyPicker
                }
                .navigationTitle("Voice")
            } else {
                ScrollView {
                    VStack(spacing: 8) {
                        modeSelector
                        Label(micStatus, systemImage: capture.phase == .listening ? "waveform" : "mic.slash")
                            .font(.caption.weight(.semibold))
                            .foregroundStyle(capture.phase == .listening ? Color.red : Color.secondary)
                        if let startedAt = capture.startedAt {
                            Text(startedAt, style: .timer)
                                .monospacedDigit()
                                .accessibilityLabel("Recording time")
                        }
                        if let error { Text(error).font(.footnote) }
                        if case .failed(let reason) = capture.phase { Text(reason).font(.footnote) }
                        if isAmbient {
                            Button(ambientButton, systemImage: canChangeMode ? "mic" : "stop.fill") {
                                toggleRecording(limit: 300)
                            }
                            .tint(capture.phase == .listening ? .red : .accentColor)
                            .buttonStyle(.borderedProminent)
                            .accessibilityIdentifier("ambient-start")
                        } else {
                            talkButton
                        }
                        policyPicker
                        if canChangeMode {
                            Text(isAmbient ? "Up to 5 minutes" : "Release to stop · up to 30 seconds")
                                .font(.caption2)
                                .foregroundStyle(.secondary)
                            connectionLink
                                .accessibilityIdentifier("ambient-connect-openai")
                            NavigationLink {
                                Form {
                                    Toggle("Double-pinch switches mode", isOn: $modeGesture)
                                }
                                .navigationTitle("Voice settings")
                            } label: {
                                Label("Voice settings", systemImage: "gearshape")
                                    .font(.caption2)
                            }
                        }
                    }
                    .padding(.horizontal, 2)
                }
                .navigationTitle("Voice")
                .defaultFocus($modeFocused, true)
            }
        }
        .onAppear { loadSavedCode() }
        .onChange(of: endpoint) { _, _ in
            code = ""
            loadSavedCode()
        }
        .onChange(of: scenePhase) { _, phase in
            if phase == .active {
                capture.reconcile()
            } else if !isAmbient {
                capture.stop()
            }
        }
        .onChange(of: capture.phase) { previous, current in
            if current == .listening {
                WKInterfaceDevice.current().play(.start)
            } else if previous == .listening {
                WKInterfaceDevice.current().play(.stop)
            }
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
            if capture.phase == .listening { WKInterfaceDevice.current().play(.stop) }
            cancelProcessing()
            capture.discard()
        }
    }

    private var connectionLink: some View {
        NavigationLink {
            AmbientConnectionView(endpoint: endpoint) { url in
                if let url { endpoint = url.absoluteString }
                code = ""
                loadSavedCode()
            }
        } label: {
            Label(storedCode == nil ? "Connect voice" : "Manage connection", systemImage: "link")
        }
    }

    private var isAmbient: Bool { mode == 1 }

    private var canChangeMode: Bool {
        switch capture.phase {
        case .idle, .failed: true
        default: false
        }
    }

    private var micStatus: String {
        switch capture.phase {
        case .listening: isAmbient ? "Ambient · listening" : "Push-to-Talk · recording"
        case .requestingPermission: "Opening microphone…"
        default: "Mic off"
        }
    }

    private var ambientButton: String {
        switch capture.phase {
        case .listening: "Stop Ambient"
        case .requestingPermission: "Cancel"
        default: "Start Ambient"
        }
    }

    private var modeSelector: some View {
        let button = Button(isAmbient ? "Ambient" : "Push-to-Talk") {
            guard canChangeMode else { return }
            mode = isAmbient ? 0 : 1
            WKInterfaceDevice.current().play(.click)
        }
        .accessibilityIdentifier("voice-mode-selector")
        .accessibilityHint("Turn the Crown or tap to switch voice mode.")
        .disabled(!canChangeMode)

        return Group {
            if #available(watchOS 11, *) {
                button.handGestureShortcut(.primaryAction, isEnabled: modeGesture && canChangeMode)
            } else {
                button
            }
        }
        .focusable()
        .focused($modeFocused)
        .digitalCrownRotation(
            Binding(get: { mode }, set: { if canChangeMode { mode = $0 } }),
            from: 0, through: 1, by: 1, sensitivity: .low,
            isContinuous: false, isHapticFeedbackEnabled: canChangeMode
        )
    }

    private var talkButton: some View {
        Label("Hold to Talk", systemImage: "mic.fill")
            .font(.headline)
            .multilineTextAlignment(.center)
            .frame(maxWidth: .infinity, minHeight: 51)
            .background(capture.phase == .listening ? Color.red : Color.accentColor, in: Capsule())
            .foregroundStyle(.black)
            .contentShape(Capsule())
            .gesture(
                DragGesture(minimumDistance: 0)
                    .updating($holdingMic) { _, holding, _ in holding = true }
            )
            .onChange(of: holdingMic) { _, held in
                if held {
                    if canChangeMode { startRecording(limit: 30) }
                } else {
                    capture.stop()
                }
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("Hold to Talk")
            .accessibilityHint("Activate to start or stop a short recording.")
            .accessibilityAddTraits(.isButton)
            .accessibilityAction { toggleRecording(limit: 30) }
            .accessibilityIdentifier("hold-to-talk")
    }

    private func startRecording(limit: TimeInterval) {
        error = nil
        startingRevision = ledgerRevision()
        grant.start(in: capturePolicy, generation: policyGeneration)
        capture.start(limit: limit)
    }

    private func toggleRecording(limit: TimeInterval) {
        if canChangeMode { startRecording(limit: limit) }
        else { capture.stop() }
    }

    @ViewBuilder
    private var clipControls: some View {
        Label("Clip ready · mic off", systemImage: "mic.slash")
        Section("Process recording") {
            connectionLink
            Button(manualClipSetup ? "Hide manual setup" : "Enter details manually") {
                manualClipSetup.toggle()
            }
            if manualClipSetup {
                TextField("HTTPS service URL", text: $endpoint)
                if storedCode == nil {
                    SecureField("Access code", text: $code)
                    Toggle("Remember code", isOn: $rememberCode)
                }
            }
            if let host = AmbientProcessor.destination(endpoint)?.host {
                Text("Send this clip to \(host) for task suggestions.")
                    .font(.caption2)
            }
            Button("Send clip", systemImage: "arrow.up.circle", action: process)
            Button("Discard recording", role: .destructive) { capture.discard() }
        }
    }

    private func loadSavedCode() {
        storedCode = AmbientProcessor.destination(endpoint).flatMap { AmbientCredentials.read(for: $0) }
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
            batch = items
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
            send(file: file, to: url, token: "simulator-access", shouldRemember: false)
            return
        }
        #endif
        guard let url = AmbientProcessor.destination(endpoint) else {
            error = AmbientProcessorError.invalidURL.localizedDescription
            return
        }
        send(file: file, to: url, token: storedCode ?? code, shouldRemember: storedCode == nil && rememberCode)
    }

    private func send(file: URL, to url: URL, token: String, shouldRemember: Bool) {
        error = nil
        sending = Task { @MainActor in
            do {
                let proposals = try await AmbientProcessor.propose(file: file, endpoint: url, token: token)
                guard !Task.isCancelled else { return }
                let rememberFailed = shouldRemember && !AmbientCredentials.save(token, for: url)
                code = ""
                if receive(proposals, file: file) { capture.discard() }
                if rememberFailed && error == nil {
                    error = "The Watch couldn’t remember the access code."
                }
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
