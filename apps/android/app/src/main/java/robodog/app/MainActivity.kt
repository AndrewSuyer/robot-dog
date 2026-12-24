// The robodog Android app (ADR 0006). Same idea as the iPhone app:
// - drive the dog straight from the phone over Bluetooth (no laptop needed), with
// - the laptop's camera video, or its whole phone page, when `robodog web --phone` runs.
// Views are built in code (no layout files, no libraries) to keep the build minimal.
// [Unverified]: written and protocol-tested on the laptop; needs a phone to try (H39).
package robodog.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.webkit.WebView
import android.widget.Button
import android.widget.EditText
import android.widget.GridLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import robodog.fengma.Action
import robodog.fengma.ButtonState
import robodog.fengma.DeepLink

class MainActivity : Activity() {
    private lateinit var radio: DogRadio
    private var voice: VoiceControl? = null
    private lateinit var heard: TextView
    private lateinit var status: TextView
    private lateinit var video: WebView
    private lateinit var page: WebView
    private lateinit var direct: View
    private val main = Handler(Looper.getMainLooper())
    private var held: Action? = null
    private val renew = object : Runnable { // the deadman needs repeats while a button is held
        override fun run() {
            held?.let { radio.hold(it) }
            main.postDelayed(this, 150)
        }
    }

    private val prefs by lazy { getSharedPreferences("robodog", MODE_PRIVATE) }
    private lateinit var linkField: EditText

    /** robodog://laptop?url=… from the phone web page: keep the link (home network only). */
    private fun takeDeepLink(intent: Intent?) {
        val link = intent?.dataString?.let { DeepLink.laptopUrl(it) } ?: return
        prefs.edit().putString("laptopLink", link).apply()
        if (::linkField.isInitialized) linkField.setText(link)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        takeDeepLink(intent) // onResume follows and loads it
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        takeDeepLink(intent)
        status = TextView(this).apply { setTextColor(Color.LTGRAY); text = "Starting…" }
        radio = DogRadio(this) { msg -> runOnUiThread { status.text = msg } }
        setContentView(buildUi())
        askPermissionsThenStart()
    }

    override fun onResume() {
        super.onResume()
        main.post(renew)
        if (hasPermissions()) radio.start()
        loadLaptop()
    }

    override fun onPause() { // leaving the screen: stop the dog first
        voice?.shutdown() // cancels a running routine before the radio goes quiet
        voice = null
        held = null
        main.removeCallbacks(renew)
        radio.shutdown()
        video.loadUrl("about:blank")
        super.onPause()
    }

    // ------------------------------------------------------------------ permissions
    private val needed: Array<String>
        get() = if (Build.VERSION.SDK_INT >= 31) arrayOf(Manifest.permission.BLUETOOTH_ADVERTISE) else emptyArray()

    private fun hasPermissions() = needed.all { checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }

    private fun askPermissionsThenStart() {
        if (hasPermissions()) radio.start() else requestPermissions(needed, 1)
    }

    override fun onRequestPermissionsResult(code: Int, perms: Array<out String>, results: IntArray) {
        super.onRequestPermissionsResult(code, perms, results)
        if (code == 2) return // the microphone: the person holds the talk button again
        if (hasPermissions()) radio.start() else status.text = "robodog needs the Nearby devices permission"
    }

