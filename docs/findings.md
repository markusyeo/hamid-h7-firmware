# How the H7 firmware works

[Back to the start page](../README.md)

This page is for developers. The findings come from disassembling one image: 1,575,088 bytes, SHA-256 `178d280716b83b11180e8c333ae6d97c816661f8afead216bfe571289bad4780`. Addresses are for that image. We also saw the items marked "observed" on a roaster.

## Problems the patch doesn't fix

- **No cutoff for overheating.** We found none.
- **No timeout when Bluetooth drops.** The heater and PID stay as they were. The PID only runs when a new target arrives, so the heater also stays where it was if Artisan stops sending targets.
- **The knobs do nothing while the PID is on.** If Bluetooth drops then, only the power switch turns the heater off.
- **A slow fan doesn't cut the heater while the PID is on.** In manual mode, the firmware sets the heater to 0 when the fan is below 30. We found no such check in PID mode.
- **The PID gains are fixed.** Every `PID,ON` loads Kp 2.0, Ki 0.12 and Kd 5.0.
- **The PID can start at the wrong power.** `PID,ON` starts from the PID's last output, not from the current heater setting. A second roast in a row can start near 100%. The first roast starts at 5%.
- **Manual and PID heater scales differ.** Manual 80 gives the same output as PID 100.
- **A Wi-Fi update can crash,** and doesn't turn the heater off.
- **The version text doesn't change.** The screen shows the same text before and after the patch.

A proper fix needs the manufacturer's source code or a replacement firmware.

## Platform

- ESP32-C3 application built with PlatformIO and Arduino on ESP-IDF 4.4.7. The banner is `MATCHBOX H7 SN3_1.3D` (observed).
- Five FreeRTOS tasks: temperature, Bluetooth telemetry, Bluetooth commands, PID autotune and the LCD.
- Bluetooth uses the Nordic UART service. Telemetry is `#ET,BT,heater,fan;`.
- BT/ET calibration offsets are stored behind I2C address `0x50`, not in the ESP32's own flash.

| Pin | Use |
| --- | --- |
| GPIO2 | Heater output (PWM) |
| GPIO5 | Fan output |
| GPIO6 / GPIO7 | I2C data / clock for the ADC and LCD |
| GPIO9 | Boot mode: low at reset selects download mode |

## Temperature

BT uses 14-bit reads (250 µV steps) and ET uses 16-bit reads (62.5 µV steps). After filtering, the firmware divides by 1000 with integer arithmetic, which leaves whole millivolts. It then converts them:

```
T = (1000 * mV / (3300 - mV) - 100) / 0.38
```

This fits a Pt100-type probe with a 1000 ohm divider at 3.3 V. We haven't checked the physical probe.

Near first crack, one millivolt is about 1.1 °C:

| Millivolts | Reported temperature |
| --- | --- |
| 484 | 189.14 °C |
| 485 | 190.24 °C |
| 486 | 191.34 °C |

The rate of rise in Artisan is noisy because of these jumps. The PID gets the same readings, so it moves the heater at each jump. Artisan and the bridge can't restore the detail, because the roaster drops it before it sends the reading.

## The patch

| Address | Original | Patched | Purpose |
| --- | --- | --- | --- |
| `0x420025ce` | `div a0,a0,s0` | `addi a0,a0,0` | Keep BT in microvolts |
| `0x4200268e` | `div a0,a0,s0` | `addi a0,a0,0` | Keep ET in microvolts |
| `0x3c1316a0` | `3300.0` | `3300000.0` | Match the formula to microvolts |

The patch also updates the file's checksum and hash. It doesn't change the PID gains, filtering, heater mapping or commands.

Only those two conversions use the constant. Running the firmware's own temperature code in an emulator over all 16,384 BT codes and every fifth ET code gave:

- Patched results are finite, always increasing, and within 0.006 °C of the exact formula.
- Between 0 and 300 °C, patched readings are 0 to about 1.1 °C higher than the original.
- Open and shorted probes read the same extremes in both, about 4040 °C and -263 °C.

The readings have finer steps. We haven't tested whether they are more accurate.

## Commands

| Command | Effect |
| --- | --- |
| `IO3,<n>` | Set the fan, 0 to 100. Values from 1 to 24 become 25 |
| `OT1,<n>` | Set the heater. Forced to 0 if the fan is below 30. Doesn't turn the PID off |
| `IO3,UP` / `DOWN`, `OT1,UP` / `DOWN` | Change by 2 |
| `PID,ON` | Reload the fixed gains and start the PID |
| `PID,OFF` | Stop the PID and set the heater to 0 |
| `PID,SV,<t>` | Set the target and run one PID step |
| `PID,TUNE` | Start the onboard autotune |
| `SET,BT,<x>` | Save a BT calibration offset |
| `SET,ET,<x>` | Does nothing. The code compares against `BT` twice (`0x420018bc`, `0x42001932`) |

End each write with a newline, or the firmware discards it. The firmware uses only the first command in a write.

## PID

- It is the Arduino `PID_v1` library with Kp 2.0, Ki 0.12 and Kd 5.0, limited to 5 to 100%.
- It computes only inside the `PID,SV` handler. Replaying logged runs through the firmware's PID code at a 1.5 s sample time matches the reported heater to about 1 unit on average.
- `PID,ON` seeds the integral from the PID's last output, not the current heater value.
- Raw PWM is 850 at PID 100%, and 1037 at manual 100.

## Safety behaviour

- BT is read by the PID, autotune, LCD, Bluetooth and an end-of-cooling trigger. ET is read only by the LCD and Bluetooth. We found no cutoff for overheating.
- The heater knob routine (`0x4200234c`) and the fan knob routine (`0x42002464`) return at once while the PID is on. With the PID off, a knob acts only when its reading changes. We haven't tried this on a roaster.
- The fan-below-30 check runs in `OT1` and in manual mode (`0x4200234c`). It is skipped while the PID is on, and neither `PID,SV` nor `IO3` cuts the heater at low fan.
- A Bluetooth disconnect only clears a flag and restarts advertising. It doesn't change the heater or PID. We found no timeout that does.

## Wi-Fi updates

- Starting an update deletes the Bluetooth command, telemetry and autotune tasks (`0x42001ef2`). It doesn't turn the heater off.
- Our first upload crashed the roaster at about 14% (observed). The likely cause is that the LCD task keeps notifying the deleted telemetry task (`0x42001b60`), which writes to freed memory. We haven't proven this.
- A failed upload shouldn't damage the installed firmware. The flash driver refuses to overwrite the running app, and the updater switches to the new image only after the whole image passes its check.
- ESP32-C3 download mode needs GPIO2 high. GPIO2 also drives the heater, so never connect USB while the roaster is plugged into the wall.
