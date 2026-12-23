# How the FENG MA app controls the Atlas dog

Decoded 2026-12-22 by static analysis of the Android app `com.frank.fengma` 1.0.0 (APK from
`http://app.lieguikeji.com/fengma.apk`, 83 951 848 bytes, sha256
`afc548ba3d83456e78608fb6235e09d636d09da3c807200480a274fa52f5397a`, decompiled with jadx 1.5.7).
The APK and decompiled code are not committed (`data/apk/`, git-ignored). Implementation:
`src/robodog/dog/protocols/fengma.py`. Status: **[Confirmed] on the real dog (2026-12-23)**, two ways: the dog obeys the
laptop's broadcasts (H16: light, greet, forward, turn, stop), and a capture of the owner's
iPhone app matches our encoder byte for byte (H17, see "The iPhone version" below).

## The short version

The dog has **no Bluetooth**. It has a cheap 2.4 GHz radio receiver, the same kind that
listens to the "THUNDER" remote. The phone app *disguises* a packet for that receiver as a
Bluetooth advertisement. This explains why the dog never showed up in our Bluetooth scans: it
never transmits anything.

## Background for the curious

**Bluetooth Low Energy advertising.** A BLE device can shout short messages (up to 31 bytes of
data) to anyone listening, without connecting. It repeats them on three "advertising channels":
37 (2402 MHz), 38 (2426 MHz) and 39 (2480 MHz). Phones use this for beacons, AirTags and so on.

**Whitening.** Before transmitting, a BLE radio XORs every bit with a pseudo-random sequence
(from a 7-bit shift register seeded by the channel number). This prevents long runs of 0s or
1s, which radios handle badly. The receiver XORs again to undo it.

**Cheap toy radios (XN297, nRF24L01 and clones).** These are simpler 2.4 GHz chips. They use the
same modulation (GFSK at 1 Mbit/s) as BLE, but no whitening and a different packet format: a
preamble, a sync address, a payload and a CRC. The receiver listens on one frequency and waits
for its sync address to appear in the bit stream.

**The trick.** If the phone pre-XORs its message with the channel-39 whitening sequence, the
phone's radio "un-does" that XOR while transmitting. The bits on the air at 2480 MHz are then
exactly the raw toy-radio packet. The dog's receiver, tuned to 2480 MHz, sees its sync address
and accepts the packet. Bluetooth itself is just being used as a programmable 2.4 GHz
transmitter. The idea is well known from hobby projects that drive nRF24/XN297 toys with BLE
phones, and in the reverse direction with "Faking BLE with an nRF24L01" by Dmitry Grinberg.

## Packet layout

The app's `AdvData.CreateData` builds 22 bytes (indices into the array):

| Bytes | Content |
|---|---|
| 0-1 | `AA 70`: preamble |
| 2-5 | `C3 C2 C1 C0`: sync address the dog listens for |
| 6-7 | `3F C0` |
| 8 | Command: `D0` = pairing ("match code"), `E0` = button state |
| 9 | `54`: "mid", a fixed model id |
| 10-13 | App ID: 4 random bytes (1-255) chosen once per phone install |
| 14-15 | Leg poses, one nibble per leg: byte 14 = front-left + 16 x front-right, byte 15 = back-left + 16 x back-right (the "Program" screen; see below) |
| 16 | "data2": `04` with music |
| 17 | "data3": flag bits. `01` music, `02` programming mode, `10` study, `20` AI, `80` light |
| 18 | "data4": the held button. See the table below |
| 19 | 8-bit sum of bytes 8-18 |
| 8-19 | then XOR-masked with a fixed 12-byte mask |
| 20-21 | CRC-16/CCITT (init FFFF) over bytes 1-5 and 8-19 |

After that, every byte's bit order is reversed (BLE sends least-significant bit first; the toy
radio expects most-significant first), and the result is XORed with the whitening keystream
for channel 39. The keystream starts **13 bytes into the advertising PDU**, which is where the
payload sits: 2-byte PDU header, 6-byte advertiser address, AD length, AD type `FF`, company id
`06 00`, then a `00` pad byte. I verified that the app's three hard-coded XOR tables are exactly
the BLE whitening sequences for channels 37, 38 and 39 at offset 13 (unit test
`test_keystream_reproduces_vendor_xor_tables`).

The advertisement itself is **non-connectable**, contains only manufacturer data
(company `0x0006`, 23 bytes), and is sent every **100 ms**.

## Buttons (product "Mechanical dog", pid 0)

| data4 | Button | data4 | Button |
|---|---|---|---|
| 0 | none (released) | 10 | Greet |
| 1 | Stop (pause key) | 11 | Handstand |
| 2 | Forward | 12 | Push-up |
| 3 | Backward | 13 | Dance |
| 4 | Turn left | 14 | Kung fu |
| 5 | Turn right | 15 | Swim |
| 6 | Sit down | 16 | Blessing |
| 7 | Get down | 17 | Patrol |
| 8 | Coquetry (act cute) | 18-25 | Feed items 1-8 (order in `fengma.Action`) |
| 9 | Urinate | | |

