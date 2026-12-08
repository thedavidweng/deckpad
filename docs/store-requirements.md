# Decky Plugin Store requirements

Snapshot checked on 2026-10-06. Re-check every source before submitting; the generative-AI rules changed
in 2026.

| Source | State when checked |
|---|---|
| decky-plugin-database README | Last changed 2025-09-16 |
| `.github/PULL_REQUEST_TEMPLATE/plugin_addition.md` | AI warning and checkbox added 2026-04-10 |
| `.github/workflows/build-plugins.yml` | Last changed 2026-09-05 (`allow-unsafe-pr-checkout`, no rule change) |
| `.github/workflows/pr-labeler.yml`, `stale.yml` | 2025-10-14 / 2025-02-20 |
| `builder/Dockerfile`, `builder/entrypoint.sh` | 2024-12-19 |
| decky-plugin-template | Commit `90d0780`, 2026-04-10 |
| Decky CLI | Latest release 0.0.8 (2025-11-20); the Store CI pins **0.0.7** |
| Decky Loader | Latest stable v3.2.10 (2026-10-04) |
| Wiki: Submitting Plugins | Edited 2025-11-27 |
| Wiki: Review and Testing | Edited 2024-10-13 |
| Wiki: Plugin Safety | Edited 2026-02-22 |
| Wiki: Testing | Edited 2026-02-22 |

## Submission mechanics

- Fork `decky-plugin-database`, add the plugin repository as a git submodule under `plugins/<name>`
  pointing at the commit to ship, and open a pull request using the **Plugin addition** sub-template
  (`?expand=1&template=plugin_addition.md`). The default template says not to use it and warns that not
  following a template may lead to rejection for suspected AI usage.
