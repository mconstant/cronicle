import SwiftUI

struct WatchFeedbackView: View {
    @AppStorage("cronicle.watch.feedback") private var draft = ""
    @State private var preview: String?

    var body: some View {
        List {
            if let preview {
                Text(verbatim: preview)
                    .font(.footnote)
                    .accessibilityIdentifier("feedback-markdown")
                ShareLink(item: preview, subject: Text("Cronicle Watch beta feedback")) {
                    Label("Share Markdown", systemImage: "square.and.arrow.up")
                }
                .accessibilityIdentifier("share-feedback")
                Button("Edit draft") { self.preview = nil }
            } else {
                TextField("What should improve?", text: $draft)
                Button("Preview Markdown", systemImage: "doc.text.magnifyingglass") {
                    preview = report.markdown
                }
                .disabled(report.markdown == nil)
                .accessibilityIdentifier("preview-feedback")
                Text("Review your note, then share it with the developer. The report includes your note and app version.")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                if report.markdown != nil {
                    Button("Clear draft", role: .destructive) { draft = "" }
                }
            }
        }
        .navigationTitle(preview == nil ? "Beta feedback" : "Preview")
    }

    private var report: WatchFeedback {
        WatchFeedback(
            notes: draft,
            version: Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "unknown",
            build: Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String ?? "unknown"
        )
    }
}
