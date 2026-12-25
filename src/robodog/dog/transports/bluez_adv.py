"""Broadcast arbitrary BLE manufacturer data from Linux via BlueZ's D-Bus advertising API.

No root needed. We register an `org.bluez.LEAdvertisement1` object of Type "broadcast":
BlueZ then adds **no Flags AD structure** (src/advertising.c, parse_discoverable), so the
manufacturer data is the only AD structure and starts at PDU byte 8 (after the 2-byte header
and 6-byte address). That gives the FENG MA payload the PDU offset (13) the protocol needs.
Updating the `ManufacturerData` property while registered makes BlueZ refresh the advertising
data in place (src/advertising.c, properties_changed).

**Robustness** (owner's H10, 2026-12-23): on the owner's first try, BlueZ refused every
registration for ~10 minutes ("Failed to add advertisement: Failed (0x03)" in the bluetoothd
log) right after the laptop resumed from suspend; later the same code worked. So `start()`:

1. checks the adapter is powered;
2. tries the fast timing profiles in turn: 20 ms with the TX power clamped to the adapter's
   maximum, 20 ms at BlueZ's power, 100 ms at BlueZ's power, then the first again (all keep
   the "broadcast" layout, so the payload offset is unchanged);
3. optionally power-cycles the adapter (like switching Bluetooth off and on in Settings) and
   tries them again;
4. as a last resort uses BlueZ's default timing, with a printed warning (it is slow);
5. otherwise raises `BroadcastError` with a plain-language diagnosis.

**Repeat rate and the "pulsing" walk** (owner's H30/H36, 2026-12-24): holding an arrow made
the real dog walk in pulses, although our logs show the held command never paused. The
vendor app repeats its packet every 100 ms (`AdvertisingSetParameters.setInterval(160)`), and
we did too. The dog's 2.4 GHz receiver listens on channel 39 only, and a toy remote sends
continuously, so the dog probably lets go of a button when packets are more than ~100 ms
apart [Inferred]. We now repeat every 20 ms, the fastest Bluetooth allows (BlueZ rejects
anything under 0x20 x 0.625 ms; src/advertising.c parse_min_interval). In BlueZ 5.86
`MinInterval`/`MaxInterval` are ordinary (non-experimental) properties, so this needs no
system setting. `dog-test --plan smooth` compares rates on the real dog.
"""

import asyncio
import logging
from dataclasses import dataclass
from typing import Annotated

from dbus_fast import BusType, Variant
from dbus_fast.aio import MessageBus
from dbus_fast.annotations import DBusSignature
from dbus_fast.errors import DBusError
from dbus_fast.service import PropertyAccess, ServiceInterface, dbus_method, dbus_property

log = logging.getLogger(__name__)

BLUEZ = "org.bluez"
ADV_PATH = "/org/robodog/advertisement0"

ManufacturerDict = Annotated[dict, DBusSignature("a{qv}")]
Str = Annotated[str, DBusSignature("s")]
UInt32 = Annotated[int, DBusSignature("u")]
Int16 = Annotated[int, DBusSignature("n")]


class BroadcastError(RuntimeError):
    """The laptop could not start broadcasting. The message explains what to try."""


class _Advertisement(ServiceInterface):
    """Minimal advertisement: BlueZ picks the timing and power."""

    def __init__(self, company_id: int, data: bytes) -> None:
        super().__init__("org.bluez.LEAdvertisement1")
        self.company_id = company_id
        self.data = data

    @dbus_method()
    def Release(self):
        pass

    @dbus_property(access=PropertyAccess.READ)
    def Type(self) -> Str:
        return "broadcast"

    @dbus_property(access=PropertyAccess.READ)
    def ManufacturerData(self) -> ManufacturerDict:
        return {self.company_id: Variant("ay", self.data)}


class _IntervalAdvertisement(_Advertisement):
    """Advertisement with an explicit interval (BlueZ picks the TX power)."""

    def __init__(self, company_id: int, data: bytes, interval_ms: int) -> None:
        super().__init__(company_id, data)
        self.interval_ms = interval_ms

    @dbus_property(access=PropertyAccess.READ)
    def MinInterval(self) -> UInt32:
        return self.interval_ms

    @dbus_property(access=PropertyAccess.READ)
    def MaxInterval(self) -> UInt32:
        return self.interval_ms


class _TimedAdvertisement(_IntervalAdvertisement):
    """Advertisement with an explicit interval and TX power."""

    def __init__(self, company_id: int, data: bytes, interval_ms: int, tx_power: int) -> None:
        super().__init__(company_id, data, interval_ms)
        self.tx_power = tx_power

    @dbus_property(access=PropertyAccess.READ)
    def TxPower(self) -> Int16:
        return self.tx_power


