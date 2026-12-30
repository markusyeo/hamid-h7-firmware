# Patch and install the firmware

[Back to the start page](../README.md)

> [!WARNING]
> Never connect USB while the roaster is plugged into the wall. It could turn the heater on with the fan off, and mains voltage could reach your computer.

If the patched firmware installs but doesn't start, you can't use Wi-Fi to fix it. You then need a USB connection to the ESP32-C3 chip. Our roaster has no USB socket or BOOT button fitted, so we would have to solder them on. We haven't tried this.

## 1. Patch your file

You need:

- Your own copy of the original firmware file.
- [uv](https://docs.astral.sh/uv/getting-started/installation/), which runs the patch script.
- [Git](https://git-scm.com/downloads).

1. Download the code:

   ```bash
   git clone https://github.com/markusyeo/hamid-h7-firmware.git
   cd hamid-h7-firmware
   ```

2. Patch the file. Replace `path/to/original.bin` with the location of yours:

   ```bash
   uv run patch_firmware.py path/to/original.bin --output h7-precision.bin
   ```

3. Check that the last line says `Wrote h7-precision.bin`. If it says `Not patched`, the script doesn't recognise your file. Don't install anything.
4. Keep the original file. You need it to go back.

## 2. Prepare the roaster

1. Empty the chamber and let the roaster cool.
2. Disconnect Artisan, the bridge and any phone app.
3. Turn the roaster off and on again.
4. Check that the heater is at 0. An upload doesn't turn the heater off, and you can't control it over Bluetooth during one.

## 3. Install over Wi-Fi

1. Put the computer beside the roaster and join its `MATCHBOX_...` Wi-Fi network.
2. Open `http://192.168.4.1/update`. The page says **ElegantOTA Lite**.
3. Leave the mode on **Firmware**.
4. Choose `h7-precision.bin`. The upload starts as soon as you choose a file.
5. Wait for **Update Successful**, then let the roaster restart.

## 4. Check the readings

The screen shows the same version text before and after the patch, so check the temperatures.

1. Keep the heater off and watch the bean temperature near 30 °C. The original firmware can only show 29.24, 30.22, 31.21, 32.20 and similar steps. The patched firmware also shows values between them.
2. Heat the empty roaster to a low temperature before you roast beans. Stay beside it.

## If the upload fails

1. Turn the roaster off and on again, and check that the heater is at 0.
2. Try the upload again.
3. If it stops at the same point each time, stop trying. Your roaster may have no room for updates.

Our first upload stopped at about 14%, and the page said "Server returned status code 0". The roaster restarted with the original firmware, and the second upload worked. The [likely cause](findings.md#wi-fi-updates) is a fault in the original firmware.

## Go back to the original firmware

Follow steps 2 and 3 with your original file. We haven't tried this.
