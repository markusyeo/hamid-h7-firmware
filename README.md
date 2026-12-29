# Hamid H7 firmware: finer temperature readings

A small patch for the Hamid H7 / MATCHBOX coffee roaster firmware (`MATCHBOX H7 SN3_1.3D`), with the findings behind it and the tests I ran. It makes the roaster report temperature in steps of about 0.25 °C instead of about 1 °C, so the onboard PID can hold a steadier temperature.

This is an unofficial project, not affiliated with the manufacturer. **The firmware itself is not included.** It belongs to the manufacturer, so this repo holds a script that patches your own copy.

> [!WARNING]
> This changes the controller of a mains-powered heater. A failed install may need soldering to recover. It has been tested on one roaster (likely an H7S from before the heater upgrade, 220 V), with an empty chamber, up to 70 °C. No beans have been roasted on it yet. You use it at your own risk.

## Why this version exists

The roaster measures its probes finely, then throws most of that away. The firmware divides each reading down to whole millivolts before converting it to temperature. Near first crack, one millivolt is about 1.1 °C, so the bean temperature moves in 1.1 °C jumps:

| Millivolts | Reported temperature |
| --- | --- |
| 484 | 189.14 °C |
| 485 | 190.24 °C |
| 486 | 191.34 °C |

Those jumps make rate of rise noisy in Artisan. They also reach the roaster's own PID, which sees nothing, then a sudden 1 °C change, and moves the heater in response. No setting in Artisan or in the Bluetooth bridge can fix this, because the detail is gone before the reading leaves the roaster.

The patch keeps the microvolts. It changes two instructions and one constant, plus the image's checksum and hash. PID gains, filtering, heater mapping and commands are unchanged.

## Result

Last minute of a 70 °C hold with an empty chamber, one run on each firmware:

| | Original | Patched |
| --- | --- | --- |
| Bean temperature range | 70.17 to 71.18 °C | 70.08 to 70.65 °C |
| Largest jump between readings | 1.01 °C | 0.12 °C |
| Heater range | 53 to 62 | 57 to 59 |

Details, raw data and limits are in [docs/results.md](docs/results.md).

**Patched readings are about 0.5 °C higher on average**, because the original always rounds millivolts down. Expect a small shift against older roast profiles.

## What it doesn't fix

These gaps are in the original firmware and remain in the patched one:

- **No over-temperature cutoff was found.**
- **The heater can stay on if Bluetooth drops.** No timeout for lost communication was found. The PID also only runs when a new target arrives, so if Artisan stops sending targets, the heater stays where it was.
- **Low fan doesn't cut the heater while the PID is on.** In manual mode the firmware forces the heater to 0 when the fan is below 30. I found no such check in PID mode, so keep the fan at 30 or above.
- **PID gains can't be changed.** Every `PID,ON` reloads Kp 2.0, Ki 0.12 and Kd 5.0.
- **The PID can start at the wrong power.** `PID,ON` starts from the PID's last output, not the current heater setting. A back-to-back roast can open near 100%, and a first roast opens at 5%.
- **Manual and PID heater scales differ.** Manual 80 gives the same output as PID 100.
- **Wi-Fi updates can crash, and don't turn the heater off.** See [docs/flashing.md](docs/flashing.md).
- **The version text doesn't change.** The screen shows the same banner before and after the patch.

Fixing these properly needs the manufacturer's source code or a replacement firmware. [docs/findings.md](docs/findings.md) has the details and code addresses.

## Use it

You need [uv](https://docs.astral.sh/uv/) and your own copy of the original firmware file. The script accepts only the exact build I analyzed (SHA-256 `178d2807…4780`) and refuses anything else.

```bash
uv run patch_firmware.py path/to/original.bin --output h7-precision.bin
```

Read [docs/flashing.md](docs/flashing.md) before you install the result. Keep the original file, because you need it to go back.

## Related repos

| Repo | What it does |
| --- | --- |
| [artisan-hamid-h7](https://github.com/markusyeo/artisan-hamid-h7) | Connects the roaster to Artisan over Bluetooth. Works with either firmware, and you don't need this patch to use it. |
| [Artisan](https://github.com/artisan-roaster-scope/artisan) | The roasting software. |

They are separate because the bridge is safe to install and undo, and this isn't.

## What's here

| Path | Contents |
| --- | --- |
| `patch_firmware.py` | Applies the patch and checks the result against the tested build |
| `docs/` | Findings, install and rollback steps, test results |
| `data/` | Samples from the three 70 °C runs |
| `bench/` | The guarded empty-chamber test runner, see [bench/README.md](bench/README.md) |
| `audit/` | Runs the firmware's own temperature code in an emulator to check the patch |
| `tests/` | `uv run pytest`. Set `H7_FIRMWARE` to your original file to include the patch test |

## License

The code and documents here are under the [MIT License](LICENSE). That doesn't cover the manufacturer's firmware.
