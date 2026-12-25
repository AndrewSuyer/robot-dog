{
  description = "Robot dog project: control, cameras, simulation and ML for a toy robot dog";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs =
    { nixpkgs, flake-utils, ... }:
    flake-utils.lib.eachDefaultSystem (
      system:
      let
        pkgs = import nixpkgs {
          inherit system;
          # jadx and some RE tools are fine, but keep unfree off unless a tool needs it.
          config.allowUnfree = false;
        };

        python = pkgs.python313;

        # Shared libraries that prebuilt Python wheels (numpy, opencv, mujoco, torch, ...)
        # expect to find on a "normal" Linux system. NixOS has no /usr/lib, so we expose
        # them through LD_LIBRARY_PATH inside the dev shell only.
        wheelLibs = with pkgs; [
          stdenv.cc.cc.lib # libstdc++, libgcc_s
          zlib
          glib # libgthread (opencv)
          libGL # mujoco / opencv rendering
          libglvnd
          libxkbcommon
          libx11
          libxext
          libxrender
          libxi
          libxrandr
          libxcursor
          libxinerama
          wayland
          mesa
          dbus # bleak talks to BlueZ over D-Bus
          portaudio # sounddevice: microphone input for voice commands
        ];

        # Grouped so it is obvious why each tool is here (see docs/dev-environment.md).
        tools = with pkgs; {
          python = [
            python
            uv
            ruff
          ];
          tasks = [
            just # task runner: `just --list`
            git
            jq
            curl
          ];
          video = [
            ffmpeg # ffmpeg / ffprobe / ffplay: inspect & play camera streams
            mediamtx # RTMP -> RTSP relay for the X3's wireless live stream (just x3-rtmp)
            v4l-utils # v4l2-ctl: probe USB (UVC) webcams
            usbutils # lsusb: identify USB vendor/product IDs
            libheif # heif-dec: convert iPhone HEIC photos
            imagemagick # resize/annotate photos and test images
            zbar # zbarimg: decode QR codes in photos
          ];
          audio = [
            espeak-ng # text-to-speech: makes spoken test phrases for the voice tests
            nodejs # node --check: syntax tests for the web pages' JavaScript
          ];
          bluetooth = [
            bluez # bluetoothctl, btmon (HCI capture)
          ];
          network = [
            nmap # scan camera hotspots for open ports
            iw # wireless interface info
            wireshark-cli # tshark: read pcaps / HCI snoop logs
            netcat-openbsd
          ];
          reverseEngineering = [
            jadx # decompile the vendor Android apps (FENG MA, camera apps)
            jdk_headless # run decompiled reference code to generate golden test vectors
            android-tools # adb: pull HCI snoop logs from an Android phone
            apktool
            unzip
            file
            binwalk # inspect firmware blobs if we ever dump one
          ];
        };
      in
      {
        devShells.default = pkgs.mkShell {
          packages = pkgs.lib.concatLists (builtins.attrValues tools);

          env = {
            # Make uv use the Nix-provided interpreter instead of downloading its own.
            UV_PYTHON = "${python}/bin/python3";
            UV_PYTHON_DOWNLOADS = "never";
            UV_PYTHON_PREFERENCE = "only-system";
            LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath wheelLibs;
          };

          shellHook = ''
            export REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
            if [ -z "''${ROBODOG_QUIET:-}" ]; then
              echo "robodog dev shell: python $(${python}/bin/python3 --version | cut -d' ' -f2), uv $(uv --version | cut -d' ' -f2)"
              echo "  first time:  uv sync        then:  just --list"
            fi
          '';
        };

        # Phone apps (ADR 0006): `nix develop .#apps`. Kept apart from the default shell because
        # the toolchains are large. Swift (Linux) compiles and tests the iPhone app's protocol
        # module; the app itself needs Xcode on a Mac. Kotlin + a JDK test the Android app's.
        devShells.apps = (pkgs.mkShell.override { stdenv = pkgs.swift.stdenv; }) {
          packages = [
            pkgs.swift
            pkgs.swiftpm
            pkgs.kotlin
            pkgs.jdk21_headless
            pkgs.just
          ];
          # Android framework classes, built from AOSP (Apache-2.0) and published by
          # Robolectric on Maven Central. Used only to type-check the Android app here;
          # building an installable APK needs the real Android SDK (Android Studio).
          env.ANDROID_ALL_JAR = pkgs.fetchurl {
            url = "https://repo1.maven.org/maven2/org/robolectric/android-all/15-robolectric-12650502/android-all-15-robolectric-12650502.jar";
            hash = "sha256-bAZwRU9vzunxsXqjk+gdcb8m5+aufFd37TkksGIZHVs=";
          };
        };

        formatter = pkgs.nixfmt;
      }
    );
}
