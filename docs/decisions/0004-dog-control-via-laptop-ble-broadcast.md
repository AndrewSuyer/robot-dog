# 0004: Control the dog by BLE broadcast from the laptop

Date: 2026-12-22 · Status: Accepted, **confirmed on the real dog 2026-12-23** (H16, H17)

## Context
Decompiling the FENG MA app showed the dog has no Bluetooth stack. The app disguises
XN297-style 2.4 GHz packets as BLE advertisements (`docs/protocols/fengma-ble.md`). Options to
transmit them:

1. The laptop's own Bluetooth through BlueZ's D-Bus advertising API.
2. An ESP32 board (~$10) with raw advertising data, connected over USB serial or Wi-Fi.
3. An nRF24L01/XN297 module on a microcontroller, transmitting the raw packet directly.
4. Wiring the remote's buttons.

## Decision
Use option 1 first. In BlueZ 5.86, a "broadcast" advertisement gets no Flags AD (checked in
`src/advertising.c`), so the payload lands at the PDU offset the protocol requires (13).
Updating the `ManufacturerData` property refreshes the advertisement in place, and
registration works without root (verified on this laptop). The encoder takes the PDU offset as
a parameter, so a stack that adds Flags can be handled too.

## Consequences
- No extra hardware and no soldering; the human only needs to switch the dog on.
- Control is one-way. There is no confirmation that the dog received a command, so closed-loop
  control must come from the cameras (master plan G7).
- If the laptop radio proves unreliable (range, update latency, the kernel choosing a different
  PDU layout), fall back to option 2. The protocol module is transport-independent.
