// Drive the dog straight from the phone. The video panel shows the laptop's camera stream
// when a laptop link is set (Laptop tab); without the laptop there's no video.
import FengmaProtocol
import SwiftUI

struct DirectView: View {
    @ObservedObject var radio: DogRadio
    @Binding var laptopLink: String
    @State private var held: Action?
    @StateObject private var voice = VoiceControl()
    @Environment(\.scenePhase) private var phase
    private let tick = Timer.publish(every: 0.15, on: .main, in: .common).autoconnect()

    var body: some View {
        ScrollView {
            VStack(spacing: 12) {
                if let url = LaptopLink.video(from: laptopLink) {
                    WebImage(url: url)
                        .aspectRatio(4 / 3, contentMode: .fit)
                        .clipShape(RoundedRectangle(cornerRadius: 12))
                }
                Text(radio.status).font(.footnote).foregroundStyle(.secondary)
                Button {
                    held = nil
                    voice.cancelRoutine()  // or the routine's next step would move the dog again
                    radio.stop()
                } label: {
                    Text("STOP").font(.title.bold()).frame(maxWidth: .infinity).padding(.vertical, 10)
                }
                .buttonStyle(.borderedProminent).tint(.red)

                Grid(horizontalSpacing: 8, verticalSpacing: 8) {
                    GridRow {
                        Color.clear
                        HoldButton(symbol: "arrow.up", action: .forward, held: $held, radio: radio)
                        Color.clear
                    }
                    GridRow {
                        HoldButton(symbol: "arrow.counterclockwise", action: .turnLeft, held: $held, radio: radio)
                        HoldButton(symbol: "arrow.down", action: .backward, held: $held, radio: radio)
                        HoldButton(symbol: "arrow.clockwise", action: .turnRight, held: $held, radio: radio)
                    }
                }

                TalkButton(voice: voice, radio: radio)

                LazyVGrid(columns: Array(repeating: GridItem(.flexible()), count: 3), spacing: 8) {
                    ForEach(ButtonState.tricks, id: \.name) { trick in
                        Button(trick.name) {
                            voice.cancelRoutine()
                            radio.press(trick.state)
                        }
                            .frame(maxWidth: .infinity)
                            .buttonStyle(.bordered)
                    }
                }

                Button("Pair with the dog") { Task { await radio.pair() } }
                    .buttonStyle(.bordered)
                Text("Pair once: switch the dog on, then tap within a few seconds.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            .padding()
        }
        .onReceive(tick) { _ in
            if let action = held { radio.hold(action) }  // renew: the deadman needs it
        }
        .onChange(of: held) { _, now in
            if now != nil { voice.cancelRoutine() }  // an arrow pressed: it wins over a routine
        }
        .onChange(of: phase) { _, newPhase in
            if newPhase != .active {
                held = nil
                voice.cancel()  // a routine must not keep sending moves
                radio.stopAndGoQuiet()
            }
        }
    }
}

/// Press and hold to move; let go (or slide off) to stop.
struct HoldButton: View {
    let symbol: String
    let action: Action
    @Binding var held: Action?
    let radio: DogRadio

    var body: some View {
        Image(systemName: symbol)
            .font(.system(size: 30, weight: .semibold))
            .frame(maxWidth: .infinity, minHeight: 64)
            .background(held == action ? Color.orange : Color(white: 0.17))
            .clipShape(RoundedRectangle(cornerRadius: 12))
            .gesture(
                DragGesture(minimumDistance: 0)
                    .onChanged { _ in
                        if held != action {
                            held = action
                            radio.hold(action)
                        }
                    }
                    .onEnded { _ in
                        held = nil
                        radio.stop()
                    }
            )
            .accessibilityLabel(Text(String(describing: action)))
    }
}
