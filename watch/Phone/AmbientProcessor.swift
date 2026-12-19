import Foundation

enum AmbientProcessorError: LocalizedError {
    case invalidURL
    case invalidToken
    case recordingTooLarge
    case remoteStatus(Int)
    case invalidResponse

    var errorDescription: String? {
        switch self {
        case .invalidURL: return "Enter the HTTPS address of your Ambient service."
        case .invalidToken: return "Enter your Ambient service access token."
        case .recordingTooLarge: return "This recording is too large to send."
        case .remoteStatus(let code): return "The Ambient service returned HTTP \(code)."
        case .invalidResponse: return "The Ambient service response couldn’t be read."
        }
    }
}

final class AmbientRedirectPolicy: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask,
                    willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest) async -> URLRequest? { nil }
}

enum AmbientProcessor {
    static func destination(_ input: String) -> URL? {
        let trimmed = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard let components = URLComponents(string: trimmed), components.scheme == "https",
              let host = components.host, !host.isEmpty,
              components.user == nil, components.password == nil,
              components.query == nil, components.fragment == nil else { return nil }
        return components.url
    }

    static func validToken(_ token: String) -> Bool {
        !token.isEmpty && token.utf8.count <= 256 && token.utf8.allSatisfy { (33...126).contains($0) }
    }

    static func propose(file: URL, endpoint: URL, token: String) async throws -> AmbientBatch {
        guard validToken(token) else {
            throw AmbientProcessorError.invalidToken
        }
        let size = try file.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
        guard (1...2_000_000).contains(size) else { throw AmbientProcessorError.recordingTooLarge }
        var request = URLRequest(url: endpoint)
        request.httpMethod = "POST"
        request.timeoutInterval = 60
        request.setValue("2", forHTTPHeaderField: "X-Cronicle-Ambient-Version")
        request.setValue("audio/mp4", forHTTPHeaderField: "Content-Type")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        request.setValue("Bearer " + token, forHTTPHeaderField: "Authorization")
        #if DEBUG
        if endpoint.absoluteString == "https://cronicle-test.invalid/ambient",
           let fixture = ProcessInfo.processInfo.environment["CRONICLE_TEST_AUDIO"],
           let expectedAudio = Data(base64Encoded: fixture) {
            guard try Data(contentsOf: file) == expectedAudio,
                  expectedAudio.count > 8, expectedAudio[4..<8] == Data("ftyp".utf8),
                  request.httpMethod == "POST",
                  request.value(forHTTPHeaderField: "Content-Type") == "audio/mp4",
                  request.value(forHTTPHeaderField: "X-Cronicle-Ambient-Version") == "2",
                  request.value(forHTTPHeaderField: "Authorization") == "Bearer simulator-access" else {
                throw AmbientProcessorError.invalidResponse
            }
            if ProcessInfo.processInfo.environment["CRONICLE_TEST_DIRECT_TASK"] == "1" {
                return try AmbientBatch.decode(Data(#"{"schema_version":2,"capture_evidence":"direct_task","proposals":[{"action":"add","title":"Gather supplies"}]}"#.utf8))
            }
            return try AmbientBatch.decode(Data("""
            {"schema_version":1,"proposals":[
              {"action":"add","title":"Gather supplies"},
              {"action":"add","title":"Check calendar"}
            ]}
            """.utf8))
        }
        if endpoint.host == "cronicle-test.invalid" {
            throw AmbientProcessorError.invalidResponse
        }
        #endif
        let configuration = URLSessionConfiguration.ephemeral
        configuration.timeoutIntervalForResource = 65
        let session = URLSession(configuration: configuration, delegate: AmbientRedirectPolicy(), delegateQueue: nil)
        defer { session.finishTasksAndInvalidate() }
        let (data, response) = try await session.upload(for: request, fromFile: file)
        guard let http = response as? HTTPURLResponse else { throw AmbientProcessorError.invalidResponse }
        guard http.statusCode == 200 else { throw AmbientProcessorError.remoteStatus(http.statusCode) }
        do { return try AmbientBatch.decode(data) }
        catch { throw AmbientProcessorError.invalidResponse }
    }
}
