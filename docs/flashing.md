# Install and roll back

## Before you start

- **You need a recovery plan.** If the new firmware installs but doesn't start, Wi-Fi is gone and you need a USB connection to the ESP32-C3. On the roaster tested here, the USB and BOOT footprints were not populated, so recovery would mean soldering. That route is untested.
- **Never connect USB while the roaster is plugged into the wall.** GPIO2 drives the heater, and ESP32-C3 download mode needs GPIO2 high, which could turn the heater on with no fan control. Unplugging also keeps your computer away from mains-powered electronics whose isolation is unknown.
- **The heater must be at 0.** An upload stops Bluetooth control and doesn't turn the heater off.

## Install over Wi-Fi

1. Empty the chamber and let the roaster cool. Disconnect Artisan, the bridge and any phone app.
2. Turn the roaster off and on, and check that the heater is at 0.
3. Put your computer beside the roaster and join its `MATCHBOX_…` Wi-Fi network.
4. Open `http://192.168.4.1/update`. The page should say **ElegantOTA Lite**.
5. Leave the mode on **Firmware**. **Choosing a file starts the upload immediately**, so check the file first. Choose `h7-precision.bin`.
6. Wait for **Update Successful**, then let the roaster restart.

## Check it

The startup text is the same in both versions. Compare readings instead. Around 30 °C the original can only show 29.24, 30.22, 31.21, 32.20 and so on. The patched firmware shows values in between.

Watch the readings with the heater off before you heat anything, then start with a low temperature and an empty chamber.

## If the upload fails

On the tested roaster the first upload stopped at about 14%. The roaster rebooted, the page said "Server returned status code 0", and the original firmware started normally. A second try worked.

The likely cause is a bug in the original firmware, not proven: starting an upload deletes the Bluetooth telemetry task, but the LCD task keeps notifying it (`0x42001b60`), which writes to freed memory. That would crash by chance.

A failed upload shouldn't damage the installed firmware. The flash driver refuses to overwrite the running app, and the updater switches over only after a complete image passes its check. If repeated uploads stop at the same point, stop and investigate, because that roaster may have no spare slot for updates.

## Roll back

Follow the same steps with your original `.bin`. Rollback uses the same updater, so it may also need more than one try. It hasn't been tested on this roaster.
