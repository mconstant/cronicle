import Foundation

struct WatchFeedback {
    let notes: String
    let version: String
    let build: String

    var markdown: String? {
        let observation = notes.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !observation.isEmpty else { return nil }
        return """
        # Cronicle Watch feedback

        App version: \(version) (\(build))

        ## Observation

        \(observation)
        """
    }
}
