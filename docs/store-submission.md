# Plugin Store submission preparation

Prepared on 2026-10-06 against the [Store requirements](store-requirements.md). Nothing has been forked,
submitted, or opened from this document. It is a preparation snapshot, not current verification evidence;
use [verification.md](verification.md) for the current hardware and software status.

The owner must settle the decisions in section 1 before anything else. The first one may block Store
distribution entirely.

## 1. Owner decisions

1. **Generative-AI declaration.** The pull request template requires ticking "Generative AI was NOT used
   to write a majority of the code I am submitting." The wiki's Submitting Plugins page says plugins with
   LLM-based code are not accepted, with no appeals, and Plugin Safety lists excessive generative-AI use
   as a denial reason. Only the owner can answer this truthfully, and it decides whether a Store
   submission is possible at all (versus distribution outside the Store, or a rewrite). The checkbox in
   the draft below is intentionally unticked.
2. **Writing bluetoothd's memory as root** ([ADR-0006](adr/0006-override-bluetoothd-deviceid-in-memory.md)).
   Reviewers read code for potentially harmful unintended behavior. DeckPad writes four u16 values into
   the running `bluetoothd` through `/proc/<pid>/mem`. Decide whether to ship it as is (with the
   explanation in the summary below), make it opt-in, or drop it and accept BlueZ's `1D6B:0246` identity
   on Hosts that read the first Device Information Service. This also affects whether the `root` flag is
   needed: without ADR-0006 and ADR-0008, DeckPad can run as the Deck user at a slower fallback report
   rate.
3. **Adapter-wide connection interval through MGMT as root**
   ([ADR-0008](adr/0008-shorter-connection-interval-and-link-paced-reports.md)). It also affects Steam's
   own LE connections while Controller Mode is on. Ship, make optional, or drop.
4. **"Hijacking controller inputs" denial reason.** DeckPad reads the Deck controller's hidraw node
   read-only and never grabs it or uses a Steam button shortcut, but a reviewer may still ask. Decide how
   to answer, and whether to mention the Steam UI interplay (Steam still sees every press unless the
   Controller Screen is open).
5. **Using Microsoft's VID/PID (`045E:0B13`) and the Xbox descriptor.** This is common emulator practice
   ([ADR-0002](adr/0002-xbox-wireless-controller-identity.md)), and no Microsoft or Xbox marks are used in
   DeckPad branding. Decide whether to state it in the pull request.
6. **License of DeckPad's own code.** `LICENSE` currently puts BSD 3-Clause at the top, above the
   template's license, matching `package.json`. Confirm the license and copyright name.
7. **First Store version number.** `package.json` is still `0.0.1`.
8. **"I have verified that my plugin works properly on the Stable and Beta update channels."** Stable has
   substantial evidence in [verification.md](verification.md), but SteamOS Beta still needs a real run
   through the panel before this box can be ticked.
9. **"I am the original author or an authorized maintainer."** The owner's call, given decision 1.
10. **Community testing of two other pull requests.** Optional, but unprioritized without it.
11. **Store image.** `publish.image` is GitHub's generated social preview. Decide whether to use a custom
    screenshot or banner instead; it must be a working HTTPS URL or upload fails.

## 2. Submodule steps

Run these only after the owner decisions:

```sh
gh repo fork SteamDeckHomebrew/decky-plugin-database --clone
cd decky-plugin-database
git checkout -b add/deckpad
git submodule add https://github.com/thedavidweng/DeckPad.git plugins/DeckPad
git -C plugins/DeckPad checkout <release commit on main>
git add .gitmodules plugins/DeckPad
git commit -m "Add DeckPad"
git push -u origin add/deckpad
# Open the PR with ?expand=1&template=plugin_addition.md and paste section 3.
```

The plugin directory name becomes the zip name (`-s directory`), so use `plugins/DeckPad` to match
`plugin.json`'s name. The submodule should point at a commit on the default branch.

## 3. Pull request body draft

