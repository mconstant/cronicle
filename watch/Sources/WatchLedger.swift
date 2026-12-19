import Foundation

struct WatchTask: Codable, Equatable, Identifiable {
    let id: UUID
    let title: String
    var done = false
    var seconds: TimeInterval = 0
}

struct WatchLedger: Codable, Equatable {
    struct Tracking: Codable, Equatable {
        let id: UUID
        let startedAt: Date
    }

    var pendingCapture: QueuedTaskUpdate?
    var captureReceipts: [String: AmbientProposal]?
    private(set) var revision: UUID?
    var tasks: [WatchTask] = []
    private(set) var active: Tracking?

    static func load(from defaults: UserDefaults, key: String) -> Self? {
        guard let data = defaults.data(forKey: key) else { return Self() }
        return try? JSONDecoder().decode(Self.self, from: data)
    }

    // All native ledger writes run synchronously on the app's main actor.
    func matchesStored(in defaults: UserDefaults, key: String) -> Bool {
        Self.load(from: defaults, key: key) == self
    }

    mutating func persist(to defaults: UserDefaults, key: String, replacing base: WatchLedger,
                          revision nextRevision: UUID = UUID()) throws {
        guard base.matchesStored(in: defaults, key: key) else { throw CocoaError(.fileWriteUnknown) }
        var next = self
        next.revision = nextRevision
        let data = try JSONEncoder().encode(next)
        defaults.set(data, forKey: key)
        guard defaults.synchronize(), next.matchesStored(in: defaults, key: key) else {
            throw CocoaError(.fileWriteUnknown)
        }
        self = next
    }

    @discardableResult
    mutating func add(_ input: String) -> UUID? {
        let title = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !title.isEmpty else { return nil }
        if let match = tasks.first(where: { !$0.done && $0.title.caseInsensitiveCompare(title) == .orderedSame }) {
            return match.id
        }
        let item = WatchTask(id: UUID(), title: title)
        tasks.append(item)
        return item.id
    }

    mutating func start(_ id: UUID, at date: Date) {
        guard active?.id != id, tasks.contains(where: { $0.id == id && !$0.done }) else { return }
        stop(at: date)
        active = Tracking(id: id, startedAt: date)
    }

    mutating func stop(at date: Date) {
        guard let active else { return }
        if let index = tasks.firstIndex(where: { $0.id == active.id }) {
            tasks[index].seconds += max(0, date.timeIntervalSince(active.startedAt))
        }
        self.active = nil
    }

    mutating func complete(_ id: UUID, at date: Date) {
        if active?.id == id { stop(at: date) }
        if let index = tasks.firstIndex(where: { $0.id == id }) { tasks[index].done = true }
    }
}

struct FocusBrief {
    let running: WatchTask?
    let next: WatchTask?
    let completed: Int
    let open: Int
    let startedAt: Date?
    let trackedSeconds: TimeInterval

    var spoken: String {
        let current = running.map { "The timer is running for \($0.title)." } ?? "No timer is running."
        let upcoming = next.map { "Next is \($0.title)." } ?? "No tasks are queued."
        let finished = completed == 1 ? "1 task complete." : "\(completed) tasks complete."
        let tracked = Duration.seconds(trackedSeconds)
            .formatted(.units(allowed: [.hours, .minutes, .seconds], width: .wide))
        return [current, upcoming, finished, "Recorded time is \(tracked)."].joined(separator: " ")
    }
}

extension WatchLedger {
    var focusBrief: FocusBrief {
        FocusBrief(
            running: tasks.first { $0.id == active?.id },
            next: tasks.first { !$0.done && $0.id != active?.id },
            completed: tasks.filter(\.done).count,
            open: tasks.filter { !$0.done }.count,
            startedAt: active?.startedAt,
            trackedSeconds: tasks.reduce(0) { $0 + $1.seconds }
        )
    }
}
