"""The broadcaster's fallback order, without D-Bus (the real radio is exercised by hand).

Why it matters: on 2026-12-24 every one of the owner's sessions silently fell back to BlueZ's
slow default timing, and the dog walked in pulses (bluez_adv.py docstring).
"""

import pytest
from dbus_fast.errors import DBusError

from robodog.dog.transports import bluez_adv
from robodog.dog.transports.bluez_adv import AdapterInfo, BlueZBroadcaster

INFO = AdapterInfo(path="/org/bluez/hci0", powered=True, active_instances=0, max_tx_power=7,
                   connected=[])


def test_profiles_fastest_first_slow_last():
    names = [p.name for p in BlueZBroadcaster().profiles(INFO)]
    assert names == ["20 ms", "20 ms (default power)", "100 ms (default power)", "bluez-default"]
    assert BlueZBroadcaster(interval_ms=100).profiles(INFO)[0].interval_ms == 100


def make(refuse: set[str], reset: bool = False):
    radio = BlueZBroadcaster(reset_on_failure=reset)
    tried: list[str] = []
    events: list[str] = []

    async def register(profile, company_id, data):
        tried.append(profile.name)
        if profile.name in refuse:
            raise DBusError("org.bluez.Error.Failed", "Failed")
        radio.profile = profile

    async def info():
        return INFO

    async def power_cycle():
        events.append("power-cycle")

    async def no_sleep(_s):
        pass

    radio._register = register
    radio.adapter_info = info
    radio.power_cycle = power_cycle
    return radio, tried, events, no_sleep


@pytest.mark.parametrize("reset", [False, True])
async def test_refused_fast_rate_falls_back_to_another_fast_one(monkeypatch, reset):
    radio, tried, _events, no_sleep = make({"20 ms"}, reset)
    monkeypatch.setattr(bluez_adv.asyncio, "sleep", no_sleep)
    assert await radio._try_profiles(INFO, 6, b"x")
    assert tried == ["20 ms", "20 ms (default power)"]
    assert not radio.profile.slow


async def test_slow_default_only_after_power_cycle_and_with_a_warning(monkeypatch, capsys):
    fast = {"20 ms", "20 ms (default power)", "100 ms (default power)"}
    radio, tried, events, no_sleep = make(fast, reset=True)
    monkeypatch.setattr(bluez_adv.asyncio, "sleep", no_sleep)

    class Bus:
        async def connect(self):
            return self

        async def introspect(self, *a):
            return None

        def get_proxy_object(self, *a):
            class O:
                def get_interface(self, *a):
                    return None

            return O()

    monkeypatch.setattr(bluez_adv, "MessageBus", lambda bus_type: Bus())
    await radio.start(6, b"x")
    assert radio.profile.slow
    assert events == ["power-cycle"]
    assert tried.index("bluez-default") > len(tried) - 2  # tried last
    assert "walking will pulse" in capsys.readouterr().out
