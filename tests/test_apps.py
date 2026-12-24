"""Checks on the phone apps' files that need no Mac or Android SDK (ADR 0006).

The protocol and voice logic are tested in Swift and Kotlin (`just ios-test`,
`just android-test`); here: the Android resource files must at least be well-formed XML, and
the things the Android manifest must declare for the app's features are there.
"""

import xml.dom.minidom
from pathlib import Path

import pytest

ANDROID = Path(__file__).resolve().parents[1] / "apps" / "android" / "app" / "src" / "main"


@pytest.mark.parametrize("path", sorted(ANDROID.rglob("*.xml")), ids=lambda p: p.name)
def test_android_xml_is_well_formed(path):
    xml.dom.minidom.parse(str(path))


def test_android_manifest_declares_what_the_features_need():
    text = (ANDROID / "AndroidManifest.xml").read_text()
    for needed in (
        "android.permission.BLUETOOTH_ADVERTISE",  # drive the dog
        "android.permission.RECORD_AUDIO",  # hold to talk
        "android.speech.RecognitionService",  # find the speech recogniser (Android 11+)
        'android:scheme="robodog"',  # "Open in the app"
        "@xml/network_security_config",  # trust the laptop's CA once installed
    ):
        assert needed in text, needed
