# Wiring (AI Thinker ESP32-CAM)

| Part | ESP32-CAM pin | Notes |
|---|---|---|
| Push button | GPIO13 -> button -> GND | uses INPUT_PULLUP, pressed = LOW |
| Green LED (healthy) | GPIO14 -> 220 ohm -> LED anode, cathode -> GND | |
| Red LED (disease) | GPIO15 -> 220 ohm -> LED anode, cathode -> GND | GPIO15 is a boot-strap pin; if the board will not boot, unplug the red LED while powering up |
| Power | 5V + GND, stable 5V / 2A | weak USB power causes resets and camera errors |

* GPIO13/14/15 are the microSD pins - do not use an SD card in this build.
* GPIO4 is the on-board flash LED, GPIO0 must be tied to GND only while flashing.
* GPIO is 3.3 V logic. Never apply 5 V to a GPIO pin.
* Camera ribbon cable must be fully seated (sensor tested: GC2145; OV2640 also works - see config.h).
