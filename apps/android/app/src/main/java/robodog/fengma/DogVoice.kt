// Voice commands on the phone: the same phrases, routines and choice rules as the laptop
// (src/robodog/voice/commands.py), read from voice-commands.json, which Python generates
// (`just voice-export`). Android's speech recogniser supplies its best guesses; this decides
// what they mean. VoiceTest replays the file's own test list against Python's answers.
// Plain Kotlin (no Android classes) so it's testable with kotlinc + java alone.
package robodog.fengma

data class VoiceAction(
    val label: String,
    val kind: String, // "stop" | "trick" | "motion" | "routine" | "show"
    val trick: String? = null, // robodog trick name, e.g. "sit_down"
    val motion: String? = null, // "forward" | "backward" | "turn_left" | "turn_right"
    val seconds: Double? = null,
    val routine: String? = null,
) {
    val isStop get() = kind == "stop"
    internal val moves get() = kind == "motion" || kind == "routine"
}

data class RoutineStep(val kind: String, val motion: String?, val trick: String?, val seconds: Double)

class DogVoice(json: String) {
    val order: List<String>
    val phrases: Map<String, VoiceAction>
    val routines: Map<String, List<RoutineStep>>
    private val unknown: String

    init {
        @Suppress("UNCHECKED_CAST")
        val root = MiniJson(json).parse() as Map<String, Any?>
        unknown = root["unknown_token"] as String
        @Suppress("UNCHECKED_CAST")
        order = root["order"] as List<String>
        @Suppress("UNCHECKED_CAST")
        phrases = (root["phrases"] as Map<String, Map<String, Any?>>).mapValues { (_, a) ->
            VoiceAction(a["label"] as String, a["kind"] as String, a["trick"] as String?,
                a["motion"] as String?, (a["seconds"] as Number?)?.toDouble(), a["routine"] as String?)
        }
        @Suppress("UNCHECKED_CAST")
        routines = (root["routines"] as Map<String, List<Map<String, Any?>>>).mapValues { (_, steps) ->
            steps.map { RoutineStep(it["kind"] as String, it["motion"] as String?, it["trick"] as String?,
                (it["seconds"] as Number).toDouble()) }
        }
    }

    private fun words(text: String) =
        text.lowercase().replace(unknown, " ").split(" ").filter { it.isNotEmpty() }

    /** The phrase an utterance stands for: any stop phrase wins, else the longest phrase.
     *  With a wake word, everything except stopping needs it in the same utterance. */
    fun match(text: String, wake: String? = null): String? {
        val padded = " " + words(text).joinToString(" ") + " "
        val found = order.filter { padded.contains(" $it ") }
        if (found.isEmpty()) return null
        val stops = found.filter { phrases.getValue(it).isStop }
        if (stops.isNotEmpty()) return longest(stops)
        if (wake != null && !padded.contains(" ${wake.lowercase()} ")) return null
        return longest(found)
    }

    private fun longest(list: List<String>): String { // ties: the earlier phrase wins
        var best = list[0]
        for (p in list.drop(1)) if (p.length > best.length) best = p
        return best
    }

    fun parse(text: String, wake: String? = null): VoiceAction? = match(text, wake)?.let { phrases[it] }

    /** Choose among the recogniser's guesses (best first), with the laptop's safety rules:
     *  a stop in the top two guesses wins; moving needs the top guess and a phrase covering
     *  every word heard, with nothing unrecognised; otherwise the best-covering guess wins. */
    fun parseAlternatives(alternatives: List<String>, wake: String? = null): VoiceAction? {
        var bestCoverage = -1.0
        var best: String? = null
        val ignore = setOf(unknown, (wake ?: "").lowercase())
        for ((rank, text) in alternatives.withIndex()) {
            val phrase = match(text, wake) ?: continue
            val action = phrases.getValue(phrase)
            if (rank <= 1 && action.isStop) return action
            val heard = text.lowercase().split(" ").filter { it.isNotEmpty() && it !in ignore }
            val coverage = phrase.split(" ").size.toDouble() / maxOf(1, heard.size)
            val unrecognised = unknown in text.lowercase().split(" ")
            if (action.moves && (rank > 0 || coverage < 1 || unrecognised)) continue
            if (coverage > bestCoverage) { bestCoverage = coverage; best = phrase }
        }
        return best?.let { phrases[it] }
    }

    /** For partial results while the person is still speaking: react to stop words at once. */
    fun wantsStop(partial: String) = parse(partial)?.isStop ?: false

