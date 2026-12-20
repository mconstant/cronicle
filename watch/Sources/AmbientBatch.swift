import Foundation

struct AmbientProposal: Codable, Equatable {
    enum Action: String, Codable {
        case add
        case complete

        var label: String { self == .add ? "Add task" : "Complete task" }
    }

    let action: Action
    let title: String

    static func corrected(action: Action, title input: String) -> Self? {
        guard input.unicodeScalars.allSatisfy({ !CharacterSet.controlCharacters.contains($0) }) else { return nil }
        let title = input.split(whereSeparator: \.isWhitespace).joined(separator: " ")
        guard !title.isEmpty, title.count <= 100 else { return nil }
        return Self(action: action, title: title)
    }

    static func validSelection(_ items: [Self]) -> Bool {
        guard (1...12).contains(items.count) else { return false }
        var titles: [String] = []
        for item in items {
            guard Self.corrected(action: item.action, title: item.title) == item,
                  !titles.contains(where: { $0.caseInsensitiveCompare(item.title) == .orderedSame }) else { return false }
            titles.append(item.title)
        }
        return true
    }
}

struct AmbientBatch: Decodable {
    enum InvalidResponse: Error { case invalid }

    let schema_version: Int
    let proposals: [AmbientProposal]

    let capture_evidence: String?

    var directTask: AmbientProposal? {
        guard schema_version == 2, capture_evidence == "direct_task", proposals.count == 1 else { return nil }
        return proposals.first
    }

    static func decode(_ data: Data) throws -> Self {
        guard data.count <= 16_384 else { throw InvalidResponse.invalid }
        let batch = try JSONDecoder().decode(Self.self, from: data)
        guard [1, 2].contains(batch.schema_version), batch.proposals.count <= 12 else {
            throw InvalidResponse.invalid
        }
        var result: [AmbientProposal] = []
        for proposal in batch.proposals {
            let title = proposal.title.split(whereSeparator: \.isWhitespace).joined(separator: " ")
            guard !title.isEmpty, title.count <= 100,
                  title.unicodeScalars.allSatisfy({ !CharacterSet.controlCharacters.contains($0) }) else {
                throw InvalidResponse.invalid
            }
            if let index = result.firstIndex(where: { $0.title.caseInsensitiveCompare(title) == .orderedSame }) {
                result[index] = AmbientProposal(action: proposal.action, title: result[index].title)
            } else {
                result.append(AmbientProposal(action: proposal.action, title: title))
            }
        }
        // Duplicate or conflicting proposals cannot become direct evidence during normalization.
        let evidence = batch.proposals.count == 1 && batch.proposals == result ? batch.capture_evidence : nil
        return Self(schema_version: batch.schema_version, proposals: result, capture_evidence: evidence)
    }
}

extension WatchLedger {
    mutating func apply(_ proposal: AmbientProposal, at date: Date) {
        switch proposal.action {
        case .add:
            add(proposal.title)
        case .complete:
            let matches = tasks.filter { $0.title.caseInsensitiveCompare(proposal.title) == .orderedSame }
            if let open = matches.first(where: { !$0.done }) {
                complete(open.id, at: date)
            } else if matches.isEmpty, let id = add(proposal.title) {
                complete(id, at: date)
            }
        }
    }
}

enum CapturePolicy: String, CaseIterable {
    case auto = "AUTO"
    case review = "REVIEW"
    case paused = "PAUSED"

    static let key = "cronicle.ambient.capturePolicy"
    static let generationKey = "cronicle.ambient.policyGeneration"
    static func current(in defaults: UserDefaults) -> Self {
        guard let raw = defaults.string(forKey: key) else { return .auto }
        return Self(rawValue: raw) ?? .paused
    }
    static func generation(in defaults: UserDefaults) -> String {
        defaults.string(forKey: generationKey) ?? ""
    }
}

enum CaptureResult {
    case saved
    case alreadySaved
    case review
    case pending
    case failed
}

// A single device-local write-ahead entry. The target is fixed before the first write.
struct QueuedTaskUpdate: Codable, Equatable {
    let eventID: String
    let stagedRevision: UUID
    let policyGeneration: String
    let expectedTask: WatchTask?
    let taskID: UUID
    let proposal: AmbientProposal
    let date: Date
}

extension WatchLedger {
    mutating func stageDirect(_ proposal: AmbientProposal, eventID: String, at date: Date,
                              policyGeneration: String) -> Bool {
        guard pendingCapture == nil else { return false }
        let matches = tasks.filter { $0.title.caseInsensitiveCompare(proposal.title) == .orderedSame }
        let taskID: UUID
        switch proposal.action {
        case .add:
            guard matches.count <= 1, matches.first?.done != true else { return false }
            taskID = matches.first?.id ?? UUID()
        case .complete:
            guard matches.count == 1, let match = matches.first, !match.done else { return false }
            taskID = match.id
        }
        pendingCapture = QueuedTaskUpdate(eventID: eventID, stagedRevision: UUID(), policyGeneration: policyGeneration,
                                          expectedTask: matches.first, taskID: taskID, proposal: proposal, date: date)
        return true
    }

