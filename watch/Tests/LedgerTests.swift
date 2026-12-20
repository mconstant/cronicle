import Foundation

// Commit the bytes but fail the synchronization acknowledgement for a chosen write.
private final class LostAcknowledgementDefaults: UserDefaults {
    var failingWrite = 0
    private var writes = 0

    override func set(_ value: Any?, forKey key: String) {
        super.set(value, forKey: key)
        if key == "ledger" { writes += 1 }
    }

    override func synchronize() -> Bool {
        let synchronized = super.synchronize()
        if failingWrite > 0 && writes == failingWrite {
            failingWrite = 0
            return false
        }
        return synchronized
    }
}

@main
struct LedgerTests {
    static func main() throws {
        let start = Date(timeIntervalSince1970: 100)
        var ledger = WatchLedger()
        precondition(ledger.add("  ") == nil)
        let first = ledger.add(" Collect probes ")!
        let second = ledger.add("Check oven")!
        precondition(ledger.add("collect probes") == first)
        precondition(ledger.tasks.count == 2)
        precondition(ledger.focusBrief.next?.id == first)
        precondition(ledger.focusBrief.running == nil)
        ledger.start(first, at: start)
        ledger.start(first, at: start.addingTimeInterval(5))
        precondition(ledger.active?.startedAt == start)
        precondition(ledger.focusBrief.running?.id == first)
        precondition(ledger.focusBrief.startedAt == start)
        precondition(ledger.focusBrief.open == 2)
        precondition(ledger.focusBrief.trackedSeconds == 0)
        precondition(ledger.focusBrief.next?.id == second)
        precondition(ledger.focusBrief.spoken.contains("Next is Check oven"))
        ledger.start(second, at: start.addingTimeInterval(20))
        precondition(ledger.tasks[0].seconds == 20)
        precondition(ledger.active?.id == second)
        let switched = try JSONDecoder().decode(WatchLedger.self, from: JSONEncoder().encode(ledger))
        precondition(switched.active?.id == second && switched.tasks[0].seconds == 20)
        ledger.stop(at: start.addingTimeInterval(30))
        precondition(!ledger.tasks[1].done)
        precondition(ledger.tasks[1].seconds == 10)
        ledger.start(first, at: start.addingTimeInterval(40))
        ledger.complete(second, at: start.addingTimeInterval(60))
        precondition(ledger.active?.id == first)
        ledger.complete(first, at: start.addingTimeInterval(65))
        precondition(ledger.active == nil && ledger.tasks.allSatisfy(\.done))
        precondition(ledger.focusBrief.next == nil)
        precondition(ledger.focusBrief.completed == 2)
        precondition(ledger.tasks[0].seconds == 45)
        precondition(ledger.focusBrief.trackedSeconds == 55)
        precondition(ledger.focusBrief.open == 0)
        precondition(ledger.focusBrief.startedAt == nil)
        let feedback = WatchFeedback(notes: "  Start was hard to find.  ", version: "1.6.1", build: "36.1")
        precondition(feedback.markdown == "# Cronicle Watch feedback\n\nApp version: 1.6.1 (36.1)\n\n## Observation\n\nStart was hard to find.")
        precondition(WatchFeedback(notes: " ", version: "1.6.1", build: "36.1").markdown == nil)
        let data = try JSONEncoder().encode(ledger)
        let restored = try JSONDecoder().decode(WatchLedger.self, from: data)
        precondition(restored == ledger)
        let batch = try AmbientBatch.decode(Data("""
        {"schema_version":1,"proposals":[
          {"action":"add","title":"Gather supplies"},
          {"action":"complete","title":"gather supplies"},
          {"action":"add","title":"Check calendar"}
        ]}
        """.utf8)).proposals
        precondition(batch.map(\.action) == [.complete, .add])
        var reviewed = WatchLedger()
        let running = reviewed.add("Current work")!
        reviewed.start(running, at: start)
        precondition(reviewed.tasks.count == 1)
        reviewed.apply(batch[0], at: start)
        precondition(reviewed.tasks.count == 2)
        precondition(reviewed.tasks.last?.done == true)
        precondition(reviewed.active?.id == running)
        reviewed.apply(batch[0], at: start)
        precondition(reviewed.tasks.count == 2)
        precondition(!reviewed.tasks.contains { $0.title == "Check calendar" })
        try lostAcknowledgementTests(at: start)
        try captureTests(at: start)
        print("Watch ledger, voice policy, proposal routing and durable replay tests passed")
    }