Flag-type buttons: Light = data3 `80`; Study = data3 `10`; AI = data3 `20`; Music = data2 `04` +
data3 `01`. Programming mode adds `02` to data3.

**Timing, as the app does it:**
- Arrows send their code while the finger is on the button, then `0` on release.
- Tricks from the Content and Feed screens send the code for 500 ms, then `0`.
- Voice commands hold an arrow for 3 s.
- Pairing: the match-code packet for 3 s, then the app assumes it's connected. There is no reply.

## Leg poses (the app's "Program" screen)

Found 2026-12-23 in `ProgramActivity` (its "Run" coroutine had to be decompiled with jadx
`--show-bad-code`). The screen shows four legs; tapping one cycles it through codes 1-6, drawn
as rotations of 0, 30, 60, 90, 120 and 300 degrees (300 = -60). "Save" stores the four codes as
one step; "Run" plays the steps:

1. `controlLeg`: an `E0` packet with the codes in bytes 14-15 and data2/3/4 = 0;
2. wait 3 s; between steps send all zeros and wait 1 s;
3. after the last step: Stop (data4 `1`) for 1 s, then all zeros.

Implemented as `FengmaDog.leg_pose(LegPose(...))` (angles snap to the nearest code).
**Result on the Atlas (H24, 2026-12-23): no reaction to any pose.** [Confirmed] This screen
probably belongs to another product the app supports. The Atlas's own Program screen is the
one below. [Inferred]

## On-dog programming (the Atlas's "Program" screen)

`Program2Activity`, decoded 2026-12-23. The dog seems to **record** a sequence of buttons and
then play it back by itself, like the THUNDER remote's programming key:

| App action | Packet(s) |
|---|---|
| Open the screen | data3 `02` (programming mode), data4 `0` |
| Tap a step (arrow or trick) | data3 `02` + the step's own flags, data4 = its code, for **200 ms**; then back to data3 `02`, data4 `0` |
| Tap "speed" / "rotate right" / "rotate left" | data2 = `22` / `64` / `128` with data3 `02` for 200 ms; then back (new byte-16 values, meaning [Unknown]) |
| "Execute" | all zeros (leave programming mode): the dog should play the recording [Inferred] |
| "Delete" | Stop (data4 `1`) |
| Leave the screen | Stop |

Implemented as `FengmaDog.record_program(steps)` / `run_program()`. The test is
`robodog dog-test --plan program` (H31).

## What each trick does on the Atlas (owner, H25) [Confirmed]

| Trick | Seen |
|---|---|
| Dance | Full dance with music |
| Swim | Swimming motion with sound effects |
| Patrol | Walks forward, looks left, right, left, then up and down |
| Urinate | Lifts the back-left leg to about 90° |
| Greet | Waves the front-left paw up and down |
| Coquetry | Lies down and swings its legs in the air |
| Blessing | Sits back and lifts the front legs up and down ("beg") |
| Kung fu | Like Blessing, with different music |
| Sit down | Sits on its back legs, front raised |
| Get down | Lies on its stomach and stays |
| Handstand | Stands on its front legs, back end raised |
| Push-up | Pushes its front and back legs outwards in turn, bobbing up and down |
| Study | A spoken lesson (about traffic lights) |
| AI | A long spoken dialogue with music |
| Music | Music, no movement |
| Stop | A chime |

## The iPhone version

iOS doesn't let apps put manufacturer data in advertisements, so the iPhone app hides the same
22 bytes in a list of **16-bit service UUIDs** instead (13 UUIDs = 26 bytes, little-endian):
`02 0B 0B` + 22-byte packet + `00`. The packet therefore sits at a different place in the
advertising PDU (offset **16** instead of 13), so it is whitened from offset 16; the channel is
still 39. Verified on the owner's capture (`data/ble-records/20261223T135423Z-iphone-app-dog-only.jsonl`,
regression test `test_real_iphone_capture_matches_encoder`): pairing packets, then forward,
release, turn left and greet, in the order the owner pressed them, every one equal to what
`fengma.encode_packet` produces. **[Confirmed]**

Analysis trick: BlueZ reports a device's UUIDs as an ever-growing, de-duplicated set, not per
packet. So instead of reading each packet, we encode every candidate command and check that all
of its 2-byte chunks have appeared (`dog_capture.commands_in_accumulated_uuids`).

## Answers from the real dog (2026-12-23)

1. Pairing at power-on works (owner: `dog-test --pair` with the dog switched on just before).
   Whether pairing is needed again after a power cycle: **[Unknown]**.
2. Stop works and visibly changes the side-light animation. **[Confirmed]**
3. Arrow commands with the deadman (Stop sent at the end) work. Whether release-only (data4 `0`)
   stops the dog: **[Unknown]**, tested by `dog-test --plan timing` (last step).
4. Leg nibbles: no effect on the Atlas (H24). **[Confirmed]**
5. Range: **[Unknown]**; the laptop worked across a room.
