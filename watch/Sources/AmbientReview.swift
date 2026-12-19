import SwiftUI
import WatchKit

struct AmbientReview: View {
    let proposals: [AmbientProposal]
    let save: (AmbientProposal) -> Bool
    let close: () -> Void

    @State private var edits: [Int: AmbientProposal] = [:]
    @State private var page = 0.0
    @State private var reviewed: Set<Int> = []
    @State private var saved: Set<Int> = []
    @State private var saveFailed = false

    var body: some View {
        if proposals.isEmpty {
            VStack {
                Text("No task changes found")
                Button("Done", action: close)
            }
        } else {
            let index = min(max(0, Int(page.rounded())), proposals.count - 1)
            let proposal = edits[index] ?? proposals[index]
            ScrollView {
                VStack(alignment: .leading, spacing: 8) {
                    Text("\(index + 1) of \(proposals.count)")
                        .font(.caption2)
                        .foregroundStyle(.secondary)
                    Text(proposal.action.label)
                        .font(.caption)
                    Text(proposal.title)
                        .font(.headline)
                        .accessibilityIdentifier("ambient-proposal")
                    if reviewed.contains(index) {
                        Label(saved.contains(index) ? "Saved" : "Skipped", systemImage: saved.contains(index) ? "checkmark" : "forward")
                    } else {
                        Button("Approve", systemImage: "checkmark") {
                            if save(proposal) {
                                saved.insert(index)
                                WKInterfaceDevice.current().play(.success)
                                advance(from: index)
                            } else {
                                saveFailed = true
                            }
                        }
                        .accessibilityIdentifier("ambient-approve")
                        NavigationLink {
                            AmbientProposalEditor(proposal: proposal) { edits[index] = $0 }
                        } label: {
                            Label("Edit proposal", systemImage: "pencil")
                        }
                        .accessibilityLabel("Edit " + proposal.title)
                        .accessibilityIdentifier("edit-proposal")
                        Button("Skip", systemImage: "forward") { advance(from: index) }
                    }
                    HStack {
                        Button("Previous", systemImage: "chevron.left") { page -= 1 }
                            .labelStyle(.iconOnly)
                            .disabled(index == 0)
                        Button("Next", systemImage: "chevron.right") { page += 1 }
                            .labelStyle(.iconOnly)
                            .disabled(index == proposals.count - 1)
                    }
                    Button("Done", action: close)
                }
            }
            .focusable()
            .digitalCrownRotation($page, from: 0, through: Double(max(1, proposals.count - 1)), by: 1,
                                  sensitivity: .low, isContinuous: false, isHapticFeedbackEnabled: true)
            .onChange(of: page) { _, value in page = min(value, Double(proposals.count - 1)) }
            .alert("Couldn’t save the task", isPresented: $saveFailed) {
                Button("OK", role: .cancel) {}
            } message: {
                Text("If the ledger or capture policy changed, close review and record again.")
            }
        }
    }

    private func advance(from index: Int) {
        reviewed.insert(index)
        if let next = proposals.indices.first(where: { $0 > index && !reviewed.contains($0) }) {
            page = Double(next)
        }
    }
}
