#if DEBUG
import SwiftUI

struct AmbientCaptureProof: View {
    @StateObject private var capture = AmbientCapture()

    var body: some View {
        List {
            switch capture.phase {
            case .idle:
                Button("Start capture", systemImage: "mic") { capture.start() }
            case .requestingPermission:
                ProgressView("Waiting for microphone")
                Button("Cancel", role: .cancel) { capture.stop() }
            case .listening:
                Label("Watch mic recording", systemImage: "waveform")
                Button("Stop", systemImage: "stop.fill") { capture.stop() }
            case .recorded:
                Label("Audio captured", systemImage: "checkmark.circle")
                Button("Discard recording", role: .destructive) { capture.discard() }
            case .failed(let reason):
                Text(reason)
                Button("Try again", systemImage: "mic") { capture.start() }
            }
        }
        .navigationTitle("Capture proof")
        .onDisappear { capture.discard() }
    }
}
#endif
