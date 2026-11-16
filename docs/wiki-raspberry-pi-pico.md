# Raspberry Pi Pico

This page explains how Cleep applications can ship **optional Pico firmwares**, how Cleep Developer / cleep-cli package them, and how end users flash them from **CleepDesktop**.

## Overview

A Cleep app may include one or more firmware **source folders** under `firmwares/` in the application sources. Those packages are:

1. **Validated** when you run **Analyze** in the developer app (source layout + author manifest + UF2 freshness)
2. **Compiled** (UF2 / C/C++ only) from the **Firmware** tab (`cleep-cli pico build`)
3. **Bundled** in the release archive when you **Build** (zip + published manifest only — no compile during packaging)
4. **Installed on the device** with the application (install/update)
5. **Flashed** to a Pico board from **CleepDesktop** (**Flash Pico**)

If your app does not need a Pico, omit `firmwares/` entirely.

## Source layout

Put **one folder per firmware** under `firmwares/`. The folder name is a short slug (lowercase, digits, `_`).

```text
myapp/
  firmwares/
    led_blink/                 # slug → published id becomes led_blink_v1.2.0
      firmware.manifest        # author-owned (basic fields only)
      CMakeLists.txt           # when kind is uf2
      main.c                   # C/C++ sources (no payload.uf2 in git)
      .build/                  # local artefact (cleep-cli pico build)
        payload.uf2
        cleep-build.json
    sensor_mpy/
      firmware.manifest
      files/
        main.py                # when kind is micropython
```

| Path | Role |
|------|------|
| `firmwares/<slug>/` | One firmware source tree |
| `firmware.manifest` | Author metadata (you edit this) |
| `CMakeLists.txt` | Pico SDK project (`kind: uf2`) |
| `.build/payload.uf2` | Built UF2 (not committed; produced by Firmware tab / `pico build`) |
| `files/**/*.py` | MicroPython app files (`kind: micropython`) |

You do **not** commit compiled binaries. **cleep-cli** fills `id` / `date` / `hash` when packaging into `firmwares/.dist/`.

## Author manifest (what you write)

Minimal UF2 example (`firmwares/led_blink/firmware.manifest`):

```json
{
  "schema_version": 1,
  "name": "MyApp Pico W",
  "app": "myapp",
  "version": "1.2.0",
  "targets": ["pico_w"],
  "kind": "uf2",
  "description": "Optional short description"
}
```

### Fields you fill in

| Field | Meaning |
|-------|---------|
| `schema_version` | Manifest schema version (currently `1`) |
| `name` | Display name in CleepDesktop |
| `app` | Cleep application name (lowercase, starts with a letter) |
| `version` | Firmware version `MAJOR.MINOR.PATCH` |
| `targets` | Non-empty list of board ids (see below) |
| `kind` | `uf2` or `micropython` |
| `description` | Optional short text |

### Allowed `targets`

Exactly these values (any non-empty subset):

| Value | Board |
|-------|--------|
| `pico` | Raspberry Pi Pico (RP2040) |
| `pico_h` | Raspberry Pi Pico H (RP2040, headers) |
| `pico_w` | Raspberry Pi Pico W (RP2040 + Wi‑Fi) |
| `pico2` | Raspberry Pi Pico 2 (RP2350) |
| `pico2_h` | Raspberry Pi Pico 2 H (RP2350, headers) |
| `pico2_w` | Raspberry Pi Pico 2 W (RP2350 + Wi‑Fi) |

For `kind: uf2`, prefer **one target per folder**. CMake uses `PICO_BOARD=<first target>`.

### Fields filled by cleep-cli at packaging

| Field | Meaning |
|-------|---------|
| `id` | `<slug>_v<version>` (also the zip basename without extension) |
| `date` | Build date `YYYY-MM-DD` |
| `hash` | `sha256:` + SHA-256 of the built zip |

## Zip content by `kind`

| `kind` | Source content | Flash path (Desktop) |
|--------|----------------|----------------------|
| `uf2` | CMake project; `.build/payload.uf2` after compile | BOOTSEL / UF2 mass-storage |
| `micropython` | `files/` with at least one `.py` | Serial push (Desktop may prepare runtime when needed) |

## CMakeLists tip (`kind: uf2`)

Import the shared SDK without vendoring files in your repo:

```cmake
cmake_minimum_required(VERSION 3.13)
include($ENV{PICO_SDK_PATH}/external/pico_sdk_import.cmake)
project(led_blink C CXX ASM)
pico_sdk_init()
add_executable(led_blink main.c)
target_link_libraries(led_blink pico_stdlib)
pico_add_extra_outputs(led_blink)
```

`cleep-cli pico build` sets `PICO_SDK_PATH` and `-DPICO_BOARD=…`.

## Developer workflow

1. Create `firmwares/<slug>/` with `firmware.manifest` (+ CMake / Python sources)
2. Open the **Firmware** tab in Developer:
   - Install / update the Pico SDK once on the device
   - **Build firmwares** (compiles UF2 into `.build/`)
3. Open **Release** → **Analyze** — UF2 freshness is checked like the changelog/version gate
4. **Build app** — packaging zips prebuilt artefacts (blocked if UF2 not built / stale)
5. Install/update on a device → **Flash Pico** from CleepDesktop

### CLI equivalents

```text
cleep-cli pico sdk install|update|uninstall|info
cleep-cli pico build --module <app> [--firmware <slug>]
cleep-cli pico status --module <app>
```

## Tips

- One folder = one firmware; use another folder for another board image
- Bump `version` in `firmware.manifest` when the payload changes
- Rebuild UF2 after any C/C++ or manifest version change (Analyze will say *stale*)
- No Pico hardware? Leave `firmwares/` out

## See also

- [CleepDesktop](https://github.com/CleepDevice/cleep-desktop) — Flash Pico UI
- [cleepapp-developer](https://github.com/CleepDevice/cleepapp-developer) — Analyze / Build on device
- [pico-sdk](https://github.com/raspberrypi/pico-sdk) / [pico-examples](https://github.com/raspberrypi/pico-examples)
- [Getting started with Raspberry Pi Pico-series C/C++ SDK](https://datasheets.raspberrypi.com/pico/getting-started-with-pico.pdf)
