// Every byte must match apps/protocol-vectors.json (made by the Python reference encoder).
// A plain main() so it runs with just kotlinc + java (`just android-test`), no Gradle needed.
package robodog.fengma

import java.io.File

/** A tiny JSON reader: enough for the vectors file (objects, arrays, strings, integers). */
private class Json(private val s: String) {
    private var i = 0
    fun parse(): Any? {
        skip()
        return when (s[i]) {
            '{' -> { i++; val m = LinkedHashMap<String, Any?>(); skip()
                if (s[i] == '}') { i++; return m }
                while (true) { skip(); val k = parse() as String; skip(); i++; m[k] = parse(); skip()
                    if (s[i++] == '}') return m } ; @Suppress("UNREACHABLE_CODE") m }
            '[' -> { i++; val l = ArrayList<Any?>(); skip()
                if (s[i] == ']') { i++; return l }
                while (true) { l.add(parse()); skip(); if (s[i++] == ']') return l } ; @Suppress("UNREACHABLE_CODE") l }
            '"' -> { val end = s.indexOf('"', i + 1); val v = s.substring(i + 1, end); i = end + 1; v }
            else -> { val start = i; while (i < s.length && (s[i] == '-' || s[i].isDigit())) i++; s.substring(start, i).toLong() }
        }
    }
    private fun skip() { while (i < s.length && s[i].isWhitespace()) i++ }
}

private fun hex(a: IntArray) = a.joinToString("") { "%02x".format(it) }
private fun hex(a: ByteArray) = a.joinToString("") { "%02x".format(it.toInt() and 0xFF) }
private fun bytes(h: String) = IntArray(h.length / 2) { h.substring(2 * it, 2 * it + 2).toInt(16) }

fun main(args: Array<String>) {
    val path = args.firstOrNull() ?: "apps/protocol-vectors.json"
    @Suppress("UNCHECKED_CAST")
    val v = Json(File(path).readText()).parse() as Map<String, Any?>
    var failures = 0
    fun check(ok: Boolean, what: String) { if (!ok) { failures++; println("FAIL $what") } }

    check(hex(Fengma.whitening(39, 32)) == v["whitening_ch39_first_32"], "whitening")
    check(Fengma.crc16("123456789".map { it.code }.toIntArray()).toLong() == v["crc16_of_123456789"], "crc16")
    val app = bytes(v["app_id"] as String)
    @Suppress("UNCHECKED_CAST")
    val cases = v["cases"] as List<Map<String, Any?>>
    for (c in cases) {
        val name = c["name"] as String
        val cmd = (c["cmd"] as Long).toInt()
        @Suppress("UNCHECKED_CAST")
        val fields = (c["fields"] as List<Long>).map { it.toInt() }.toIntArray()
        check(hex(Fengma.rawPacket(app, cmd, fields)) == c["raw_packet"], "$name raw")
        check(hex(Fengma.manufacturerData(app, cmd, fields)) == c["android_manufacturer_data"], "$name android")
        check(Fengma.iosServiceUuids(app, cmd, fields) == c["ios_service_uuids"], "$name ios")
    }
    check(ButtonState.TRICKS.map { it.second.fields.toList() }.toSet().size == ButtonState.TRICKS.size, "tricks distinct")
    check((1..50).all { Fengma.newAppId().none { b -> b == 0 } }, "app ids 1-255")
    println(if (failures == 0) "OK: ${cases.size} vector cases match the Python encoder" else "$failures failure(s)")
    if (failures > 0) kotlin.system.exitProcess(1)
}
