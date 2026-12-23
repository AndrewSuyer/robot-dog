"""Broadcast arbitrary BLE manufacturer data from Linux via BlueZ's D-Bus advertising API.

No root needed. We register an `org.bluez.LEAdvertisement1` object of Type "broadcast":
BlueZ then adds **no Flags AD structure** (src/advertising.c, parse_discoverable), so the
manufacturer data is the only AD structure and starts at PDU byte 8 (after the 2-byte header
and 6-byte address). That gives the FENG MA payload the PDU offset (13) the protocol needs.
Updating the `ManufacturerData` property while registered makes BlueZ refresh the advertising
data in place (src/advertising.c, properties_changed).
"""

from typing import Annotated

from dbus_fast import BusType, Variant
from dbus_fast.aio import MessageBus
from dbus_fast.annotations import DBusSignature
from dbus_fast.service import PropertyAccess, ServiceInterface, dbus_method, dbus_property

BLUEZ = "org.bluez"
ADV_PATH = "/org/robodog/advertisement0"

ManufacturerDict = Annotated[dict, DBusSignature("a{qv}")]
Str = Annotated[str, DBusSignature("s")]
UInt32 = Annotated[int, DBusSignature("u")]
Int16 = Annotated[int, DBusSignature("n")]


class _Advertisement(ServiceInterface):
    def __init__(self, company_id: int, data: bytes, interval_ms: int, tx_power: int) -> None:
        super().__init__("org.bluez.LEAdvertisement1")
        self.company_id = company_id
        self.data = data
        self.interval_ms = interval_ms
        self.tx_power = tx_power

    @dbus_method()
    def Release(self):
        pass

    @dbus_property(access=PropertyAccess.READ)
    def Type(self) -> Str:
        return "broadcast"

    @dbus_property(access=PropertyAccess.READ)
    def ManufacturerData(self) -> ManufacturerDict:
        return {self.company_id: Variant("ay", self.data)}

    @dbus_property(access=PropertyAccess.READ)
    def MinInterval(self) -> UInt32:
        return self.interval_ms

    @dbus_property(access=PropertyAccess.READ)
    def MaxInterval(self) -> UInt32:
        return self.interval_ms

    @dbus_property(access=PropertyAccess.READ)
    def TxPower(self) -> Int16:
        return self.tx_power


class BlueZBroadcaster:
    def __init__(self, adapter: str = "hci0", interval_ms: int = 100, tx_power: int = 10) -> None:
        self.adapter_path = f"/org/bluez/{adapter}"
        self.interval_ms = interval_ms
        self.tx_power = tx_power
        self._bus: MessageBus | None = None
        self._adv: _Advertisement | None = None
        self._manager = None

    async def start(self, company_id: int, data: bytes) -> None:
        self._bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
        self._adv = _Advertisement(company_id, data, self.interval_ms, self.tx_power)
        self._bus.export(ADV_PATH, self._adv)
        intro = await self._bus.introspect(BLUEZ, self.adapter_path)
        obj = self._bus.get_proxy_object(BLUEZ, self.adapter_path, intro)
        self._manager = obj.get_interface("org.bluez.LEAdvertisingManager1")
        await self._manager.call_register_advertisement(ADV_PATH, {})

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
            if self._manager is not None:
                await self._manager.call_unregister_advertisement(ADV_PATH)
        finally:
            if self._bus is not None:
                self._bus.unexport(ADV_PATH)
                self._bus.disconnect()
            self._bus = self._adv = self._manager = None
