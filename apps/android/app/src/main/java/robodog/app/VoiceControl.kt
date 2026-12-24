// Hold to talk, with no laptop: Android's speech recogniser (on the phone when it can) turns
// speech into text guesses, and DogVoice (the same rules as the laptop's robodog.voice) decides
// what they mean. Stop words act on partial results, mid-sentence. Routines run as a sequence
// that any new command cancels. [Unverified]: needs an Android phone (H39).
package robodog.app

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import robodog.fengma.DogVoice
import robodog.fengma.RoutineStep

class VoiceControl(
    private val context: Context,
    private val radio: DogRadio,
    private val onHeard: (String) -> Unit,
) {
    private val voice = DogVoice(context.assets.open("voice-commands.json").bufferedReader().readText())
    private val main = Handler(Looper.getMainLooper())
    private var recognizer: SpeechRecognizer? = null
    private var stoppedEarly = false
    private var plan = 0 // bumping it cancels the running routine / timed walk

    val available get() = SpeechRecognizer.isRecognitionAvailable(context)

    fun start() {
        if (!available) { onHeard("No speech recogniser on this phone"); return }
        // A running routine keeps going until a command is understood (as on the laptop);
        // a spoken "stop" still acts at once, on the partial result.
        stoppedEarly = false
        val r = recognizer ?: SpeechRecognizer.createSpeechRecognizer(context).also { recognizer = it }
        r.setRecognitionListener(listener)
        r.startListening(Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
            putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
            putExtra(RecognizerIntent.EXTRA_LANGUAGE, "en-US")
            putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
            putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 5)
            putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true)
        })
        onHeard("listening…")
    }

    /** The button was released: the recogniser finishes the sentence, then onResults. */
    fun finish() { recognizer?.stopListening() }

    fun shutdown() { cancelRunning(); recognizer?.destroy(); recognizer = null }

    private fun cancelRunning() { plan++; main.removeCallbacksAndMessages(null) }

    /** A button was pressed (STOP, a trick, an arrow): it wins over a voice routine. */
    fun cancelRoutine() = cancelRunning()

    private val listener = object : RecognitionListener {
        override fun onPartialResults(partial: Bundle) {
            val top = guesses(partial).firstOrNull() ?: return
            onHeard("“$top” …")
            if (!stoppedEarly && voice.wantsStop(top)) { cancelRunning(); radio.stop(); stoppedEarly = true }
        }

        override fun onResults(results: Bundle) {
            val all = guesses(results)
            val top = all.firstOrNull() ?: return onHeard("didn't catch that")
            val action = voice.parseAlternatives(all) ?: return onHeard("“$top”: not a command")
            onHeard("“$top” → ${action.label}")
            cancelRunning()
            when (action.kind) {
                "stop" -> if (!stoppedEarly) radio.stop()
                "trick" -> DogVoice.buttonForTrick(action.trick!!)?.let { radio.press(it) }
                "motion" -> play(listOf(RoutineStep("move", action.motion, null, action.seconds ?: 1.0)))
                "routine" -> voice.routines[action.routine]?.let { play(it) }
                else -> onHeard("“$top”: the show needs the laptop")
            }
        }

        override fun onError(error: Int) {
            onHeard(if (error == SpeechRecognizer.ERROR_NO_MATCH) "didn't catch that" else "speech error $error")
        }

        override fun onReadyForSpeech(params: Bundle?) {}
        override fun onBeginningOfSpeech() {}
        override fun onRmsChanged(rmsdB: Float) {}
        override fun onBufferReceived(buffer: ByteArray?) {}
        override fun onEndOfSpeech() {}
        override fun onEvent(eventType: Int, params: Bundle?) {}
    }

    private fun guesses(b: Bundle): List<String> =
        b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION).orEmpty()
            .map { DogVoice.clean(it) }

    /** Run steps one after another on the main thread; moves are renewed every 150 ms. */
    private fun play(steps: List<RoutineStep>) {
        val mine = ++plan
        var at = 0L
        for (s in steps) {
            when (s.kind) {
                "move" -> {
                    val move = DogVoice.actionForMotion(s.motion!!) ?: continue
                    var t = 0L
                    while (t < (s.seconds * 1000).toLong()) {
                        main.postDelayed({ if (plan == mine) radio.hold(move) }, at + t)
                        t += 150
                    }
                    at += (s.seconds * 1000).toLong()
                    main.postDelayed({ if (plan == mine) radio.stop() }, at)
                }
                "trick" -> {
                    val state = DogVoice.buttonForTrick(s.trick!!) ?: continue
                    main.postDelayed({ if (plan == mine) radio.press(state) }, at)
                    at += (s.seconds * 1000).toLong()
                }
                else -> at += (s.seconds * 1000).toLong()
            }
        }
        main.postDelayed({ if (plan == mine) radio.stop() }, at)
    }
}
