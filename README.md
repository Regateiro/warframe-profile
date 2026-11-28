# Warframe Profile

A command-line toolkit and local web UI for analyzing your Warframe inventory.
Cross-reference your in-game inventory against the official item database to
decide what to build, what to sell for ducats at Baro Ki'Teer, and what
materials you still need to farm.

## Features

| Command | Description |
|---|---|
| `serve` (default) | Start the local web UI |
| `ducats` | Prime-part / ducats analysis — shows owned, buildable, and partial items with surplus ducat values |
| `relics` | Owned relics that can drop missing Prime parts, grouped by age, rarity, or equipment category |
| `craft` | Crafting-tree browser for any item, with owned relic sources for Prime parts; `--weapon-chain` shows weapon upgrade chains |
| `mastery` | Mastery progression, unmastered owned items, build readiness, and missing parts |
| `mods` | Missing mods with acquisition hints |
| `cleanup` | Inventory cleanup — lists weapons safe to sell (re-buyable or replaced by a Prime variant) |
| `update` | Download and merge the latest DE export + WFCD item database |

Additional highlights:

- **Live inventory scanning** — reads the Warframe process memory to discover
  your account credentials and fetches the official DE inventory API
  (no manual file exports needed).
- **Offline cache** — inventory and item databases are cached locally after
  the first fetch.
- **Weapon chain analysis** — traces full crafting upgrade chains (e.g.
  `MK1-Braton → Braton → Braton Prime`) and shows what you need to farm.
- **Colour-coded output** — green / cyan / yellow / red terminal output for
  crafting tree browser.

## Documentation

- [Web UI design](docs/web-design.md) — page layout, routes, and the logic
  behind every tab and subtab.

## Requirements

- Python 3.10+
- Linux (including Warframe under Wine/Proton) or Windows 10/11
- On Windows, a **64-bit** Python interpreter (Warframe is a 64-bit
  process; a 32-bit interpreter cannot read its memory)
- Warframe must be running and in the Orbiter for live inventory fetching

Live inventory scanning works by reading the game process's memory:
Linux uses `/proc`, Windows uses the Win32 API (`OpenProcess` /
`ReadProcessMemory`). On Windows the tool normally runs with the same
privileges as the game; if the game was launched elevated, run the tool
as Administrator too.

## Installation

```bash
git clone <repo-url> warframe-profile
cd warframe-profile
python -m pip install -e .
```

This installs `prettytable` plus the `warframe` console command. You can
also run the project directly with `python warframe.py`, which only needs
`prettytable` installed (`python -m pip install prettytable`).

On Windows, use `py -3` (or `python`) in place of `python3`. The
`Makefile` packaging targets require `bash`, `find`, and `rm`, so run
them on Linux/macOS (WSL or Git Bash also works); on native Windows use
the `python -m PyInstaller` commands below instead.

### Makefile targets

The `Makefile` wraps the common workflows:

| Target | Description |
|---|---|
| `make install` | Install into the Poetry virtualenv (dev tools included) and install/start the systemd user service |
| `make uninstall` | Remove the systemd user service (keeps the Poetry environment) |
| `make start` | Start the systemd user service |
| `make stop` | Stop the systemd user service |
| `make restart` | Restart the systemd user service |
| `make run ARGS='...'` | Run the CLI, e.g. `make run ARGS='ducats'` |
| `make check` | Format, lint, and type check (CI-friendly) |
| `make test` | Run the test suite (`pytest`) |
| `make update` | Refresh the merged game database |
| `make build-linux` | Build the one-file Linux executable at `dist/linux/warframe-profile` |
| `make install-linux` | Build and install it to `$(BINDIR)` (default `~/.local/bin`), plus the systemd service |
| `make uninstall-linux` | Remove the installed Linux executable and systemd service |
| `make build-windows` | Cross-build and zip the Windows executable through Wine |
| `make wine-setup` | Install Windows Python + PyInstaller in the Wine prefix |
| `make clean-build` | Remove `dist/` and `build/` |
| `make clean-wine` | Remove the Wine build prefix |

