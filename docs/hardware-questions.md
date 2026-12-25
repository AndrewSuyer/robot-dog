# Hardware tasks and questions for the human

These are the things I (Claude) can't do from the laptop. Each task says **why** it matters,
**what to do** step by step, and **what to send back**. They're ordered by value. Do whatever
is convenient: any single task helps, and none needs to be finished in one go.

**How to send results back:** put photos in `docs/hardware/photos/` (any file names) and type
short answers into the "Answers" box under each task in this file, or just tell me in chat.
Commands below are typed in a terminal inside the project folder after running `nix develop`
(or automatically if direnv is active).

**Safety basics for the dog:** when testing movement, hold it in the air or lay it on its
side so the legs move freely and it can't walk off a table. The first command I ever send to
it will be "Stop".

---

# Round 7 (2026-12-24, evening): smooth walking, the X3 on the dog

What's new since your answers:

- **The pulsing walk: likely root cause found.** The laptop's Bluetooth log shows that at the
  start of **every** session you ran tonight it refused our fast repeat rate, and the
  software quietly fell back to Bluetooth's slow default: about one packet a second. A
  walking command arriving once a second gives exactly a pulsing walk. Tricks still worked,
  because one packet is enough for them. Now the laptop repeats every **20 ms** (5 times
  faster than the vendor's app). It has more fast fallbacks and prints the rate it got. If
  it ever ends up slow again, it prints a clear WARNING instead of carrying on silently.
  H40 checks it.
- **X3 webcam:** `/dev/video1` was the camera's metadata channel, not its picture. Every
  webcam makes one, and that caused your error. Now just say `--camera x3` and the software
  finds the right one, or tells you plainly that the camera isn't in webcam mode.
- **X3 microphone:** in webcam mode the X3 is also a USB microphone. Voice can use it:
  `--device x3`.
- **Voice ignoring the dog's own music:** for 8 seconds after a trick, only "stop" is obeyed
  (your H32 report).
- **X3 wireless, with sound:** the Insta360 phone app can send its live stream to the
  laptop. I tested the laptop side with a stand-in stream: video and voice both worked. H43
  tries it for real.
- **A mount design for your snow kit:** `docs/hardware/x3-mount.md`. With
  `--camera-on-dog`, the software refuses tricks that tip the dog (handstand, push-up, swim,
  kung fu, dance).
- **"Save as app" on the phone:** fixed, I think (H44).

**Order:** H40 (the most important) → H42 → H44 → H41 → H43. Then the leftovers from
rounds 5–6: H28, H22, H31, H33–H35, and H21 (the microSD card).

## H40. Does the dog walk smoothly now? (10 minutes)

*Why:* to confirm the fix, and to learn how fast the dog needs its packets.

**Safety:** legs free at first (hold the dog or lay it on its side), then on the floor with
room. Ctrl-C stops everything.

Steps:
1. Switch the dog on.
2. Run `uv run robodog dog-test --pair --plan smooth`.
3. Near the top it prints `Bluetooth: repeating every 20 ms`. Note the line it shows: it
   could also say `100 ms (default power)`, or a WARNING.
4. It walks forward for 4 s three times: with a packet every 100 ms (the vendor app's
   rate), then 50 ms, then 20 ms. Then it turns for 4 s at 20 ms. After each one, type
   "smooth" or "pulsing" (or describe it).
5. Then try `just teleop` and hold an arrow key, and the phone app (H36) holding an arrow.

**Send back:**
- The "repeating every ..." line, and any WARNING.
- Smooth or pulsing for each of the four steps.
- Teleop and phone: smooth now?

**Answers:**


## H42. The X3 as a webcam again, plus its microphone (10 minutes)

*Why:* webcam mode worked once, then not again. I want to know what makes it appear, and to
try the camera's microphone.

Steps:
1. Charge the X3 first (your guess about the battery may be right). Then switch it on so
   its screen is lit **before** plugging in the USB cable.
2. Plug it in. If the camera's screen asks what to do, choose **Webcam** (or "USB webcam").
   Note exactly what it shows.
3. Stand the X3 upright on a table, lenses facing front and back, and run `just x3-view`. It
   now finds the camera by itself. If the camera isn't in webcam mode, it says so in plain
   words: note the message. If you get a picture: does it look like a normal, straight view?
   Move the **turn** slider until the camera's front (the side without the screen) is in the
   middle, and note the number.
4. If the picture shows: Ctrl-C, then `uv run robodog voice --device x3`, and say "sit" and
   "come here" from about 1 m away, then from 2 m. The first line shows which microphone it
   uses.
5. If webcam mode never appears: run `uv run robodog usb-watch --label x3`, unplug and
   replug, and note what you did on the camera's screen.

**Send back:**
- What the camera's screen showed when plugged in, and what you chose.
- Did `just x3-view` show the picture? Any message? Did the view look normal (not
  stretched or mirrored)? The turn number that put the front in the middle.
- Voice through the X3's mic: did it hear you, and from how far?
- The battery level when it worked or failed.

**Answers:**


## H44. Save the phone page as an app, second try (2 minutes)

*Why:* an iPhone home-screen app keeps its own cookies, separate from Safari, so it opened
without the access key and was refused. The app now remembers the key itself.

Steps:
1. Delete the old robodog icon from your home screen (press and hold it → Remove App).
2. On the laptop, run `uv run robodog web --phone` and scan the new QR code.
3. In Safari: Share button → **Add to Home Screen**.
4. Open it from the home screen.

**Send back:** did it open and drive the simulator? If not, what did it show?

**Answers:**


## H41. Mount the X3 on the dog with the snow kit (20 minutes)

*Why:* on the dog, the X3 sees everything around it. The software can then find the dog's
position from wall markers and show its view on the phone.

Read `docs/hardware/x3-mount.md` first (two minutes, it has a picture).

Steps:
1. **Photo first:** lay out everything in the snow kit on a table, take one photo, and put
   it in `docs/hardware/photos/`. Then I can name the exact parts in future instructions.
2. Build the "saddle": put the strap round the dog's **waist** (the middle section between
   the front and back leg joints), with the mount base on top and centred. Put something
   anti-slip underneath (foam, rubber or tape). The strap must not touch the leg joints or
   cover the speaker (underneath, toward the back).
3. **Dry run without the camera:** screw something of about 180 g onto the mount instead (a
   phone in a sock, an apple in a bag). Then run
   `uv run robodog dog-test --pair --plan first --camera-on-dog`. This is H29 too. Note
   whether the dog walks, leans or struggles.
4. Only if that went well: the real X3, upright, lenses facing front and back, with the
   lanyard tied to the strap. Walk it with `just teleop`. Stay within arm's reach.
5. Measure the height from the floor to the middle of the lens, in cm.

**Safety:** no handstands, push-ups, swim, kung fu or dance with the camera on (with
`--camera-on-dog` the software refuses them). Check the strap every few minutes.

**Send back:**
- The snow-kit photo, and a photo of the dog wearing the camera.
- The dry run: did it walk normally with the weight?
- With the camera: did it walk? Did the strap slip? The lens height (cm).

**Answers:**


## H43. X3 wireless, with sound, through the Insta360 app (20 minutes, an experiment)

*Why:* on the dog the camera can't have a cable. The Insta360 app can send its live stream
to a custom address. The laptop can receive it and show it on the dashboard, and voice
commands can listen through the camera's microphone.

**Note:** for this, the laptop joins the **camera's** Wi-Fi, so it has no internet until you
switch back. That's fine: the dog uses Bluetooth, not Wi-Fi. Your phone joins the camera's
Wi-Fi too, as the app normally does.

Steps:
1. Connect the phone to the X3 in the Insta360 app as usual. The phone joins the camera's
   Wi-Fi, named like `X3 XXXXXX.OSC`.
2. On the laptop: Wi-Fi menu → join the same `X3 XXXXXX.OSC` network (password `88888888`,
   unless you changed it).
3. In a laptop terminal: `ip -4 addr`. Find the address starting with **192.168.42.** and
   note it, for example 192.168.42.23.
4. Run `just phone-open 1935`. This lets the stream through the laptop's firewall; it asks
   for your password.
5. Run `just x3-rtmp` and leave it running.
6. In the app: **Live** → choose **RTMP / Streaming Software** (not YouTube or Facebook).
   For the address, type `rtmp://192.168.42.23:1935/dog`, using your address from step 3.
   Start the live stream, and keep the app open on screen.
7. The `x3-rtmp` window should print `is publishing to path 'dog'`. In a second terminal:
   `uv run robodog web --camera rtsp://127.0.0.1:8554/dog --reframe auto --voice --mic rtsp://127.0.0.1:8554/dog`.
   Then open http://127.0.0.1:8000/ on the laptop.
8. Say "sit" near the camera (the simulator should react). Then stop the stream, Ctrl-C both
   terminals, and switch the laptop back to your normal Wi-Fi.

