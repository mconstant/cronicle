import AVFoundation
import Foundation
import SwiftUI
import UIKit

/// Owns the short-lived audio file for an explicitly started iPhone Ambient session.
@MainActor
final class AmbientCapture: NSObject, ObservableObject, AVAudioRecorderDelegate {
    enum Phase: Equatable {
        case idle
        case requestingPermission
        case listening
        case recorded
        case failed(String)
    }

    @Published private(set) var phase: Phase = .idle
    @Published private(set) var startedAt: Date?
    private(set) var recordedFile: URL?
    private var recorder: AVAudioRecorder?
    private var requestedSession = UUID()
    private var audioSessionActive = false

    #if DEBUG
    private var testRecording: URL?
    private var testTimeout: Task<Void, Never>?
    #endif

    func start() {
        discard()
        let request = requestedSession
        phase = .requestingPermission
        #if DEBUG
        let environment = ProcessInfo.processInfo.environment
        let audio = environment["CRONICLE_TEST_AUDIO"].flatMap { Data(base64Encoded: $0) }
        if audio != nil || environment["CRONICLE_TEST_MICROPHONE"] == "1" {
            Task { @MainActor [weak self] in
                try? await Task.sleep(for: .milliseconds(35))
                guard let self, self.requestedSession == request else { return }
                let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
                do {
                    try (audio ?? Data([0])).write(to: file)
                    self.testRecording = file
                    self.startedAt = .now
                    self.phase = .listening
                    self.testTimeout = Task { @MainActor [weak self] in
                        do { try await Task.sleep(for: .seconds(300)) }
                        catch { return }
                        self?.stop()
                    }
                } catch {
                    self.phase = .failed("No recording was captured.")
                }
            }
            return
        }
        #endif
        AVAudioApplication.requestRecordPermission { [weak self] granted in
            Task { @MainActor in
                guard let self, self.requestedSession == request else { return }
                guard UIApplication.shared.applicationState != .background else {
                    self.stop()
                    return
                }
                if granted { self.beginRecording() }
                else { self.phase = .failed("Microphone access is off.") }
            }
        }
    }

    func reconcile() {
        guard let recorder else { return }
        if AVAudioApplication.shared.recordPermission != .granted || !recorder.isRecording {
            stop()
        }
    }

    func stop() {
        requestedSession = UUID()
        #if DEBUG
        testTimeout?.cancel()
        testTimeout = nil
        if let file = testRecording {
            testRecording = nil
            finish(file, success: true)
            return
        }
        #endif
        guard let recorder else {
            if phase == .requestingPermission { phase = .idle }
            return
        }
        recorder.stop()
        finish(recorder.url, success: true)
    }

    func discard() {
        requestedSession = UUID()
        #if DEBUG
        testTimeout?.cancel()
        testTimeout = nil
        if let file = testRecording {
            try? FileManager.default.removeItem(at: file)
            testRecording = nil
        }
        #endif
        let inProgressFile = recorder?.url
        recorder?.stop()
        recorder = nil
        if let inProgressFile { try? FileManager.default.removeItem(at: inProgressFile) }
        if let recordedFile { try? FileManager.default.removeItem(at: recordedFile) }
        recordedFile = nil
        deactivateAudio()
        startedAt = nil
        phase = .idle
    }

    private func beginRecording() {
        let audio = AVAudioSession.sharedInstance()
        let file = FileManager.default.temporaryDirectory
            .appendingPathComponent("cronicle-ambient-\(UUID().uuidString).m4a")
        do {
            try audio.setCategory(.record, mode: .default)
            try audio.setActive(true)
            audioSessionActive = true
            let capture = try AVAudioRecorder(url: file, settings: [
                AVFormatIDKey: kAudioFormatMPEG4AAC,
                AVSampleRateKey: 16_000,
                AVNumberOfChannelsKey: 1,
                AVEncoderBitRateKey: 32_000,
            ])
            capture.delegate = self
            guard capture.record(forDuration: 300) else {
                finish(file, success: false)
                return
            }
            recorder = capture
            startedAt = .now
            phase = .listening
        } catch {
            finish(file, success: false)
        }
    }

    private func finish(_ file: URL, success: Bool) {
        recorder = nil
        startedAt = nil
        deactivateAudio()
        let bytes = (try? file.resourceValues(forKeys: [.fileSizeKey]).fileSize) ?? 0
        if success && bytes > 0 {
            recordedFile = file
            phase = .recorded
        } else {
            try? FileManager.default.removeItem(at: file)
            phase = .failed("No recording was captured.")
        }
    }

    private func deactivateAudio() {
        guard audioSessionActive else { return }
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        audioSessionActive = false
    }

    nonisolated func audioRecorderDidFinishRecording(_ recorder: AVAudioRecorder, successfully flag: Bool) {
        let file = recorder.url
        Task { @MainActor [weak self] in
            guard let self, self.recorder?.url == file else { return }
            self.finish(file, success: flag)
        }
    }
}