@dataclass(frozen=True)
class Profile:
    name: str
    interval_ms: int | None  # None: BlueZ default timing (slow: see SLOW_WARNING)
    tx_power: int | None = None  # None: BlueZ picks the power

    @property
    def slow(self) -> bool:
        return self.interval_ms is None


# Owner's sessions of 2026-12-24 21:21-21:29: bluetoothd logged "Failed to add advertisement:
# Failed (0x03)" at the exact second each one started, i.e. the timed profile was refused and
# the old code silently fell back to BlueZ's default timing (the kernel's 0x0800 slots = 1.28 s
# between packets [Inferred from the kernel source]). That matches the pulsing walk.
SLOW_WARNING = (
    "WARNING: Bluetooth refused the fast repeat rate and fell back to its slow default "
    "(about one packet a second). Tricks still work, but walking will pulse. Switch "
    "Bluetooth off and on and run the command again."
)


@dataclass
class AdapterInfo:
    path: str
    powered: bool
    active_instances: int
    max_tx_power: int | None
    connected: list[str]


FASTEST_MS = 20  # Bluetooth's minimum advertising interval (BlueZ: 0x20 slots of 0.625 ms)
APP_MS = 100  # the vendor app's rate


class BlueZBroadcaster:
    def __init__(
        self,
        adapter: str = "hci0",
        interval_ms: int = FASTEST_MS,
        tx_power: int = 7,
        reset_on_failure: bool = False,
    ) -> None:
        self.adapter_path = f"/org/bluez/{adapter}"
        self.interval_ms = interval_ms
        self.tx_power = tx_power
        self.reset_on_failure = reset_on_failure
        self.profile: Profile | None = None  # the one that worked
        self.attempts: list[tuple[str, str]] = []  # (profile, error) for diagnostics
        self._bus: MessageBus | None = None
        self._adv: _Advertisement | None = None
        self._manager = None

    # ---------------------------------------------------------------- adapter helpers
    async def _props(self, path: str, iface: str) -> dict:
        intro = await self._bus.introspect(BLUEZ, path)
        props = self._bus.get_proxy_object(BLUEZ, path, intro).get_interface(
            "org.freedesktop.DBus.Properties"
        )
        return {k: v.value for k, v in (await props.call_get_all(iface)).items()}

    async def adapter_info(self) -> AdapterInfo:
        a = await self._props(self.adapter_path, "org.bluez.Adapter1")
        m = await self._props(self.adapter_path, "org.bluez.LEAdvertisingManager1")
        caps = m.get("SupportedCapabilities", {})
        max_tx = caps.get("MaxTxPower")
        connected = []
        om = self._bus.get_proxy_object(BLUEZ, "/", await self._bus.introspect(BLUEZ, "/"))
        manager = om.get_interface("org.freedesktop.DBus.ObjectManager")
        objects = await manager.call_get_managed_objects()
        for path, ifaces in objects.items():
            dev = ifaces.get("org.bluez.Device1")
            if dev and path.startswith(self.adapter_path) and dev["Connected"].value:
                name = dev.get("Name") or dev.get("Address")
                connected.append(str(name.value))
        return AdapterInfo(
            path=self.adapter_path,
            powered=bool(a.get("Powered")),
            active_instances=int(m.get("ActiveInstances", 0)),
            max_tx_power=None if max_tx is None else int(getattr(max_tx, "value", max_tx)),
            connected=connected,
        )

    async def _set_powered(self, on: bool) -> None:
        intro = await self._bus.introspect(BLUEZ, self.adapter_path)
        props = self._bus.get_proxy_object(BLUEZ, self.adapter_path, intro).get_interface(
            "org.freedesktop.DBus.Properties"
        )
        await props.call_set("org.bluez.Adapter1", "Powered", Variant("b", on))

    async def power_cycle(self) -> None:
        """Switch the Bluetooth adapter off and on (headphones etc. will reconnect)."""
        await self._set_powered(False)
        await asyncio.sleep(1.5)
        await self._set_powered(True)
        await asyncio.sleep(2.5)

    def profiles(self, info: AdapterInfo) -> list[Profile]:
        """Timing profiles to try, fastest first. All keep the "broadcast" layout."""
        tx = self.tx_power if info.max_tx_power is None else min(self.tx_power, info.max_tx_power)
        rates = [self.interval_ms] + ([APP_MS] if self.interval_ms < APP_MS else [])
        timed = [Profile(f"{ms} ms", ms, tx) for ms in rates[:1]]
        timed += [Profile(f"{ms} ms (default power)", ms) for ms in rates]
        return [*timed, Profile("bluez-default", None)]

    # ---------------------------------------------------------------- lifecycle
    async def _register(self, profile: Profile, company_id: int, data: bytes) -> None:
        if profile.interval_ms is None:
            adv: _Advertisement = _Advertisement(company_id, data)
        elif profile.tx_power is None:
            adv = _IntervalAdvertisement(company_id, data, profile.interval_ms)
        else:
            adv = _TimedAdvertisement(company_id, data, profile.interval_ms, profile.tx_power)
        self._bus.export(ADV_PATH, adv)
        try:
            await self._manager.call_register_advertisement(ADV_PATH, {})
        except DBusError:
            self._bus.unexport(ADV_PATH)
            raise
        self._adv, self.profile = adv, profile

    async def _try_profiles(
        self, info: AdapterInfo, company_id: int, data: bytes, slow: bool = False
    ) -> bool:
        """Try the fast profiles (each refusal can be momentary, so the first gets a second
        chance), or with `slow` only BlueZ's default timing."""
        profiles = [p for p in self.profiles(info) if p.slow == slow]
        for p in profiles if slow else [*profiles, *profiles[:1]]:
            try:
                await self._register(p, company_id, data)
                log.info("broadcasting with profile %s", p.name)
                return True
            except DBusError as e:
                self.attempts.append((p.name, str(e)))
                log.warning("advertising profile %s failed: %s", p.name, e)
                await asyncio.sleep(0.3)
        return False

    async def start(self, company_id: int, data: bytes) -> None:
        self._bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        try:
            info = await self.adapter_info()
        except DBusError as e:
            raise BroadcastError(
                f"No Bluetooth adapter at {self.adapter_path} ({e}). Is Bluetooth enabled?"
            ) from e
        if not info.powered:
            raise BroadcastError(
                "Bluetooth is switched off. Turn it on (Settings > Bluetooth) and try again."
            )
        intro = await self._bus.introspect(BLUEZ, self.adapter_path)
        obj = self._bus.get_proxy_object(BLUEZ, self.adapter_path, intro)
        self._manager = obj.get_interface("org.bluez.LEAdvertisingManager1")
        if await self._try_profiles(info, company_id, data):
            return
        if self.reset_on_failure:
            print(
                "Bluetooth refused the fast repeat rate; switching Bluetooth off and on to "
                "recover (headphones/speakers will disconnect briefly) ...",
                flush=True,
            )
            await self.power_cycle()
            info = await self.adapter_info()
            if await self._try_profiles(info, company_id, data):
                return
        if await self._try_profiles(info, company_id, data, slow=True):  # last resort
            print(SLOW_WARNING, flush=True)
            return
        self._bus.disconnect()
        self._bus = None
        raise BroadcastError(self.diagnosis(info))

    def diagnosis(self, info: AdapterInfo) -> str:
        lines = ["The laptop's Bluetooth refused to start broadcasting.", "Attempts:"]
        lines += [f"  - {name}: {err}" for name, err in self.attempts]
        lines.append(
            f"Adapter: powered={info.powered}, active broadcasts={info.active_instances}, "
            f"connected devices={info.connected or 'none'}"
        )
        lines += [
            "Try, in order:",
            "  1. Switch Bluetooth off and on (Settings > Bluetooth), then run the command again.",
            "  2. Run it with --reset-bluetooth (does step 1 automatically).",
            "  3. Disconnect Bluetooth headphones/speakers and close other Bluetooth apps.",
            "  4. Restart the laptop (this cleared it last time: it followed a sleep/resume).",
            "The bluetoothd log has details: journalctl -u bluetooth -n 20",
        ]
        return "\n".join(lines)

    async def set_interval(self, interval_ms: int) -> Profile:
        """Re-register the advertisement at a new repeat rate (keeps the current bytes).

        There is a gap of a few milliseconds without packets while BlueZ swaps them over.
        """
        if self._adv is None or self._manager is None:
            raise RuntimeError("broadcaster not started")
        company_id, data = self._adv.company_id, self._adv.data
        await self._manager.call_unregister_advertisement(ADV_PATH)
        self._bus.unexport(ADV_PATH)
        self._adv = None
        self.interval_ms = interval_ms
        info = await self.adapter_info()
        if not await self._try_profiles(info, company_id, data):
            if not await self._try_profiles(info, company_id, data, slow=True):
                raise BroadcastError(self.diagnosis(info))
            print(SLOW_WARNING, flush=True)
        return self.profile

    def update(self, data: bytes) -> None:
        """Change the advertised bytes. Non-blocking: BlueZ picks it up asynchronously."""
        if self._adv is None:
            raise RuntimeError("broadcaster not started")
        if data == self._adv.data:
            return
        self._adv.data = data
        self._adv.emit_properties_changed(
            {"ManufacturerData": {self._adv.company_id: Variant("ay", data)}}
        )

    async def stop(self) -> None:
        try:
            if self._manager is not None and self._adv is not None:
                await self._manager.call_unregister_advertisement(ADV_PATH)
        finally:
            if self._bus is not None:
                if self._adv is not None:
                    self._bus.unexport(ADV_PATH)
                self._bus.disconnect()
            self._bus = self._adv = self._manager = None
