import SwiftUI

struct AmbientConnectionView: View {
    let onCredentialsChanged: (URL?) -> Void
    @State private var address: String
    @State private var invitation = ""
    @State private var manual = false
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
            _invitation = State(initialValue: environment["CRONICLE_TEST_PAIR_INVITATION"] ?? "")
            return
        }
        #endif
        _address = State(initialValue: endpoint)
    }

    var body: some View {
        Form {
            if !manual {
                Section {
                    SecureField("Setup invitation", text: $invitation)
                        .accessibilityIdentifier("watch-invitation")
                    if let parsed = AmbientProcessor.Invitation(invitation) {
                        Text("Connect to " + (parsed.endpoint.host ?? "gateway"))
                            .font(.footnote)
                    }
                    Button("Pair Watch", action: pair)
                        .disabled(verification != nil || AmbientProcessor.Invitation(invitation) == nil)
                } header: {
                    Text("Pair with Hermes")
                } footer: {
                    Text("Enter the invitation shown on your Hermes host. You can paste it using the iPhone keyboard.")
                }
                .disabled(verification != nil)
            }
            Button(manual ? "Use setup invitation" : "Manual gateway setup") {
                if manual { code = "" }
                manual.toggle()
                error = nil
                verified = false
                invitation = ""
            }
            .disabled(verification != nil)
            if manual {
                Section {
                    TextField("HTTPS service URL", text: Binding(
                        get: { address },
                        set: { value in
                            address = value
                            code = ""
                            loadSavedCode()
                        }
                    ))
                        .accessibilityIdentifier("openai-gateway-url")
                    SecureField(savedCode == nil ? "Gateway access code" : "Access code saved", text: $code)
                } header: {
                    Text("Voice gateway")
                } footer: {
                    Text("Use the address and access code from your Cronicle gateway.")
                }
                .disabled(verification != nil)
            }
            Section {
                if manual {
                    Button("Verify and save", action: verify)
                        .accessibilityIdentifier("openai-gateway-verify")
                        .disabled(verification != nil || AmbientProcessor.destination(address) == nil ||
                                  (code.isEmpty && savedCode == nil))
                }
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
                if savedCode != nil, let host = AmbientProcessor.destination(address)?.host {
                    Text("Saved gateway: " + host)
                        .font(.footnote)
                    Button("Forget saved code", role: .destructive, action: forgetCode)
                        .accessibilityIdentifier("openai-gateway-forget")
                        .disabled(verification != nil)
                }
            } footer: {
                Text("Verification sends no audio. Sending clips for review is a separate action.")
            }
        }
        .navigationTitle("Connect voice")
        .onAppear(perform: loadSavedCode)
        .onChange(of: invitation) { _, input in
            if !input.isEmpty {
                verified = false
                error = nil
            }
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

    private func pair() {
        guard let parsed = AmbientProcessor.Invitation(invitation) else { return }
        connect(to: parsed.endpoint) { try await AmbientProcessor.redeem(parsed) }
    }

    private func verify() {
        guard verification == nil, let url = AmbientProcessor.destination(address),
              let token = code.isEmpty ? savedCode : code else { return }
        connect(to: url) { token }
    }

    private func connect(to url: URL, credential: @escaping () async throws -> String) {
        guard verification == nil else { return }
        verified = false
        error = nil
        verification = Task { @MainActor in
            do {
                let token = try await credential()
                try Task.checkCancellation()
                try await AmbientProcessor.verifyGateway(endpoint: url, token: token)
                guard !Task.isCancelled else { return }
                if AmbientCredentials.save(token, for: url) {
                    address = url.absoluteString
                    invitation = ""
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
