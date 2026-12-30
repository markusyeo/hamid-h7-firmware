# Test results

[Back to the start page](../README.md)

On 29 December 2026, we ran the original and the patched firmware on one roaster with an empty chamber and the fan at 50. The roaster is an H7s with the upgraded fan, on 220 V. We don't know its heater wattage. The target rose from 32 to 70 °C over 120 s, then held for 120 s. The roaster's own PID controlled the heater, and we sent the targets over Bluetooth.

## Last minute of the hold

| | Original | Patched |
| --- | --- | --- |
| Bean temperature range | 70.17 to 71.18 °C | 70.08 to 70.65 °C |
| Bean temperature standard deviation | 0.35 °C | 0.13 °C |
| Largest jump between readings | 1.01 °C | 0.12 °C |
| Heater range | 53 to 62 | 57 to 59 |
| Heater standard deviation | 1.79 | 0.45 |

Over the whole run, peak bean temperature was 71.18 °C on the original and 71.43 °C on the patched firmware. Peak heater was 68 on the original and 65 on the patched firmware.

## Limits

- The table compares one run on each firmware.
- You can't compare the warm-ups. The original's full run started with a warm chamber, just after an aborted run. The patched run started cold and fell up to 11.7 °C behind the target. The original fell 11.8 °C behind in its own cold run.
- We have measured nothing above a 70 °C target. Beans have since been roasted on the same roaster with the patch, but we have no measurements from that roast.
- The temperatures are the roaster's own readings. We had no reference thermometer.

## Data

| File | Run |
| --- | --- |
| [`original-70c-cold-aborted.csv`](../data/original-70c-cold-aborted.csv) | Original, cold start. Stopped at 77 s by a heater limit of 60 in the test script, which was then raised to 90 |
| [`original-70c-warm.csv`](../data/original-70c-warm.csv) | Original, warm start, complete. Used in the table |
| [`patched-70c-cold.csv`](../data/patched-70c-cold.csv) | Patched, cold start, complete. Used in the table |

Heater and fan are the roaster's own 0 to 100 units, not measured watts.