    companion object {
        /** A phone recogniser's text in the phrase table's form: "Who’s a good boy?" ->
         *  "who's a good boy", "Push-up!" -> "push up", "High 5" -> "high five". */
        fun clean(s: String): String =
            s.lowercase().replace('\u2019', '\'').replace('-', ' ')
                .filter { it.isLetterOrDigit() || it == ' ' || it == '\'' }
                .split(" ").filter { it.isNotEmpty() }
                .joinToString(" ") { NUMBER_WORDS[it] ?: it } // recognisers write "high 5"

        private val NUMBER_WORDS = mapOf(
            "0" to "zero", "1" to "one", "2" to "two", "3" to "three", "4" to "four", "5" to "five",
            "6" to "six", "7" to "seven", "8" to "eight", "9" to "nine", "10" to "ten",
        )

        /** The dog button for a robodog trick name ("sit_down", "music", ...). */
        fun buttonForTrick(name: String): ButtonState? = when (name) {
            "sit_down" -> ButtonState(Action.SIT_DOWN)
            "get_down" -> ButtonState(Action.GET_DOWN)
            "greet" -> ButtonState(Action.GREET)
            "urinate" -> ButtonState(Action.URINATE)
            "dance" -> ButtonState(Action.DANCE)
            "coquetry" -> ButtonState(Action.COQUETRY)
            "blessing" -> ButtonState(Action.BLESSING)
            "kungfu" -> ButtonState(Action.KUNGFU)
            "swim" -> ButtonState(Action.SWIM)
            "patrol" -> ButtonState(Action.PATROL)
            "handstand" -> ButtonState(Action.HANDSTAND)
            "push_up" -> ButtonState(Action.PUSH_UP)
            "music" -> ButtonState(flags = Flag.MUSIC, data2 = 0x04)
            "light" -> ButtonState(flags = Flag.LIGHT)
            "study" -> ButtonState(flags = Flag.STUDY)
            "ai" -> ButtonState(flags = Flag.AI)
            else -> null
        }

        /** The dog button for a robodog motion name. */
        fun actionForMotion(name: String): Action? = mapOf(
            "forward" to Action.FORWARD, "backward" to Action.BACKWARD, "turn_left" to Action.TURN_LEFT,
            "turn_right" to Action.TURN_RIGHT, "stop" to Action.STOP,
        )[name]
    }
}

/** A small, complete JSON reader (objects, arrays, strings with escapes, numbers, literals). */
class MiniJson(private val s: String) {
    private var i = 0

    fun parse(): Any? {
        skip()
        val c = s[i]
        return when {
            c == '{' -> obj()
            c == '[' -> arr()
            c == '"' -> str()
            s.startsWith("true", i) -> { i += 4; true }
            s.startsWith("false", i) -> { i += 5; false }
            s.startsWith("null", i) -> { i += 4; null }
            else -> num()
        }
    }

    private fun obj(): Map<String, Any?> {
        i++
        val m = LinkedHashMap<String, Any?>()
        skip()
        if (s[i] == '}') { i++; return m }
        while (true) {
            skip(); val k = str(); skip(); expect(':'); m[k] = parse(); skip()
            if (s[i++] == '}') return m
        }
    }

    private fun arr(): List<Any?> {
        i++
        val l = ArrayList<Any?>()
        skip()
        if (s[i] == ']') { i++; return l }
        while (true) {
            l.add(parse()); skip()
            if (s[i++] == ']') return l
        }
    }

    private fun str(): String {
        expect('"')
        val b = StringBuilder()
        while (true) {
            val c = s[i++]
            when (c) {
                '"' -> return b.toString()
                '\\' -> when (val e = s[i++]) {
                    'n' -> b.append('\n'); 't' -> b.append('\t'); 'r' -> b.append('\r')
                    'b' -> b.append('\b'); 'f' -> b.append('\u000c')
                    'u' -> { b.append(s.substring(i, i + 4).toInt(16).toChar()); i += 4 }
                    else -> b.append(e)
                }
                else -> b.append(c)
            }
        }
    }

    private fun num(): Number {
        val start = i
        while (i < s.length && (s[i] in "+-.eE" || s[i].isDigit())) i++
        val t = s.substring(start, i)
        return if (t.any { it in ".eE" }) t.toDouble() else t.toLong()
    }

    private fun expect(c: Char) { check(s[i] == c) { "expected '$c' at $i" }; i++ }
    private fun skip() { while (i < s.length && s[i].isWhitespace()) i++ }
}
