import Foundation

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
        """.utf8))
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
        print("Watch ledger and Ambient proposal tests passed")
    }
}
