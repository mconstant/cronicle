import Foundation

@available(macOS 26.0, *)
@main
struct ClipTranscriptionSmoke {
    static func main() async throws {
        let clip = URL(fileURLWithPath: CommandLine.arguments[1])
        let transcript = try await LocalClipTranscription.transcribe(clip, locale: Locale(identifier: "en_US"))
        let words = transcript.lowercased()
        guard words.contains("check"), words.contains("calendar") else {
            throw SmokeFailure.expectedWordsMissing
        }
        print("Apple Speech recognized the synthesized clip.")
    }

    private enum SmokeFailure: Error {
        case expectedWordsMissing
    }
}
