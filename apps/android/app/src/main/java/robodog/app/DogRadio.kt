// Talks to the dog the way the vendor's Android app does: a non-connectable Bluetooth LE
// advertisement whose manufacturer data (company 0x0006) carries the dog's radio packet,
// repeated every 100 ms. No connection, no reply.
//
// Safety, as everywhere in robodog: Stop as soon as advertising starts, Stop when the app
// leaves the screen, and held moves need renewing (deadman): no renewal for 0.5 s means Stop.
// [Unverified]: needs a real Android phone + the dog (hardware question H39).
package robodog.app

import android.annotation.SuppressLint
import android.bluetooth.BluetoothManager
import android.bluetooth.le.AdvertiseData
import android.bluetooth.le.AdvertisingSet
import android.bluetooth.le.AdvertisingSetCallback
import android.bluetooth.le.AdvertisingSetParameters
import android.content.Context
import android.os.Handler
import android.os.Looper
import robodog.fengma.Action
import robodog.fengma.ButtonState
import robodog.fengma.Fengma

@SuppressLint("MissingPermission") // MainActivity asks for BLUETOOTH_ADVERTISE first
class DogRadio(context: Context, private val onStatus: (String) -> Unit) {
    private val adapter = (context.getSystemService(Context.BLUETOOTH_SERVICE) as BluetoothManager).adapter
    private val prefs = context.getSharedPreferences("robodog", Context.MODE_PRIVATE)
    private val appId: IntArray = loadAppId()
    private val main = Handler(Looper.getMainLooper())
    private var set: AdvertisingSet? = null
    private var pending: AdvertiseData? = null // set before advertising has started
    private var holding: Action? = null
    private var lastRenew = 0L
    private val release = Runnable { send(ButtonState.IDLE) }
    private val deadman = object : Runnable {
        override fun run() {
            if (holding != null && System.currentTimeMillis() - lastRenew > 500) stop()
            main.postDelayed(this, 100)
        }
    }

    /** The dog remembers the app id it paired with, so keep ours forever (like the vendor app). */
    private fun loadAppId(): IntArray {
        prefs.getString("appId", null)?.let { s -> return s.split(",").map { it.toInt() }.toIntArray() }
        return Fengma.newAppId().also { prefs.edit().putString("appId", it.joinToString(",")).apply() }
    }

    private val callback = object : AdvertisingSetCallback() {
        override fun onAdvertisingSetStarted(s: AdvertisingSet?, txPower: Int, status: Int) {
            if (status != ADVERTISE_SUCCESS || s == null) {
                onStatus("Bluetooth advertising failed (code $status)"); return
            }
            set = s
            onStatus("Ready")
            pending?.let { s.setAdvertisingData(it) }
            pending = null
            stop() // safety: Stop first
        }
    }

    fun start() {
        if (adapter == null || !adapter.isEnabled) { onStatus("Turn Bluetooth on"); return }
        val advertiser = adapter.bluetoothLeAdvertiser ?: run { onStatus("This phone can't advertise"); return }
        val params = AdvertisingSetParameters.Builder()
            .setLegacyMode(true) // classic 31-byte advertisement, like the vendor app
            .setConnectable(false)
            .setScannable(false)
            .setInterval(Fengma.ADV_INTERVAL_UNITS)
            .setTxPowerLevel(AdvertisingSetParameters.TX_POWER_HIGH)
            .build()
        val first = data(Fengma.CMD_DATA, ButtonState(Action.STOP).fields)
        advertiser.startAdvertisingSet(params, first, null, null, null, callback)
        main.post(deadman)
    }

    /** Stop the dog, then stop advertising (the app is leaving the screen). */
    fun shutdown() {
        stop()
        main.removeCallbacks(deadman)
        main.postDelayed({
            set?.let { adapter?.bluetoothLeAdvertiser?.stopAdvertisingSet(callback) }
            set = null
        }, 700)
    }

    /** Like the vendor app's "connect": the match code for 3 s, right after the dog is switched on. */
    fun pair() {
        main.removeCallbacks(release)
        push(data(Fengma.CMD_PAIR, IntArray(5)))
        onStatus("Pairing… (switch the dog on just before)")
        main.postDelayed({ send(ButtonState.IDLE); onStatus("Paired (if the dog chimed)") }, 3000)
    }

    /** Keep moving while a button is held; call again at least every 0.5 s. */
    fun hold(action: Action) {
        lastRenew = System.currentTimeMillis()
        if (holding != action) { holding = action; send(ButtonState(action)) }
    }

    /** A momentary button (trick, light, music): pressed for 0.5 s, then released. */
    fun press(state: ButtonState) {
        holding = null
        send(state)
        main.postDelayed(release, Fengma.PRESS_MILLIS)
    }

    fun stop() = press(ButtonState(Action.STOP))

    private fun send(state: ButtonState) {
        main.removeCallbacks(release)
        push(data(Fengma.CMD_DATA, state.fields))
    }

    private fun data(cmd: Int, fields: IntArray): AdvertiseData = AdvertiseData.Builder()
        .addManufacturerData(Fengma.MANUFACTURER_ID, Fengma.manufacturerData(appId, cmd, fields))
        .setIncludeDeviceName(false)
        .setIncludeTxPowerLevel(false)
        .build()

    private fun push(d: AdvertiseData) {
        val s = set ?: run { pending = d; return }
        s.setAdvertisingData(d)
    }
}
