// The FENG MA "Atlas" dog's radio protocol, ported from the Python reference
// (src/robodog/dog/protocols/fengma.py; docs/protocols/fengma-ble.md).
//
// The dog has a cheap 2.4 GHz receiver, not real Bluetooth. A phone can still reach it: it
// pre-whitens a 22-byte packet so the BLE radio's own whitening cancels out, and the raw
// packet appears on air at 2480 MHz (BLE channel 39). Android sends the packet as manufacturer
// data; iOS can't, so the vendor's iPhone app hides it in 13 16-bit service UUIDs. This file
// builds both. Its tests compare every byte with apps/protocol-vectors.json.

import Foundation

public enum Action: UInt8, CaseIterable, Sendable {
    case none = 0, stop = 1, forward = 2, backward = 3, turnLeft = 4, turnRight = 5
    case sitDown = 6, getDown = 7, coquetry = 8, urinate = 9, greet = 10, handstand = 11
    case pushUp = 12, dance = 13, kungfu = 14, swim = 15, blessing = 16, patrol = 17
}

public enum Flag {
    public static let music: UInt8 = 0x01
    public static let programMode: UInt8 = 0x02
    public static let study: UInt8 = 0x10
    public static let ai: UInt8 = 0x20
    public static let light: UInt8 = 0x80
}

/// Everything a command packet carries in bytes 14-18.
public struct ButtonState: Equatable, Sendable {
    public var legs: (UInt8, UInt8) = (0, 0)  // bytes 14-15: leg pose nibbles (no effect on the Atlas)
    public var data2: UInt8 = 0  // byte 16 (0x04 with music)
    public var flags: UInt8 = 0  // byte 17
    public var action: Action = .none  // byte 18: the held button

    public init(action: Action = .none, flags: UInt8 = 0, data2: UInt8 = 0) {
        self.action = action
        self.flags = flags
        self.data2 = data2
    }

    public var fields: [UInt8] { [legs.0, legs.1, data2, flags, action.rawValue] }

    public static func == (a: ButtonState, b: ButtonState) -> Bool { a.fields == b.fields }

    public static let idle = ButtonState()

    /// The app's buttons, by the names the robodog project uses for tricks.
    public static let tricks: [(name: String, state: ButtonState)] = [
        ("sit", .init(action: .sitDown)), ("lie down", .init(action: .getDown)),
        ("greet", .init(action: .greet)), ("pee", .init(action: .urinate)),
        ("dance", .init(action: .dance)), ("roll over", .init(action: .coquetry)),
        ("beg", .init(action: .blessing)), ("kung fu", .init(action: .kungfu)),
        ("swim", .init(action: .swim)), ("patrol", .init(action: .patrol)),
        ("handstand", .init(action: .handstand)), ("push-up", .init(action: .pushUp)),
        ("music", .init(flags: Flag.music, data2: 0x04)), ("light", .init(flags: Flag.light)),
        ("study", .init(flags: Flag.study)), ("talk", .init(flags: Flag.ai)),
    ]
}

public enum Fengma {
    public static let manufacturerID: UInt16 = 0x0006
    public static let channel = 39
    public static let androidPDUOffset = 13
    public static let iosPDUOffset = 16
    public static let cmdPair: UInt8 = 0xD0  // "match code"
    public static let cmdData: UInt8 = 0xE0
    /// How long the vendor app holds a momentary button (tricks, Stop), in seconds.
    public static let pressSeconds = 0.5

    static let template: [UInt8] = [
        0xAA, 0x70, 0xC3, 0xC2, 0xC1, 0xC0, 0x3F, 0xC0, 0x61, 0x23, 0x12, 0x34, 0x56, 0x78,
        0x00, 0x00, 0x00, 0x07, 0x00, 0x9F, 0x00, 0x00,
    ]
    static let syncAddress: [UInt8] = [0xC3, 0xC2, 0xC1, 0xC0]
    static let mid: UInt8 = 0x54
    static let mask: [UInt8] = [0x80, 0xF5, 0x3B, 0x0D, 0x6D, 0x2A, 0xF9, 0xBC, 0x51, 0x8E, 0x4C, 0xFD]