    static func lostAcknowledgementTests(at date: Date) throws {
        let proposal = AmbientProposal(action: .add, title: "Mail the letter")
        for failedWrite in [1, 2] {
            let suite = "cronicle.lost-ack." + UUID().uuidString
            let defaults = LostAcknowledgementDefaults(suiteName: suite)!
            defer { defaults.removePersistentDomain(forName: suite) }
            defaults.failingWrite = failedWrite
            var state = WatchLedger()
            let result = state.saveDirect(proposal, eventID: "clip", at: date, defaults: defaults, key: "ledger")
            precondition(state == WatchLedger.load(from: defaults, key: "ledger"))
            if failedWrite == 1 {
                precondition(result == .pending && state.pendingCapture?.eventID == "clip")
                precondition(state.tasks.isEmpty)
                defaults.failingWrite = 2
                precondition(state.retryCapture(defaults: defaults, key: "ledger"))
            } else {
                precondition(result == .alreadySaved)
            }
            precondition(state.pendingCapture == nil && state.captureReceipts?["clip"] == proposal)
            precondition(state.tasks.count == 1 && state.tasks[0].title == proposal.title)
            precondition(state.saveDirect(proposal, eventID: "clip", at: date, defaults: defaults, key: "ledger") == .alreadySaved)
            let base = state
            state.add("Next task")
            try state.persist(to: defaults, key: "ledger", replacing: base)
            precondition(state == WatchLedger.load(from: defaults, key: "ledger") && state.tasks.count == 2)
        }
    }

