import Foundation
import Security

struct AmbientCredentials: Codable {
    let endpoint: String
    let token: String

    private static var query: [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: "com.mconstant.cronicle.ios.ambient",
            kSecAttrAccount as String: "gateway",
        ]
    }

    static func read() throws -> Self? {
        var request = query
        request[kSecReturnData as String] = true
        request[kSecMatchLimit as String] = kSecMatchLimitOne
        var result: CFTypeRef?
        let status = SecItemCopyMatching(request as CFDictionary, &result)
        if status == errSecItemNotFound { return nil }
        guard status == errSecSuccess, let data = result as? Data else { throw StorageError.unavailable }
        return try JSONDecoder().decode(Self.self, from: data)
    }

    func save() throws {
        let fields = [kSecValueData as String: try JSONEncoder().encode(self)]
        let updated = SecItemUpdate(Self.query as CFDictionary, fields as CFDictionary)
        if updated == errSecSuccess { return }
        guard updated == errSecItemNotFound else { throw StorageError.unavailable }
        var entry = Self.query.merging(fields) { _, new in new }
        entry[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        guard SecItemAdd(entry as CFDictionary, nil) == errSecSuccess else { throw StorageError.unavailable }
    }

    private enum StorageError: Error { case unavailable }
}
