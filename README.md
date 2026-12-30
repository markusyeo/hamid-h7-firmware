# Hamid H7 firmware patch

This patch makes the Hamid H7 coffee roaster report temperature in steps of about 0.25 °C instead of 1 °C. [Artisan](https://artisan.tools) then draws a smoother curve, and the roaster holds a steadier temperature.

> [!WARNING]
> The patch changes the controller of a mains-powered heater. If the install fails, you may need to solder to recover the roaster. It has run on **one roaster**, an H7s with the upgraded fan. We measured it with an empty chamber up to 70 °C. Beans have since been roasted on it, but we have no measurements from that roast. We haven't tried the patch on a plain H7.

You can use the H7 with Artisan without this patch. Get the [Hamid H7 Bridge](https://github.com/markusyeo/artisan-hamid-h7) for that.

![Last minute of a 70 °C hold. The original jumps between 70.17 and 71.18 °C and its heater moves between 53 and 62. The patched firmware stays between 70.08 and 70.65 °C with the heater between 57 and 59.](docs/hold.png)

## Start here

1. Turn the roaster on and read its screen. The patch only works if it says `MATCHBOX H7 SN3_1.3D`.
2. Find your own copy of the original firmware file. We can't share it, because it belongs to the manufacturer.
3. [Patch the file and install it](docs/flashing.md).

Patched temperatures read about 0.5 °C higher on average, because the original rounds down. Allow for this when you follow an older roast.

## When to use the power switch

Turn the roaster off at its power switch if Bluetooth disconnects during a roast. The heater stays on, and the roaster's knobs don't work while it follows a curve. The power switch also stops the fan.

The heater also stays on if Artisan stops sending target temperatures. If the bridge is still connected, click **Turn heater off** in the bridge.

Stay with the roaster while it is on. We found nothing in the firmware that switches the heater off when the roaster gets too hot.

Keep the fan at 30 or more while the roaster follows a curve. We found no check that turns the heater off if the fan is slower.

All of this applies to the original firmware too. We know about the knobs from reading the firmware, and haven't tried them on a real roaster.

## More

- [Test results](docs/results.md)
- [How the firmware works](docs/findings.md), with the problems that the patch doesn't fix
- [Contribute](CONTRIBUTING.md), or report a firmware version that the patch refuses
- [MIT license](LICENSE), which doesn't cover the manufacturer's firmware

This project isn't affiliated with the manufacturer.