```markdown
# Add DeckPad to Plugin Store

DeckPad lets you use your Steam Deck as a Bluetooth game controller for another device (a PC, phone, or
tablet). The other device pairs with the Deck through its own normal Bluetooth settings and needs no extra
software: the Deck presents itself as a Bluetooth LE (HID over GATT) gamepad with an Xbox Wireless
Controller identity.

From the QAM panel you turn on Controller Mode, open a three-minute Pairing Mode, and then manage Paired
Hosts (status, Disconnect, Forget). Paired Hosts reconnect without pairing again. A Troubleshooting
section shows and copies a diagnostics report.

**How it differs from the Bluetooth plugin (Outpox):** that plugin connects the Deck to already paired
Bluetooth devices such as headphones and controllers, so the Deck is the one using them. DeckPad does the
opposite: the Deck becomes the controller that another device uses.

**What it touches, stated up front (runs as root):**
- BlueZ D-Bus registrations only (GATT application, LE advertisement, a default pairing agent) while
  Controller Mode is on; all of them are dropped when it turns off or the plugin unloads. Steam's agent
  is restored, and other Bluetooth devices are never listed, disconnected, or removed.
- While Controller Mode is on, it rewrites the four DeviceID u16s inside the running `bluetoothd` through
  `/proc/<pid>/mem`, so Hosts read the controller identity from bluetoothd's own Device Information
  Service, and writes the original values back on stop, unload, or the next start after a crash. It only
  writes if the original value appears exactly once in bluetoothd's writable image mapping, and verifies
  PID, executable, and start time before restoring. No files are changed and bluetoothd is never restarted.
  Rationale and safety rules: docs/adr/0006-override-bluetoothd-deviceid-in-memory.md.
- While Controller Mode is on, it sets the adapter's default LE connection interval (MGMT Set Default
  System Configuration) to 15-20 ms and restores it afterwards
  (docs/adr/0008-shorter-connection-interval-and-link-paced-reports.md).
- Reads the Deck controller's hidraw node read-only (no feature reports, no grabbing).
- Files: only `paired_hosts.json` in its settings directory, a crash-restore file in its runtime
  directory, and `diagnostics.txt` in its log directory.

Python backend only. Vendored pure-Python dbus-fast 5.2.0 (MIT) and CPython 3.11.7's `xml.etree`
(PSF, used only because Decky's interpreter lacks it) are in `py_modules/` with their licenses. No
binaries, no network access, no remote code.

Tested so far: see docs/verification.md in the DeckPad repository for the exact SteamOS, Decky, BlueZ,
and Host evidence and the open compatibility boundaries.

## Task Checklist

### Developer

- [ ] I am the original author or an authorized maintainer of this plugin.
- [ ] I have abided by the licenses of the libraries I am utilizing, including attaching license notices where appropriate.
- [ ] Generative AI was NOT used to write a majority of the code I am submitting.

### Plugin

- [ ] I have verified that my plugin works properly on the Stable and Beta update channels of SteamOS.
- [ ] I have verified my plugin is unique or provides more/alternative functionality to a plugin already on the store.

### Backend

- **No**: I am using a custom backend other than Python.
- **No**: I am using a tool or software from a 3rd party FOSS project that does not have it's dependencies [statically linked](https://en.wikipedia.org/wiki/Static_library).
- **No**: I am using a custom binary that has all of it's dependencies statically linked.

### Community

- [ ] I have tested and left feedback on two other [pull requests][pulls] for new or updating plugins.
- [ ] I have commented links to my testing report in this PR.

## Testing

- [ ] Tested by a third party on SteamOS Stable or Beta update channel.

[pulls]: https://github.com/steamdeckHomebrew/decky-plugin-database/pulls?q=is%3Apr+is%3Aopen+sort%3Acreated-desc+-status%3Afailure+-draft%3Atrue+-author%3A%40me
```

Notes on the draft:

- The three Backend answers are factual for the current design: Python backend, no binaries, vendored
  pure Python only.
- License support is in `LICENSE`, `THIRD_PARTY_NOTICES.md`, and the license files inside `py_modules/`,
  but ticking the box is still the owner's decision.
- The Store snapshot in [store-requirements.md](store-requirements.md) supports the uniqueness claim, but
  ticking the box is the owner's decision.
- Only the Stable-or-Beta testing line is kept (Track B); the Preview line is deleted, as the bot requires.
- Every Developer and Plugin checkbox remains unticked for the owner.

## 4. Testing track plan

Status: **not started**. Third-party testing can begin only after a maintainer approves DeckPad onto the
testing Store.

Before opening the pull request:

1. On SteamOS Stable, install the Store-shaped zip the way a user would, then run the QAM checks in
   [manual-test-checklist.md](manual-test-checklist.md) that apply to the current build.
2. Switch the Deck to SteamOS **Beta** (the OS update channel in Steam's System settings), update, and
   repeat the panel checks plus one pairing and one reconnect. Only then consider ticking "Stable and
   Beta".
3. Pair at least one non-Linux Host (Windows, Android, iOS, or macOS) and record the result in
   [verification.md](verification.md). Windows, Android, and iOS remain untested in the current evidence.
4. Check that the current stable Decky Loader loads DeckPad.

After the pull request is on the testing Store:

5. Recruit testers in the Decky community. Ask them to report their SteamOS channel, Decky branch, and
   Host OS. A short script: install from the testing Store, turn on Controller Mode, pair from a PC or
   phone, play a game for a few minutes, Disconnect, Allow Reconnecting, turn Controller Mode off,
   Forget, and check Steam's own Bluetooth devices still work.
6. Respond within seven days to avoid the stale bot; fix cosmetic issues reviewers raise.
7. Optionally test two other open plugin pull requests and link the reports.

## 5. Package verification

The package contents, licenses, metadata, official build behavior, and hardware smoke tests are tracked
in [verification.md](verification.md). Rebuild and re-check the exact release commit before submission;
do not rely on an older zip or a build produced from another revision.