**Send back:**
- Did the app let you enter the RTMP address? Did it need internet or a login? Any error
  code?
- Did the `x3-rtmp` window say "publishing"? Did the video appear on the dashboard? Roughly
  how much delay?
- Did voice hear you through the camera?

**Answers:**


---

# Round 6 (2026-12-23, evening): the phone app (do these together with round 5)

What's new: you can drive the dog and watch its camera from your **phone**.
- **Web app (works today):** the laptop serves it to your phone over the Wi-Fi.
- **Native iPhone and Android apps (written, need a build):** they talk to the dog directly
  over Bluetooth, so no laptop is needed for driving.

Also 137 voice phrases, including "guard" and "shake buttocks" (list:
`docs/voice-commands.md`), from the laptop's microphone, the phone, or the native apps.

**Order for rounds 5 and 6 together:**
1. **Answer H38 and H39 now.** Each is a yes/no question: do you have a Mac, and an Android
   phone?
2. **H27** (X3 as a webcam, 10 min): it unlocks everything camera-based.
3. **H36** (phone app in the browser, 15 min). It starts with the simulator, so no dog is
   needed.
4. **H30** (demo show), then **H22** (speeds, tape measure).
5. **H32 + H37** (voice from the laptop, then from the phone): do them together.
6. **H31, H28, H29, H35** as time allows. **H33/H34** are the bonus rounds once H27 and H29
   worked.
7. H38/H39 building, only if you said yes.

## H36. The phone app in your browser (15 minutes)

*Why:* this is the phone app. I tested it in a phone-sized browser on the laptop, but never
on a real phone, over Wi-Fi, through the laptop's firewall.

Steps:
1. Make sure the phone is on the **same Wi-Fi** as the laptop.
2. The laptop's firewall blocks phones by default. Open the port until the next reboot (it
   asks for your password): `just phone-open`. Afterwards you can close it with
   `just phone-close` (a reboot also closes it).
3. Start the simulator version first (no dog needed): `uv run robodog web --phone`.
   It prints a link and a QR code. Scan the QR code with the phone's camera and open the
   link.
4. It should look like [this screenshot](images/phone-app.png): the simulated room as video,
   a red STOP, arrows, tricks and a map. Hold ▲:
   does the dog in the video walk? Let go: does it stop? Tap a spot on the map.
5. Add it to the home screen:
   - iPhone: Share → **Add to Home Screen**.
   - Android: ⋮ → **Add to Home screen** / **Install app**.
   Open it from the home screen: it should fill the screen like an app.
