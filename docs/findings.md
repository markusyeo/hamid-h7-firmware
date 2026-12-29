# Findings from the original firmware

These come from disassembling one image: 1,575,088 bytes, SHA-256 `178d280716b83b11180e8c333ae6d97c816661f8afead216bfe571289bad4780`. Addresses are for that image. Items marked "observed" were also seen on a roaster.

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

BT uses 14-bit reads (250 µV steps) and ET uses 16-bit reads (62.5 µV steps). After filtering, the firmware divides by 1000 with integer arithmetic, then converts:

```
T = (1000 * mV / (3300 - mV) - 100) / 0.38
```

This fits a Pt100-type probe with a 1000 ohm divider at 3.3 V. The physical probe hasn't been checked.

## The patch

| Address | Original | Patched | Purpose |
| --- | --- | --- | --- |
| `0x420025ce` | `div a0,a0,s0` | `addi a0,a0,0` | Keep BT in microvolts |
| `0x4200268e` | `div a0,a0,s0` | `addi a0,a0,0` | Keep ET in microvolts |
| `0x3c1316a0` | `3300.0` | `3300000.0` | Match the formula to microvolts |

The constant is used only by those two conversions. Running the firmware's own temperature code in an emulator over all 16,384 BT codes and every fifth ET code gave:

- Patched results are finite, always increasing, and within 0.006 °C of the exact formula.
- Between 0 and 300 °C, patched readings are 0 to about 1.1 °C higher than the original.
- Open and shorted probes read the same extremes in both, about 4040 °C and -263 °C.

This is finer resolution. It isn't proof of better absolute accuracy.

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

Each write must end with a newline, or it is discarded. Only the first command in a write is used.

## PID

- It is the Arduino `PID_v1` library with Kp 2.0, Ki 0.12 and Kd 5.0, limited to 5 to 100%.
- It computes only inside the `PID,SV` handler. Replaying logged runs through the firmware's PID code at a 1.5 s sample time matches the reported heater to about 1 unit on average.
- `PID,ON` seeds the integral from the PID's last output, not the current heater value.
- Raw PWM is 850 at PID 100%, and 1037 at manual 100.

## Safety behaviour

- BT is read by the PID, autotune, LCD, Bluetooth and an end-of-cooling trigger. ET is read only by the LCD and Bluetooth. No over-temperature cutoff was found.
- The fan-below-30 check runs in `OT1` and in manual mode (`0x4200234c`). It is skipped while the PID is on, and neither `PID,SV` nor `IO3` cuts the heater at low fan.
- A Bluetooth disconnect only clears a flag and restarts advertising. The heater and PID are left as they were.
- No timeout that turns the heater off when communication is lost was found.
- Starting a Wi-Fi update deletes the Bluetooth command, telemetry and autotune tasks (`0x42001ef2`) and doesn't turn the heater off.
