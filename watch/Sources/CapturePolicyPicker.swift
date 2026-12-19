import SwiftUI

struct CapturePolicyPicker: View {
    @Binding var policy: CapturePolicy

    var body: some View {
        Picker("Task capture", selection: $policy) {
            ForEach(CapturePolicy.allCases, id: \.self) { policy in
                Text(policy.rawValue).tag(policy)
            }
        }
        .accessibilityIdentifier("capture-policy")
        Text(help).font(.caption).foregroundStyle(.secondary)
    }

    private var help: String {
        switch policy {
        case .auto: "Start authorizes local task capture. After Send, a clear task update saves automatically."
        case .review: "Review each task change after Send."
        case .paused: "Task storage is paused. You can still record and send a clip."
        }
    }
}

struct QueuedCaptureSection: View {
    let ledger: WatchLedger
    let defaults: UserDefaults
    let retry: () -> Void
    let discard: () -> Void

    var body: some View {
        if let pending = ledger.pendingCapture {
            Section("Queued task update") {
                Text(pending.proposal.title)
                if ledger.canReplayCapture(in: defaults) {
                    Button("Retry queued task update", action: retry)
                } else {
                    Text("The ledger or capture policy changed. Discard this update and record again.")
                }
                Button("Discard queued update", role: .destructive, action: discard)
            }
        }
    }
}