6. Ctrl-C on the laptop. Now the real dog (switch it on just before):
   `uv run robodog web --driver fengma --pair --phone`
   (if H27 worked, add `--camera /dev/video2 --reframe auto` to see the X3's video, using
   the video number from H27 if it wasn't 2). Drive a
   little, try a trick, and press STOP.

**Safety:** dog's legs free the first time. STOP on the phone works at any time; so does
Ctrl-C on the laptop. If the phone loses the connection, the dog stops by itself.

**Send back:**
- Did the page load on the phone? (If not: what did the phone say?)
- Do the arrows feel responsive? How far behind is the video (roughly, in seconds)? What
  number of **ms** does the top right of the page show (the Wi-Fi round trip)?
- A screenshot from the phone.
- While you hold an arrow, does the dog walk smoothly, or stop-start (pulse)?
- Anything awkward to press.

**Answers:**
The page loaded on phone and the arrows feel responsive. The response time on the page
varies greatly, idling at around 10ms and moving between 10 and 100 ms. The actual robot
dog moves in pulses while holding the arrows, not in a continuous movement (unlike with
the simulation, which is smooth). That is something to fix.


## H37. Talk to the dog through the phone (10 minutes)

*Why:* phones only allow the microphone on secure (https) pages. The laptop can make its own
certificate, but phones distrust it at first, and I can't test that flow here.

Steps:
1. Once only: `just voice-model` (downloads the 40 MB speech model, if you haven't yet).
2. Same firewall step as H36, then `uv run robodog web --phone --https` (add
   `--driver fengma --pair` for the real dog).
3. Scan the new QR code (it now starts with https). The phone warns that the connection
   "isn't private". That's expected for a device on your own Wi-Fi:
   - iPhone: **Show Details** → **visit this website** → **Visit Website**.
   - Android/Chrome: **Advanced** → **Proceed**.
4. Hold **🎤 Hold to talk**, allow the microphone, say "sit", then let go. The video shows
   what was heard. Try "shake buttocks", "good boy" and "stop", plus any from
   `docs/voice-commands.md`.

If on the iPhone the page loads but the dot top-left stays red, or the buttons do nothing,
iOS is refusing the laptop's certificate for live connections. Trust it once:
1. In Safari open `https://<laptop address>:8000/robodog.crt` (the same address as the QR
   link, ending in `/robodog.crt`; on the laptop, the dashboard link the terminal printed
   ("open … in a browser") shows it under "On your phone") → **Allow** (downloads a profile).
2. Settings → **Profile Downloaded** → Install (enter the passcode).
3. Settings → General → About → **Certificate Trust Settings** → switch on **robodog**.
4. Reload the page.

(On Android, only if needed: download the same `/robodog.crt`, then Settings → Security →
Encryption & credentials → **Install a certificate** → **CA certificate**. Menu names vary by
phone.)

**Safety:** "stop" works mid-sentence; so does the STOP button.

**Send back:**
- Did the microphone permission appear and work? Did you need the certificate steps?
- Which phrases worked and which were misheard (the phone shows what it heard)?
- On iPhone, did anything fail after the warning page, for example the controls not
  responding?

**Answers:**
Test voice on phone with simulation (ont real dog) and it worked, but only from the
website. Saving the page as an app does not appear to work.


## H38. Do you have (or can you borrow) a Mac? For the native iPhone app (question + 30 minutes)

*Why:* the native iPhone app drives the dog **without the laptop**, the way the FENG MA app
does. Apple only lets iPhone apps be built on a Mac with Xcode. Everything that can be checked
on Linux is checked: the dog-protocol part matches your iPhone recording byte for byte.

If yes: follow `apps/ios/README.md` (install Xcode, `xcodegen`, plug in the iPhone, Run).
Then, dog's legs free: tap Pair with the dog just after switching it on, then STOP, a trick,
and hold ▲. Then **Hold to talk** and say "sit" (this voice works without the laptop). For
the laptop's video in the app: open the phone web page (H36) and tap **Open in the app** at
the bottom.

**Send back:**
- Is a Mac available?
- If you tried: did it build (paste any red errors from Xcode), and did the dog react?

**Answers:**
I don't have a Mac :(


## H39. Do you have an Android phone? (question + 30 minutes)

*Why:* the Android app also drives the dog without the laptop. It builds on any computer with
Android Studio. Only if you have an Android phone, or a friend's you can borrow.

If yes: follow `apps/android/README.md`. Same test as H38.

**Send back:**
- Do you have an Android phone, and which model?
- Did it build, and did the dog react?

**Answers:**
I don't have an android phone.


---

# Round 5 (2026-12-23): current tasks

What changed since round 4:

- **Teleop pulsing: fixed.** Holding an arrow key makes the keyboard repeat it about 30 times
  a second. The old program treated "same arrow again" as *stop*, so the dog got
  walk-stop-walk-stop. Your recording showed exactly that. Now holding (or tapping) an arrow
  keeps the dog walking until you press Space or another arrow.
- **Your new goal, voice commands: built.** `just voice-dog` listens to the laptop microphone
  and understands about 40 phrases (137 now, see round 6), including "sit", "pee" and
  "shut up". It runs offline. "Stop", "shut up" and "no" stop the dog before you've finished
  saying them.
- **A demo: `robodog show`**, a 70-second narrated routine: lights, hello, a short walk,
  sit, dance, push-ups, bow.
- **Leg poses:** your H24 test showed they do nothing on this dog. Digging further, the leg
  screen belongs to a different toy. The Atlas's own "Program" screen does something
  better: it **records a sequence into the dog, which then performs it by itself**. That's
  H31.
- **Insta360 X3:** I read up on it (`docs/hardware/insta360-x3.md`). It can act as a
  **plain USB webcam**, so no Wi-Fi and no SD card should be needed. That makes it our best
  camera by far. H27 tests it.
- **Your other cameras:** the action cam has no HDMI socket. The dash cam's USB-C port showed
  nothing even with a proven data cable, so it's probably power-only. Its **AV** jack is a
  possible future route. Both still wait for the microSD card.

- **More, ready for the X3:** `robodog room-calib` works out where the camera is from the
  printed floor markers, with no checkerboard needed for a 360° camera. The dashboard can show
  the X3's picture with **turn / tilt / zoom** sliders. Click-to-go on the map now **plans a
  route around furniture** (A* path planning). The dashboard also has **Demo show** buttons.
  Voice control has an optional wake word (`--wake atlas`). Everything is listed in
  `docs/demos.md`.

- **Added in the extra half hour:**
  - With a calibrated camera, the dashboard map shows **your real floor from above**, plus
    where the camera is.
  - **Shift+drag** on the map draws furniture, and routes go around it.
  - If the camera loses sight of the dog (behind furniture), the dog steps back and tries
    again more carefully instead of giving up.
  - Real-dog dashboard sessions are recorded, so I can study them afterwards
    (`robodog session-report latest`).

**Order of value:** H27 > H30 > H22 > H32 > H31 > H28 > H29, then H33 if H27 worked (the big one), and H34 if H29 went well too. H35 (5 minutes) fits in any time. Each takes 5-15 minutes.

## H27. Insta360 X3 as a USB webcam (10 minutes, most valuable)

*Why:* if the laptop sees the X3 as a webcam, we finally have live video. It can then be the
room camera that tracks the dog (the printed markers, H13).

Steps:
1. On the X3, check the firmware. Open the **Insta360 app on your phone**, connect to the
   camera, and install any firmware update it offers. Webcam mode arrived in 2023, around
   version 1.0.60. Never update from the laptop.
2. On the X3 touchscreen: swipe down → **Settings** (gear) → **USB mode** → choose
   **Webcam**. (If there's no such entry, write down the exact names you see in the USB
   section.)
3. On the laptop, run `just usb-watch x3`.
4. Plug the X3 into the laptop with a USB-C cable that carries data (the iPhone's cable works).
   Watch the terminal. Within a few seconds you should see `WEBCAM MODE!` and
   `reading /dev/video...`.
5. If the camera shows a choice of view (front lens / back lens / 360), try each one and type
   a note for each (`front lens`, `360`) + Enter. Then wait 20 seconds.
6. Ctrl-C.
7. If it worked, watch it live in the browser (the dog isn't needed and won't move). Use the
   video number that `usb-watch` printed, e.g. `/dev/video2`:
   - `uv run robodog web --camera /dev/video2`, then open http://127.0.0.1:8000. This shows
     the picture exactly as the X3 sends it.
   - If the picture is 360° (a stretched "world map", two circles, or two strips on top
     of each other), stop with Ctrl-C and run
     `uv run robodog web --camera /dev/video2 --reframe auto --pitch 0` (shortcut:
     `just x3-view /dev/video2`). You get a normal view plus **turn / tilt / zoom** sliders to
     look around the room.
   - Tell me what the raw picture looks like (one wide image? two circles? two strips?).

**Safety:** the X3's lenses stick out and scratch easily. Lay it on a cloth, lens cap on the
side that's not in use, or stand it upright.

**Send back:** the terminal output, plus a photo of the X3's screen if it shows anything
unusual. Snapshots are saved automatically in `data/usb-probes/`.

**Answers:**
Ran USB test, saved to `data/usb-probes/20261225T024625Z-x3`. Showed moves `video0` and
`video1`. Ran web in `video0` mode, which showed vertical split with camera facing me on
top and forward facing camera on bottom. I tried running with `/dev/video1`, but that
failed with an exception:
```
open http://127.0.0.1:8000/ in a browser (Ctrl-C to quit; the dog stops)
ERROR:    Traceback (most recent call last):
  File "/home/asuyer/Documents/robot-dog/.venv/lib/python3.13/site-packages/starlette/routing.py", line 675, in lifespan
    async with self.lifespan_context(app) as maybe_state:
               ~~~~~~~~~~~~~~~~~~~~~^^^^^
  File "/nix/store/d9813i38ci56mx35701n6yhq5v19q2gz-python3-3.13.18/lib/python3.13/contextlib.py", line 214, in __aenter__
    return await anext(self.gen)
           ^^^^^^^^^^^^^^^^^^^^^
  File "/home/asuyer/Documents/robot-dog/.venv/lib/python3.13/site-packages/fastapi/routing.py", line 265, in merged_lifespan
    async with nested_context(app) as maybe_nested_state:
               ~~~~~~~~~~~~~~^^^^^
  File "/nix/store/d9813i38ci56mx35701n6yhq5v19q2gz-python3-3.13.18/lib/python3.13/contextlib.py", line 214, in __aenter__
    return await anext(self.gen)
           ^^^^^^^^^^^^^^^^^^^^^
  File "/home/asuyer/Documents/robot-dog/src/robodog/web/server.py", line 95, in lifespan
    session = make_session()
  File "/home/asuyer/Documents/robot-dog/src/robodog/cli.py", line 444, in <lambda>
    app = create_app(lambda: _web_session(args), key=key, phone_link=link, cert=cert)
                             ~~~~~~~~~~~~^^^^^^
  File "/home/asuyer/Documents/robot-dog/src/robodog/cli.py", line 367, in _web_session
    camera = OpenCVSource(target, size=size)
  File "/home/asuyer/Documents/robot-dog/src/robodog/camera/source.py", line 52, in __init__
    raise RuntimeError(f"cannot open camera source {target!r}")
RuntimeError: cannot open camera source '/dev/video1'
```

After that, I could not get webcam to work anymore when plugging the camera in (see
`20261225T025130Z-x3` session).


## H30. The demo show and smoother teleop (10 minutes, fun)

*Why:* this is the first demo on the real dog. It also checks the teleop fix on your hardwood
floor.

Steps:
1. Dog on the floor with about 1.5 m of space in front and to the left. Switch it on.
2. Run `just show` (same as `uv run robodog show --driver fengma --pair`) and watch. (Use `--step` to press Enter
   before each step, or `--no-walk` for tricks only.)
3. Then `just teleop`, and drive around **holding** the arrow keys. Is the movement now
   continuous? Space stops.
4. Optional: `just web-dog`, open http://127.0.0.1:8000 and press **▶ Demo show**. The big
   STOP button (or Space) interrupts it at any moment.

**Send back:** what went well and what looked wrong. A short phone video of the show is
welcome but optional (please don't put videos in the repo: just tell me where it is).

**Answers:**
Ran `just show`, session saved in `20261225T022358Z.jsonl`. With `just teleop`, the dog
still moves in pulses after choosing a direction, not in a smooth motion. This still needs
to be fixed. The same issue happens in the web version and the phone web app, which makes
me thing there is a problem with your software library. It does not pulse when using the
remote controller.


## H22. How fast does the dog walk and turn? (15 minutes, needs a tape measure)

(Carried over from round 4, now with trick timing.)

*Why:* to steer the dog to a spot, the planner needs its real speed and turning rate. Trick
durations let the show and voice control wait exactly as long as needed.

Steps:
1. Put the dog on the floor with about 2 m of clear space in front of it. Mark where its
   nose is with tape or a coin.
2. Switch the dog on, then run `uv run robodog dog-test --plan timing --pair`.
3. At each step, press Enter, watch, then type what you measured, e.g. `62 cm, drifted
   left`. For turns, estimate the angle (a quarter turn = 90°). Put the dog back on its
   mark before each step.
4. The last movement step sends "forward" for 1 s and then **only releases the button** (no
   Stop). Note whether the dog stops by itself, finishes a step, or keeps walking.
5. Bonus: with a phone stopwatch, time how long **dance**, **sit**, **greet** and **push-up**
   take from start to end (`uv run robodog dog-test --plan tricks --pair`, then write the
   seconds in your notes).
6. Once the timing test has finished, run
   `uv run robodog fit-timing latest` ("latest" = your newest timing test). It reads your
   measurements (the first number in each note), prints the dog's speed and turning rate, and
   saves them. From then on, click-to-go and the simulator use them. Paste its output below.

**Answers:**


## H32. Voice commands (10 minutes)

*Why:* this is your new goal. It works with recorded speech; now it needs a real voice in a
real room, including the dog's own noise.

Steps:
1. Run `just voice-dog`. The first run downloads a 40 MB speech model. Switch the dog on
   just before you run it, as with the other tests.
2. Speak normally from about 1 m from the laptop: "sit", "hello", "come here", "turn left",
   "shut up", "pee", "dance", "stop", and your new ones, "guard" and "shake buttocks". The
   full list (137 phrases, such as "roll over", "good boy", "fetch", "play dead") is
   in `docs/voice-commands.md`; try any you like.
3. The terminal prints what it heard. Try each command a few times, then try from further
   away (2-3 m), and while the dog is playing music.
4. Ctrl-C to quit.
5. Say **"show off"**: the dog performs the show's tricks (no walking). Say "stop" partway
   through: does it stop at once?
6. If the dog's own sounds, a TV or people talking set off commands, try the wake-word mode.
   (My robot-voice test of everyday talk set off a *trick* about half the time without it,
   but never a walk; with the wake word, only harmless stops.)
   `uv run robodog voice --driver fengma --pair --wake atlas`, then say "atlas sit",
   "atlas dance" and so on. "Stop" and "shut up" still work without the wake word.
7. Bonus: voice and the dashboard together. Run
   `uv run robodog web --driver fengma --pair --voice` and open the page. What it hears
   shows at the bottom of the page. Press "Demo show", then say "stop": the show should
   end. Then say "sit".

**Send back:** which words worked well, which were misheard (the printed `heard '...'` lines
help), and from how far.

**Answers:**
I tested a bunch of words that were displayed and it was correct most of the time, given
that I spoke loudly and clearly. It sometimes picked up on its own dialog/music and
interpreted that as a new command.

## H31. Let the dog remember a routine (5 minutes)

*Why:* the app's Program screen seems to *store* a sequence in the dog and then replay it.
If that works, the dog could perform routines even without the laptop.

Steps:
1. Dog on the floor with some space, switched on.
2. Run `uv run robodog dog-test --plan program --pair`.
3. Step 1 records "forward, turn left, greet" into the dog. Listen for beeps and note them.
4. Step 2 tells the dog to **execute**. Does it do forward, left, greet by itself? Wait about
   15 seconds before answering.
5. Step 3 stops it.

**Answers:**


## H28. Insta360 X3 over Wi-Fi (10 minutes; the internet goes off for ~30 s)

*Why:* on the dog, the X3 can't have a cable, so the video must come over Wi-Fi. This tests
the X3's live preview, the same feed the phone app shows.

Note: this uses an open-source package that copies the Insta360 phone app's protocol
(`insta360` 0.1.26, GPL licence). The command installs it into its own separate environment,
which needs the internet the first time. I haven't been able to run it myself, so treat it as
an experiment.

Steps:
1. Turn the X3's Wi-Fi on: swipe down on its screen → Wi-Fi icon. (Opening the Insta360 phone
   app once also turns it on. Close the app afterwards so the phone doesn't hold the
   connection.) If you changed the X3's Wi-Fi password, have it ready.
2. Run `uv run robodog x3-probe` (or `uv run robodog x3-probe --password YOURPASSWORD`).
3. It finds the camera, joins its Wi-Fi for about 30 seconds, records a 10-second preview,
   and reconnects to your normal Wi-Fi.
4. It prints `SUCCESS` or `No video this time`, and saves everything in `data/x3/<time>/`.
   Look at the two `front-if-...jpg` pictures. Tell me which one looks like a normal photo.

**Answers:**


## H29. Can the dog carry 180 g? (5 minutes, dry run without the camera)

*Why:* the X3 weighs 180 g. Before risking the camera, test with something of the same weight
on the dog's back.

Steps:
1. Find something weighing about 180 g: a small apple, a phone, or a 200 g pack of butter.
2. Tape it or attach it with rubber bands to the middle of the dog's back, low and centred.
3. Run `just teleop`, and drive forward, turn and back.
4. Does it still walk straight, or does it tip, slip or struggle?

**Answers:**


## H33. Only if H27 worked: the dog's first camera-guided walk (30 minutes, bonus)

*Why:* this is the step everything has been building towards. The X3 watches the room from
above, the laptop sees where the dog is, and clicking on the map sends the dog there, around
the furniture. It needs the printed sheets that H13 postponed.

You need: the printer, a tape measure, some tape, and a high spot for the X3 (a tripod, a
shelf or the top of a wardrobe), as high as you can and looking down at the floor.

Steps:
1. Print `docs/print/floor-markers-id0-3-150mm.pdf` (4 pages) and
   `docs/print/dog-marker-id7-120mm.pdf` at **100% / "Actual size"**. Check that the 10 cm
   bar measures 100 mm.
2. Cut out the dog marker along the dashed line and tape it **flat on the dog's back**, with
   the marked edge towards the dog's head. Measure the marker's height above the floor
   (e.g. 0.19 m).
3. Lay the 4 floor markers flat in the corners of a free area of about 2.5 × 2.5 m, with
   their **top edges** (marked on each sheet) all facing the same way. Tape them down.
4. Choose one corner of the room as (0, 0), so that the top edges face **along y**: y runs
   along one wall in that direction, and x runs along the other wall. Measure each floor
   marker's centre (where the tick marks point) as x and y in metres. Copy
   `docs/print/floor-layout.example.json` to `data/calib/floor-layout.json` and write your
   numbers in.
5. Put the X3 up high, in **webcam** mode, plugged into the laptop, and run (with the
   `/dev/videoN` from H27):
   `uv run robodog room-calib --camera /dev/video2 --reframe auto --layout data/calib/floor-layout.json`
   (shortcut: `just room-calib /dev/video2`).
   It prints where it thinks the camera is. Does that roughly match where you put it
   (x, y and height)?
   If it says it saw fewer than 2 markers (the camera sits low or tilted), run the same
   command with `--auto-aim` added: it looks all around for the markers first.
   A low camera sees far-away markers too much edge-on to read them. If it's below about
   1.5 m, keep the markers within about 2 m of the spot under the camera.
6. Switch the dog on, put it on the floor, and run
   `uv run robodog web --driver fengma --pair --camera /dev/video2 --calib data/calib/room.json --marker-height 0.19 --room-file data/calib/furniture.json`
   (use your height from step 2; `data/calib/room.json` is what step 5 saved; shortcut:
   `just web-room /dev/video2 0.19`). Open
   http://127.0.0.1:8000.
   - The **map** should now show your real floor, seen from above. A magenta arrow should
     follow the dog.
   - Draw the furniture in the area: hold **Shift** and drag a rectangle over each piece,
     following where it *touches* the floor. Then press **Save furniture**. Next time, the
     same command loads it again.
7. Click a spot on the map and watch the dog walk there, around the furniture. **Space or the
   STOP button stops everything.**
8. Leave one object you did **not** draw (a shoe box) in the dog's way and click past it.
   The dog should notice it's stuck and add a **yellow** box to the map, then go around.
   (Gently stop it if it keeps pushing.)

**Safety:** the X3 must sit securely so it can't fall. Keep the cable out of the dog's way.

**Send back:** what `room-calib` printed, whether the arrow followed the dog, how close it got
to the spot you clicked, and whether the floor map looked right (straight lines straight,
furniture in the right place). Also send one screenshot of the dashboard, and the output of
`uv run robodog session-report latest`.

**Answers:**


## H34. Only if H27 and H29 went well: the X3 rides on the dog (20 minutes, bonus)

*Why:* with the camera on its back, the dog can work out where it is **by itself**, from
markers taped to the walls, with no camera in the room. The simulator says it should be
accurate to a few cm.

Steps:
1. Print `docs/print/wall-markers-id10-14-150mm.pdf` (5 pages, **100%** scale).
2. Mount the X3 on the dog as in H29: low and centred, lenses pointing up and down, with the
   USB cable to the laptop loose enough for the dog to walk. Measure the height of the
   lenses' centre above the floor (e.g. 0.25 m).
3. Tape the 5 markers flat on the walls (or on boxes standing against them) around the area,
   with their centres **at that height** and their top edges up. Use at least one per side
   of the area.
4. As in H33, pick a corner as (0, 0). For each marker, measure the centre's x and y (one of
   them is the wall's position) and its height z, and note which way it faces into the room
   (0 = towards +x, 90 = towards +y, 180 = towards -x, -90 = towards -y). Copy
   `docs/print/walls.example.json` to `data/calib/walls.json` and write the numbers in.
5. Put the dog somewhere you've measured, then run
   `uv run robodog self-locate --camera /dev/video2 --walls data/calib/walls.json --height 0.25`
   (use your video number and height). Does the printed position match? Try 3 spots.
6. Bonus:
   `uv run robodog web --driver fengma --pair --camera /dev/video2 --walls data/calib/walls.json --x3-height 0.25`,
   then click on the map. The dog navigates from its own view.

**Safety:** only walking and turning with the camera on: **no tricks** (handstand, push-ups or
dance could throw the camera off). Keep a hand near the dog the first time.

**Send back:** the self-locate output at each spot next to your tape-measure numbers.

**Answers:**


## H35. Does the dog have a slower speed? (5 minutes, needs a tape measure)

*Why:* on hardwood a slower walk might slip less. The app's Program screen has "speed" and
"rotate" buttons. I want to know whether they also work in normal driving: a speed setting,
and turning on the spot.

Steps:
1. Dog on the floor with 2 m clear in front. Switch it on.
2. Run `uv run robodog dog-test --plan speed --pair`.
3. At each step press Enter, watch, and type what you saw, e.g. `45 cm, slower`. Put the dog
   back on its mark before each forward step.

**Safety:** only walking and turning. Space or Ctrl-C stops everything.

**Send back:** nothing extra: your notes are saved in the session file.

**Answers:**


(H21, the microSD card, is still open. When it arrives, tell me and I'll write the card tests.)

---

# Round 4 (2026-12-23): done (answers below)

**Outcome:** all 15 tricks work (H25); leg poses do nothing (H24); dash cam USB-C shows nothing even with a data cable (H23); camera photos and dash cam version received (H26). H22 moved to round 5.

Round 3 results, in short:

- **The dog works from the laptop.** Light, greet, forward, turn and stop all worked. Your
  iPhone capture also matched my encoder byte for byte. The iPhone app hides the same packet in
  a different part of the Bluetooth message, and that's now documented and tested.
- **Dash cam:** it has no Wi-Fi. Your menu photos show no Wi-Fi item, and no hotspot appeared.
  USB showed nothing either.
- **Action cam:** none of the 3 cables made it show up. Your iPhone *did* show up on the same
  port, so the laptop's port is fine.
- **About direct access to the cameras:** I wrote up every route I know, from "try another
  cable" to opening the case, in `docs/hardware/camera-direct-access.md`. The cheapest gap is
  this: **no cable we've used has been proven to carry data.** The iPhone's cable is proven,
  which is H23. Everything else waits for the SD card.
- **New for the dog:** I found the app's hidden "Program" screen, which moves **individual
  legs**. The laptop can now send those commands, and H24 tests whether the dog obeys.

**Order of value:** H22 > H23 > H24 > H25 > H26. Each takes 5-15 minutes.

## H22. How fast does the dog walk and turn? (15 minutes, needs a tape measure)

> **Moved to Round 5 above; do that copy.** This one is kept for the record.

*Why:* to steer the dog to a spot, the planner needs its real speed and turning rate. The last
step also answers an open question: does the dog stop when a button is *released*, or only
when it receives "Stop"?

Steps:
1. Put the dog on the floor with about 2 m of clear space in front of it. Mark where its
   nose is with tape or a coin.
2. Switch the dog on, then within a few seconds run:
   `uv run robodog dog-test --plan timing --pair`
3. At each step, press Enter, watch, then type what you measured, e.g. `62 cm, drifted
   left`. For the turns, estimate the angle (a quarter turn = 90°). Put the dog back on its
   mark before each step.
4. The last movement step sends "forward" for 1 s and then **only releases the button** (no
   Stop). Note whether the dog stops by itself, finishes a step, or keeps walking. If it
   keeps walking, just press Enter on the final STOP step, or switch the dog off.

**Safety:** keep a hand near the power switch. Every step also has a 1-4 s timer.

**Send back:** nothing extra. Your notes are saved to `data/sessions/` automatically.

**Answers:**


## H23. Dash cam over USB with the iPhone's cable (5 minutes)

*Why:* the iPhone appeared on the laptop, so its cable carries data. The cable you used for the
dash cam may only carry power, which would explain why the laptop saw nothing.

Steps:
1. Look at the iPhone cable's phone end. Is it **USB-C** (oval, symmetric)? If it's Lightning
   (thin and flat), write that in the answers and skip this task.
2. Run `just usb-watch dashcam-iphonecable`.
3. Plug the iPhone cable into the laptop (the same port as before), then into the dash cam.
   Watch the dash cam screen. If a menu appears, choose **PC camera** (or "PCCAM" / "Webcam"),
   then type a note with what you chose and press Enter.
4. If nothing happens, switch the dash cam off and on while it's plugged in, and type a note.
5. Wait 30 seconds, then press Ctrl-C.

**Send back:** the camera screen (a photo, if anything appeared) and the answers below.

**Answers:**
Did not work with a USB-C cable (that I know can transfer data).


## H24. Can the laptop move single legs? (10 minutes)

*Why:* the app's "Program" screen sets each leg to one of six angles. If the dog obeys, we get
fine control for poses, small steps and getting up. Nobody knows yet whether the Atlas reacts.

Steps:
1. Hold the dog in the air, or lay it on its side, so the legs can move freely.
2. Switch it on, then run `uv run robodog dog-test --plan legs --pair`.
3. Each step holds a pose for 3 s. Note which legs moved and which way, e.g. `front left
   swung forward ~90°`, or `nothing`.

**Send back:** nothing extra (your notes are saved).

**Answers:**
None of the movement commands did anything. Results in: `20261223T201531Z.jsonl`


## H25. Every trick, one by one (10 minutes, fun)

*Why:* to confirm what each trick does on this dog. Two of them still have guessed names
("coquetry" and "blessing").

Steps:
1. Dog on the floor with some space, switched on.
2. Run `uv run robodog dog-test --plan tricks --pair`.
3. After each trick finishes, describe it in a few words.

**Answers:**
I ran the script. It did all the tricks successfully. Results in: `20261223T201753Z.jsonl`


## H26. Photos of both cameras (5 minutes)

*Why:* a socket I don't know about (micro-HDMI, AV) would be another route to live video, and
the "Version" screens often name the chip.

Steps:
1. Photograph **every side** of the action cam, with any covers or flaps opened, close enough
   to read small labels.
2. Photograph every side of the dash cam the same way.
3. Dash cam: in the settings menu, open **Version** and photograph the screen (your
   `dashcam-menu-4.jpg` shows where it is).
4. Action cam: press Power/mode until you reach Settings, open **Version** and photograph it.
   If you see a setting like "USB mode", "PC camera" or "TV mode", photograph that too.
5. Put the photos in `docs/hardware/photos/`.

**Answers:**
Dash cam version is "7675-M70-8340 20260521 V1.0" according to the version screen.
I inserted several images of both cameras into `docs/hardware/photos/`, and also pictures
of the action cam screen for the 4 modes (4K, A, Mic, Video).


(H21, the microSD card, is still open. When it arrives, tell me and I'll write the card tests.)

---

# Round 3 (2026-12-23): done (answers below)

**Outcome:** dog control confirmed on hardware (H16, H17); no camera found over Wi-Fi or USB (H18-H20); card on its way (H21).

Thank you for round 2, and understood: **no new cameras. We make the ones you have work.** Here
is what your results told me and what I changed:

- **Dog:** the laptop's Bluetooth refused to start broadcasting. The Bluetooth log shows it
  failed only for ~10 minutes right after the laptop woke from sleep; it works now. The
  software now retries with other settings, switches Bluetooth off and on by itself if needed
  (your headphones/speaker reconnect after a few seconds), and explains in plain words if it
  still can't. Not seeing the dog in nRF Connect is **normal**: the dog only *listens*, it never
  transmits.
- **Dash cam `cam-probe` crash:** a bug in my setup, not your camera. It's fixed. Also, the
  manual's QR text says "WIFI products download the app (**non-WIFI products don't need to**)",
  so this manual is shared by Wi-Fi and non-Wi-Fi versions, and yours may have no Wi-Fi. The
  tests below settle it.
- **Dashboard Ctrl-C hang:** fixed; it now stops the dog and quits in under a second.
- **Both cameras:** the most promising route to live video is **USB "PC camera" (webcam)
  mode**. Most cheap action cams and dash cams have it. I wrote a tool that watches the USB port
  and grabs the video the moment a camera offers it.

**Order of value:** H16 > H17 > H19 > H20 > H18 > H21. Each takes 5-15 minutes.

## H16. Dog, second try (10 minutes, highest value)

*Why:* everything builds on controlling the dog. First we prove the laptop transmits (with your
iPhone), then we try the dog.

Before you start: dog charged, THUNDER remote off (battery out), dog's legs free or ~1 m of
floor space, within 1-2 m of the laptop.

Steps:
1. **Laptop check with the iPhone.** Run `just ble-beacon`. It broadcasts for 60 s and prints a
   long hex string. On the iPhone, open **nRF Connect**, Scanner tab, pull down to refresh. Look
   for the entry with the **strongest signal** (the number closest to 0, like -40 dBm) that has
   "Manufacturer data" from **Microsoft (0x0006)**. Tap it and compare the data with the laptop's.
   Take a screenshot.
   - If the command prints an ERROR instead, copy the whole message here; it says what it tried.
2. **The dog.** Type `just dog-test` but **don't press Enter yet**. Switch the dog on; as soon
   as it starts speaking, press Enter. Then follow the prompts (press Enter for each command,
   type what the dog did).
3. If the dog doesn't react: run `just dog-test` again, but this time press Enter **first** and
   switch the dog on within 3 seconds.

**Send back:** the nRF Connect screenshot (into `docs/hardware/photos/`), and the terminal
output of steps 1-3 (copy-paste is fine).

1 output:
```
uv run robodog ble-beacon
Broadcasting for 60 s with profile 'fast'.
In nRF Connect on the iPhone (Scanner tab, pull down to refresh), look for a
device with the strongest signal whose 'Manufacturer data' shows company
0x0006 (Microsoft) and data 0x000CD022CC98A653417DCB952BBB6BBDADA69EC2D2111A
(iPhones may show a random name like 'N/A' and a random identifier.)
stopped
```

I saw the device in nRF Connect and it showed the same data string (screenshot in
`docs/hardware/photos`). 

2 output: the dog connected and I answered the questions from the script. In session 
`20261223T134941Z.jsonl`. 

## H17. Let the laptop listen to the iPhone app driving the dog (10 minutes)

*Why:* your iPhone app **does** control the dog. iPhones aren't allowed to send the kind of
signal the Android app uses, so the iPhone app must use a different layout that the dog still
understands. If the laptop records it, I can (1) check my code against signals the dog is
known to accept, and (2) copy the iPhone's layout as a second way for the laptop to talk to the
dog. I wrote a tool that finds the dog's commands in such a recording automatically.

Steps:
1. Terminal 1: `just ble-record iphone-app 240` (records Bluetooth around the laptop for 4
   minutes). Leave it running.
2. Optional but very useful, terminal 2: `just ble-sniff iphone-app`. It asks for **your laptop
   password** (raw Bluetooth recording needs administrator rights; it only listens). Press
   Ctrl-C there when done.
3. Put the iPhone next to the laptop. Open the FENG MA app and connect to the dog as usual.
4. Do these slowly, and after each one type a short note in terminal 1 and press Enter:
   `connect`, `forward` (hold 2 s), `stop`, `left` (hold 2 s), `light`, `greet`.
5. Wait for terminal 1 to finish (or press Ctrl-C).

**Safety:** same as always: legs free or room to walk.

**Send back:** just tell me it's done; the files are saved in `data/ble-records/` and
`data/raw/`.

BLE session stored in `20261223T135423Z-iphone-app.jsonl`

## H18. Does the dash cam have Wi-Fi at all? (10 minutes)

*Why:* if it has a hotspot, it can stream video over Wi-Fi. This test joins **nothing** (your
internet is safe), it only watches which Wi-Fi networks appear.

Steps:
1. Dash cam **off**. Run `just wifi-watch dashcam` and wait for "Now switch the camera ON".
2. Plug the dash cam into power (USB charger) and switch it on. Wait 30 seconds. Then type
   `on` + Enter.
3. One at a time, **press and hold each key for 5 seconds**: left, right, OK, M (not power).
   After each, wait 20 seconds and type which key you held + Enter (e.g. `held right 5s`).
4. Lines starting with `***` mean a new strong or camera-like network appeared. Note what
   you'd done just before.
5. **Photos:** long-press M to open the settings menu, and take a photo of **every page** of
   the menu (scroll through all of it). Some cameras hide Wi-Fi under a name like "APP",
   "AP", "Wireless", "WLAN", "Hotspot" or a Chinese word.
6. Ctrl-C to finish.

**Send back:** the menu photos (into `docs/hardware/photos/`) and anything marked `***`.

Ran the script and recorded left, M, right, and OK button presses. Pictures are included
in `docs/hardware/photos/`.

## H19. Dash cam as a USB webcam (10 minutes)

*Why:* most dash cams turn into a webcam ("PC camera") when connected to a computer.

Steps:
1. Tell me: **what plug does the dash cam's power cable have** at the camera end (small
   trapezoid = mini-USB; small flat = micro-USB; oval = USB-C)? Does the cable go into a car
   lighter adapter, or end in a normal USB plug?
2. Run `just usb-watch dashcam`.
3. Plug the dash cam into the laptop with that cable (use an adapter if you need one, and plug
   straight into the laptop, not via a hub). Watch both the camera screen and the terminal.
4. If the camera screen shows a menu like "Mass storage / PC camera / Charging", choose
   **PC camera** (or "PCCAM" / "Webcam" / "UVC"), then type `chose pc camera` + Enter.
5. If nothing happens: switch the camera on while it's plugged in; or switch it off and on
   again; type a note each time.
6. Leave it 30 seconds, then Ctrl-C.

**Send back:** what the camera screen showed (a photo is perfect), and the terminal output.

1. USB-C. The included cable goes into a circle car charger port, but I have a USB to
   USB-C cord if needed (I attached it to a power bank for testing).
2-5. The dash cam powers on once being plugged in. No message about using PC storage was
shown.
5. Did this, and no difference.

## H20. Action cam as a USB webcam, and finding a data cable (15 minutes)

*Why:* same idea for the action cam. Many micro-USB cables (especially ones that come with
toys, lights and speakers) are **charge-only**: they have no data wires, so the laptop never
even sees the camera. You can't tell by looking; `usb-watch` tells us.

Steps:
1. Gather **every micro-USB cable** in the house (cables from old Android phones, e-readers,
   game controllers, Bluetooth speakers, power banks). A cable that came with a phone or a game
   controller almost always carries data.
2. Run `just usb-watch actioncam`.
3. For each cable: plug it into the laptop, then into the action cam, and switch the camera
   on. Watch the camera screen: if a menu appears (e.g. "MSDC / PCCAM", "Storage / Camera"),
   choose the camera/PCCAM option. Wait 15 seconds. Type a note (`cable 2, phone cable, no
   menu`) + Enter. Unplug, next cable.
4. If you have any other gadget with a micro-USB port that normally shows up on a computer
   (an old Android phone, a Kindle, a game controller), plugging it in with a cable is a quick
   way to prove that cable carries data: `usb-watch` prints `+++ NEW USB DEVICE`.
5. Ctrl-C when done.

**Send back:** the terminal output, and photos of any menu the camera showed.

Tested with 3 cords, and none of them showed up. I also tested plugging my phone in, and
that showed an output (noted). Saved in `20261223T141844Z-actioncam/`.

## H21. A microSD card (purchase, about $8)

*Why:* both cameras display **"No card"**, and many cheap cameras switch off their USB webcam
mode and Wi-Fi when there's no card. This isn't a new camera: it's the part these cameras are
designed to have. It also lets each camera record test clips, which tells me their real
resolution, frame rate and lens.

**What to buy:** one **32 GB microSD card, "Class 10" or "U1"/"U3"** (any known brand:
SanDisk, Samsung, Kingston). 32 GB, not bigger: some cheap cameras can't read 64 GB+ cards.
If H19 and H20 work without a card, this becomes optional.

**Send back:** tell me when you have it. I'll write the next steps (format it *in the camera*,
record clips, retry H18-H20).

---

# Round 2 (2026-12-22): done (answers below)

Thanks for round 1 (answers kept below). Big news: I decompiled the dog's phone app and found
how it talks to the dog (`docs/protocols/fengma-ble.md`). The laptop can now send the same
signals with its own Bluetooth, so **the next test is controlling the dog from the laptop**.

Round 2 outcome: H10 failed (BlueZ error, now fixed); H11 failed (nmcli bug, now fixed); H12 open (cable?); H13 deferred by the owner; H14 declined by the owner (no new cameras); H15 sim works, Ctrl-C hang fixed.

## H10. First contact: control the dog from the laptop (15 minutes, highest value)

*Why:* everything else in the project builds on this. Nothing here can damage the dog; the
worst case is that it doesn't react.

Before you start:
- Charge the dog. Switch the **THUNDER remote off** (take a battery out), so it can't
  interfere or hold the dog's pairing.
- Put the dog on the floor with ~1 m of free space, or hold it so its legs swing freely.
  Keep it within 1-2 m of the laptop.
- Have the terminal open in the project folder (`nix develop` done).

Steps:
1. Type `just dog-test` but **don't press Enter yet**.
2. Switch the dog on. As soon as it starts speaking, press Enter. The laptop sends a 3-second
   "pairing" signal, exactly as the phone app does when you tap connect.
3. The program then offers one command at a time (light toggle, greet, a 1-second walk, a turn,
   stop). Press Enter to send each one, then type what the dog did (or "nothing").
4. When finished, tell me. Everything is saved in `data/sessions/`.

If nothing reacts at all:
- a. Try again, switching the dog on *while* the pairing signal is running (press Enter first,
  then switch on within 3 s).
- b. Try once with `uv run robodog dog-test` (no pairing), in case the dog accepts commands
  without it.
- c. **iPhone check (optional, 5 min):** install the free app **nRF Connect**, run
  `uv run robodog dog-pair` on the laptop, and scan on the phone. You should see a device with
  "Manufacturer data: Microsoft <0x0006>" with a long hex value. A screenshot tells me the laptop
  really transmits.

Bonus, if it works: `just teleop` lets you drive with the arrow keys (Space = stop, q = quit;
letter keys for tricks, listed on screen).

Answers:

Output of `just dog-test`:
```
uv run robodog dog-test --pair
Broadcasting the pairing code for 3 s (switch the dog on just before this) ...
session recorded to data/sessions/20261223T130540Z.jsonl
Traceback (most recent call last):
  File "/home/asuyer/Documents/robot-dog/.venv/bin/robodog", line 10, in <module>
    sys.exit(main())
             ~~~~^^
  File "/home/asuyer/Documents/robot-dog/src/robodog/cli.py", line 325, in main
    return args.func(args)
           ~~~~~~~~~^^^^^^
  File "/home/asuyer/Documents/robot-dog/src/robodog/cli.py", line 190, in _cmd_dog_test
    asyncio.run(go())
    ~~~~~~~~~~~^^^^^^
  File "/nix/store/d9813i38ci56mx35701n6yhq5v19q2gz-python3-3.13.18/lib/python3.13/asyncio/runners.py", line 196, in run
    return runner.run(main)
           ~~~~~~~~~~^^^^^^
  File "/nix/store/d9813i38ci56mx35701n6yhq5v19q2gz-python3-3.13.18/lib/python3.13/asyncio/runners.py", line 119, in run
    return self._loop.run_until_complete(task)
           ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^
  File "/nix/store/d9813i38ci56mx35701n6yhq5v19q2gz-python3-3.13.18/lib/python3.13/asyncio/base_events.py", line 726, in run_until_complete
    return future.result()
           ~~~~~~~~~~~~~^^
  File "/home/asuyer/Documents/robot-dog/src/robodog/cli.py", line 175, in go
    async with dog:
               ^^^
  File "/home/asuyer/Documents/robot-dog/src/robodog/dog/driver.py", line 69, in __aenter__
    await self.connect()
  File "/home/asuyer/Documents/robot-dog/src/robodog/dog/driver.py", line 46, in connect
    await self._open()
  File "/home/asuyer/Documents/robot-dog/src/robodog/dog/fengma_dog.py", line 96, in _open
    await self.radio.start(fm.MANUFACTURER_ID, self._payload(IDLE))
  File "/home/asuyer/Documents/robot-dog/src/robodog/dog/transports/bluez_adv.py", line 76, in start
    await self._manager.call_register_advertisement(ADV_PATH, {})
  File "/home/asuyer/Documents/robot-dog/.venv/lib/python3.13/site-packages/dbus_fast/aio/proxy_object.py", line 117, in method_fn
    BaseProxyInterface._check_method_return(msg, intr_method.out_signature)
    ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/asuyer/Documents/robot-dog/.venv/lib/python3.13/site-packages/dbus_fast/proxy_object.py", line 96, in _check_method_return
    raise DBusError._from_message(msg)
dbus_fast.errors.DBusError: Failed to register advertisement
error: recipe `dog-test` failed on line 74 with exit code 1
```

I was not able to connect to the dog without getting this exception after many attempts. I
could connect to and control the dog using the official "FENG MA" app that is advertised
in the instruction manual. I did not see the dog show up in the nRF Connect app.

## H11. Dash cam over Wi-Fi, with Ethernet plugged in (10 minutes)

*Why:* tells me which protocol the dash cam speaks, so I can get its live video. You said the
laptop has Ethernet. Plug it into your router; then the laptop's Wi-Fi is free to join the
camera while the internet keeps working.

1. Plug the laptop into the router with Ethernet.
2. Power the dash cam from a USB-C phone charger and switch it on.
3. **Long-press the DOWN key** (the manual's QR page says so) until a Wi-Fi icon appears.
4. Run `just cam-probe`. It joins the `XC201` network, sends only read-only questions to the
   camera, saves the answers in `data/cam-probes/`, then puts your Wi-Fi back. It refuses to
   run if Ethernet isn't connected, so you can't lose the internet by accident.
5. If it asks for a password or permission, tell me what it said.

Answers:
There is no "Down key" on the dashcam. There is power, left, M, right, and OK. The left
key does nothing, the right key cycles between the 3 cameras, the M key cycles modes
(video, picture, gallery?), the OK shows "Prompt. No Card". I tried long pressing each of
the keys, only the M key does something: it brings me to a settings menu for the camera. I
did not see any menu for WiFi connection.

Output of `just cam-probe`:
```
v run robodog cam-probe --ssid XC201 --password 12345678 --label dashcam
Traceback (most recent call last):
  File "/home/asuyer/Documents/robot-dog/.venv/bin/robodog", line 10, in <module>
    sys.exit(main())
             ~~~~^^
  File "/home/asuyer/Documents/robot-dog/src/robodog/cli.py", line 325, in main
    return args.func(args)
           ~~~~~~~~~^^^^^^
  File "/home/asuyer/Documents/robot-dog/src/robodog/cli.py", line 85, in _cmd_cam_probe
    with wifi.camera_network(args.ssid, args.password) as host:
         ~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/nix/store/d9813i38ci56mx35701n6yhq5v19q2gz-python3-3.13.18/lib/python3.13/contextlib.py", line 141, in __enter__
    return next(self.gen)
  File "/home/asuyer/Documents/robot-dog/src/robodog/tools/wifi.py", line 66, in camera_network
    devs = devices()
  File "/home/asuyer/Documents/robot-dog/src/robodog/tools/wifi.py", line 55, in devices
    return parse_devices(nmcli("-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device"))
                         ~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/asuyer/Documents/robot-dog/src/robodog/tools/wifi.py", line 32, in nmcli
    raise WifiError(f"nmcli {' '.join(args)} failed: {proc.stderr.strip() or proc.stdout}")
robodog.tools.wifi.WifiError: nmcli -t -f DEVICE,TYPE,STATE,CONNECTION device failed: nmcli: /nix/store/pagq7gjgxqbi09g0091x2cxwq2kwxyx8-glibc-2.42-103/lib/libc.so.6: version `GLIBC_2.43' not found (required by /nix/store/6rbmc3cha6plfjlzii95vic5c4xkkcrx-glib-2.90.1/lib/libglib-2.0.so.0)
error: recipe `cam-probe` failed on line 49 with exit code 1
```

## H12. Action camera USB, second try (5 minutes, plus a small purchase)

*Why:* in round 1 the laptop didn't see the camera **at all**, not even as a USB device. The
usual causes are a charge-only cable or a camera that needs a memory card.

1. Try a cable you know carries data (e.g. one you've used to copy photos from a phone).
   Repeat round-1 task H3 and send the `just usb-probe` output.
2. **Please buy a microSD card**, 32 GB, "Class 10" or "U1" (any brand, ~$6-10). Both cameras
   accept it, and many cheap cameras won't do USB modes without one. With it we can also record
   test clips (round-1 task H6).

Answers:
The camera uses a Micro USB, I'm not sure how to tell if the cable can carry data.

## H13. Print the tracking sheets (10 minutes, needs only the printer)

**Why:** the plan to *see* where the dog is (goal G7) uses printed square patterns ("ArUco
markers", like simple QR codes) that a camera can find and measure precisely. The software for
this is written and tested in the simulator; the next step is paper.

**Steps:**
1. Open the three PDFs in `docs/print/` (see `docs/print/README.md` for what each is).
2. Print each one with the scale set to **100%** or **"Actual size"**. Do **not** use "Fit to
   page" or "Shrink to fit". Plain paper is fine; matte is better than glossy (less glare).
3. On each sheet, measure the black **10 cm scale bar** with a ruler or tape measure.
4. Don't cut or stick anything yet. Just keep the sheets flat (in a book or folder).

**Safety:** none.

**Send back:** the measured length of the scale bar on each of the 3 PDFs (e.g. "100 mm, 100 mm,
99 mm"), and whether your printer cut off any edge of the pages.

I will do this once the camera and dog are working.

## H14. Buy a cheap USB webcam for the room (purchase, ~$20-35)

**Why:** the dash cam and action cam tests weren't promising, and the plan's most important
camera job is a **fixed view of the floor** to track the dog. An ordinary USB webcam does that
job well: it's plug-and-play on Linux (no Wi-Fi hotspot, no vendor app), and its resolution and
latency are known. The simulator says a 720p-or-better camera looking down from ~2.4 m tracks a
12 cm marker reliably anywhere in a 3 x 3 m area, with errors of a few millimetres.

**What to buy:** any **1080p USB webcam that says "UVC" or "plug and play, no driver needed"**,
ideally with a **wide field of view (90 degrees or more)** and a **tripod screw or clip**. Cheap
no-name ones are fine. Avoid ones that need a Windows app. A **USB extension cable (3-5 m)** is
very useful, because the camera will sit high up and the laptop on a table.

**Mounting (later, when it arrives):** high up and looking down at the driving area: top of a
bookshelf, taped to a door frame, or on a tripod. I'll write exact steps then.

**Send back:** the product name/link when ordered. Nothing else yet.

I will not be purchasing a new camera. I require us to use these cameras that we already
have, no matter how bad they may be. Put in the work to make the cameras I have work.

## H15. Try the dashboard (5 minutes, no hardware, just for fun and feedback)

**Why:** this is how you'll drive and watch the dog from now on, so your opinion counts.

**Steps:**
1. In a terminal in the repo: `just web-sim`
2. Open **http://127.0.0.1:8000** in a browser.
3. Hold the arrow keys to drive the simulated dog; press Space to stop. Try trick buttons.
4. Click somewhere on the map: the dog should walk there by itself, guided by the camera.
5. Ctrl-C in the terminal to quit.
6. **Once H10 has worked** (the real dog responds), you can also try `just web-dog` to drive
   the real dog from the browser (no camera yet). Legs-free test first, same as H10.

**Send back:** anything confusing, broken or missing. A screenshot is welcome.

The `web-sim` seems to work just fine. `web-dog` does not work because I could not connect
to the dog in H10. Also, Ctrl+C does not seem to stop the app (it hangs for several
minutes). I Ctrl+C again to force quit the app.

## Purchases, updated

- **USB Wi-Fi adapter:** not needed while Ethernet works. Skip it.
- **microSD card, 32 GB:** yes, please (H12).
- **USB webcam, 1080p, wide-angle, plus a 3-5 m USB extension cable:** yes, please (H14).
- **Later, only if laptop Bluetooth turns out to be unreliable:** an ESP32 development board
  (~$10) could become a dedicated, always-on transmitter for the dog. Not yet.

---

# Round 1 (2026-12-22): done

Results are summarised in each dossier's "§0 Findings" table (`docs/hardware/`).

## H0. Quick questions (just answer in chat; no setup)

1. **Phone:** do you have an **Android** phone you could install apps on? (Android can record
   Bluetooth traffic; iPhone can't easily.) An iPhone is still useful for the `nRF Connect` app.
2. **Printer:** can you print a sheet of paper? (I want to print markers that the cameras can
   track, and a checkerboard for calibrating the lenses.)
3. **Ethernet:** does the laptop have an Ethernet expansion card or dongle, and can you plug it
   into your router? *Why:* the dash cam makes its own Wi-Fi network. When the laptop joins it,
   the laptop loses its internet, and I lose my connection. A second network path fixes that.
4. **Would you buy a USB Wi-Fi adapter (~$15-25)?** Same reason as 3. It lets the laptop sit
   on the camera's network and the internet at once. I'll name a specific Linux-friendly model
   if you say yes.
5. **Room:** roughly how big is the room the dog will drive in, and what's the floor (wood,
   tile, carpet)? Is there somewhere high (shelf, top of a door frame, tripod) where a camera
   could look down on most of the floor?
6. **Tools:** do you have a small Phillips screwdriver, a kitchen scale and a tape measure?
7. **Did the dash cam come with the separate wired rear camera?**

Answers:
1. I have an IPhone, no access to an Andriod phone
2. Yes
3. Yes
4. Yes
5. Big enough, and I can place obstacles arbitrarily
6. Yes to all
7. Yes

---

## H1. Find the dog's Bluetooth signal (about 5 minutes, highest value)

*Why:* nobody has published how this dog's app talks to it. If its Bluetooth "fingerprint"
matches a related dog (the Rapidpower), I can probably control it this week with no wiring.

1. Make sure the **phone app is closed** and the dog is **off**. Put the dog within 1-2 m of
   the laptop.
2. Run: `just ble-scan dog-off 20` and wait 20 seconds.
3. Switch the dog **on** (hold the belly switch until it speaks). Wait 5 seconds.
4. Run: `just ble-scan dog-on 20`.
5. Switch the dog off again, then run `just ble-scan dog-off2 20`.
6. Tell me it's done. The scans save themselves to `data/ble-scans/`; I'll do the comparing.

If something errors, copy the error text to me. Nothing here can harm the dog.

Answers:
Tests are done.

> **Claude's conclusion:** nothing new appeared when the dog was on. The app decompile later
> explained why: the dog only *receives* (see `docs/protocols/fengma-ble.md`).

---

## H2. Photos (10 minutes, can do anytime)

Phone photos are fine; good light, in focus, close enough to read small print.

1. **The remote, close up, front**: I need to read every button's icon/label.
2. **The dash cam's QR code** (in the manual or on the box), sharp and flat. This tells me
   which phone app it uses, which tells me its network protocol.
3. **Any stickers or labels** on the dog (belly, battery compartment, under the battery),
   the remote (battery compartment) and both cameras.
4. **Action cam: Settings → Version** screen, and the dash cam's equivalent if it has one.
5. **The dog's battery compartment opened** (one screw), showing the battery and its label.
   Don't remove anything else yet.

Answers:
Photos inserted into `docs/hardware/photos/`

---

## H3. Action camera as a USB webcam (10 minutes)

*Why:* if it works as a normal webcam over USB, that's our easiest live video, with no hacking.

1. Charge the camera a bit. Use a USB cable that carries **data** (the one in the box
   should, but some cheap cables are charge-only).
2. Run `just usb-probe` with the camera **unplugged** and keep the output.
3. Turn the camera on, plug it into the laptop. **Watch the camera's screen**: if a menu
   appears (e.g. "Mass Storage / PC Camera"), choose **PC Camera** (Up/Down then OK).
4. Run `just usb-probe` again.
5. If no menu appeared: unplug, take out the microSD card, and repeat step 3-4.
6. Send me both outputs (or tell me it's done and I'll read them from the terminal history if
   you ran them in my session, e.g. by typing `! just usb-probe` in the Claude prompt).

Answers:
2 Output:
```
lsusb
Bus 001 Device 001: ID 1d6b:0002 Linux Foundation 2.0 root hub
Bus 002 Device 001: ID 1d6b:0003 Linux Foundation 3.0 root hub
Bus 003 Device 001: ID 1d6b:0002 Linux Foundation 2.0 root hub
Bus 003 Device 002: ID 32ac:0002 Framework HDMI Expansion Card
Bus 003 Device 003: ID 27c6:609c Shenzhen Goodix Technology Co.,Ltd. Goodix Fingerprint USB Device
Bus 003 Device 004: ID 8087:0032 Intel Corp. AX210 Bluetooth
Bus 004 Device 001: ID 1d6b:0003 Linux Foundation 3.0 root hub
v4l2-ctl --list-devices || true
```

3: no menu appeared on the camera screen after pluggin in.

4 output:
```
lsusb
Bus 001 Device 001: ID 1d6b:0002 Linux Foundation 2.0 root hub
Bus 002 Device 001: ID 1d6b:0003 Linux Foundation 3.0 root hub
Bus 003 Device 001: ID 1d6b:0002 Linux Foundation 2.0 root hub
Bus 003 Device 002: ID 32ac:0002 Framework HDMI Expansion Card
Bus 003 Device 003: ID 27c6:609c Shenzhen Goodix Technology Co.,Ltd. Goodix Fingerprint USB Device
Bus 003 Device 004: ID 8087:0032 Intel Corp. AX210 Bluetooth
Bus 004 Device 001: ID 1d6b:0003 Linux Foundation 3.0 root hub
v4l2-ctl --list-devices || true
```

There is no microsd in the camera.

> **Claude's conclusion:** the kernel log shows no USB connection attempt at all, so the
> cable is charge-only or the camera needs a card. Follow-up: H12.

---

## H4. Does the action camera have Wi-Fi? (2 minutes)

1. Turn the camera on (it starts in video mode).
2. Short-press **Up**, then try a short press of **Down**. Look for a Wi-Fi icon on screen.
3. On your phone, look at the Wi-Fi network list for anything new (e.g. "SPORTS DV…").

Answers (Wi-Fi icon? network name?):
The up and down buttons activate mute and unmute respectively. There does not seem to be
any WiFi networks from the camera.

> **Claude's conclusion:** no Wi-Fi. This camera is the manual's 1080P model; USB is the
> only live-video route.

---

## H5. Dash cam hotspot (15 minutes, best done after H0 #3/#4 is sorted)

*Why:* tells me which chip family the dash cam uses and therefore how to get live video.

1. Power the dash cam from any USB-C phone charger (5 V). Its internal battery is tiny, so it
   needs constant power.
2. Turn on its hotspot. The manual doesn't say which button; try a long press (2-3 s) of
   **Up** first, then the other buttons. Look for a Wi-Fi icon.
3. On your phone, check that a network called **XC201** appears. Tell me if it does; I'll
   then give you a one-line command that connects the laptop, probes the camera, saves the
   results and reconnects you to your normal Wi-Fi automatically.

Answers:

---

## H6. Record a short clip on each camera (10 minutes)

*Why:* the file format reveals the chip and the real resolution.

1. Put a microSD card in each camera, record ~10 seconds of something with small text in it.
2. Copy the files to `data/raw/cameras/` in the project (create the folders). Either use an
   SD card reader or plug the camera in by USB and choose "Mass Storage".
3. Tell me the file names.

---

## Later (no need to do these yet)

- **H7 Dog measurements:** weight; how far it walks in 5 s of "forward"; how long a 360° turn
  takes; how long until it auto-powers-off when idle; does "forward" from the remote keep
  going until "stop"?
- **H8 Payload:** can it walk carrying the action camera (about 58 g)? Tape a 60 g object to its
  back and try.
- **H9 Opening the dog's body** to photograph the main circuit board (only if Bluetooth
  control turns out not to work).
