# LithosAI Bar

See this month's LithosAI spend or your remaining credit in the macOS menu bar.
Click the amount to see today's cost, input, cached and output tokens, plus a
30-day spending chart and totals by model. The app refreshes every five minutes
and has no Dock icon or main window.

![LithosAI menu bar item showing spend and remaining credit](docs/menubar-clean.png)

Choose **Bar shows** in the dropdown to switch readings. Your choice persists across launches.

| Reading | Menu bar amount | Dropdown bar |
| --- | --- | --- |
| **Spend** (default) | Current month's spend in the 30-day report | Fills as you spend |
| **Remaining** | Available credit | Drains as you use credit |

On the 31st, the 30-day report excludes the first day of the month. Use
**Usage Dashboard** to check the full month in the console.

## Try it on macOS

You'll need **macOS 14 or later** and a **Swift 6** toolchain. To preview the
dropdown with sample data before installing the app, run:

```sh
git clone https://github.com/apoorvdarshan/lithosai-bar.git
cd lithosai-bar
swift run LithosAIBar --render-popover "$PWD/preview.png" --sample
open preview.png
```

![LithosAI dropdown with today's usage, token breakdown, spending trend and model totals](docs/popover.png)

Both screenshots use sample values and a placeholder account.

## Install and connect your account

1. Sign in to the [LithosAI console](https://console.lithosai.cloud) in Brave,
   Chrome, Edge, Chromium or Vivaldi. The app checks Brave first.
2. From the repository root, run the following command. It builds, signs,
   **replaces any existing copy** in `/Applications` and launches the app.

   ```sh
   ./build-app.sh
   ```

3. To let the app read your browser session, open **System Settings → Privacy &
   Security → Full Disk Access**. Click **+**, select **LithosAI Bar** from
   Applications and enable it. This grants broad file access; review
   [how the app reads your session](#why-it-reads-browser-cookies) before granting it.
4. Relaunch the app using **Relaunch** in the error popup. Click the menu bar
   amount to check the account shown. Use **Refresh** (⌘R) to update it immediately.

The script assembles the bundle in `build/` and installs it with `ditto` to
preserve the signature. Set `NO_LAUNCH=1` to skip launching. The script looks
for a Developer ID Application identity in your Keychain. A stable signing
identity (team `23RV7FYH36` for the author's builds) lets Full Disk Access
persist across rebuilds. Ad-hoc builds can require a new grant each time.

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

## If the menu bar shows `!`

Open the dropdown for the refresh error. Check that you're still signed in
and that the installed app has Full Disk Access. To inspect the account,
balance, daily and monthly spend, and model totals from Terminal:

```sh
"/Applications/LithosAI Bar.app/Contents/MacOS/LithosAIBar" --verify
```

For a debug build, run the following from the repository root. Terminal may
have different permissions from the installed app. Redact account details
before sharing diagnostic output.

```sh
swift build
.build/debug/LithosAIBar --verify
```

## Command line

The binary carries a few developer switches:

| Flag | Effect |
|---|---|
| `--verify` | print account, balance, and spend without the UI |
| `--render-popover <path>` | render the dropdown to a PNG |
| `--render-status <path>` | render the menu bar item in both readings |
| `--sample` | with either PNG renderer, force sample data instead of live values |
| `--install-login-item` | register the app to start at login |

<details>
<summary>Release DMG and notarization</summary>

```sh
NOTARY_PROFILE=lithosai-notary ./build-dmg.sh
```

`build-dmg.sh` builds the app, wraps it in a drag-to-install DMG, signs the DMG,
submits it to Apple's notary service, and staples the ticket so the download
opens without a Gatekeeper warning. Store the notary credentials once:

```sh
xcrun notarytool store-credentials lithosai-notary \
    --key "$NOTARY_KEY" --key-id "$NOTARY_KEY_ID" --issuer "$NOTARY_ISSUER"
```

Or supply the key file path, key ID and issuer directly to the script with `NOTARY_KEY`, `NOTARY_KEY_ID`, and
`NOTARY_ISSUER`. Set `APP_VERSION` to stamp the release version.

</details>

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

## License

[MIT](LICENSE) © 2026 Apoorv Darshan.
