// The robodog iPhone app (ADR 0006). Two tabs:
// - Direct: drive the dog from the phone itself over Bluetooth (no laptop needed), with the
//   laptop's video on top when the laptop is running.
// - Laptop: the full web app from `robodog web --phone` (video, map, voice).
// [Unverified]: written on Linux, where the iOS SDK isn't available. The protocol module it
// uses is tested byte for byte (`just ios-test`); this UI and the Bluetooth calls need a Mac.
import FengmaProtocol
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
    @State private var tab = 0

    var body: some View {
        TabView(selection: $tab) {
            DirectView(radio: radio, laptopLink: $laptopLink)
                .tabItem { Label("Direct", systemImage: "dot.radiowaves.left.and.right") }
                .tag(0)
            LaptopView(laptopLink: $laptopLink)
                .tabItem { Label("Laptop", systemImage: "laptopcomputer") }
                .tag(1)
        }
        .preferredColorScheme(.dark)
        // "Open in the robodog app" on the phone web page: take its link (home network only)
        .onOpenURL { url in
            if let link = DeepLink.laptopURL(from: url.absoluteString) {
                laptopLink = link
                tab = 0  // Direct: drive over Bluetooth with the laptop's video on top
            }
        }
    }
}
