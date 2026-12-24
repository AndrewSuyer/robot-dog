// The FENG MA "Atlas" dog's radio protocol, ported from the Python reference
// (src/robodog/dog/protocols/fengma.py; docs/protocols/fengma-ble.md). Plain Kotlin, no
// Android imports, so it is unit-tested on the laptop (`just android-test`) against
// apps/protocol-vectors.json, byte for byte.
//
// Android sends the packet the way the vendor app does: as manufacturer data (company 0x0006)
// in a non-connectable advertisement, pre-whitened so that the BLE radio's own whitening
// cancels out and the raw packet appears on air at 2480 MHz, where the dog listens.
package robodog.fengma

enum class Action(val code: Int) {
    NONE(0), STOP(1), FORWARD(2), BACKWARD(3), TURN_LEFT(4), TURN_RIGHT(5),
    SIT_DOWN(6), GET_DOWN(7), COQUETRY(8), URINATE(9), GREET(10), HANDSTAND(11),
    PUSH_UP(12), DANCE(13), KUNGFU(14), SWIM(15), BLESSING(16), PATROL(17),
}

object Flag {
    const val MUSIC = 0x01
    const val PROGRAM_MODE = 0x02
    const val STUDY = 0x10
    const val AI = 0x20
    const val LIGHT = 0x80
}

/** Bytes 14-18 of a command packet. */
data class ButtonState(
    val action: Action = Action.NONE,
    val flags: Int = 0,
    val data2: Int = 0,
    val legs: Pair<Int, Int> = 0 to 0,
) {
    val fields: IntArray get() = intArrayOf(legs.first, legs.second, data2, flags, action.code)

    companion object {
        val IDLE = ButtonState()
        val TRICKS: List<Pair<String, ButtonState>> = listOf(
            "sit" to ButtonState(Action.SIT_DOWN), "lie down" to ButtonState(Action.GET_DOWN),
            "greet" to ButtonState(Action.GREET), "pee" to ButtonState(Action.URINATE),
            "dance" to ButtonState(Action.DANCE), "roll over" to ButtonState(Action.COQUETRY),
            "beg" to ButtonState(Action.BLESSING), "kung fu" to ButtonState(Action.KUNGFU),
            "swim" to ButtonState(Action.SWIM), "patrol" to ButtonState(Action.PATROL),
            "handstand" to ButtonState(Action.HANDSTAND), "push-up" to ButtonState(Action.PUSH_UP),
            "music" to ButtonState(flags = Flag.MUSIC, data2 = 0x04),
            "light" to ButtonState(flags = Flag.LIGHT),
            "study" to ButtonState(flags = Flag.STUDY), "talk" to ButtonState(flags = Flag.AI),
        )
    }
}

object Fengma {
    const val MANUFACTURER_ID = 0x0006
    const val CHANNEL = 39
    const val ANDROID_PDU_OFFSET = 13
    const val IOS_PDU_OFFSET = 16
    const val CMD_PAIR = 0xD0
    const val CMD_DATA = 0xE0
    const val PRESS_MILLIS = 500L  // how long the vendor app holds a momentary button
    const val ADV_INTERVAL_UNITS = 160  // 160 x 0.625 ms = 100 ms, like the vendor app

    private val TEMPLATE = intArrayOf(
        0xAA, 0x70, 0xC3, 0xC2, 0xC1, 0xC0, 0x3F, 0xC0, 0x61, 0x23, 0x12, 0x34, 0x56, 0x78,
        0x00, 0x00, 0x00, 0x07, 0x00, 0x9F, 0x00, 0x00,
    )
    private val SYNC = intArrayOf(0xC3, 0xC2, 0xC1, 0xC0)
    private const val MID = 0x54
    private val MASK = intArrayOf(0x80, 0xF5, 0x3B, 0x0D, 0x6D, 0x2A, 0xF9, 0xBC, 0x51, 0x8E, 0x4C, 0xFD)

    /** Reverse the bit order (BLE sends LSB first; the toy radio expects MSB first). */
    fun swapBits(v: Int): Int {
        var r = 0
        for (i in 0 until 8) if (v and (1 shl i) != 0) r = r or (1 shl (7 - i))
        return r
    }

    /** BLE data-whitening keystream for [channel], starting [offset] bytes into the PDU. */
    fun whitening(channel: Int, length: Int, offset: Int = 0): IntArray {
        var coeff = swapBits(channel) or 0x02
        val out = IntArray(length)
        for (i in 0 until offset + length) {
            var b = 0
            var m = 1
            while (m < 0x100) {
                if (coeff and 0x80 != 0) {
                    coeff = coeff xor 0x11
                    b = b or m
                }
                coeff = (coeff shl 1) and 0xFF
                m = m shl 1
            }
            if (i >= offset) out[i - offset] = b
        }
        return out
    }

    /** CRC-16/CCITT (poly 0x1021, init 0xFFFF), byte-wise form used by the vendor app. */
    fun crc16(data: IntArray, start: Int = 0xFFFF): Int {
        var crc = start
        for (byte in data) {
            crc = (((crc shl 8) or (crc ushr 8)) and 0xFFFF) xor (byte and 0xFF)
            crc = crc xor ((crc and 0xFF) ushr 4)
            crc = crc xor ((crc shl 12) and 0xFFFF)
            crc = crc xor (((crc and 0xFF) shl 5) and 0xFFFF)
        }
        return crc
    }

    /** The 22-byte packet as the dog's receiver sees it (before bit reversal + whitening). */
    fun rawPacket(appId: IntArray, cmd: Int, fields: IntArray): IntArray {
        require(appId.size == 4 && fields.size == 5)
        val a = TEMPLATE.copyOf()
        SYNC.copyInto(a, 2)
        a[8] = cmd and 0xFF
        a[9] = MID
        appId.copyInto(a, 10)
        for (i in 0 until 5) a[14 + i] = fields[i] and 0xFF
        a[19] = (8 until 19).sumOf { a[it] } and 0xFF
        for (i in 0 until 12) a[8 + i] = a[8 + i] xor MASK[i]
        val crc = crc16(a.sliceArray(1 until 6) + a.sliceArray(8 until 20))
        a[20] = crc ushr 8
        a[21] = crc and 0xFF
        return a
    }

    fun encodePacket(appId: IntArray, cmd: Int, fields: IntArray, pduOffset: Int = ANDROID_PDU_OFFSET): IntArray {
        val raw = rawPacket(appId, cmd, fields)
        val key = whitening(CHANNEL, raw.size, pduOffset)
        return IntArray(raw.size) { swapBits(raw[it]) xor key[it] }
    }

    /** Manufacturer-specific data after the company id: a 0x00 pad byte + the packet. */
    fun manufacturerData(appId: IntArray, cmd: Int, fields: IntArray): ByteArray =
        (intArrayOf(0) + encodePacket(appId, cmd, fields)).map { it.toByte() }.toByteArray()

    /** iPhone layout (13 16-bit service UUIDs), kept here so both apps share one test file. */
    fun iosServiceUuids(appId: IntArray, cmd: Int, fields: IntArray): List<String> {
        val blob = intArrayOf(0x02, 0x0B, 0x0B) + encodePacket(appId, cmd, fields, IOS_PDU_OFFSET) + intArrayOf(0)
        return (blob.indices step 2).map { "%02X%02X".format(blob[it + 1], blob[it]) }
    }

    /** A fresh app id: 4 random bytes, each 1-255 (the vendor app's rule). */
    fun newAppId(random: kotlin.random.Random = kotlin.random.Random.Default): IntArray =
        IntArray(4) { random.nextInt(1, 256) }
}
