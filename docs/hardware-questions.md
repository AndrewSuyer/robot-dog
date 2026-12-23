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

# Round 2 (2026-12-22): current tasks

Thanks for round 1 (answers kept below). Big news: I decompiled the dog's phone app and found
how it talks to the dog (`docs/protocols/fengma-ble.md`). The laptop can now send the same
signals with its own Bluetooth, so **the next test is controlling the dog from the laptop**.

**Order of value:** H10 (dog) > H15 (try dashboard) > H13 (print sheets) > H14 (buy webcam) > H11 (dash cam) > H12.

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

## H12. Action camera USB, second try (5 minutes, plus a small purchase)

*Why:* in round 1 the laptop didn't see the camera **at all**, not even as a USB device. The
usual causes are a charge-only cable or a camera that needs a memory card.

1. Try a cable you know carries data (e.g. one you've used to copy photos from a phone).
   Repeat round-1 task H3 and send the `just usb-probe` output.
2. **Please buy a microSD card**, 32 GB, "Class 10" or "U1" (any brand, ~$6-10). Both cameras
   accept it, and many cheap cameras won't do USB modes without one. With it we can also record
   test clips (round-1 task H6).

Answers:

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
