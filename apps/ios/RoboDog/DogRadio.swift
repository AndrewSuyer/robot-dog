// Talks to the dog the way the vendor's iPhone app does: by *advertising* 13 16-bit service
// UUIDs that carry the dog's radio packet (FengmaProtocol.iosServiceUUIDs). There is no
// connection and no reply; the advertisement just keeps repeating the current button state.
//
// Safety, as everywhere in robodog: Stop as soon as Bluetooth is on, Stop when the app leaves
// the screen, and held moves need renewing (deadman): if the finger's updates stop for
// 0.5 s, the dog is told to Stop.
import CoreBluetooth
import FengmaProtocol
import Foundation

@MainActor
final class DogRadio: NSObject, ObservableObject {
    @Published private(set) var ready = false
    @Published private(set) var status = "Bluetooth is starting…"

    private var manager: CBPeripheralManager!
    private let appID: [UInt8]
    private var releaseTask: Task<Void, Never>?
    private var holding: Action?
    private var lastRenew = Date.distantPast
    private var deadman: Timer?

    override init() {
        appID = DogRadio.loadAppID()
        super.init()
        manager = CBPeripheralManager(delegate: self, queue: nil)
        deadman = Timer.scheduledTimer(withTimeInterval: 0.1, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.checkDeadman() }
        }
    }

    /// The dog remembers the app id it paired with, so keep ours forever (like the vendor app).
    private static func loadAppID() -> [UInt8] {
        let key = "fengmaAppID"
        if let saved = UserDefaults.standard.array(forKey: key) as? [Int], saved.count == 4 {
            return saved.map { UInt8($0) }
        }
        let fresh = Fengma.newAppID()
        UserDefaults.standard.set(fresh.map { Int($0) }, forKey: key)
        return fresh
    }

    // MARK: - what the buttons call

    /// Like the vendor app's "connect": send the match code for 3 s, with the dog just switched on.
    func pair() async {
        advertise(cmd: Fengma.cmdPair, fields: [0, 0, 0, 0, 0])
        status = "Pairing… (switch the dog on just before)"
        try? await Task.sleep(for: .seconds(3))
        set(.idle)
        status = "Paired (if the dog chimed)"
    }

    /// Keep moving while a button is held; call again at least every 0.5 s.
    func hold(_ action: Action) {
        lastRenew = Date()
        if holding != action {
            holding = action
            set(ButtonState(action: action))
        }
    }

    /// A momentary button (trick, light, music): pressed for 0.5 s, then released.
    func press(_ state: ButtonState) {
        holding = nil
        set(state)
        releaseTask = Task { [weak self] in
            try? await Task.sleep(for: .seconds(Fengma.pressSeconds))
            guard !Task.isCancelled else { return }
            self?.set(.idle)
        }
    }

    func stop() { press(ButtonState(action: .stop)) }

    /// The app is leaving the screen: Stop, then go quiet (iOS would strip the UUIDs anyway).
    func stopAndGoQuiet() {
        stop()
        Task { [weak self] in
            try? await Task.sleep(for: .seconds(0.7))
            self?.manager.stopAdvertising()
        }
    }

    // MARK: - internals

    private func checkDeadman() {
        if holding != nil, Date().timeIntervalSince(lastRenew) > 0.5 { stop() }
    }

    private func set(_ state: ButtonState) {
        releaseTask?.cancel()
        advertise(cmd: Fengma.cmdData, fields: state.fields)
    }

    private func advertise(cmd: UInt8, fields: [UInt8]) {
        guard manager.state == .poweredOn else { return }
        let uuids = Fengma.iosServiceUUIDs(appID: appID, cmd: cmd, fields: fields)
        manager.stopAdvertising()
        // Only service UUIDs: no name, so all 13 fit in the 31-byte advertisement.
        manager.startAdvertising([CBAdvertisementDataServiceUUIDsKey: uuids.map { CBUUID(string: $0) }])
    }
}

extension DogRadio: CBPeripheralManagerDelegate {
    nonisolated func peripheralManagerDidUpdateState(_ peripheral: CBPeripheralManager) {
        let state = peripheral.state
        Task { @MainActor in
            self.ready = state == .poweredOn
            switch state {
            case .poweredOn:
                self.status = "Ready"
                self.stop()  // safety: Stop first
            case .unauthorized: self.status = "Allow Bluetooth for robodog in Settings"
            case .poweredOff: self.status = "Turn Bluetooth on"
            default: self.status = "Bluetooth unavailable"
            }
        }
    }
}
