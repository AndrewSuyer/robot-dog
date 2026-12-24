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
    check(DogVoice.clean("Who\u2019s a good boy?") == "who's a good boy", "clean apostrophe")
    check(DogVoice.clean("Do push-ups!") == "do push ups", "clean hyphen")
    check(voice.parse(DogVoice.clean("High 5!"))?.label == "greet", "clean digits")
    check(voice.parse(DogVoice.clean("Who\u2019s a good boy?"))?.label == "happy", "clean -> phrase")
    failures += deepLinkFailures()
    if (failures > 0) { println("$failures failures"); kotlin.system.exitProcess(1) }
    println("OK: ${cases.size} voice cases match the Python parser; ${voice.phrases.size} phrases map to the dog")
}

/** Deep links: only a laptop on the home network (run from VoiceTest's main). */
internal fun deepLinkFailures(): Int {
    var failures = 0
    fun check(ok: Boolean, what: String) { if (!ok) { failures++; println("FAIL deep link: $what") } }
    check(DeepLink.laptopUrl("robodog://laptop?url=http%3A%2F%2F192.168.1.59%3A8000%2Fphone%3Fkey%3Dabc") == "http://192.168.1.59:8000/phone?key=abc", "LAN link")
    check(DeepLink.laptopUrl("robodog://laptop?url=https%3A%2F%2F10.0.0.7%3A8000%2Fphone%3Fkey%3Dk") == "https://10.0.0.7:8000/phone?key=k", "https")
    check(DeepLink.laptopUrl("robodog://laptop?url=http%3A%2F%2Fmy-laptop.local%3A8000%2Fphone") != null, ".local")
    check(DeepLink.laptopUrl("robodog://laptop?url=http%3A%2F%2F172.20.1.2%2Fphone") != null, "172.16/12")
    for (bad in listOf(
        "robodog://laptop?url=http%3A%2F%2Fevil.example%2Fphone",
        "robodog://laptop?url=http%3A%2F%2F8.8.8.8%2Fphone",
        "robodog://laptop?url=http%3A%2F%2F172.32.0.1%2Fphone",
        "robodog://laptop?url=javascript%3Aalert(1)",
        "robodog://laptop?url=file%3A%2F%2F%2Fetc%2Fpasswd",
        "robodog://laptop?url=http%3A%2F%2F192.168.1.5%2Fadmin",
        "robodog://other?url=http%3A%2F%2F192.168.1.5%2Fphone",
        "https://laptop?url=http%3A%2F%2F192.168.1.5%2Fphone",
        "robodog://laptop",
    )) check(DeepLink.laptopUrl(bad) == null, "rejects $bad")
    return failures
}
