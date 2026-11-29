import AVFoundation
import SwiftUI

struct FocusBriefView: View {
    let brief: FocusBrief
    let startNext: (UUID) -> Void
    @Environment(\.dismiss) private var dismiss
    @State private var speaker = AVSpeechSynthesizer()

    var body: some View {
        NavigationStack {
            List {
                Section("Now") {
                    VStack(alignment: .leading, spacing: 3) {
                        Text(brief.running?.title ?? "No timer running")
                            .accessibilityIdentifier("brief-running")
                        if let startedAt = brief.startedAt {
                            Text(startedAt, style: .timer)
                                .font(.caption)
                                .monospacedDigit()
                                .accessibilityLabel("Current timer")
                        }
                    }
                }
                Section("Next") {
                    if let next = brief.next {
                        let action = brief.running == nil ? "Start next" : "Switch timer"
                        Button {
                            startNext(next.id)
                        } label: {
                            VStack(alignment: .leading, spacing: 3) {
                                Text(next.title).font(.headline)
                                Label(action, systemImage: brief.running == nil ? "play.fill" : "arrow.left.arrow.right")
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                            }
                        }
                        .accessibilityLabel("\(action), \(next.title)")
                        .accessibilityIdentifier("brief-start")
                    } else {
                        Text("No tasks queued")
                    }
                }
                Section("Watch ledger") {
                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: 12) {
                            metric(brief.completed, "Complete")
                            Spacer(minLength: 0)
                            metric(brief.open, "Open")
                        }
                        VStack(alignment: .leading, spacing: 6) {
                            metric(brief.completed, "Complete")
                            metric(brief.open, "Open")
                        }
                    }
                    if brief.completed + brief.open > 0 {
                        ProgressView(value: Double(brief.completed), total: Double(brief.completed + brief.open))
                            .accessibilityHidden(true)
                    }
                    LabeledContent("Recorded time") {
                        Text(Duration.seconds(brief.trackedSeconds)
                            .formatted(.units(allowed: [.hours, .minutes, .seconds], width: .abbreviated)))
                            .monospacedDigit()
                    }
                    .accessibilityIdentifier("brief-recorded-time")
                }
                Section {
                    Button("Read aloud", systemImage: "speaker.wave.2") {
                        speaker.stopSpeaking(at: .immediate)
                        speaker.speak(AVSpeechUtterance(string: brief.spoken))
                    }
                    .accessibilityIdentifier("brief-speak")
                }
            }
            .navigationTitle("Focus Brief")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Done") { dismiss() }
                }
            }
        }
        .onDisappear { speaker.stopSpeaking(at: .immediate) }
    }

    private func metric(_ count: Int, _ label: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(count, format: .number).font(.title3.weight(.semibold)).monospacedDigit()
            Text(label).font(.caption2).foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(count) \(label.lowercased())")
    }
}