    static func captureTests(at start: Date) throws {
        let original = AmbientProposal(action: .add, title: "Pack the box")
        let correction = AmbientProposal.corrected(action: .complete, title: "  Pack  the crates   ")!
        precondition(correction.action == .complete && correction.title == "Pack the crates")
        precondition(original.title == "Pack the box" && original.action == .add)
        for invalid in ["   ", "two\nlines", "tab\there", "zero\u{200B}width", String(repeating: "x", count: 101)] {
            precondition(AmbientProposal.corrected(action: .add, title: invalid) == nil)
            precondition(!AmbientProposal.validSelection([AmbientProposal(action: .add, title: invalid)]))
        }
        precondition(AmbientProposal.validSelection([original, correction]))
        precondition(!AmbientProposal.validSelection([]))
        precondition(!AmbientProposal.validSelection([original, AmbientProposal(action: .complete, title: "PACK THE BOX")]))
        precondition(!AmbientProposal.validSelection((0..<13).map { AmbientProposal(action: .add, title: "Task " + String($0)) }))
        var reviewLedger = WatchLedger()
        // Keeping an edited draft in review has no effect until the corrected selection is approved.
        precondition(reviewLedger.tasks.isEmpty)
        reviewLedger.apply(correction, at: start)
        precondition(reviewLedger.tasks.map(\.title) == ["Pack the crates"] && reviewLedger.tasks[0].done)
        let name = "cronicle.capture.tests." + UUID().uuidString
        let storage = UserDefaults(suiteName: name)!
        defer { storage.removePersistentDomain(forName: name) }
        func response(version: Int = 2, evidence: String = "direct_task", items: String) throws -> AmbientBatch {
            try AmbientBatch.decode(Data("""
            {"schema_version":\(version),"capture_evidence":"\(evidence)","proposals":[\(items)]}
            """.utf8))
        }
        let item = #"{"action":"add","title":"Gather supplies"}"#
        let direct = try response(items: item)
        let approved = direct.directTask!
        var state = try JSONDecoder().decode(WatchLedger.self, from: Data(#"{"tasks":[]}"#.utf8))
        var grant = CaptureGrant()
        var writes = 0
        func route(_ batch: AmbientBatch, policy: CapturePolicy = .auto, generation: String = "", baseMatches: Bool = true) -> CaptureDisposition {
            grant.receive(batch, current: policy, generation: generation, baseMatches: baseMatches, eventID: "clip-1") { proposal, eventID in
                writes += 1
                return state.saveDirect(proposal, eventID: eventID, at: start, defaults: storage, key: "ledger")
            }
        }
        precondition(route(direct) == .finished("Task storage paused for this clip."))
        grant.start(in: .auto, generation: "")
        let legacy = try response(version: 1, items: item)
        let weak = try response(evidence: "suggested", items: item)
        let duplicate = try response(items: item + "," + item)
        for batch in [legacy, weak, duplicate] {
            precondition(route(batch) == .review([approved]))
        }
        grant.restrict(to: .review, generation: "")
        precondition(route(direct) == .review([approved]))
        grant.start(in: .review, generation: "")
        precondition(route(direct) == .review([approved]))
        grant.restrict(to: .paused, generation: "")
        precondition(route(direct) == .finished("Task storage paused for this clip."))
        grant.start(in: .paused, generation: "")
        precondition(route(direct) == .finished("Task storage paused for this clip."))
        grant.start(in: .auto, generation: "")
        precondition(route(direct, policy: .paused) == .finished("Task storage paused for this clip."))
        precondition(route(direct, generation: "revoked") == .finished("Task storage paused for this clip."))
        precondition(route(direct, baseMatches: false) == .review([approved]))
        precondition(writes == 0 && storage.data(forKey: "ledger") == nil)

        precondition(route(direct) == .finished("Saved · Gather supplies"))
        let stored = try JSONDecoder().decode(WatchLedger.self, from: storage.data(forKey: "ledger")!)
        precondition(stored == state && stored.pendingCapture == nil && stored.tasks.count == 1)
        state = stored
        state.complete(state.tasks[0].id, at: start)
        try state.persist(to: storage, key: "ledger", replacing: stored)
        precondition(route(direct) == .finished("Previously saved · Gather supplies"))
        precondition(state.tasks.count == 1 && state.tasks[0].done)

        let done = AmbientProposal(action: .complete, title: "Supplies")
        precondition(state.saveDirect(done, eventID: "clip-1", at: start, defaults: storage, key: "ledger") == .failed)
        precondition(!state.stageDirect(done, eventID: "missing", at: start, policyGeneration: ""))
        let base = state
        let first = state.add("Supplies")!
        state.start(first, at: start)
        precondition(state.stageDirect(done, eventID: "clip-2", at: start.addingTimeInterval(30), policyGeneration: ""))
        try state.persist(to: storage, key: "ledger", replacing: base, revision: state.pendingCapture!.stagedRevision)
        // Relaunch after the durable queue write and before ledger application.
        var recovered = try JSONDecoder().decode(WatchLedger.self, from: storage.data(forKey: "ledger")!)
        precondition(recovered.pendingCapture?.taskID == first)
        storage.set("PAUSED", forKey: CapturePolicy.key)
        precondition(!recovered.retryCapture(defaults: storage, key: "ledger"))
        storage.set("AUTO", forKey: CapturePolicy.key)
        storage.set("changed", forKey: CapturePolicy.generationKey)
        precondition(!recovered.retryCapture(defaults: storage, key: "ledger"))
        storage.removeObject(forKey: CapturePolicy.generationKey)
        let staged = recovered
        // A second scene persists a correction while the first holds the staged snapshot.
        var corrected = recovered
        corrected.tasks[1].done = true
        try corrected.persist(to: storage, key: "ledger", replacing: recovered)
        precondition(!recovered.retryCapture(defaults: storage, key: "ledger"))
        let closed = corrected
        corrected.tasks[1].done = false
        try corrected.persist(to: storage, key: "ledger", replacing: closed)
        precondition(!corrected.retryCapture(defaults: storage, key: "ledger"))
        precondition(corrected.matchesStored(in: storage, key: "ledger"))
        // Independently resume the unmodified crash snapshot.
        storage.set(try JSONEncoder().encode(staged), forKey: "ledger")
        recovered = staged
        precondition(recovered.retryCapture(defaults: storage, key: "ledger"))
        precondition(recovered.tasks.last?.done == true && recovered.tasks.last?.seconds == 30)
        precondition(recovered.retryCapture(defaults: storage, key: "ledger"))
        let committed = try JSONDecoder().decode(WatchLedger.self, from: storage.data(forKey: "ledger")!)
        precondition(committed == recovered && committed.captureReceipts == ["clip-1": approved, "clip-2": done])
        recovered.add("Supplies")
        precondition(!recovered.stageDirect(done, eventID: "ambiguous", at: start, policyGeneration: ""))
    }
}
