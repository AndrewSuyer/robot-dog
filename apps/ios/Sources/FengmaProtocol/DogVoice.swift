// Voice commands on the phone: the same phrases, routines and choice rules as the laptop
// (src/robodog/voice/commands.py), loaded from voice-commands.json, which Python generates.
// The speech recogniser (Apple's, in the app) supplies its best guesses; this decides what
// they mean. Tests replay the file's own test list, so the answers match Python's exactly.
import Foundation

public struct VoiceAction: Decodable, Equatable, Sendable {
    public let label: String
    public let kind: String  // "stop" | "trick" | "motion" | "routine" | "show"
    public let trick: String?  // robodog trick name, e.g. "sit_down"
    public let motion: String?  // "forward" | "backward" | "turn_left" | "turn_right"
    public let seconds: Double?
    public let routine: String?

    public var isStop: Bool { kind == "stop" }
    var moves: Bool { kind == "motion" || kind == "routine" }
}

public struct RoutineStep: Decodable, Sendable {
    public let kind: String  // "move" | "trick" | "wait"
    public let motion: String?
    public let trick: String?
    public let seconds: Double
}

public struct DogVoice: Decodable, Sendable {
    public let order: [String]
    public let phrases: [String: VoiceAction]
    public let routines: [String: [RoutineStep]]
    let unknown_token: String

    /// The table shipped inside the package (Resources/voice-commands.json).
    public static func bundled() throws -> DogVoice {
        guard let url = Bundle.module.url(forResource: "voice-commands", withExtension: "json") else {
            throw CocoaError(.fileNoSuchFile)
        }
        return try JSONDecoder().decode(DogVoice.self, from: Data(contentsOf: url))
    }

    private func words(_ text: String) -> [String] {
        text.lowercased().replacingOccurrences(of: unknown_token, with: " ")
            .split(whereSeparator: { $0 == " " }).map(String.init)
    }

    /// The phrase an utterance stands for: any stop phrase wins, else the longest phrase.
    /// With a wake word, everything except stopping needs it in the same utterance.
    public func match(_ text: String, wake: String? = nil) -> String? {
        let padded = " " + words(text).joined(separator: " ") + " "
        let found = order.filter { padded.contains(" \($0) ") }
        if found.isEmpty { return nil }
        let stops = found.filter { phrases[$0]!.isStop }
        if !stops.isEmpty { return longest(stops) }
        if let wake, !padded.contains(" \(wake.lowercased()) ") { return nil }
        return longest(found)
    }

    private func longest(_ list: [String]) -> String {
        var best = list[0]
        for p in list.dropFirst() where p.count > best.count { best = p }  // ties: earlier wins
        return best
    }

    public func parse(_ text: String, wake: String? = nil) -> VoiceAction? {
        match(text, wake: wake).flatMap { phrases[$0] }
    }

    /// Choose among the recogniser's guesses (best first), with the laptop's safety rules:
    /// a stop in the top two guesses wins; moving needs the top guess and a phrase covering
    /// every word heard, with nothing unrecognised; otherwise the best-covering guess wins.
    public func parseAlternatives(_ alternatives: [String], wake: String? = nil) -> VoiceAction? {
        var best: (coverage: Double, phrase: String)?
        for (rank, text) in alternatives.enumerated() {
            guard let phrase = match(text, wake: wake), let action = phrases[phrase] else { continue }
            if rank <= 1 && action.isStop { return action }
            let ignore: Set<String> = [unknown_token, (wake ?? "").lowercased()]
            let heard = text.lowercased().split(separator: " ").map(String.init).filter { !ignore.contains($0) }
            let coverage = Double(phrase.split(separator: " ").count) / Double(max(1, heard.count))
            let unrecognised = text.lowercased().split(separator: " ").contains { String($0) == unknown_token }
            if action.moves && (rank > 0 || coverage < 1 || unrecognised) { continue }
            if best == nil || coverage > best!.coverage { best = (coverage, phrase) }
        }
        return best.flatMap { phrases[$0.phrase] }
    }

    /// A phone recogniser's text in the phrase table's form: "Who’s a good boy?" ->
    /// "who's a good boy", "Push-up!" -> "push up", "High 5" -> "high five".
    public static func clean(_ s: String) -> String {
        let plain = s.lowercased().replacingOccurrences(of: "\u{2019}", with: "'")
            .replacingOccurrences(of: "-", with: " ")
        let kept = plain.filter { $0.isLetter || $0.isNumber || $0 == " " || $0 == "'" }
        // recognisers write numbers as digits ("high 5"); the phrases spell them out
        return kept.split(separator: " ").map { numberWords[String($0)] ?? String($0) }
            .joined(separator: " ")
    }

    static let numberWords = [
        "0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six",
        "7": "seven", "8": "eight", "9": "nine", "10": "ten",
    ]

    /// For partial results while the person is still speaking: react to stop words at once.
    public func wantsStop(_ partial: String) -> Bool { parse(partial)?.isStop ?? false }
}

extension ButtonState {
    /// The dog button for a robodog trick name ("sit_down", "music", ...).
    public static func forTrick(_ name: String) -> ButtonState? {
        switch name {
        case "sit_down": return .init(action: .sitDown)
        case "get_down": return .init(action: .getDown)
        case "greet": return .init(action: .greet)
        case "urinate": return .init(action: .urinate)
        case "dance": return .init(action: .dance)
        case "coquetry": return .init(action: .coquetry)
        case "blessing": return .init(action: .blessing)
        case "kungfu": return .init(action: .kungfu)
        case "swim": return .init(action: .swim)
        case "patrol": return .init(action: .patrol)
        case "handstand": return .init(action: .handstand)
        case "push_up": return .init(action: .pushUp)
        case "music": return .init(flags: Flag.music, data2: 0x04)
        case "light": return .init(flags: Flag.light)
        case "study": return .init(flags: Flag.study)
        case "ai": return .init(flags: Flag.ai)
        default: return nil
        }
    }
}

extension Action {
    /// The dog button for a robodog motion name.
    public static func forMotion(_ name: String) -> Action? {
        ["forward": .forward, "backward": .backward, "turn_left": .turnLeft, "turn_right": .turnRight,
         "stop": .stop][name]
    }
}
