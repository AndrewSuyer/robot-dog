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

---

## H4. Does the action camera have Wi-Fi? (2 minutes)

1. Turn the camera on (it starts in video mode).
2. Short-press **Up**, then try a short press of **Down**. Look for a Wi-Fi icon on screen.
3. On your phone, look at the Wi-Fi network list for anything new (e.g. "SPORTS DV…").

Answers (Wi-Fi icon? network name?):
The up and down buttons activate mute and unmute respectively. There does not seem to be
any WiFi networks from the camera.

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
