# 011 · 2026-12-23 · Phone app hardening before the owner's tests

The last part of the 2-hour block (20:13 to 21:07): make H36/H37 likely to work first time.

## Done
- **Video sized for phones:** `/video.mjpg?w=` shrinks each frame once per width (160 px
  steps, never enlarges). The phone page and the native apps ask for their screen size.
- **Delay readout:** the phone page pings the laptop every 2 s and shows the round trip
  ("· 35 ms"), which separates a slow Wi-Fi from a slow dog. H36 asks for the number.
- **Plain http checked as a phone sees it.** Chromium treats 127.0.0.1 as secure, so I
  loaded the page through the LAN address. Driving, video and the readout work; the talk
  button explains it needs `--https`. No JS errors after making pointer capture tolerant.
- **`just phone-open` / `just phone-close`** for the firewall port (idempotent; host
  iptables without the dev shell's library path).
- **No pulsing over Wi-Fi:** phone drives hold 0.7 s (dashboard 0.4 s). Phone Wi-Fi often
  pauses 200-400 ms, which would have brought back the stop-start pulsing the owner
  disliked. Letting go still stops at once; 0.7 s only matters if the connection is lost.
- **Who drove:** phone commands are recorded with source "phone", dashboard ones with "web".
- **Android trusts the laptop's CA** once installed (network security config); a Python
  test checks the Android XML and the manifest's required declarations.
- **Safety fix (the important one): STOP didn't end a voice routine.**
  - The STOP button (or a drive, trick or map tap) cancelled navigation and the show, but not
    a routine started by voice. After "wiggle" from the phone, STOP was followed by ~2 s more
    voice turns.
  - Now the voice runners report their routine tasks, and `cancel_nav` ends them. A test
    fails on the old code.
  - The iPhone and Android apps had the same gap: their STOP, trick and arrow buttons now end
    a voice routine first.
  - Routines came in this session; nothing outside the simulator ever ran them.
- **Bug fixes from reviewing my own code:**
  - **iOS:** a cancelled voice walk sent a late Stop that could override the *next* command.
    Python awaits the cancelled routine first, and Android guards each step, so only iOS had
    it. iOS voice is now also cancelled when the app leaves the screen.
  - **Phone + wake word:** with `web --voice --wake atlas`, the phone's push-to-talk also
    demanded "atlas", so a plain "sit" did nothing. The button is the wake word now (the
    test fails on the old code).
  - **Android:** pressing talk cancelled a running routine before anything was said. It now
    waits for an understood command, like the other two.
- **`voice-check --more`** adds four harder robot voices (faster, higher, Scottish). It found
  "stand still" heard as "stand tail": a stop lost, so the phrase is gone.
  - Standard voices: 266/274 understood.
  - Harder voices: 535/548 understood.
  - Both 0 unsafe. 137 phrases.
- **Chatter sweep (`voice-check --chatter`):** 30 everyday sentences that aren't commands
  ("let's watch a movie", "where are my keys"...) x 4 robot voices.
  - Without a wake word they set off tricks 68/120 times, and once a *turn*: "let's watch a
    movie" was heard as "left [unk]".
  - Rule added in all three languages: moving also needs nothing unrecognised in the guess.
  - Now 0 moves with or without the wake word. Commands are unchanged (266/274, 0 unsafe).
  - H32 now mentions the wake word for chatty rooms. Phone push-to-talk is gated by the
    button anyway.
- **Native voice text clean-up**, shared and tested in Swift and Kotlin. Phone recognisers
  return free text, so it is normalised before matching:
  - typographic apostrophes from iOS ("who’s" -> "who's");
  - hyphens ("push-up" -> "push up");
  - digits ("high 5" -> "high five").
  With exact text, the chatter sentences only ever trigger a harmless wave. Walking needs
  the command on its own; ADR 0006, the cheat sheet and both app READMEs say so.
- `docs/phone-app.md`: how the phone app works, for learning. Also an updated screenshot,
  the server docstring, and Round 6 wording (one combined order for rounds 5 and 6).

## Final checks (20:55)
- Voice sweep over all 6 robot voices: 801/822 understood, 0 unsafe; chatter: 0 moves.
- Swift and Kotlin agree with Python on all 301 shared voice cases and all 12 protocol
  vectors. 353 Python tests pass; lint clean.
- The phone page ran end to end in Chromium through the LAN address, over https (fake
  microphone: "sit" made the sim dog sit) and over plain http.

## Next
- The owner's tests (rounds 5 and 6). After H36: if the delay is high, try a lower `w` or a
  lower JPEG quality for phones.
