import AVFoundation
import Foundation
import Speech

@available(iOS 26.0, macOS 26.0, *)
enum LocalClipTranscription {
    enum Failure: LocalizedError {
        case unavailable
        case unsupportedLanguage
        case invalidDuration
        case empty

        var errorDescription: String? {
            switch self {
            case .unavailable: return "On-device transcription is unavailable on this device."
            case .unsupportedLanguage: return "On-device transcription is unavailable for this language."
            case .invalidDuration: return "Choose a nonempty audio clip up to five minutes long."
            case .empty: return "No speech was recognized in this clip."
            }
        }
    }

    static func transcribe(_ url: URL, locale: Locale = .current) async throws -> String {
        guard SpeechTranscriber.isAvailable else { throw Failure.unavailable }
        guard let language = await SpeechTranscriber.supportedLocale(equivalentTo: locale) else {
            throw Failure.unsupportedLanguage
        }

        let accessible = url.startAccessingSecurityScopedResource()
        defer { if accessible { url.stopAccessingSecurityScopedResource() } }
        let audio = try AVAudioFile(forReading: url)
        let sampleRate = audio.processingFormat.sampleRate
        // Allow one second of AAC container padding at the Watch's five-minute limit.
        guard sampleRate > 0, audio.length > 0, Double(audio.length) / sampleRate <= 301 else {
            throw Failure.invalidDuration
        }

        let transcriber = SpeechTranscriber(locale: language, preset: .transcription)
        if let installation = try await AssetInventory.assetInstallationRequest(supporting: [transcriber]) {
            try await installation.downloadAndInstall()
        }
        try Task.checkCancellation()

        let analyzer = SpeechAnalyzer(modules: [transcriber])
        return try await withTaskCancellationHandler {
            do {
                try await analyzer.start(inputAudioFile: audio, finishAfterFile: true)
                var segments: [String] = []
                for try await result in transcriber.results where result.isFinal {
                    try Task.checkCancellation()
                    let text = String(result.text.characters).trimmingCharacters(in: .whitespacesAndNewlines)
                    if !text.isEmpty { segments.append(text) }
                }
                try Task.checkCancellation()
                guard !segments.isEmpty else { throw Failure.empty }
                return segments.joined(separator: " ")
            } catch {
                await analyzer.cancelAndFinishNow()
                throw error
            }
        } onCancel: {
            Task { await analyzer.cancelAndFinishNow() }
        }
    }
}
