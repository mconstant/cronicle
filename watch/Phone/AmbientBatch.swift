import Foundation

struct AmbientProposal: Decodable, Equatable {
    enum Action: String, Decodable {
        case add
        case complete

        var label: String { self == .add ? "Add task" : "Complete task" }
    }

    let action: Action
    let title: String
}

struct AmbientBatch: Decodable {
    enum InvalidResponse: Error { case invalid }

    let schema_version: Int
    let proposals: [AmbientProposal]

    static func decode(_ data: Data) throws -> [AmbientProposal] {
        guard data.count <= 16_384 else { throw InvalidResponse.invalid }
        let batch = try JSONDecoder().decode(Self.self, from: data)
        guard batch.schema_version == 1, batch.proposals.count <= 12 else {
            throw InvalidResponse.invalid
        }
        var result: [AmbientProposal] = []
        for proposal in batch.proposals {
            let title = proposal.title.split(whereSeparator: \.isWhitespace).joined(separator: " ")
            guard !title.isEmpty, title.count <= 100,
                  title.unicodeScalars.allSatisfy({ !CharacterSet.controlCharacters.contains($0) }) else {
                throw InvalidResponse.invalid
            }
            if let index = result.firstIndex(where: { $0.title.caseInsensitiveCompare(title) == .orderedSame }) {
                result[index] = AmbientProposal(action: proposal.action, title: result[index].title)
            } else {
                result.append(AmbientProposal(action: proposal.action, title: title))
            }
        }
        return result
    }
}

extension WatchLedger {
    mutating func apply(_ proposal: AmbientProposal, at date: Date) {
        switch proposal.action {
        case .add:
            add(proposal.title)
        case .complete:
            let matches = tasks.filter { $0.title.caseInsensitiveCompare(proposal.title) == .orderedSame }
            if let open = matches.first(where: { !$0.done }) {
                complete(open.id, at: date)
            } else if matches.isEmpty, let id = add(proposal.title) {
                complete(id, at: date)
            }
        }
    }
}
