import SwiftUI

struct AmbientProposalEditor: View {
    @Environment(\.dismiss) private var dismiss
    @State private var action: AmbientProposal.Action
    @State private var title: String
    let useEdit: (AmbientProposal) -> Void

    init(proposal: AmbientProposal, useEdit: @escaping (AmbientProposal) -> Void) {
        _action = State(initialValue: proposal.action)
        _title = State(initialValue: proposal.title)
        self.useEdit = useEdit
    }

    var body: some View {
        Form {
            Picker("Action", selection: $action) {
                Text("Add task").tag(AmbientProposal.Action.add)
                Text("Complete task").tag(AmbientProposal.Action.complete)
            }
            TextField("Task title", text: $title)
                .accessibilityIdentifier("edit-proposal-title")
            let corrected = AmbientProposal.corrected(action: action, title: title)
            if corrected == nil {
                Text("Enter a task title of 1 to 100 characters on one line.")
                    .font(.caption)
            }
            Button("Use edit") {
                if let corrected {
                    useEdit(corrected)
                    dismiss()
                }
            }
            .disabled(corrected == nil)
            .accessibilityIdentifier("use-proposal-edit")
        }
        .navigationTitle("Edit proposal")
    }
}
