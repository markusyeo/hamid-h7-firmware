# Bench test runner

`bench.py` runs a fixed temperature profile on an **empty** roaster and logs it. Stay beside the roaster, ready to use its power switch. The stop conditions run on your computer, so they can't turn the heater off if Bluetooth drops.

The bridge mode needs a checkout of [artisan-hamid-h7](https://github.com/markusyeo/artisan-hamid-h7) next to this repo, or pass `--bridge-repo`. We tested it with commit `e374506`.

Watch readings only. This mode blocks every control command:

```bash
uv run bench/bench.py bridge
```

```bash
uv run bench/bench.py monitor --duration 60
```

To heat, stop that bridge and start one that allows control. Then run the profile in a second terminal:

```bash
uv run bench/bench.py bridge --allow-control
```

```bash
uv run bench/bench.py run --profile bench/curves/01-low-70.json --empty-chamber --attended
```

The run stops at BT 85 °C, ET 115 °C, or heater above 90. It then turns the heater off, keeps the fan on until the chamber cools, and confirms both from the roaster's own readings. If it prints `STOP NOT CONFIRMED`, turn the roaster off at its power switch.

On macOS, start the bridge from a terminal app that has Bluetooth permission.