- The pull request body's `# Add ...` heading makes the labeler tag it `plugin-addition`. A bot checks
  that exactly one of the two testing lines is present (see [Testing tracks](#testing-tracks)).
- Bump `package.json` version for each submission. Pull request builds append `-<sha7>` to the version.
- The repository must be public. No black-box binaries or obfuscated code; minified JavaScript is case by
  case.
- Include `LICENSE` or `LICENSE.md`. For template-based plugins, put the plugin's license at the top of
  the existing `LICENSE` and keep the template license, as its BSD 3-Clause terms require.
- `pnpm-lock.yaml` must be `lockfileVersion: '9.0'`.
- A pull request without updates or testing reports for seven days is labeled stale and closed seven days
  later. If the developer shows no testing progress, the review team may close the pull request after
  about two to three weeks.

## How the Store CI builds the zip

1. `decky plugin build -b -o /tmp/output -s directory plugins/<name>` (CLI 0.0.7, run with sudo, Docker).
2. Frontend: image `ghcr.io/steamdeckhomebrew/builder:latest` = `node:20-alpine` + `pnpm@9` (the action
   pins pnpm 9.4.0). It runs `pnpm i --frozen-lockfile`, `pnpm run build`, then
   `rsync -r --exclude src/ --exclude __pycache__ --exclude node_modules /plugin/ /out/`.
3. Backend: if a `backend/` directory exists, the CLI builds `backend/Dockerfile` and copies
   `backend/out` to `bin/`. An unused template `backend/` would therefore ship a template binary.
4. `remote_binary` entries in `package.json` are downloaded and checksummed into `bin/`.
5. `py_modules/` is copied, skipping `__pycache__`.
6. The zip contains `<dir>/` with `LICENSE`, `main.py`, `package.json`, `plugin.json`, `README.md`, any
   top-level `*.py`, and the directories `dist` (mandatory), `bin` (0755), `defaults` (contents placed at
   the plugin root), and `py_modules` (0755). Nothing else ships: not `THIRD_PARTY_NOTICES.md`, `docs/`,
   `tests/`, or `decky.pyi`.
7. Upload reads `plugin.json` name/author/`publish.description`/`publish.image`/`publish.tags` and
   `package.json` version. A `dnu` tag means "do not upload". A broken `publish.image` URL fails the
   upload.

## Review checklist

From the wiki's "Review and Testing" page:

1. The submodule exists in `.gitmodules` and `plugins/<name>`.
2. `remote_binary` legitimacy; npm dependencies and package name follow npm conventions.
3. Lockfile version 9.0.
4. A cursory code read for remote code, external resources, malicious behavior, or unintended harmful
   behavior.
5. Follow any URL found.
6. Config files needed by the plugin must live in `defaults/`.
7. Unused `backend/`, `assets/` (unless the icon is used), and `defaults/defaults.txt` must be deleted;
   `backend/` "no matter what if not utilized".
8. Review submitted; malicious submitters are banned.

## Testing tracks

- **Track B (DeckPad):** Python backend + React frontend with no custom backend and no pre-built binaries:
  must be tested by a third party with no functionality-breaking issues on the latest SteamOS **Stable or
  Beta** channel. The pull request keeps only the line
  `- [ ] Tested by a third party on SteamOS Stable or Beta update channel.` and deletes the Preview line.
- Track A: custom backends or binaries with non-static dependencies: tested on SteamOS **Preview**.
- The Developer checklist still says "I have verified that my plugin works properly on the Stable **and**
  Beta update channels of SteamOS" (self-verification by the author; the third-party test is "Stable or
  Beta").
- The Submitting page adds "Stable is preferred but not always required".
- Testers install from the **testing store** (Decky settings → store channel Testing) once a maintainer
  has approved the plugin onto it, and comment a report on the pull request naming their SteamOS channel
  and Decky branch. Do not post a test report before the plugin is on the testing store.
- Testing two other plugin pull requests and linking the reports is optional, but pull requests without
  it are prioritized lower.

## Generative-AI policy

- Pull request template Developer checkbox: "Generative AI was NOT used to write a majority of the code I
  am submitting", plus the suspected-AI warning.
- The wiki's Submitting Plugins page says plugins using LLM-based code are not accepted, with no appeals.
- Plugin Safety lists "Excessive use of generative AI to develop the plugin" as a denial reason.
- The policy pull request describes excessive generative-AI use in plugin development as unsafe and
  unwanted on the Decky Plugin Store.

## Other denial reasons

From Plugin Safety: not using checksum verification for downloaded binaries; self-update systems;
**"Hijacking controller inputs (e.g. using an existing Steam button shortcut to activate the plugin)"**;
code that could easily delete or corrupt data; excessive generative AI; unwillingness to work with
reviewers.

## Template and Decky conventions

- `plugin.json`: `flags` (the template ships `["debug", "_root"]`; `root` runs the backend as root,
  `_root` is the disabled spelling, `debug` enables hot reload and is for development), `api_version: 1`,
  and `publish.tags`/`description`/`image`.
- `decky.pyi`: settings in `DECKY_PLUGIN_SETTINGS_DIR` (`~/homebrew/settings/<plugin>`), runtime data in
  `DECKY_PLUGIN_RUNTIME_DIR` (`~/homebrew/data/<plugin>`), logs in `DECKY_PLUGIN_LOG_DIR`
  (`~/homebrew/logs/<plugin>`); avoid writing outside `DECKY_HOME`.
- Python dependencies are vendored in `py_modules/`.
- Decky Loader v3.2.10 adds `http.server`, `socketserver`, and `configparser` to its frozen interpreter.
  It still does not add `xml.etree`, so DeckPad's fallback stays needed (it activates only when missing).

## Similar plugins on the Store

On 2026-10-06 the store listed 110 plugins.

- **Bluetooth** (Outpox): "Quickly connect to your already paired bluetooth devices." The Deck is the
  central; DeckPad makes the Deck a peripheral. No Store plugin found then turned the Deck into a
  controller.
- Related but different: BT Wake Control, Controller Tools, and steamdeck-input-disabler.
