# Hamid H7 firmware patch

Finer temperature readings for the Hamid H7 coffee roaster.

The H7 rounds its temperatures to steps of about 1 °C. This patch brings that down to about 0.25 °C, so Artisan gets a smoother curve and the roaster's own PID holds a steadier temperature.

![Last minute of a 70 °C hold. The original jumps between 70.17 and 71.18 °C and its heater moves between 53 and 62. The patched firmware stays between 70.08 and 70.65 °C with the heater between 57 and 59.](docs/hold.png)

> [!WARNING]
> This changes the controller of a mains-powered heater, and a failed install may need soldering to recover. So far it has been tested on **one roaster, with an empty chamber, up to 70 °C**. No beans have been roasted on it yet. Use it at your own risk.

This is an unofficial community project, not affiliated with the manufacturer.

## Is this for you?

| If you want to | Go to |
| --- | --- |
| Use your H7 with Artisan | [artisan-hamid-h7](https://github.com/markusyeo/artisan-hamid-h7). It works with the original firmware, and you don't need this patch |
| Get finer temperature steps, and you accept the risk | [Use it](#use-it) |
| Learn how the H7 works inside | [docs/findings.md](docs/findings.md) |
| Help test or improve it | [CONTRIBUTING.md](CONTRIBUTING.md) |

The patch works on one firmware version only. Your roaster's startup screen should say `MATCHBOX H7 SN3_1.3D`, and the script checks your file's exact fingerprint before it changes anything.

## Why this version exists

The roaster measures its probes finely, then divides each reading down to whole millivolts before converting it to temperature. Near first crack, one millivolt is about 1.1 °C:

| Millivolts | Reported temperature |
| --- | --- |
| 484 | 189.14 °C |
| 485 | 190.24 °C |
| 486 | 191.34 °C |

Those jumps make rate of rise noisy in Artisan. They also reach the roaster's PID, which sees nothing, then a sudden 1 °C change, and moves the heater in response. Artisan and the Bluetooth bridge can't fix this, because the detail is gone before the reading leaves the roaster.

The patch keeps the fine reading. It changes two instructions and one constant, plus the file's checksum and hash. PID gains, filtering, heater mapping and commands stay the same.

## Results

Last minute of a 70 °C hold with an empty chamber, one run on each firmware:

| | Original | Patched |
| --- | --- | --- |
| Bean temperature range | 70.17 to 71.18 °C | 70.08 to 70.65 °C |
| Largest jump between readings | 1.01 °C | 0.12 °C |
| Heater range | 53 to 62 | 57 to 59 |

[docs/results.md](docs/results.md) has the method, limits and raw data.

**Patched readings are about 0.5 °C higher on average**, because the original always rounds down. Expect a small shift against your older roast profiles.

## Use it

You need [uv](https://docs.astral.sh/uv/) and your own copy of the original firmware file. It isn't included here, because it belongs to the manufacturer.

1. Get the code:

   ```bash
   git clone https://github.com/markusyeo/hamid-h7-firmware.git
   cd hamid-h7-firmware
   ```

2. Patch your file. The script refuses any file it doesn't recognise, and leaves your original untouched:

   ```bash
   uv run patch_firmware.py path/to/original.bin --output h7-precision.bin
   ```

3. Read [docs/flashing.md](docs/flashing.md) before you install the result. Keep the original file, because you need it to go back.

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

Fixing these properly needs the manufacturer's source code or a replacement firmware. [docs/findings.md](docs/findings.md) has the details.

## What's in the repo

| Path | Contents |
| --- | --- |
| `patch_firmware.py` | Applies the patch and checks the result against the tested build |
| `docs/` | Findings, install and rollback steps, test results |
| `data/` | Samples from the three 70 °C runs |
| `bench/` | The empty-chamber test runner, see [bench/README.md](bench/README.md) |
| `audit/` | Runs the firmware's own temperature code in an emulator to check the patch |
| `tests/` | Offline tests that need no roaster |

## Contributing

Reports from other roasters are the most useful thing right now, including "my firmware version isn't recognised". See [CONTRIBUTING.md](CONTRIBUTING.md).

Please don't post firmware files or decompiled code in issues or pull requests.

## Related projects

- [artisan-hamid-h7](https://github.com/markusyeo/artisan-hamid-h7) connects the H7 to Artisan over Bluetooth. It's a separate repo because the bridge is easy to undo and flashing isn't.
- [Artisan](https://github.com/artisan-roaster-scope/artisan) is the roasting software.

## License

The code and documents here are under the [MIT License](LICENSE). That doesn't cover the manufacturer's firmware.
