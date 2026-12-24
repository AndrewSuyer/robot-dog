// The phone must understand speech exactly as the laptop does: replay Python's answers
// from voice-commands.json. A plain main() so `just android-test` runs it without Gradle.
package robodog.fengma

import java.io.File

fun main(args: Array<String>) {
    val text = File(args.firstOrNull() ?: "apps/android/app/src/main/assets/voice-commands.json").readText()
    val voice = DogVoice(text)
    var failures = 0
    fun check(ok: Boolean, what: String) { if (!ok) { failures++; println("FAIL $what") } }

    @Suppress("UNCHECKED_CAST")
    val cases = (MiniJson(text).parse() as Map<String, Any?>)["tests"] as List<Map<String, Any?>>
    for (c in cases) {
        @Suppress("UNCHECKED_CAST")
        val alternatives = c["alternatives"] as List<String>
        val got = voice.parseAlternatives(alternatives, c["wake"] as String?)?.label
        check(got == c["label"], "$alternatives wake=${c["wake"]}: got $got, want ${c["label"]}")
    }
    check(voice.order.toSet() == voice.phrases.keys, "order lists every phrase")
    for ((phrase, a) in voice.phrases) {
        when (a.kind) {
            "trick" -> check(DogVoice.buttonForTrick(a.trick!!) != null, "trick for '$phrase'")
            "motion" -> check(DogVoice.actionForMotion(a.motion!!) != null, "motion for '$phrase'")
            "routine" -> check(voice.routines[a.routine] != null, "routine for '$phrase'")
        }
    }
    for ((name, steps) in voice.routines) for (s in steps) {
        if (s.kind == "move") check(DogVoice.actionForMotion(s.motion!!) != null, "$name step")
        if (s.kind == "trick") check(DogVoice.buttonForTrick(s.trick!!) != null, "$name step")
    }
    check(voice.wantsStop("shut up") && !voice.wantsStop("shut"), "stop on partial results")
    if (failures > 0) { println("$failures failures"); kotlin.system.exitProcess(1) }
    println("OK: ${cases.size} voice cases match the Python parser; ${voice.phrases.size} phrases map to the dog")
}
