import Foundation

enum AmbientProcessorError: LocalizedError {
    case invalidURL
    case invalidToken
    case recordingTooLarge
    case remoteStatus(Int)
    case invalidResponse
    case rejectedCode
    case unsupportedGateway

    var errorDescription: String? {
        switch self {
        case .invalidURL: return "Enter the HTTPS address of your Ambient service."
        case .invalidToken: return "Enter your Ambient service access code."
        case .recordingTooLarge: return "This recording is too large to send."
        case .remoteStatus(let code): return "The Ambient service returned HTTP \(code)."
        case .invalidResponse: return "The Ambient service response couldn’t be read."
        case .rejectedCode: return "The gateway rejected the access code."
        case .unsupportedGateway: return "Check the gateway address and allow HTTPS HEAD requests on a current Cronicle gateway."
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

    private static func authorizedRequest(endpoint: URL, token: String) throws -> URLRequest {
        guard !token.isEmpty, token.utf8.count <= 256,
              token.utf8.allSatisfy({ $0 >= 33 && $0 <= 126 }) else {
            throw AmbientProcessorError.invalidToken
        }
        var request = URLRequest(url: endpoint, cachePolicy: .reloadIgnoringLocalCacheData)
        request.setValue("Bearer " + token, forHTTPHeaderField: "Authorization")
        return request
    }

    static func verifyGateway(endpoint: URL, token: String) async throws {
        var request = try authorizedRequest(endpoint: endpoint, token: token)
        request.httpMethod = "HEAD"
        request.timeoutInterval = 12
        let response = try await verificationResponse(for: request)
        guard let http = response as? HTTPURLResponse else { throw AmbientProcessorError.invalidResponse }
        if http.statusCode == 401 { throw AmbientProcessorError.rejectedCode }
        guard http.statusCode == 204, http.value(forHTTPHeaderField: "X-Cronicle-Ambient") == "1" else {
            throw AmbientProcessorError.unsupportedGateway
        }
    }

    private static func verificationResponse(for request: URLRequest) async throws -> URLResponse {
        #if DEBUG && targetEnvironment(simulator)
        if let url = request.url, url.host == "cronicle-test.invalid",
           let receipt = ProcessInfo.processInfo.environment["CRONICLE_TEST_GATEWAY_RECEIPT"] {
            let headers = receipt == "verified" ? ["X-Cronicle-Ambient": "1"] : [:]
            guard request.httpMethod == "HEAD", request.httpBody == nil, request.httpBodyStream == nil,
                  request.value(forHTTPHeaderField: "Authorization") == "Bearer simulator-gateway-code",
                  let response = HTTPURLResponse(url: url, statusCode: 204, httpVersion: nil, headerFields: headers)
            else { throw AmbientProcessorError.invalidResponse }
            return response
        }
        #endif
        let configuration = URLSessionConfiguration.ephemeral
        configuration.timeoutIntervalForResource = 15
        let session = URLSession(configuration: configuration, delegate: AmbientRedirectPolicy(), delegateQueue: nil)
        defer { session.finishTasksAndInvalidate() }
        let (_, response) = try await session.data(for: request)
        return response
    }

    static func propose(file: URL, endpoint: URL, token: String) async throws -> [AmbientProposal] {
        var request = try authorizedRequest(endpoint: endpoint, token: token)
        let size = try file.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
        guard (1...2_000_000).contains(size) else { throw AmbientProcessorError.recordingTooLarge }
        request.httpMethod = "POST"
        request.timeoutInterval = 60
        request.setValue("audio/mp4", forHTTPHeaderField: "Content-Type")
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        #if DEBUG
        if endpoint.absoluteString == "https://cronicle-test.invalid/ambient",
           let fixture = ProcessInfo.processInfo.environment["CRONICLE_TEST_AUDIO"],
           let expectedAudio = Data(base64Encoded: fixture) {
            guard try Data(contentsOf: file) == expectedAudio,
                  expectedAudio.count > 8, expectedAudio[4..<8] == Data("ftyp".utf8),
                  request.httpMethod == "POST",
                  request.value(forHTTPHeaderField: "Content-Type") == "audio/mp4",
                  request.value(forHTTPHeaderField: "Authorization") == "Bearer simulator-access" else {
                throw AmbientProcessorError.invalidResponse
            }
            return try AmbientBatch.decode(Data("""
            {"schema_version":1,"proposals":[
              {"action":"add","title":"Gather supplies"},
              {"action":"add","title":"Check calendar"}
            ]}
            """.utf8))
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
