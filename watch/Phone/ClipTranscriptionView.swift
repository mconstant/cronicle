import SwiftUI
import UniformTypeIdentifiers

@available(iOS 26.0, *)
struct ClipTranscriptionView: View {
    @Environment(\.dismiss) private var dismiss
    @State private var choosing = false
    @State private var work: Task<Void, Never>?
    @State private var transcript: String?
    @State private var error: String?

    var body: some View {
        NavigationStack {
            List {
                Section {
                    Button("Choose audio file", systemImage: "waveform.badge.plus", action: chooseClip)
                        .accessibilityIdentifier("choose-clip")
                        .disabled(work != nil)
                } footer: {
                    Text("Transcription runs on this iPhone. The first use may need to download your language model.")
                }

                if work != nil {
                    ProgressView("Preparing on-device transcription")
                    Button("Cancel transcription", role: .cancel, action: cancel)
                }
                if let error {
                    Text(error).foregroundStyle(.secondary)
                }
                if let transcript {
                    Section("Transcript") {
                        Text(verbatim: transcript)
                            .textSelection(.enabled)
                            .accessibilityIdentifier("clip-transcript")
                    }
                }
            }
            .navigationTitle("Transcribe a clip")
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") { dismiss() }
                }
            }
            .fileImporter(isPresented: $choosing, allowedContentTypes: [.audio]) { result in
                switch result {
                case .success(let url): recognize(url)
                case .failure: error = "Couldn’t open the selected audio file."
                }
            }
        }
        .onDisappear(perform: cancel)
    }

    private func chooseClip() {
        #if DEBUG
        if let fixture = ProcessInfo.processInfo.environment["CRONICLE_TEST_CLIP_TRANSCRIPT"] {
            transcript = fixture
            return
        }
        #endif
        choosing = true
    }

    private func recognize(_ url: URL) {
        cancel()
        error = nil
        transcript = nil
        work = Task { @MainActor in
            do {
                let result = try await LocalClipTranscription.transcribe(url)
                guard !Task.isCancelled else { return }
                transcript = result
            } catch {
                guard !Task.isCancelled else { return }
                self.error = (error as? LocalClipTranscription.Failure)?.errorDescription
                    ?? "Couldn’t transcribe this clip. Try another audio file or check your connection for the language download."
            }
            work = nil
        }
    }

    private func cancel() {
        work?.cancel()
        work = nil
    }
}
