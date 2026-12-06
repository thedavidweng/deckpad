# Troubleshooting

## Diagnostics

The DeckPad panel has a collapsed **Troubleshooting** section. Expanding it collects a diagnostics report
(DeckPad, dbus-fast, and Python versions, whether DeckPad runs as root, the Bluetooth service and
adapter state, the DeviceID override, connection intervals, Paired Hosts, controls availability, report
counters, recent errors, and recent log lines), shows a summary, and offers a copy button. The full
report is also saved to `~/homebrew/logs/DeckPad/diagnostics.txt`. Please attach it when you
[report an issue](https://github.com/thedavidweng/DeckPad/issues).
Bluetooth addresses become consistent labels; the summary and Host list omit device names. Recent
logs can contain arbitrary external error text, so check them for other identifying information before
sharing the report.

If the panel itself stops responding, reload DeckPad from Decky's settings.

## Common problems

- **The Host does not find the Deck.** Make sure Pairing Mode is open (the countdown is showing) and scan
  again on the Host. Some Hosts list Bluetooth LE devices only after a fresh scan.
- **The Host finds the Deck but pairing fails.** Remove the Deck from the Host's Bluetooth settings if it
  is listed there, then try again. Retrying also helps; some Hosts fail the first attempts for reasons
  unrelated to DeckPad.
- **Connected but no input.** Check the Troubleshooting summary for controls availability and the report
  counters. A Host that paired with a pre-release build from before GATT handles were fixed
  ([ADR-0010](adr/0010-register-gatt-services-at-fixed-handles.md)) may keep a stale copy of the Deck's
  services: remove the Deck on the Host, select **Forget** in DeckPad, and pair again once. Restarting
  the Deck also clears it.
- **A Host does not reconnect by itself.** A Host disconnected from its own side (for example from its
  Bluetooth menu) usually does not reconnect by itself; connect again from the Host's Bluetooth settings.

## Fire TV and Firestick

DeckPad is not verified on Fire TV devices. If you try one, pair it through the Fire TV settings rather
than inside a game-streaming app: open **Settings → Controllers & Bluetooth Devices → Game Controllers →
Add New Game Controller** while DeckPad's Pairing Mode countdown is showing. Amazon documents that path in
[Pair a Controller to Play Games on Fire TV](https://www.amazon.com/gp/help/customer/display.html?nodeId=TTOWLiqJCVlaZEFOOy).

The Xbox app has its own device requirements. Amazon lists it only for Fire TV Stick 4K Max (2023), Fire TV
Stick 4K (2023), Fire TV Stick 4K Max (1st Gen), and Fire TV Cube (3rd Gen); see
[Amazon's Xbox on Fire TV announcement](https://www.aboutamazon.com/news/devices/xbox-gaming-on-amazon-fire-tv).
Check the model before treating an Xbox app failure as a DeckPad pairing failure, and test whether the
paired controller can navigate Fire TV outside the app.

When reporting a Fire TV problem, include the exact Fire TV model, its Fire OS version, whether failure
happened while discovering, pairing, navigating Fire TV, or inside the Xbox app, and DeckPad's diagnostics
report.

## Messages the panel can show

| Title | Message | What it means |
|---|---|---|
| Could not turn on Controller Mode | The Bluetooth service is not running. Restart the Deck, then try again. | `bluetoothd` is not available. |
| Could not turn on Controller Mode | No Bluetooth adapter was found on this Deck. | |
| Could not turn on Controller Mode | Bluetooth is turned off. Turn it on in Steam's Bluetooth settings, then try again. | |
| Could not turn on Controller Mode | Controller Mode could not start. Try again; if it keeps failing, restart the Deck. | BlueZ rejected a registration; details are in the diagnostics. |
| Pairing did not finish | The Deck could not become discoverable. Turn Controller Mode off and on, then try again. | |
| Pairing did not finish | No device paired in time. Select Pair a Device again, then pick this Deck in the other device's Bluetooth settings. | Pairing Mode's three minutes ran out. |
| Pairing did not finish | Pairing with *Host* did not finish. If this Deck is already listed in *Host*'s Bluetooth settings, remove it there, then select Pair a Device and try again. | Usually the Host still holds an old pairing with the Deck. |
| Controller Mode turned off | Bluetooth was turned off. Turn it on in Steam's Bluetooth settings, then turn Controller Mode on again. | Bluetooth stayed off for more than 20 seconds. |
| Controller Mode turned off | Bluetooth stopped working and did not come back. Turn Controller Mode on again; if it keeps happening, restart the Deck. | |
| Could not forget *Host* | Bluetooth did not remove the pairing. Try again; if it keeps failing, remove *Host* in Steam's Bluetooth settings. | |
| Could not disconnect *Host* | Try again, or turn Controller Mode off to disconnect every device. | |
| Paired devices cannot reconnect | The Deck could not start advertising to them. Turn Controller Mode off and on, then try again. | |
| Could not save Quit Combo | The previous setting is still in use. Check the Deck's free disk space and try again; if it keeps failing, collect diagnostics. | `settings_failed`; failed persistence does not change the active preference. |
| No input from the Deck's controls | DeckPad cannot read the Deck's controls right now, so the connected device gets no input. DeckPad keeps trying; if this lasts, restart the Deck. | |
