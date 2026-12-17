# LithosAI Bar

A menu bar app for LithosAI spend: the provider mark plus your remaining balance
at a glance, with today's usage, a token breakdown, a 30-day spend trend, and a
per-model breakdown in the dropdown. It is a menu bar extra only — no Dock icon
and no window.

The month figure has two readings, flipped from the dropdown's **Bar shows**
row: **Spend** (the bar fills as you spend, the menu bar shows this month's
cost) or **Remaining** (the bar drains as credit is used, the menu bar shows the
balance left). The choice persists across launches.

![Menu bar item, both readings](docs/menubar-clean.png)

![Dropdown](docs/popover.png)

The screenshots use sample values; the account line is a placeholder.

## Why it reads browser cookies

LithosAI has no public usage or billing API keyed by the inference token. Spend
lives behind the signed-in console session at `console.lithosai.cloud`, so this
app reads that browser session the same way CodexBar reads other providers'
sessions:

1. Copies the Chromium cookie database (Chrome, Brave, Edge, Chromium, Vivaldi).
2. Derives the AES key from the browser's Keychain entry (`* Safe Storage`).
3. Decrypts the session cookie (AES-128-CBC, fixed IV, 32-byte host-hash prefix).
4. Calls the console API with the cookie plus its CSRF header.

Only two cookies matter: `__Host-console_session` and `__Host-console_csrf`.

## Requirements

**Full Disk Access.** macOS blocks one app from reading another app's data, and
a browser's cookie store is exactly that. Grant it once:

1. System Settings → Privacy & Security → Full Disk Access
2. Click `+`, choose **LithosAI Bar** from Applications, and enable it
3. Relaunch the app (the error popup has a Relaunch button)

The app is signed with a stable Developer ID (`23RV7FYH36`), so the grant
survives rebuilds. Ad-hoc signing would not — the permission is bound to the
binary hash.

You must be logged in to `console.lithosai.cloud` in one of the browsers for
usage to be readable. Brave is tried first.

## Build

```sh
./build-app.sh          # builds, signs, installs to /Applications
```

The bundle is assembled in `build/` and installed with `ditto` so the signature
survives the copy.

### Release DMG

```sh
NOTARY_PROFILE=lithosai-notary ./build-dmg.sh
```

`build-dmg.sh` builds the app, wraps it in a drag-to-install DMG, signs the DMG,
submits it to Apple's notary service, and staples the ticket so the download
opens without a Gatekeeper warning. Store the notary credentials once:

```sh
xcrun notarytool store-credentials lithosai-notary \
    --key AuthKey_XXXX.p8 --key-id XXXX --issuer <uuid>
```

Or pass an API key inline with `NOTARY_KEY`, `NOTARY_KEY_ID`, and
`NOTARY_ISSUER`. Set `APP_VERSION` to stamp the release version.

Headless data check, useful when the UI shows nothing:

```sh
swift build
.build/debug/LithosAIBar --verify
```

This prints the resolved account, balance, today/month spend, and per-model
totals without launching the UI.

### GitHub releases (maintainers)

Set the next version and build in `release.json`, replace `RELEASE_NOTES.md`
(first line: `# vX.Y.Z`), and push the commit to `main`. Use a clean checkout,
Python 3, Xcode and the Mac architecture you want to distribute.

```sh
python3 release.py vX.Y.Z  # isolated tests + ad-hoc DMG; no install or upload
# Only for an authorized release, with gh signed in and Developer ID in Keychain:
NOTARY_PROFILE=lithosai-notary python3 release.py vX.Y.Z --publish
```

Publishing signs and notarizes the DMG, creates or verifies the tag at the
pushed commit and verifies the DMG and SHA-256 file in a draft before going
public. Retry at the same commit to resume. Conflicting tags and assets stop
the release. Neither packaging command replaces the installed app.

## Layout

| File | Role |
|---|---|
| `LithosAIBarApp.swift` | App entry, menu bar item, timer |
| `PopoverView.swift` | Dropdown UI and its reusable pieces |
| `UsageStore.swift` | Refresh loop and display state |
| `LithosAIClient.swift` | Console API client and aggregation |
| `BrowserCookies.swift` | Cookie store read and decryption |
| `Log.swift` | Error log at `~/Library/Logs/lithosai-bar.log` |
| `VerifyCLI.swift` | `--verify` diagnostics |
| `PopoverRender.swift` | `--render-popover` layout preview |
| `Resources/` | Menu bar mark (template) and app icon |
| `docs/` | Screenshots used above |

## Command line

The binary carries a few developer switches:

| Flag | Effect |
|---|---|
| `--verify` | print account, balance, and spend without the UI |
| `--render-popover <path>` | render the dropdown to a PNG |
| `--render-status <path>` | render the menu bar item in both readings |
| `--sample` | with the above, force sample data instead of live values |
| `--install-login-item` | register the app to start at login |

Run them from the installed bundle:

```sh
"/Applications/LithosAI Bar.app/Contents/MacOS/LithosAIBar" --verify
```

## Notes on the console API

Discovered by reading the console's JavaScript bundle; none of it is documented.

| Endpoint | Returns |
|---|---|
| `GET /api/me` | Account and active organization |
| `GET /api/billing` | `balanceNanos`, card state |
| `GET /api/billing/spend?start=…&end=…` | Daily rows per model with token counts |

Money is integer **nanocents**: the console treats values below `1e7` as
"less than $0.01", so `1e7` nanocents = 1 cent and `1 USD = 1e9`.

`start` and `end` are both required (`YYYY-MM-DD`); the endpoint 400s on any
other range spelling. Rows are only returned for days that had activity.