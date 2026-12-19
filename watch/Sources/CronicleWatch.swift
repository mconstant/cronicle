import SwiftUI

@main
struct ChronicleWatchApp: App {
    var body: some Scene {
        WindowGroup {
            #if DEBUG
            if ProcessInfo.processInfo.environment["CRONICLE_AMBIENT_CAPTURE_PROOF"] == "1" {
                NavigationStack { AmbientCaptureProof() }
            } else {
                WatchHome()
            }
            #else
            WatchHome()
            #endif
        }
    }
}

private struct WatchHome: View {
    private let defaults: UserDefaults
    private let key = "cronicle.ledger"
    @State private var ledger: WatchLedger?
    @State private var path: [UUID] = []
    @State private var title = ""
    @State private var error = false
    @State private var showingBrief = false
    @State private var showingVoice = false
    @State private var showingFeedback = false
    @State private var revealTimerAfterBrief = false

    init() {
        var defaults = UserDefaults.standard
        #if DEBUG
        if let suite = ProcessInfo.processInfo.environment["CRONICLE_TEST_LEDGER"],
           let testDefaults = UserDefaults(suiteName: "cronicle-test-" + suite) {
            defaults = testDefaults
            if defaults.data(forKey: key) == nil {
                var fixture = WatchLedger()
                if let first = fixture.add("Collect probes"),
                   ProcessInfo.processInfo.environment["CRONICLE_TEST_SECOND_TASK"] == "1" {
                    fixture.add("Check oven")
                    fixture.start(first, at: Date.now.addingTimeInterval(-30))
                }
                defaults.set(try? JSONEncoder().encode(fixture), forKey: key)
                if let note = ProcessInfo.processInfo.environment["CRONICLE_TEST_FEEDBACK"] {
                    defaults.set(note, forKey: "cronicle.watch.feedback")
                }
            }
        }
        #endif
        self.defaults = defaults
        _ledger = State(initialValue: WatchLedger.load(from: defaults, key: key))
    }

    var body: some View {
        NavigationStack(path: $path) {
            if let ledger {
                ScrollViewReader { scroll in
                    List {
                        if let active = ledger.active,
                           let task = ledger.tasks.first(where: { $0.id == active.id }) {
                            Section("Now") {
                                VStack(alignment: .leading, spacing: 5) {
                                    Text(task.title).font(.headline)
                                    Text(active.startedAt, style: .timer)
                                        .monospacedDigit()
                                        .foregroundStyle(.secondary)
                                }
                                .id("running-timer")
                                Button("Stop timer", systemImage: "stop.fill") {
                                    update { $0.stop(at: .now) }
                                }
                                .accessibilityIdentifier("stop-timer")
                                Button("Mark complete", systemImage: "checkmark.circle") {
                                    update { $0.complete(task.id, at: .now) }
                                }
                            }
                        }
                        Section {
                            Button("Voice", systemImage: "waveform") { showingVoice = true }
                                .accessibilityIdentifier("ambient-mode")
                        }
                        QueuedCaptureSection(ledger: ledger, defaults: defaults, retry: retryCapture) {
                            update { $0.pendingCapture = nil }
                        }
                        Section("Tasks") {
                            TextField(
                                "New task",
                                text: $title,
                                prompt: Text("New task").foregroundColor(.primary)
                            )
                                .submitLabel(.done)
                                .onSubmit(addTask)
                            if !title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
                                Button("Add task", systemImage: "plus", action: addTask)
                            }
                            ForEach(ledger.tasks.filter { !$0.done && $0.id != ledger.active?.id }) { task in
                                NavigationLink(value: task.id) {
                                    Text(task.title)
                                }
                                .accessibilityIdentifier("open-task-" + task.title)
                            }
                        }
                        Section {
                            Button("Focus Brief", systemImage: "list.bullet.rectangle") {
                                showingBrief = true
                            }
                            .accessibilityIdentifier("focus-brief")
                            Button("Beta feedback", systemImage: "text.bubble") {
                                showingFeedback = true
                            }
                            .accessibilityIdentifier("watch-feedback")
                        }
                        if ledger.tasks.contains(where: \.done) {
                            Section("Completed") {
                                ForEach(ledger.tasks.filter(\.done)) { task in
                                    Text(task.title)
                                        .accessibilityIdentifier("completed-task-" + task.title)
                                }
                            }
                        }
                    }
                    .navigationTitle("Cronicle")
                    .sheet(isPresented: $showingBrief, onDismiss: {
                        if revealTimerAfterBrief {
                            scroll.scrollTo("running-timer", anchor: .top)
                            revealTimerAfterBrief = false
                        }
                    }) {
                        FocusBriefView(brief: ledger.focusBrief) { id in
                            if update({ $0.start(id, at: .now) }) {
                                revealTimerAfterBrief = true
                                showingBrief = false
                            }
                        }
                    }
                    .sheet(isPresented: $showingVoice) {
                        AmbientSessionView(save: { proposal in
                            update { $0.apply(proposal, at: .now) }
                        }, ledgerRevision: { self.ledger?.revision }, saveDirect: saveDirect)
                        .defaultAppStorage(defaults)
                    }
                    .sheet(isPresented: $showingFeedback) {
                        NavigationStack {
                            WatchFeedbackView()
                                .defaultAppStorage(defaults)
                        }
                    }
                    .navigationDestination(for: UUID.self) { id in taskDetail(id) }
                }
            } else {
                Text("Saved tasks couldn’t be read.")
                    .navigationTitle("Cronicle")
            }
        }
        .onAppear(perform: retryCapture)
        .alert("Couldn’t save changes", isPresented: $error) {
            Button("OK", role: .cancel) {}
        }
    }

    private func taskDetail(_ id: UUID) -> some View {
        List {
            if let task = ledger?.tasks.first(where: { $0.id == id }) {
                Text(task.title).font(.headline)
                if task.seconds > 0 {
                    Text(Duration.seconds(task.seconds).formatted(.units(allowed: [.hours, .minutes, .seconds], width: .abbreviated)))
                        .foregroundStyle(.secondary)
                        .accessibilityIdentifier("task-time-spent")
                }
                if !task.done {
                    Button(ledger?.active == nil ? "Start timer" : "Switch timer", systemImage: "play.fill") {
                        if update({ $0.start(id, at: .now) }) { path.removeAll() }
                    }
                    Button("Mark complete", systemImage: "checkmark.circle") {
                        if update({ $0.complete(id, at: .now) }) { path.removeAll() }
                    }
                }
            }
        }
        .navigationTitle("Task")
    }

    private func addTask() {
        if update({ $0.add(title) }) { title = "" }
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
        else { error = true }
    }

    @discardableResult
    private func update<T>(_ change: (inout WatchLedger) -> T) -> Bool {
        guard let base = ledger else { return false }
        var state = base
        _ = change(&state)
        do {
            try state.persist(to: defaults, key: key, replacing: base)
            ledger = state
            return true
        } catch {
            self.error = true
            return false
        }
    }
}
