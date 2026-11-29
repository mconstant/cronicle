import Foundation

@available(macOS 26.0, *)
@main
struct ClipTranscriptionSmoke {
    static func main() async {
        do {
            try await verifyClip()
        } catch {
            let message = "Apple Speech smoke check failed: \(error.localizedDescription)\n"
            FileHandle.standardError.write(Data(message.utf8))
            exit(1)
        }
    }

    private static func verifyClip() async throws {
        let clip = URL(fileURLWithPath: CommandLine.arguments[1])
        let transcript = try await LocalClipTranscription.transcribe(clip, locale: Locale(identifier: "en_US"))
        let words = transcript.lowercased()
        guard words.contains("check"), words.contains("calendar") else {
            throw SmokeFailure.expectedWordsMissing
        }
        print("Apple Speech recognized the synthesized clip.")
    }

    private enum SmokeFailure: LocalizedError {
        case expectedWordsMissing

        var errorDescription: String? { "The synthesized phrase was not recognized." }
    }
}
