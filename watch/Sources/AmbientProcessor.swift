import Foundation

enum AmbientProcessorError: LocalizedError {
    case invalidURL
    case invalidToken
    case recordingTooLarge
    case remoteStatus(Int)
    case invalidResponse
    case invalidInvitation
    case rejectedCode
    case unsupportedGateway

    var errorDescription: String? {
        switch self {
        case .invalidURL: return "Enter the HTTPS address of your Ambient service."
        case .invalidToken: return "Enter your Ambient service access code."
        case .recordingTooLarge: return "This recording is too large to send."
        case .remoteStatus(let code): return "The Ambient service returned HTTP \(code)."
        case .invalidResponse: return "The Ambient service response couldn’t be read."
        case .invalidInvitation: return "Pairing failed. Get a fresh invitation from your gateway and try again."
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

    struct Invitation {
        let endpoint: URL
        let pin: String

        init?(_ input: String) {
            let parts = input.split(whereSeparator: { $0.isWhitespace })
            guard parts.count == 2,
                  parts[0].range(of: #"^[a-zA-Z0-9][a-zA-Z0-9.\-]*(?::[0-9]{1,5})?$"#,
                                 options: .regularExpression) != nil,
                  parts[1].utf8.count == 8, parts[1].utf8.allSatisfy({ (48...57).contains($0) }),
                  let url = AmbientProcessor.destination("https://" + parts[0] + "/ambient"),
                  (1...65535).contains(url.port ?? 443) else { return nil }
            endpoint = url
            pin = String(parts[1])
        }
    }

    static func redeem(_ invitation: Invitation) async throws -> String {
        var request = try authorizedRequest(endpoint: invitation.endpoint, token: invitation.pin)
        request.httpMethod = "POST"
        request.setValue("application/vnd.cronicle.watch-pair", forHTTPHeaderField: "Content-Type")
        request.timeoutInterval = 12
        let (data, response) = try await gatewayResponse(for: request)
        struct Receipt: Decodable { let access_code: String }
        guard (response as? HTTPURLResponse)?.statusCode == 200, data.count <= 2048,
              let receipt = try? JSONDecoder().decode(Receipt.self, from: data),
              (16...256).contains(receipt.access_code.utf8.count),
              receipt.access_code.utf8.allSatisfy({ (33...126).contains($0) }) else {
            throw AmbientProcessorError.invalidInvitation
        }
        return receipt.access_code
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
        let (_, response) = try await gatewayResponse(for: request)
        guard let http = response as? HTTPURLResponse else { throw AmbientProcessorError.invalidResponse }
        if http.statusCode == 401 { throw AmbientProcessorError.rejectedCode }
        guard http.statusCode == 204, http.value(forHTTPHeaderField: "X-Cronicle-Ambient") == "1" else {
            throw AmbientProcessorError.unsupportedGateway
        }
    }

    private static func gatewayResponse(for request: URLRequest) async throws -> (Data, URLResponse) {
        #if DEBUG && targetEnvironment(simulator)
        if let url = request.url, url.host == "cronicle-test.invalid",
           let receipt = ProcessInfo.processInfo.environment["CRONICLE_TEST_GATEWAY_RECEIPT"] {
            if request.httpMethod == "POST" {
                guard request.value(forHTTPHeaderField: "Content-Type") == "application/vnd.cronicle.watch-pair",
                      request.value(forHTTPHeaderField: "Authorization") == "Bearer 12345678",
                      request.httpBody == nil, request.httpBodyStream == nil,
                      let response = HTTPURLResponse(url: url, statusCode: 200, httpVersion: nil, headerFields: nil)
                else { throw AmbientProcessorError.invalidInvitation }
                return (Data(#"{"access_code":"simulator-gateway-code"}"#.utf8), response)
            }
            let headers = receipt == "verified" ? ["X-Cronicle-Ambient": "1"] : [:]
            guard request.httpMethod == "HEAD", request.httpBody == nil, request.httpBodyStream == nil,
                  request.value(forHTTPHeaderField: "Authorization") == "Bearer simulator-gateway-code",
                  let response = HTTPURLResponse(url: url, statusCode: 204, httpVersion: nil, headerFields: headers)
            else { throw AmbientProcessorError.invalidResponse }
            return (Data(), response)
        }
        #endif
        let configuration = URLSessionConfiguration.ephemeral
        configuration.timeoutIntervalForResource = 15
        let session = URLSession(configuration: configuration, delegate: AmbientRedirectPolicy(), delegateQueue: nil)
        defer { session.finishTasksAndInvalidate() }
        return try await session.data(for: request)
    }

    static func propose(file: URL, endpoint: URL, token: String) async throws -> AmbientBatch {
        var request = try authorizedRequest(endpoint: endpoint, token: token)
        let size = try file.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
        guard (1...2_000_000).contains(size) else { throw AmbientProcessorError.recordingTooLarge }
        request.httpMethod = "POST"
        request.timeoutInterval = 60
        request.setValue("2", forHTTPHeaderField: "X-Cronicle-Ambient-Version")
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
