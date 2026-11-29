import Foundation
import Security

enum AmbientCredentials {
    #if DEBUG && targetEnvironment(simulator)
    private static func fixtureKey(for endpoint: URL) -> String? {
        guard endpoint.host == "cronicle-test.invalid",
              ProcessInfo.processInfo.environment["CRONICLE_TEST_GATEWAY_RECEIPT"] != nil
        else { return nil }
        return "cronicle.test.gateway." + endpoint.absoluteString
    }
    #endif

    private static func query(_ endpoint: URL) -> [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: "com.mconstant.cronicle.ambient",
            kSecAttrAccount as String: endpoint.absoluteString,
        ]
    }

    static func read(for endpoint: URL) -> String? {
        #if DEBUG && targetEnvironment(simulator)
        if let key = fixtureKey(for: endpoint) {
            return UserDefaults.standard.bool(forKey: key) ? "simulator-gateway-code" : nil
        }
        #endif
        var request = query(endpoint)
        request[kSecReturnData as String] = true
        request[kSecMatchLimit as String] = kSecMatchLimitOne
        var data: CFTypeRef?
        guard SecItemCopyMatching(request as CFDictionary, &data) == errSecSuccess,
              let bytes = data as? Data else { return nil }
        return String(data: bytes, encoding: .utf8)
    }

    @discardableResult
    static func save(_ token: String, for endpoint: URL) -> Bool {
        #if DEBUG && targetEnvironment(simulator)
        if let key = fixtureKey(for: endpoint) {
            guard token == "simulator-gateway-code" else { return false }
            UserDefaults.standard.set(true, forKey: key)
            return true
        }
        #endif
        let request = query(endpoint)
        let data = Data(token.utf8)
        let fields = [kSecValueData as String: data]
        let changed = SecItemUpdate(request as CFDictionary, fields as CFDictionary)
        if changed == errSecSuccess { return true }
        guard changed == errSecItemNotFound else { return false }
        var entry = request
        entry[kSecValueData as String] = data
        entry[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        return SecItemAdd(entry as CFDictionary, nil) == errSecSuccess
    }

    @discardableResult
    static func remove(for endpoint: URL) -> Bool {
        #if DEBUG && targetEnvironment(simulator)
        if let key = fixtureKey(for: endpoint) {
            UserDefaults.standard.removeObject(forKey: key)
            return true
        }
        #endif
        let status = SecItemDelete(query(endpoint) as CFDictionary)
        return status == errSecSuccess || status == errSecItemNotFound
    }
}
