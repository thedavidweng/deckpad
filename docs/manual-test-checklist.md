# Manual hardware checklist

Checks that still need a person holding a Steam Deck. Completed hardware evidence and the detailed open
unknowns live in [verification.md](verification.md); this checklist is limited to acceptance checks that
remain open, must be repeated for a Store submission, or depend on human judgment.

## Store submission

- [ ] On SteamOS Stable, install the exact Store-shaped zip through Decky's **Install Plugin from ZIP**
  flow -> the panel loads with Controller Mode off and no error, without any Desktop Mode setup.
- [ ] On that user installation, turn Controller Mode on, pair a Host, open the Controller Screen, copy
  diagnostics, turn Controller Mode off, and uninstall DeckPad -> each panel control works, Bluetooth
  returns to its original state, and uninstall finishes normally.
- [ ] Switch the Deck to SteamOS Beta, update, and repeat the panel checks plus one pairing and one
  reconnect -> the results match Stable. The Store checklist's "Stable and Beta" box depends on this.
- [ ] Read [README.md](../README.md) as a user while following it on the panel -> the pairing walkthrough,
  compatibility statements, and limitations match the build being submitted.

## Host compatibility

- [ ] Pair a Windows 11 PC through its normal Bluetooth settings -> it appears as a game controller;
  record the reported VID/PID, whether Windows treats it as an Xbox controller/XInput device, and whether
  pairing, input, reconnect, Disconnect, and Forget work.
- [ ] Pair an Android phone -> record the same identity and compatibility details with a gamepad tester
  or a game. Watch whether Android derives a Classic Bluetooth link key or tries a Classic connection.
- [ ] Pair an iPhone or iPad -> record whether it is accepted as a game controller and whether input is
  visible to a GameController-aware app.
- [ ] On a Linux Host, run `evtest` on the Deck's event device and press each control in turn ->
  A/B/X/Y, bumpers, triggers, sticks, stick clicks, D-pad, View, Menu, Steam/Guide, and Quick Access/Share
  match the mapping table in [README.md](../README.md); rear buttons, trackpads, gyro, and pad clicks
  produce no events.
- [ ] With nothing touched for 30 seconds -> the Host receives no input events (reports are sent only
  when something changes).
- [ ] Play a fast game on the Host for 10 minutes -> input feels immediate, lag does not build up, and
  the link does not drop. Record the connection interval in DeckPad's log and any disconnects.
- [ ] Pair each supported kind of Host, then turn Controller Mode off and on five times -> record whether
  each reconnects by itself, needs a manual connect, or needs re-pairing. Repeat manual Connect attempts
  on macOS; repeated manual-Connect failure is still an open reliability question.
- [ ] Forget a Host in DeckPad, remove the Deck on that Host, and pair again several times -> record any
  BlueZ accept-list errors or pairing failures. Repeatable Forget/re-pair reliability is still open.

## Bluetooth coexistence

- [ ] Pair and connect Bluetooth headphones to the Deck, play audio, then turn Controller Mode on and use
  a connected Host for two minutes -> audio has no persistent dropouts, the Host keeps receiving input,
  and the headphones still work after Controller Mode turns off.
- [ ] Repeat the coexistence check with a Bluetooth keyboard or controller paired to the Deck -> it keeps
  working while Controller Mode is on.
- [ ] With headphones or a keyboard paired to the Deck, use Disconnect and Forget on a Host in DeckPad ->
  the headphones never appear in DeckPad's Paired Devices list, stay connected and paired throughout, and
  remain in Steam's Bluetooth settings.
- [ ] With Controller Mode on, pair a new headset or keyboard from Steam's Bluetooth settings -> Steam's
  normal pairing prompt and flow still work. Afterwards inspect whether Steam marks the device trusted;
  if it does not, record whether it can still use the Deck while Controller Mode is on.
- [ ] With headphones playing audio and a Host connected, restart Bluetooth from Desktop Mode -> the
  headphones reconnect as usual, DeckPad resumes, and the headphones never appear in DeckPad's list.

## Controller Screen and Steam UI

- [ ] Open the Controller Screen in Gaming Mode and press Steam-button chords (hold Steam, Steam + B) ->
  record whether Steam's chords still work while the screen is open.
- [ ] Leave the screen with the touch **Close** control -> the previous Steam UI state returns and the
  Steam/`…` menu behavior is restored.
- [ ] Turn Quit Combo off, open the Controller Screen, press `…`, and choose **Close Controller Screen**
  -> the screen closes without the quit chord and menu behavior is restored.
- [ ] Reload or unload DeckPad while the Controller Screen is open -> record the visible route, menu
  restoration, and whether the backend returns cleanly after reload.
- [ ] Turn Controller Mode off while the Controller Screen is open -> the screen closes or stops capturing
  input, and the Steam UI is usable again.

## Power and recovery

- [ ] With a Host connected, suspend the Deck with the power button and resume -> record whether the Host
  reconnects without re-pairing; if not, capture diagnostics before changing any settings.
- [ ] Turn Bluetooth off in Steam's settings and back on within about 10 seconds -> Controller Mode
  recovers and the Host reconnects. Leave Bluetooth off for more than 20 seconds -> Controller Mode turns
  off with the Bluetooth error.
- [ ] Try Disconnect and Forget while Bluetooth is turned off -> each action either succeeds or shows a
  plain-language error; it never fails silently.
- [ ] If the Deck's controls become unavailable while a Host is connected, record whether the panel shows
  **No input from the Deck's controls** and whether normal use can trigger that state.

## Uninstall isolation

- [ ] Pair one Host through DeckPad and keep headphones paired to the Deck, then uninstall DeckPad from
  Decky's settings -> the Host pairing is removed, the headphones stay paired and working, and DeckPad's
  settings/runtime files are deleted.
- [ ] Reinstall DeckPad afterwards -> it starts with Controller Mode off, no paired Hosts, and no error.

## Optional coverage

- [ ] Steam Deck OLED, if hardware is available -> repeat one pairing, input check, reconnect, and
  Controller Mode off/on cycle. The OLED has a different Bluetooth chip and is currently unverified.
- [ ] Fire TV, game consoles, or smart TVs -> pair through the device's normal controller settings and
  record the exact model, OS version, and whether failure happens during discovery, pairing, navigation,
  or inside a streaming app. See [troubleshooting.md](troubleshooting.md).