`make install-linux` honours `DESTDIR` for staged installs and
`BINDIR` to change the destination:

```bash
make install-linux DESTDIR=/tmp/pkgroot
make install-linux BINDIR="$HOME/bin"
```

Staged installs (`DESTDIR=...`) skip the systemd service, since it must
run from its final location.

`make build-windows` uses Wine and downloads a 64-bit Windows Python into
`.wine-build/` on first use. Override the prefix with
`WINEPREFIX=/path/to/prefix` to reuse an existing one. The target is
optional: the GitHub Actions workflow produces the same `.exe` on a
genuine Windows runner.

### Web service (systemd)

On Linux, `make install` (Poetry environment) and `make install-linux`
(self-contained binary) both register a **systemd user service** and start
it. `make install-linux` points the unit at `$(BINDIR)/warframe-profile`;
`make install` points it at the project's Poetry virtualenv, which is
handy while developing.

```bash
make start      # systemctl --user start warframe-profile
make restart    # restart after a rebuild or config change
make stop       # stop the server
make uninstall  # stop, disable, and delete the unit
```

The server listens on `127.0.0.1:8090`. To change the address or port,
edit the `WARFRAME_WEB_HOST` / `WARFRAME_WEB_PORT` lines in the unit at
`~/.config/systemd/user/warframe-profile.service` (source:
`packaging/warframe-profile.service`), then run `make restart`. Logs are
available with:

```bash
journalctl --user -u warframe-profile -f
```

The unit intentionally does not use mount-namespace sandboxing
(`PrivateTmp`, `ProtectSystem`, `ProtectHome`): in a rootless user service
those options create a separate user namespace, which prevents the credential
scanner from reading the running game's `/proc/<pid>/mem`.

The service is a *user* unit, so it starts when you log in. To keep it
running while logged out, enable lingering once:

```bash
sudo loginctl enable-linger "$USER"
```

`make uninstall-service` removes the service without touching the
installed binary or Poetry environment.

### Data directory

Cached databases and exports are stored per user:

| Platform | Default path |
|---|---|
| Linux / macOS | `~/.local/share/warframe-profile/` |
| Windows | `%LOCALAPPDATA%\warframe-profile\` |

Set the `WARFRAME_DATA_DIR` environment variable to override it. The
directory is created automatically when data is first written.

| File | Description |
|---|---|
| `export_db.json` | Merged DE + WFCD item database |
| `inventory.json` | Cached inventory |
| `mod_drop_locations.json` | Cached WFCD mod drop table |
| `export_db.json.corrupt` | A cache moved aside when it could not be decoded |

### Single-file executables

PyInstaller can bundle the tool into one self-contained executable (no
Python installation needed on the target machine). The spec collects the
dynamically imported sub-command modules, which static analysis alone
would miss.

**Linux**

```bash
make build-linux    # -> dist/linux/warframe-profile
make install-linux  # -> ~/.local/bin/warframe-profile
```

**Windows (native)**

```bat
py -3 -m pip install pyinstaller
py -3 -m PyInstaller --clean --noconfirm warframe.spec
```

The executable is written to `dist\warframe-profile.exe`. PyInstaller does not
cross-compile, so build it on Windows (or run the **Build Windows
executable** GitHub Actions workflow manually from the Actions tab). Use a
64-bit Python: the bundled interpreter must be 64-bit for live scanning.

Pushing a `v*` tag runs both platform workflows; each builds its executable
and attaches the binary plus its SHA-256 checksum to the GitHub Release for
that tag. The release is created automatically if it does not exist, and its
notes are generated only on creation so the two platform jobs cannot append
duplicate changelogs. Runs without a tag (manual dispatches and normal
pushes) only upload workflow artifacts.

**Windows (cross-build from Linux)**

```bash
make build-windows
# -> dist/windows/warframe-profile.exe
# -> dist/windows/warframe-profile.zip
```

This requires Wine (plus `zip`) and downloads a 64-bit Windows Python on
first use.

The `.exe` still downloads game data on first use, so run `update`
once. Its data directory is `%LOCALAPPDATA%\warframe-profile`. The binary
is unsigned, so Windows SmartScreen may show a warning on first launch.

## Usage

All sub-commands are accessed through the unified `warframe.py` entrypoint
(or via `python -m warframe_profile`).

### Web UI (default)

Running with no sub-command starts the web UI:

```bash
python warframe.py            # starts the web UI
python warframe.py serve      # explicit form
python warframe.py --port 8091
python warframe.py serve --host 0.0.0.0   # expose on the LAN (see below)
WARFRAME_WEB_PORT=8091 python warframe.py
WARFRAME_WEB_HOST=0.0.0.0 python warframe.py
```

The default port is **8090** (Steam's `steamwebhelper` commonly occupies
8080). The server binds to **127.0.0.1** by default and is therefore only
reachable from the same machine. Pass `--host 0.0.0.0` (or set
`WARFRAME_WEB_HOST`) to expose it on the network; the UI has no
authentication, so only do that on a trusted network. Opening a matching
`http://localhost:<port>/` URL is printed at startup.
Every analysis command has a matching web tab: ducats, relics, crafting,
weapon chains, mastery progression, missing mods, and cleanup. They share
the same inventory model and derived ownership state, including
mastered-but-sold items.
The **Refresh Inventory** button re-scans the game and reloads the page you
are currently viewing; any expanded crafting results stay open. A dismissible
notification confirms a successful refresh. If the game isn't running, the
notification explains why and the cached data is kept. The **Refresh Item DB** button next to it re-downloads and merges
the item database (the same work as `python warframe.py update`) without
touching your inventory.

