# Emulator checks

These scripts run the firmware's own temperature code on the original and patched images and compare the results.

```bash
export H7_ORIGINAL=/path/to/original.bin H7_PATCHED=/path/to/h7-precision.bin
uvx --with unicorn python sweep.py bt
uvx --with unicorn python sweep.py et
uvx --with unicorn python cool.py
```

The scripts replace the ROM maths, ADC, timing and PWM calls with stubs. They check the conversion, not the hardware.