    // ------------------------------------------------------------------ UI
    /** Hold to talk: ask for the microphone the first time, then listen. */
    private fun talk() {
        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.RECORD_AUDIO), 2)
            heard.text = "Allow the microphone, then hold the button again"
            return
        }
        val v = voice ?: VoiceControl(this, radio) { heard.text = it }.also { voice = it }
        v.start()
    }

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    @SuppressLint("SetJavaScriptEnabled")
    private fun buildUi(): View {
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setBackgroundColor(Color.rgb(20, 22, 26)) }
        val tabs = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        val directTab = Button(this).apply { text = "Direct" }
        val laptopTab = Button(this).apply { text = "Laptop page" }
        tabs.addView(directTab, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        tabs.addView(laptopTab, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        root.addView(tabs)

        page = WebView(this).apply { settings.javaScriptEnabled = true; settings.mediaPlaybackRequiresUserGesture = false; visibility = View.GONE }
        direct = buildDirect()
        root.addView(direct, LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f))
        root.addView(page, LinearLayout.LayoutParams(MATCH_PARENT, 0, 1f))
        directTab.setOnClickListener { direct.visibility = View.VISIBLE; page.visibility = View.GONE }
        laptopTab.setOnClickListener { direct.visibility = View.GONE; page.visibility = View.VISIBLE }
        return root
    }

    private fun buildDirect(): View {
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(12), dp(8), dp(12), dp(24)) }
        video = WebView(this).apply { setBackgroundColor(Color.BLACK) }
        col.addView(video, LinearLayout.LayoutParams(MATCH_PARENT, dp(240)))
        col.addView(status)

        col.addView(Button(this).apply {
            text = "STOP"; textSize = 26f; setTypeface(typeface, Typeface.BOLD)
            setBackgroundColor(Color.rgb(217, 48, 37)); setTextColor(Color.WHITE)
            setOnClickListener { held = null; voice?.cancelRoutine(); radio.stop() }
        }, LinearLayout.LayoutParams(MATCH_PARENT, dp(72)).apply { topMargin = dp(8) })

        val pad = GridLayout(this).apply { columnCount = 3 }
        fun spacer() = View(this)
        listOf<Pair<String, Action>?>(null, "▲" to Action.FORWARD, null, "↺" to Action.TURN_LEFT, "▼" to Action.BACKWARD, "↻" to Action.TURN_RIGHT)
            .forEach { cell -> pad.addView(cell?.let { holdButton(it.first, it.second) } ?: spacer(), GridLayout.LayoutParams().apply {
                width = 0; height = dp(72); columnSpec = GridLayout.spec(GridLayout.UNDEFINED, 1f); setMargins(dp(4), dp(4), dp(4), dp(4))
            }) }
        col.addView(pad, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT).apply { topMargin = dp(8) })

        heard = TextView(this).apply { setTextColor(Color.GRAY) }
        col.addView(Button(this).apply {
            text = "🎤 Hold to talk"; isAllCaps = false
            setOnTouchListener { v, e ->
                when (e.actionMasked) {
                    MotionEvent.ACTION_DOWN -> { v.isPressed = true; talk() }
                    MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> { v.isPressed = false; voice?.finish() }
                }
                true
            }
        }, LinearLayout.LayoutParams(MATCH_PARENT, dp(64)).apply { topMargin = dp(8) })
        col.addView(heard)

        val tricks = GridLayout(this).apply { columnCount = 3 }
        for ((name, state) in ButtonState.TRICKS) {
            tricks.addView(Button(this).apply { text = name; isAllCaps = false; setOnClickListener { voice?.cancelRoutine(); radio.press(state) } },
                GridLayout.LayoutParams().apply { width = 0; columnSpec = GridLayout.spec(GridLayout.UNDEFINED, 1f) })
        }
        col.addView(tricks)

        col.addView(Button(this).apply { text = "Pair with the dog"; isAllCaps = false; setOnClickListener { radio.pair() } })
        col.addView(TextView(this).apply { setTextColor(Color.GRAY); text = "Pair once: switch the dog on, then tap within a few seconds." })

        val link = EditText(this).apply {
            linkField = this
            hint = "Laptop link (http://…/phone?key=…)"; setTextColor(Color.WHITE); setHintTextColor(Color.GRAY)
            setText(prefs.getString("laptopLink", "")); setSingleLine()
        }
        col.addView(link)
        col.addView(Button(this).apply {
            text = "Use this laptop"; isAllCaps = false
            setOnClickListener { prefs.edit().putString("laptopLink", link.text.toString().trim()).apply(); loadLaptop() }
        })
        return ScrollView(this).apply { addView(col) }
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun holdButton(label: String, action: Action) = Button(this).apply {
        text = label; textSize = 26f; gravity = Gravity.CENTER
        setOnTouchListener { v, e ->
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN -> { voice?.cancelRoutine(); held = action; radio.hold(action); v.isPressed = true }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> { held = null; radio.stop(); v.isPressed = false }
            }
            true
        }
    }

    /** Video (and the whole phone page) from `robodog web --phone`, if a link is set. */
    private fun loadLaptop() {
        val link = prefs.getString("laptopLink", "") ?: ""
        val uri = Uri.parse(link)
        if (uri.scheme?.startsWith("http") != true || uri.host == null) return
        // a phone-sized stream (the laptop shrinks it): less to send, so less delay
        val videoUrl = uri.buildUpon().path("/video.mjpg").appendQueryParameter("w", "1280").build().toString()
        video.loadDataWithBaseURL(link,
            "<body style='margin:0;background:#000'><img src='$videoUrl' style='width:100%;height:100vh;object-fit:contain'></body>",
            "text/html", "utf-8", null)
        if (page.url != link) page.loadUrl(link)
    }
}
