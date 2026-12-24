// Hold to talk, with no laptop: Apple's speech recogniser (on the phone when supported)
// turns speech into text guesses, and DogVoice (the same rules as the laptop's
// robodog.voice) decides what they mean. Stop words act on partial results, mid-sentence.
// Routines ("shake buttocks", "good boy", "fetch") run as a task that any new command
// cancels. [Unverified]: needs a Mac to build and an iPhone to try (H38).
import AVFoundation
import FengmaProtocol
import Speech
import SwiftUI

@MainActor
final class VoiceControl: ObservableObject {
    @Published private(set) var heard = ""
    @Published private(set) var listening = false

    private let voice = try? DogVoice.bundled()
    private let recognizer = SFSpeechRecognizer(locale: Locale(identifier: "en-US"))
    private let engine = AVAudioEngine()
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?
    private var running: Task<Void, Never>?  // the current routine or timed walk
    private var stoppedEarly = false
    private weak var radio: DogRadio?

    func start(radio: DogRadio) async {
        self.radio = radio
        guard await Self.authorize() else {
            heard = "Allow the microphone and speech recognition for robodog in Settings"
            return
        }
        guard let recognizer, recognizer.isAvailable, let voice else {
            heard = "Speech recognition isn't available right now"
            return
        }
        let request = SFSpeechAudioBufferRecognitionRequest()
        request.shouldReportPartialResults = true
        request.contextualStrings = Array(voice.order.prefix(100))  // hint: these phrases
        if recognizer.supportsOnDeviceRecognition { request.requiresOnDeviceRecognition = true }

        let session = AVAudioSession.sharedInstance()
        try? session.setCategory(.record, mode: .measurement, options: .duckOthers)
        try? session.setActive(true, options: .notifyOthersOnDeactivation)
        let input = engine.inputNode
        input.removeTap(onBus: 0)
        input.installTap(onBus: 0, bufferSize: 1024, format: input.outputFormat(forBus: 0)) { buffer, _ in
            request.append(buffer)
        }
        engine.prepare()
        do { try engine.start() } catch {
            heard = "The microphone didn't start: \(error.localizedDescription)"
            return
        }
        self.request = request
        listening = true
        stoppedEarly = false
        heard = "listening…"
        task = recognizer.recognitionTask(with: request) { [weak self] result, _ in
            guard let result else { return }
            let guesses = result.transcriptions.map { Self.clean($0.formattedString) }
            let final = result.isFinal
            Task { @MainActor in self?.handle(guesses, final: final) }
        }
    }

    /// A button was pressed (STOP, a trick, an arrow): it wins over a voice routine.
    func cancelRoutine() {
        running?.cancel()
        running = nil
    }

    /// The app is leaving the screen: stop listening and drop any routine or timed walk.
    func cancel() {
        running?.cancel()
        running = nil
        task?.cancel()
        finish()
    }

    /// The button was released: finish the utterance (the final result follows).
    func finish() {
        guard listening else { return }
        engine.stop()
        engine.inputNode.removeTap(onBus: 0)
        request?.endAudio()
        listening = false
    }

    private func handle(_ guesses: [String], final: Bool) {
        guard let voice, let radio, let top = guesses.first else { return }
        if !final {
            heard = "“\(top)” …"
            if !stoppedEarly && voice.wantsStop(top) {  // safety: don't wait for the sentence
                running?.cancel()
                radio.stop()
                stoppedEarly = true
            }
            return
        }
        guard let action = voice.parseAlternatives(guesses) else {
            heard = "“\(top)”: not a command"
            return
        }
        heard = "“\(top)” → \(action.label)"
        running?.cancel()
        switch action.kind {
        case "stop":
            if !stoppedEarly { radio.stop() }
        case "trick":
            if let state = ButtonState.forTrick(action.trick ?? "") { radio.press(state) }
        case "motion":
            if let move = Action.forMotion(action.motion ?? "") {
                running = Task { await Self.walk(radio, move, seconds: action.seconds ?? 1) }
            }
        case "routine":
            if let steps = voice.routines[action.routine ?? ""] {
                running = Task { await Self.play(radio, steps) }
            }
        default:
            heard = "“\(top)”: the show needs the laptop"
        }
    }

    /// Hold a move for a while, renewing it like a held button (the deadman needs that).
    private static func walk(_ radio: DogRadio, _ move: Action, seconds: Double) async {
        let end = Date().addingTimeInterval(seconds)
        while Date() < end, !Task.isCancelled {
            radio.hold(move)
            try? await Task.sleep(for: .milliseconds(150))
        }
        // Cancelled means a newer command took over (or the app left): its own stop or
        // command must not be overridden by a late stop from here.
        if !Task.isCancelled { radio.stop() }
    }

    private static func play(_ radio: DogRadio, _ steps: [RoutineStep]) async {
        for step in steps where !Task.isCancelled {
            switch step.kind {
            case "move":
                if let move = Action.forMotion(step.motion ?? "") {
                    await walk(radio, move, seconds: step.seconds)
                }
            case "trick":
                if let state = ButtonState.forTrick(step.trick ?? "") { radio.press(state) }
                try? await Task.sleep(for: .seconds(step.seconds))
            default:
                try? await Task.sleep(for: .seconds(step.seconds))
            }
        }
        if !Task.isCancelled { radio.stop() }
    }

    /// "Sit!" -> "sit": the phrase table is lower case without punctuation.
    private static func clean(_ s: String) -> String { DogVoice.clean(s) }

    private static func authorize() async -> Bool {
        let speech = await withCheckedContinuation { c in
            SFSpeechRecognizer.requestAuthorization { c.resume(returning: $0 == .authorized) }
        }
        let mic = await AVAudioApplication.requestRecordPermission()
        return speech && mic
    }
}

/// Press and hold to talk; let go to finish the sentence.
struct TalkButton: View {
    @ObservedObject var voice: VoiceControl
    let radio: DogRadio

    var body: some View {
        VStack(spacing: 4) {
            Label(voice.listening ? "Listening…" : "Hold to talk", systemImage: "mic.fill")
                .font(.title3)
                .frame(maxWidth: .infinity, minHeight: 56)
                .background(voice.listening ? Color.green : Color(white: 0.17))
                .clipShape(RoundedRectangle(cornerRadius: 12))
                .gesture(
                    DragGesture(minimumDistance: 0)
                        .onChanged { _ in
                            if !voice.listening { Task { await voice.start(radio: radio) } }
                        }
                        .onEnded { _ in voice.finish() }
                )
            Text(voice.heard).font(.footnote).foregroundStyle(.secondary)
        }
    }
}