    // Both the task change and its receipt are written in the same snapshot.
    mutating func finishCapture() -> Bool {
        guard let pending = pendingCapture else { return true }
        let matches = tasks.filter { $0.title.caseInsensitiveCompare(pending.proposal.title) == .orderedSame }
        let expectedMatches = pending.expectedTask.map { [$0] } ?? []
        guard revision == pending.stagedRevision,
              matches == expectedMatches,
              tasks.first(where: { $0.id == pending.taskID }) == pending.expectedTask else { return false }
        switch pending.proposal.action {
        case .add:
            if !tasks.contains(where: { $0.id == pending.taskID }) {
                tasks.append(WatchTask(id: pending.taskID, title: pending.proposal.title))
            }
        case .complete:
            guard tasks.contains(where: { $0.id == pending.taskID }) else { return false }
            complete(pending.taskID, at: pending.date)
        }
        if captureReceipts == nil { captureReceipts = [:] }
        captureReceipts?[pending.eventID] = pending.proposal
        pendingCapture = nil
        return true
    }

    // Persist and read back the outbox before attempting its ledger mutation.
    mutating func saveDirect(_ proposal: AmbientProposal, eventID: String, at date: Date,
                             defaults: UserDefaults, key: String) -> CaptureResult {
        if !matchesStored(in: defaults, key: key) || captureReceipts?[eventID] != nil {
            return reconcileCapture(eventID: eventID, proposal: proposal, defaults: defaults, key: key)
        }
        guard CapturePolicy.current(in: defaults) == .auto else { return .review }
        if pendingCapture == nil {
            var staged = self
            guard staged.stageDirect(proposal, eventID: eventID, at: date,
                                     policyGeneration: CapturePolicy.generation(in: defaults)),
                  let pending = staged.pendingCapture else { return .review }
            do {
                try staged.persist(to: defaults, key: key, replacing: self, revision: pending.stagedRevision)
            } catch {
                return reconcileCapture(eventID: eventID, proposal: proposal, defaults: defaults, key: key)
            }
            self = staged
        }
        guard pendingCapture?.eventID == eventID, pendingCapture?.proposal == proposal else { return .failed }
        return applyPending(defaults: defaults, key: key)
    }

    func canReplayCapture(in defaults: UserDefaults) -> Bool {
        guard let pending = pendingCapture else { return false }
        return revision == pending.stagedRevision && CapturePolicy.current(in: defaults) == .auto &&
            pending.policyGeneration == CapturePolicy.generation(in: defaults)
    }

    // A failed acknowledgement can follow a successful write. Reload the canonical
    // revision before interpreting the receipt, even when the event is absent or changed.
    private mutating func reconcileCapture(eventID: String, proposal: AmbientProposal,
                                           defaults: UserDefaults, key: String) -> CaptureResult {
        let synchronized = defaults.synchronize()
        guard let canonical = Self.load(from: defaults, key: key) else { return .failed }
        self = canonical
        guard synchronized else { return .failed }
        if let receipt = captureReceipts?[eventID] {
            return receipt == proposal ? .alreadySaved : .failed
        }
        if pendingCapture?.eventID == eventID && pendingCapture?.proposal == proposal { return .pending }
        return .failed
    }

    private mutating func applyPending(defaults: UserDefaults, key: String) -> CaptureResult {
        guard let pending = pendingCapture else { return .failed }
        guard canReplayCapture(in: defaults) else { return .pending }
        var finished = self
        guard finished.finishCapture() else { return .pending }
        do {
            try finished.persist(to: defaults, key: key, replacing: self)
        } catch {
            return reconcileCapture(eventID: pending.eventID, proposal: pending.proposal, defaults: defaults, key: key)
        }
        self = finished
        return .saved
    }

    mutating func retryCapture(defaults: UserDefaults, key: String) -> Bool {
        guard pendingCapture != nil else { return true }
        let result = applyPending(defaults: defaults, key: key)
        return result == .saved || result == .alreadySaved
    }
}

// Scope permission to this recording. Switching back to AUTO cannot revive an earlier grant.
struct CaptureGrant {
    private(set) var policy: CapturePolicy = .paused

    private var generation = ""

    mutating func start(in policy: CapturePolicy, generation: String) {
        self.policy = policy
        self.generation = generation
    }

    mutating func restrict(to current: CapturePolicy, generation: String) {
        self.generation = generation
        if current == .paused { policy = .paused }
        else if current == .review && policy == .auto { policy = .review }
    }

    func permitsAuto(in current: CapturePolicy) -> Bool { policy == .auto && current == .auto }
    func permitsReview(in current: CapturePolicy, generation currentGeneration: String) -> Bool {
        policy != .paused && current != .paused && generation == currentGeneration
    }
}

enum CaptureDisposition: Equatable {
    case review([AmbientProposal])
    case finished(String)
    case retry
}

extension CaptureGrant {
    func receive(_ response: AmbientBatch, current: CapturePolicy, generation currentGeneration: String,
                 baseMatches: Bool = true, eventID: String,
                 save: (AmbientProposal, String) -> CaptureResult) -> CaptureDisposition {
        guard permitsReview(in: current, generation: currentGeneration) else {
            return .finished("Task storage paused for this clip.")
        }
        if baseMatches, permitsAuto(in: current), let direct = response.directTask {
            switch save(direct, eventID) {
            case .saved: return .finished("Saved · " + direct.title)
            case .alreadySaved: return .finished("Previously saved · " + direct.title)
            case .pending: return .finished("Queued on this device · " + direct.title)
            case .failed: return .retry
            case .review: break
            }
        }
        return .review(response.proposals)
    }
}
