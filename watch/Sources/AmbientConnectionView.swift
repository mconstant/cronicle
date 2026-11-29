import SwiftUI

struct AmbientConnectionView: View {
    let onCredentialsChanged: (URL?) -> Void
    @State private var address: String
    @State private var code = ""
    @State private var savedCode: String?
    @State private var verification: Task<Void, Never>?
    @State private var verified = false
    @State private var error: String?

    init(endpoint: String, onCredentialsChanged: @escaping (URL?) -> Void) {
        self.onCredentialsChanged = onCredentialsChanged
        #if DEBUG && targetEnvironment(simulator)
        let environment = ProcessInfo.processInfo.environment
        if environment["CRONICLE_TEST_GATEWAY_RECEIPT"] != nil,
           let fixture = environment["CRONICLE_TEST_LEDGER"] {
            _address = State(initialValue: "https://cronicle-test.invalid/\(fixture)/ambient")
            _code = State(initialValue: "simulator-gateway-code")
            return
        }
        #endif
        _address = State(initialValue: endpoint)
    }

    var body: some View {
        Form {
            Section {
                TextField("HTTPS service URL", text: $address)
                    .accessibilityIdentifier("openai-gateway-url")
                SecureField(savedCode == nil ? "Gateway access code" : "Access code saved", text: $code)
            } header: {
                Text("OpenAI gateway")
            } footer: {
                Text("Use your Cronicle gateway URL and access code. Keep your OpenAI API key on the gateway.")
            }
            .disabled(verification != nil)
            Section {
                Button("Verify and save", action: verify)
                    .accessibilityIdentifier("openai-gateway-verify")
                    .disabled(verification != nil || AmbientProcessor.destination(address) == nil ||
                              (code.isEmpty && savedCode == nil))
                if verification != nil {
                    ProgressView("Checking gateway")
                }
                if verified {
                    Label("Gateway verified", systemImage: "checkmark.circle")
                        .accessibilityIdentifier("openai-gateway-verified")
                }
                if let error {
                    Text(error).font(.footnote)
                        .accessibilityIdentifier("openai-gateway-error")
                }
                if savedCode != nil {
                    Button("Forget saved code", role: .destructive, action: forgetCode)
                        .accessibilityIdentifier("openai-gateway-forget")
                        .disabled(verification != nil)
                }
            } footer: {
                Text("Verification sends no audio. Sending clips for review is a separate action.")
            }
        }
        .navigationTitle("Connect OpenAI")
        .onAppear(perform: loadSavedCode)
        .onChange(of: address) { _, _ in
            code = ""
            loadSavedCode()
        }
        .onChange(of: code) { _, value in
            if !value.isEmpty { verified = false }
            if !verified { error = nil }
        }
        .onDisappear {
            verification?.cancel()
            verification = nil
        }
    }

    private func loadSavedCode() {
        savedCode = AmbientProcessor.destination(address).flatMap { AmbientCredentials.read(for: $0) }
        verified = false
        error = nil
    }

    private func forgetCode() {
        guard let url = AmbientProcessor.destination(address), AmbientCredentials.remove(for: url) else {
            error = "The Watch couldn’t remove the saved access code."
            return
        }
        code = ""
        loadSavedCode()
        onCredentialsChanged(nil)
    }

    private func verify() {
        guard verification == nil, let url = AmbientProcessor.destination(address),
              let token = code.isEmpty ? savedCode : code else { return }
        verified = false
        error = nil
        verification = Task { @MainActor in
            do {
                try await AmbientProcessor.verifyGateway(endpoint: url, token: token)
                guard !Task.isCancelled else { return }
                if AmbientCredentials.save(token, for: url) {
                    savedCode = token
                    code = ""
                    onCredentialsChanged(url)
                    verified = true
                } else {
                    error = "The Watch couldn’t save the gateway access code."
                }
            } catch {
                guard !Task.isCancelled else { return }
                self.error = (error as? AmbientProcessorError)?.localizedDescription ??
                    "The Watch couldn’t reach your gateway."
            }
            verification = nil
        }
    }
}
