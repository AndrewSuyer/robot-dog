// Every byte must match apps/protocol-vectors.json, made by the Python reference encoder.
import Foundation
import XCTest

@testable import FengmaProtocol

final class VectorTests: XCTestCase {
    struct Case: Decodable {
        let name: String
        let cmd: UInt8
        let fields: [UInt8]
        let raw_packet: String
        let android_manufacturer_data: String
        let ios_service_uuids: [String]
    }

    struct Vectors: Decodable {
        let app_id: String
        let whitening_ch39_first_32: String
        let crc16_of_123456789: UInt16
        let cases: [Case]
    }

    static func hex(_ b: [UInt8]) -> String { b.map { String(format: "%02x", $0) }.joined() }

    static func bytes(_ s: String) -> [UInt8] {
        stride(from: 0, to: s.count, by: 2).map {
            let i = s.index(s.startIndex, offsetBy: $0)
            return UInt8(s[i..<s.index(i, offsetBy: 2)], radix: 16)!
        }
    }

    func load() throws -> Vectors {
        let url = URL(fileURLWithPath: #filePath)  // apps/ios/Tests/FengmaProtocolTests/x.swift
            .deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("protocol-vectors.json")
        return try JSONDecoder().decode(Vectors.self, from: Data(contentsOf: url))
    }

    func testBuildingBlocks() throws {
        let v = try load()
        XCTAssertEqual(Self.hex(Fengma.whitening(channel: 39, length: 32)), v.whitening_ch39_first_32)
        XCTAssertEqual(Fengma.crc16(Array("123456789".utf8)), v.crc16_of_123456789)
        XCTAssertEqual(Fengma.swapBits(0x01), 0x80)
    }

    func testEveryCaseMatchesThePythonEncoder() throws {
        let v = try load()
        let app = Self.bytes(v.app_id)
        XCTAssertFalse(v.cases.isEmpty)
        for c in v.cases {
            XCTAssertEqual(Self.hex(Fengma.rawPacket(appID: app, cmd: c.cmd, fields: c.fields)), c.raw_packet, c.name)
            XCTAssertEqual(
                Self.hex(Fengma.manufacturerData(appID: app, cmd: c.cmd, fields: c.fields)),
                c.android_manufacturer_data, c.name)
            XCTAssertEqual(Fengma.iosServiceUUIDs(appID: app, cmd: c.cmd, fields: c.fields), c.ios_service_uuids, c.name)
        }
    }

    func testTrickButtonsAreDistinctAndAppIDsValid() {
        let states = ButtonState.tricks.map { $0.state.fields }
        XCTAssertEqual(Set(states.map { $0.description }).count, states.count)
        for _ in 0..<50 { XCTAssertFalse(Fengma.newAppID().contains(0)) }
    }
}