### Update the item database

If `export_db.json` is missing, commands download and merge the game data
automatically. To refresh it manually:

```bash
python warframe.py update
```

Downloads the official Digital Extremes public export manifests plus the
WFCD community item database, merging them into
`export_db.json` in the per-user data directory (see [Data directory](#data-directory)).

### Prime-part / ducats analysis

```bash
# With live inventory scan (Warframe must be running):
python warframe.py ducats --refresh

# With a cached inventory file:
python warframe.py ducats --inventory path/to/inventory.json

# Refresh the items database first:
python warframe.py ducats --refresh-items

# Show only the sell-for-ducats list:
python warframe.py ducats --sell-only
```

The analysis shows:

- **Missing Prime items** — masterable Primes where you own zero parts.
- **Ready to Build** — Primes whose every part is owned, including finished
  Prime weapons consumed by akimbo variants (e.g. two Magnus Prime for
  Akmagnus Prime). An item only counts as buildable when those sub-crafts
  can actually be made from owned parts. This is shown in the CLI Prime report;
  the web Mastery tab tracks all masterable equipment separately.
- **Crafting** — items currently in the foundry. Their blueprint and parts
  are already committed, so they are counted separately rather than as
  owned or buildable.
- **Excess Prime parts** — per-item breakdown of missing and spare components.
- **Ducat summary** — total ducats from surplus parts and from parts you
  need to keep for builds.

In the web UI the **Ducats** tab shows the sell-for-ducats list.

### Mastery progression

The web **Mastery** tab is split into **Unmastered Owned Items**, **Ready to
Build**, and **Missing Parts** subtabs, with the progression summary shown
below them. All three are driven by masterable items, not just Primes. Ready
to Build includes items whose blueprints and components are owned and which
either have all materials or are missing only farmable materials. The tab
shows a combined per-material total to farm, counting current stock once.
Items missing blueprints or crafted components remain under Missing Parts.
Owned items with 0 XP count as unmastered owned items, and item names link to
the Craft tab for their full breakdown.

### Crafting tree browser

```bash
# Look up a specific item:
python warframe.py craft "Paracesis"
python warframe.py craft "Acceltra Prime" --depth 3

# Interactive mode (search and pick from multiple matches):
python warframe.py craft --interactive

# Analyze all weapon upgrade chains:
python warframe.py craft --weapon-chain

# Refresh inventory:
python warframe.py craft --refresh
```

The tree uses colour-coded output:

- <span style="color:green">**Green**</span> — you have enough.
- <span style="color:cyan">**Cyan**</span> — a required part is still being
  crafted in the foundry.
- <span style="color:yellow">**Yellow**</span> — you have some but not enough.
- <span style="color:red">**Red**</span> — you have none.

Colour is used automatically for interactive terminals (including Windows
Terminal and classic consoles) and is disabled when output is redirected.
Set `FORCE_COLOR=1` to keep it in a pipe or `NO_COLOR=1` to turn it off.

### Inventory cleanup

```bash
python warframe.py cleanup [--refresh] [--refresh-items]
```

Shows two sections:

1. **Market Re-Buyable Equipment** — weapons you can sell because they
   can be re-purchased from the in-game market for credits.
2. **Items to Sell (Own Prime Variant)** — non-Prime weapons whose Prime
   variant you already own.

## Data sources

- **DE Public Export**: [`origin.warframe.com/PublicExport/`](https://origin.warframe.com/PublicExport/index_en.txt.lzma) (index) and [`content.warframe.com/PublicExport/Manifest/`](https://content.warframe.com/PublicExport/Manifest/) (manifests)
- **WFCD Items**: [`https://github.com/WFCD/warframe-items`](https://github.com/WFCD/warframe-items)

The `update` command downloads both sources and merges them into
`export_db.json` in the per-user data directory.  The merge enriches DE items with fields from
WFCD (e.g., `isPrime`, `marketCost`, `components` with ducat values)
and adds WFCD-only items not present in the DE export (mods, relics, and
similar data).

## Project structure

```
warframe-profile/
  warframe.py                                # Unified entrypoint
  tests/                                     # Pytest suite (no network access)
  .github/workflows/                         # CI (lint + tests) and Windows build
  warframe_profile/
    __init__.py                              # Package init, DATA_DIR
    __main__.py                              # Sub-command dispatcher (craft/ducats/...)
    compat.py                                # UTF-8 stdio, ANSI/colour platform helpers
    model/                                   # Data layer: inventory, export DB, analysis
      errors.py                              # Shared exception types
      scanner/                               # Live process scanning backends
        linux.py                             # /proc backend
        windows.py                           # Win32 API backend (ctypes)
      inventory.py                           # API fetching, cache, raw inventory helpers
      data.py                                # ItemData + Inventory (central data access)
      analysis.py                            # Prime-map indexing & ducat analysis
      relics.py                              # Relic coverage & missing-part analysis
      cleanup.py                             # Excess/rebuyable cleanup analysis
      craft_index.py                         # Item/recipe indices, names, search
      craft_model.py                         # Craft-tree resolution + view models
      weapon_chains.py                       # Weapon upgrade-chain discovery
      mastery.py                             # Mastery classification/report model
      mods.py                                # Missing-mod categorization/report model
      ...
    presenter/                               # Orchestration only (load → model → view)
      cli.py                                 # ducats / relics
      craft_tree.py                          # craft
      inventory_cleanup.py                   # cleanup
      mastery.py                             # mastery
      missing_mods.py                        # mods
      web_server.py                          # serve
    view/                                    # Passive rendering (tables / HTML)
      report.py                              # ducats/relic/craft/cleanup tables
      mastery.py                             # mastery report tables
      mods.py                                # missing-mod report tables
      web/templates.py                       # Web UI HTML templates
    scripts/
      update_export_db.py                    # update: download & merge export data

~/.local/share/warframe-profile/            # Linux/macOS data dir
%LOCALAPPDATA%\warframe-profile\            # Windows data dir
  export_db.json                           # Merged item database (generated)
  inventory.json                           # Cached inventory (generated)
```
