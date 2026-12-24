// swift-tools-version:5.9
// The dog protocol for the iPhone app, as a Swift package. It is plain Swift + Foundation, so
// it builds and tests on Linux too (`just ios-test`, in `nix develop .#apps`). The app itself
// (RoboDog/) adds SwiftUI + CoreBluetooth and needs Xcode on a Mac; see README.md.
import PackageDescription

let package = Package(
    name: "FengmaProtocol",
    platforms: [.iOS(.v16), .macOS(.v13)],
    products: [.library(name: "FengmaProtocol", targets: ["FengmaProtocol"])],
    targets: [
        .target(name: "FengmaProtocol", resources: [.copy("Resources/voice-commands.json")]),
        .testTarget(name: "FengmaProtocolTests", dependencies: ["FengmaProtocol"]),
    ]
)
