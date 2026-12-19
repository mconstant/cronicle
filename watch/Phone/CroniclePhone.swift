import AVFoundation
import SwiftUI

@main
struct CroniclePhoneApp: App {
    var body: some Scene {
        WindowGroup { PhoneHome() }
    }
}

private struct PhoneHome: View {
    @Environment(\.scenePhase) private var scenePhase
    @StateObject private var speech = VoiceCapture()
    @State private var ledger: WatchLedger?
    @State private var capturing = false
    @State private var showingClipTranscription = false
    @State private var ambient = false
    @State private var title = ""
    @State private var saveFailed = false
    private let defaults: UserDefaults
    private let key = "cronicle.ledger"

    init() {
        var storage = UserDefaults.standard
        #if DEBUG
        if let suite = ProcessInfo.processInfo.environment["CRONICLE_TEST_LEDGER"],
           let isolated = UserDefaults(suiteName: "cronicle-phone-test-" + suite) {
            storage = isolated
        }
        #endif
        defaults = storage
        _ledger = State(initialValue: WatchLedger.load(from: storage, key: key))
    }

    var body: some View {
        NavigationStack {
            if let ledger {
                List {
                    Section {
                        Button {
                            openCapture(byVoice: true)
                        } label: {
                            Label("Speak a task", systemImage: "waveform")
                                .font(.headline)
                                .frame(minHeight: 44)
                        }
                        .accessibilityIdentifier("speak-task")
                        if #available(iOS 26.0, *) {
                            Button("Transcribe a clip", systemImage: "waveform.badge.plus") {
                                showingClipTranscription = true
                            }
                            .accessibilityIdentifier("transcribe-clip")
                        }
                    } footer: {
                        Text("Say what you want to do. Review it before saving.")
                    }

                    Section {
                        Button {
                            speech.stop()
                            ambient = true
                        } label: {
                            Label("Ambient Listening", systemImage: "mic")
                                .font(.headline)
                                .frame(minHeight: 44)
                        }
                        .accessibilityIdentifier("ambient-helper")
                    } footer: {
                        Text("Record a session and choose how task changes are saved.")
                    }

                    if let timer = ledger.active,
                       let task = ledger.tasks.first(where: { $0.id == timer.id }) {
                        Section("In progress") {
                            Text(task.title)
                                .font(.headline)
                                .accessibilityIdentifier("running-task")
                            Text(timer.startedAt, style: .timer)
                                .font(.title2.monospacedDigit())
                            Button("Stop timer", systemImage: "stop.circle") {
                                update { $0.stop(at: .now) }
                            }
                            Button("Mark complete", systemImage: "checkmark.circle") {
                                update { $0.complete(task.id, at: .now) }
                            }
                            .accessibilityIdentifier("complete-running")
                        }
                    }

                    QueuedCaptureSection(ledger: ledger, defaults: defaults, retry: retryCapture) {
                        update { $0.pendingCapture = nil }
                    }
                    Section("Up next") {
                        let ready = ledger.tasks.filter { !$0.done && $0.id != ledger.active?.id }
                        if ready.isEmpty {
                            Text("Your list is clear.").foregroundStyle(.secondary)
                        }
                        ForEach(ready) { task in
                            HStack {
                                Text(task.title)
                                Spacer()
                                Button {
                                    update { $0.start(task.id, at: .now) }
                                } label: {
                                    Image(systemName: "play.circle")
                                        .font(.title2)
                                        .frame(minWidth: 44, minHeight: 44)
                                }
                                .buttonStyle(.borderless)
                                .accessibilityLabel(ledger.active == nil ? "Start \(task.title)" : "Switch to \(task.title)")
                                .accessibilityIdentifier("start-" + task.title)
                            }
                            .swipeActions(edge: .trailing, allowsFullSwipe: false) {
                                Button("Complete", systemImage: "checkmark") {
                                    update { $0.complete(task.id, at: .now) }
                                }
                                .tint(.green)
                            }
                        }
                    }

                    if ledger.tasks.contains(where: \.done) {
                        Section("Completed") {
                            ForEach(ledger.tasks.filter(\.done)) { task in
                                Label(task.title, systemImage: "checkmark.circle")
                                    .accessibilityIdentifier("completed-" + task.title)
                            }
                        }
                    }
                }
                .navigationTitle("Today")
                .toolbar {
                    Button("Type a task", systemImage: "plus") {
                        openCapture(byVoice: false)
                    }
                    .accessibilityIdentifier("capture-task")
                }
            } else {
                ContentUnavailableView("Saved tasks couldn’t be read", systemImage: "exclamationmark.circle")
            }
        }
        .sheet(isPresented: $capturing, onDismiss: { speech.stop() }) {
            NavigationStack {
                Form {
                    Section("Task") {
                        TextField("What do you want to do?", text: Binding(
                            get: { title },
                            set: {
                                speech.stop()
                                title = $0
                            }
                        ))
                            .accessibilityIdentifier("task-title")
                        Button(speech.listening ? "Stop listening" : "Speak", systemImage: speech.listening ? "stop.circle" : "mic") {
                            if speech.listening { speech.stop() }
                            else { startListening() }
                        }
                        if let message = speech.message {
                            Text(message).foregroundStyle(.secondary)
                        }
                    }
                }
                .navigationTitle("New task")
                .navigationBarTitleDisplayMode(.inline)
                .toolbar {
                    ToolbarItem(placement: .cancellationAction) {
                        Button("Cancel", action: closeCapture)
                    }
                    ToolbarItem(placement: .confirmationAction) {
                        Button("Save") {
                            if update({ $0.add(title) }) { closeCapture() }
                        }
                        .disabled(title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                        .accessibilityIdentifier("save-task")
                    }
                }
            }
        }
        .sheet(isPresented: $showingClipTranscription) {
            if #available(iOS 26.0, *) {
                ClipTranscriptionView()
            }
        }
        .sheet(isPresented: $ambient) {
            AmbientSessionView(apply: { proposals in
                let appliedAt = Date.now
                return update(reportFailure: false) { ledger in
                    for proposal in proposals {
                        ledger.apply(proposal, at: appliedAt)
                    }
                }
            }, ledgerRevision: { self.ledger?.revision }, saveDirect: saveDirect)
            .defaultAppStorage(defaults)
        }
        .onAppear(perform: retryCapture)
        .onChange(of: scenePhase) { _, phase in
            if phase == .background { speech.stop() }
            if phase == .active { speech.reconcile() }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.interruptionNotification)) { notice in
            if let type = notice.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt,
               type == AVAudioSession.InterruptionType.began.rawValue {
                speech.stop()
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.mediaServicesWereLostNotification)) { _ in
            speech.stop()
        }
        .alert("Couldn’t save changes", isPresented: $saveFailed) {
            Button("OK", role: .cancel) {}
        }
    }

    private func openCapture(byVoice: Bool) {
        title = ""
        speech.message = nil
        capturing = true
        if byVoice { startListening() }
    }

    private func closeCapture() {
        speech.stop()
        capturing = false
    }

    private func startListening() {
        speech.start { transcript in
            if capturing { title = transcript }
        }
    }

    private func saveDirect(_ proposal: AmbientProposal, eventID: String) -> CaptureResult {
        guard var state = ledger else { return .failed }
        let result = state.saveDirect(proposal, eventID: eventID, at: .now, defaults: defaults, key: key)
        if result == .failed && !state.matchesStored(in: defaults, key: key) {
            ledger = WatchLedger.load(from: defaults, key: key)
        } else {
            ledger = state
        }
        return result
    }

    private func retryCapture() {
        guard var state = ledger, state.canReplayCapture(in: defaults) else { return }
        if state.retryCapture(defaults: defaults, key: key) { ledger = state }
        else { saveFailed = true }
    }

    @discardableResult
    private func update<T>(reportFailure: Bool = true, _ change: (inout WatchLedger) -> T) -> Bool {
        guard let base = ledger else { return false }
        var updated = base
        _ = change(&updated)
        do {
            try updated.persist(to: defaults, key: key, replacing: base)
            ledger = updated
            return true
        } catch {
            if reportFailure { saveFailed = true }
            return false
        }
    }
}
