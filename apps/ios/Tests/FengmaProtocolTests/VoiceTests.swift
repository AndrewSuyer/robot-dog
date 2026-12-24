// The phone must understand speech exactly as the laptop does: replay Python's answers.
import Foundation
import XCTest

@testable import FengmaProtocol

final class VoiceTests: XCTestCase {
    struct File: Decodable {
        struct Case: Decodable {
            let alternatives: [String]
            let wake: String?
            let label: String?
        }
        let tests: [Case]
    }

    func testSameAnswersAsThePythonParser() throws {
        let voice = try DogVoice.bundled()
        let url = Bundle.module.url(forResource: "voice-commands", withExtension: "json")!
        let cases = try JSONDecoder().decode(File.self, from: Data(contentsOf: url)).tests
        XCTAssertGreaterThan(cases.count, 10)
        for c in cases {
            XCTAssertEqual(voice.parseAlternatives(c.alternatives, wake: c.wake)?.label, c.label, "\(c.alternatives) wake=\(c.wake ?? "-")")
        }
    }

    func testEveryPhraseMapsToSomethingTheDogCanDo() throws {
        let voice = try DogVoice.bundled()
        XCTAssertEqual(Set(voice.order), Set(voice.phrases.keys))
        for (phrase, action) in voice.phrases {
            switch action.kind {
            case "trick": XCTAssertNotNil(ButtonState.forTrick(action.trick!), phrase)
            case "motion": XCTAssertNotNil(Action.forMotion(action.motion!), phrase)
            case "routine": XCTAssertNotNil(voice.routines[action.routine!], phrase)
            default: break
            }
        }
        for (_, steps) in voice.routines {
            for s in steps where s.kind == "move" { XCTAssertNotNil(Action.forMotion(s.motion!)) }
            for s in steps where s.kind == "trick" { XCTAssertNotNil(ButtonState.forTrick(s.trick!)) }
        }
        XCTAssertEqual(DogVoice.clean("Who\u{2019}s a good boy?"), "who's a good boy")
        XCTAssertEqual(DogVoice.clean("Do push-ups!"), "do push ups")
        XCTAssertEqual(voice.parse(DogVoice.clean("High 5!"))?.label, "greet")
        XCTAssertEqual(voice.parse(DogVoice.clean("Who\u{2019}s a good boy?"))?.label, "happy")
        XCTAssertTrue(voice.wantsStop("shut up"))
        XCTAssertFalse(voice.wantsStop("shut"))
    }
}