    /// Reverse the bit order (BLE sends LSB first; the toy radio expects MSB first).
    public static func swapBits(_ v: UInt8) -> UInt8 {
        var r: UInt8 = 0
        for i in 0..<8 where v & (1 << i) != 0 { r |= 1 << (7 - i) }
        return r
    }

    /// BLE data-whitening keystream for `channel`, starting `offset` bytes into the PDU.
    public static func whitening(channel: Int, length: Int, offset: Int = 0) -> [UInt8] {
        var coeff = Int(swapBits(UInt8(channel))) | 0x02
        var out: [UInt8] = []
        for i in 0..<(offset + length) {
            var b = 0
            var m = 1
            while m < 0x100 {
                if coeff & 0x80 != 0 {
                    coeff ^= 0x11
                    b |= m
                }
                coeff = (coeff << 1) & 0xFF
                m <<= 1
            }
            if i >= offset { out.append(UInt8(b)) }
        }
        return out
    }

    /// CRC-16/CCITT (poly 0x1021, init 0xFFFF), byte-wise form used by the vendor app.
    public static func crc16(_ data: [UInt8], start: UInt16 = 0xFFFF) -> UInt16 {
        var crc = Int(start)
        for byte in data {
            crc = (((crc << 8) | (crc >> 8)) & 0xFFFF) ^ Int(byte)
            crc ^= (crc & 0xFF) >> 4
            crc ^= (crc << 12) & 0xFFFF
            crc ^= ((crc & 0xFF) << 5) & 0xFFFF
        }
        return UInt16(crc)
    }

    /// The 22-byte packet as the dog's receiver sees it (before bit reversal and whitening).
    public static func rawPacket(appID: [UInt8], cmd: UInt8, fields: [UInt8]) -> [UInt8] {
        precondition(appID.count == 4 && fields.count == 5)
        var a = template
        a.replaceSubrange(2..<6, with: syncAddress)
        a[8] = cmd
        a[9] = mid
        a.replaceSubrange(10..<14, with: appID)
        a.replaceSubrange(14..<19, with: fields)
        a[19] = UInt8(a[8..<19].reduce(0) { ($0 + Int($1)) } & 0xFF)
        for i in 0..<12 { a[8 + i] ^= mask[i] }
        let crc = crc16(Array(a[1..<6]) + Array(a[8..<20]))
        a[20] = UInt8(crc >> 8)
        a[21] = UInt8(crc & 0xFF)
        return a
    }

    /// The packet ready for a BLE radio to whiten, for a payload at `pduOffset` in the PDU.
    public static func encodePacket(
        appID: [UInt8], cmd: UInt8, fields: [UInt8], pduOffset: Int = androidPDUOffset
    ) -> [UInt8] {
        let raw = rawPacket(appID: appID, cmd: cmd, fields: fields)
        let key = whitening(channel: channel, length: raw.count, offset: pduOffset)
        return zip(raw, key).map { swapBits($0) ^ $1 }
    }

    /// Android: manufacturer-specific data after the company id (a 0x00 pad byte + packet).
    public static func manufacturerData(appID: [UInt8], cmd: UInt8, fields: [UInt8]) -> [UInt8] {
        [0x00] + encodePacket(appID: appID, cmd: cmd, fields: fields)
    }

    /// iPhone: 13 16-bit service UUIDs (`CBUUID(string:)` form), 02 0B 0B + packet + 00.
    public static func iosServiceUUIDs(appID: [UInt8], cmd: UInt8, fields: [UInt8]) -> [String] {
        let blob = [0x02, 0x0B, 0x0B]
            + encodePacket(appID: appID, cmd: cmd, fields: fields, pduOffset: iosPDUOffset) + [0x00]
        return stride(from: 0, to: blob.count, by: 2).map {
            String(format: "%02X%02X", blob[$0 + 1], blob[$0])  // little-endian on air
        }
    }

    /// A fresh app id: 4 random bytes, each 1-255 (the vendor app's rule).
    public static func newAppID() -> [UInt8] { (0..<4).map { _ in UInt8.random(in: 1...255) } }
}
