# Emulator checks

These run the firmware's own temperature code on the original and patched images and compare the results.

```bash
export H7_ORIGINAL=/path/to/original.bin H7_PATCHED=/path/to/h7-precision.bin
uvx --with unicorn python sweep.py bt
uvx --with unicorn python sweep.py et
uvx --with unicorn python cool.py
```

ROM maths, ADC, timing and PWM calls are stubbed, so this checks the conversion and not the hardware.
