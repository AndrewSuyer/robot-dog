// The robodog iPhone app (ADR 0006). Two tabs:
// - Direct: drive the dog from the phone itself over Bluetooth (no laptop needed), with the
//   laptop's video on top when the laptop is running.
// - Laptop: the full web app from `robodog web --phone` (video, map, voice).
// [Unverified]: written on Linux, where the iOS SDK isn't available. The protocol module it
// uses is tested byte for byte (`just ios-test`); this UI and the Bluetooth calls need a Mac.
import SwiftUI

@main
struct RoboDogApp: App {
    var body: some Scene {
        WindowGroup { RootView() }
    }
}

struct RootView: View {
    @StateObject private var radio = DogRadio()
    @AppStorage("laptopLink") private var laptopLink = ""

    var body: some View {
        TabView {
            DirectView(radio: radio, laptopLink: $laptopLink)
                .tabItem { Label("Direct", systemImage: "dot.radiowaves.left.and.right") }
            LaptopView(laptopLink: $laptopLink)
                .tabItem { Label("Laptop", systemImage: "laptopcomputer") }
        }
        .preferredColorScheme(.dark)
    }
}
