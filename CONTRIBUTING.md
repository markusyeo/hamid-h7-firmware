# Contributing

[Back to the start page](README.md)

## What to send

- **Your firmware version.** Open an issue with the startup text, your roaster model and voltage, and the SHA-256 of your firmware file if you have one (`shasum -a 256 file.bin`).
- **Test results.** Say which firmware you ran, the profile, whether the chamber was empty, and what happened. Include failed attempts.
- **Corrections.** If a finding in `docs/` is wrong for your roaster, tell us what you saw.
- **Code and docs.** Keep each pull request to one change.

## Please don't post

- Firmware files, original or patched, or decompiled code. They're the manufacturer's.
- Your roaster's full `MATCHBOX_...` name or Bluetooth address.

## Run the checks

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

The patch test needs your own original file. Without it, pytest skips that test:

```bash
H7_FIRMWARE=path/to/original.bin uv run pytest
```

## Changes to the patch

A new patch needs a new fingerprint, an explanation of every changed byte, emulator results from `audit/`, and a low-temperature run with an empty chamber before anyone is told to use it. State clearly what hasn't been tested.

## Safety

Stay beside the roaster during a test. Keep the fan at 30 or above while the PID is on. Never connect USB while the roaster is plugged into the wall.
