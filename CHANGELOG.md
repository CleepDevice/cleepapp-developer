# Changelog

## [4.0.0] - 2026-12-20

### Added

- Release Build: live progress bar with Cancel beside the gauge (`developer.build.progress`)
- Build failure UI: keep full CLI error text (EndlessConsole lines are strings, not char-iterated)
- Release Build: restore last package after Cleep restart when the zip still exists and module sources are not newer (mtime snapshot at Analyze/Build; `rsync -a` keeps times)
- Release Build: reload developer config on page enter / after build so Download/Publish survive leave→return (boot-time getModuleConfig cache was stale)
- Release Build: keep last successful build module on developerService so Download/Publish survive leave→return in the same Desktop session
- Release Build: push `module`/`package` on build-success event and patch Desktop config cache; apply cached config before reload on page enter
- Fix developer config page crash: do not call `__loadConfig()` during controller construction (helpers not defined yet)
- Release Build: sticky `packageReady` on developerService + success note so Download/Publish survive leave→return (config reload race was clearing the flag)
- Release Build: keep last Analyze report on developerService so Build stays unlocked after leave→return without re-clicking Analyze
- Release Build: persist last Analyze report in `developer.conf` (`lastcheck`) and restore it on page enter so Build unlocks after reload; show Download/Publish even when the report is missing
- Release Build: drop restored package/Analyze when sources changed since the snapshot; refresh Release state after Desktop sync
- Release Build: gray note when a previous zip still exists but sources changed, so a rebuild is required

### Fixed

- Tests console: stop mixing phase banners with the coverage table (merge CLI stderr into stdout; never glue stdout+stderr lines in one RPC message)
- Release Build: drop redundant “Building application…” toast (progress bar is enough)
- Release Build: replace the success toast with a green card above the Build button (same place as the failure card)
- Release Build: show the success/failure cards in the progress-gauge slot under Build, so the gauge is replaced in place
- Ensure watch: do not ERROR when `watchsvc status` is `active` on stderr (old CLI); warn only if truly inactive

### Changed

- Require `cleepcli>=1.50.25` (`modtests` installs Cleep test helpers `boddle` / `responses` by default)
- Require `cleepcli>=1.50.24` (`modbuild` auto-purges previous `cleepapp_<module>_*.zip` under /tmp)
- Require `cleepcli>=1.50.23` (`watchsvc status` on stdout — no false “cleep-watch not active” ERROR)
- Require `cleepcli>=1.50.22` (`modbuild` `CLEEP_BUILD_STEP` markers for real build progress)
- Require `cleepcli>=1.50.20` (`modtestscov --threshold` human report parse; avoids false exit 1 after green unit tests)
- Tests tab: print coverage once (drop `modtests --coverage`; gate step still runs `modtestscov --threshold 7`)
- Require `cleepcli>=1.50.19` (pytest `-v` + unbuffered output for live test console)
- Analyze: also run `modcheckpragma` + `modcheckfilesystem` with actionable error messages (no long test/doc runs)
- Tests tab: aim for **70%** coverage (CI gate); checkbox to run functional tests after unit tests; toast warning when coverage is below the release threshold
- Launch tests: install `tests/requirements.txt` via CLI, then unit tests + `modtestscov --threshold 7`
- Tests console: flush every 0.5s (like firmware) + phase markers (`unit` / `coverage` / `functional`) so the UI is not stuck on “Please wait…”
- Tooling parity with mandatory apps: `pyproject.toml` (black/isort), `.pre-commit-config.yaml`, `.codacy.yml`, leaner `.gitignore`, pytest warning filter
- Backend unit tests at 100% coverage (events + developer module)
- Firmware tab: one `config-buttons` row per firmware (folder + UF2/MicroPython, status subtitle, Build + Flash); drop Build all and config-list
- Firmware tab: single header banner for all errors/warnings (disk, tools, UF2 status); SDK Install/Update/Uninstall locked during UF2 build
- Release analyze: show firmwares as a config comment count; Build only builds; separate Download; Publish (Desktop embed) emits `developer.publish.request`
- Require `cleepcli>=1.50.10` (RPC docs for breaking-changes / moddoc after `cimodinstall` kills Cleep; still covers Pico incremental builds)
- Drop hard pin `cleepcli==1.49.8` in `postinst.json` — it downgraded the CI-upgraded CLI and brought back `cidoc` SIGKILL `-9` on breaking-changes
- Firmware tab: UF2 section first, then “Pico UF2 compilation tools”; Install / Update / Uninstall share one `config-buttons` row
- Tools status: `ready` / `incomplete` / `not installed` (no misleading “installed” when apt tools missing); disk alerts as error/warning notes only
- Persist last Pico SDK status in `developer.conf` (`picosdk`) so Firmware tab buttons/status work without Refresh
- Pin Pico SDK to `2.1.1` (`PICO_SDK_VERSION`); install/update pass `--version` to cleep-cli (no more tracking `master`)
- Firmware console: larger RPC batches + 0.5s flush + drop git/apt percent noise (avoids long-poll queue overflow)
- Create-app dialog: 860×600 (five tabs: Base / Usage / Infos / Companion / Build); raised Cancel/Back; space between Back and Next
- Install scripts: `postinst.json` / `postuninst.json` (pip only); drop legacy `postinst.sh` / `postuninst.sh`
- Create-app wizard (base, usage, infos, companion, build) replaces the inline name field
- Create-app wizard uses `config-tabs` / `config-select` / `config-comment` (no custom step bar or type radios)
- Create-app wizard: `config-tabs` fills the dialog content area; lock-ahead via `cl-disabled-tabs`
- Components showcase groups each component in an `md-card` (instead of `config-section` headers)
- Move CleepDesktop tip above the app selector; friendlier wording; hide the tip when already embedded in Desktop
- Tabs order: Release, Tests, Documentation, Breaking changes, Firmware, Helpers, Guidelines
- Helpers: create-app wizard + clear Cleep logs + sync core sources (no section header)
- Boot `coreget` only when `/root/cleep-dev` is missing (no pull every start — avoids overwriting Desktop-synced sources)
- Guidelines: Pico wiki link; drop Develop Pico shortcut section
- Firmware console is a fixed-height `<pre>` (scroll only when output overflows); drop SDK info note
- Rename create action to “Create a new empty application”; require ≥3 chars and normalize lowercase
- Guidelines links are always visible (no collapse) with short explanatory subtitles
- Pico firmwares Analyze checks `firmwares/<slug>/` author sources + UF2 freshness; Release Build blocked until UF2 is built (Firmware tab)
- Rewrite Pico wiki draft: sources-only UF2 (CMake), Firmware tab / `pico build`, kinds `uf2` / `micropython`; list all allowed `targets`
- Create-app Build step: always-visible progress under the ready card; error/success notes below; success asks to restart Cleep and refreshes the system need-restart toolbar
- Analyze RPC timeout raised to 90s; CLI check soft-fail keeps JSON reports when exit ≠ 0 (same idea as breaking changes)
- Analyze report: summary note (error/warning/success); flat section titles (`Backend warnings`, `Changelog errors`, …); Unreleased / missing / mismatched version counted as Changelog errors; single Build blocked note while errors remain
- Analyze firmwares: per-slug content checks (manifest, layout, `app` = module); drop empty “no firmwares” note; UF2 sources must include C/C++ (core `validate_source_layout`)

### Added

- Firmware Flash: package slug under `APP_FIRMWARE_ROOT` and emit `update.module.firmware` so CleepDesktop can download and Flash Pico
- Firmware rows show board + version next to the slug (`hello_cleep (UF2 · pico_w · v0.1.0)`)
- `publish_application` + `developer.publish.request` for CleepDesktop market / Discord interest flow
- Create-app wizard Usage step: optional Dependencies multi-select (installed non-core apps → `MODULE_DEPS` via `modcreate --dep`)
- Create-app wizard Infos step: short/long description + website URL (`MODULE_DESCRIPTION` / `MODULE_LONGDESCRIPTION` / `MODULE_URLSITE`)
- Create-app wizard Companion step: choose UF2 (C/C++) or MicroPython companion (`modcreate --firmware`)
- Firmware tab: Pico SDK install/update step progress bar + streamed apt/git console (`developer.pico.progress`)
- Firmware tab: `config-console` (follow / top / bottom / download) + disk-space guard before Pico SDK install
- Application creation assistant modal with category, tags, core base class and optional Pico firmware skeleton
- Firmware tab: Pico SDK install/update/uninstall + UF2 build with streamed console (`developer.firmware.output`)
- Helpers tab: manual “Sync core sources from Cleep repository” (`sync_core_sources` / cleep-cli coreget) with overwrite warning
- Draft wiki page for Pico firmwares (`docs/wiki-raspberry-pi-pico.md`) to paste on [Cleep wiki — Raspberry Pi Pico](https://github.com/CleepDevice/cleep/wiki/Raspberry-pi-Pico)
- Analyze (Release): step progress via `developer.check.progress` + in-page `config-progress` (no bottom loading toast)

### Fixed

- Release Build: show the real cleep-cli error in a persistent note (not a fleeting toast); surface last stderr/stdout line instead of “Check Cleep logs”
- Pico SDK install end: no longer sets global `loading` (all buttons stayed disabled) while refreshing status; cap console lines; dedupe done progress
- Pico SDK status/info JSON parse (pretty-printed CLI output broke Refresh)
- Components showcase: restore `md-dynamic-height` (same as developer `config-tabs`) so tab slide animation works without the vertical offset from `position:static` panels
- Create-app wizard shows the real failure reason (e.g. module already exists) instead of “check Cleep logs”
- Create-app resumes `cleep-watch` with `watchsvc start --skip-catchup` so catch-up does not restart Cleep and kill the dialog (manual restart via Close)
- Documentation check: warnings were rendered as Errors (red) instead of Warnings
- Documentation check output uses a clearer per-command report (summary, badges, typed args/returns)
- Breaking changes output uses the same report style (summary, per-command grouping, error/warning alerts)
- Tests tab: spinner until run ends; taller output (520px); wrap long lines in text viewers (core)
- Developer module owns watchsvc / first-boot core workspace / remotedev cleanup on start; tears down watchsvc on uninstall
- Filter coverage `no-ctracer` warning lines from Tests output (do not rebuild C tracer)
- Components showcase scrolls to the last cards (`md-dynamic-height` + `md-tabs` overflow was clipping the catalog)
- God mode no longer leaves multiple apps marked selected in the module list (resync select after options grow)
- Stop restart loop: ensure uses `watchsvc install` without `--restart-if-active` (CLI restarts watch after pip when the binary is newer than the running process)
- Stop restart loop: do not `pkill -f "cleep-cli watch"` on ensure — that SIGKILLed the durable `cleep-watch` unit every boot (catch-up → restart Cleep)
- Development mode: enable/disable root+boot write once per session (re-selecting an app no longer bumps the filesystem write refcount and leaves RO stuck off)
- Create-app: pass `modcreate`/`modsync` as argv lists so descriptions/URLs with quotes cannot break the shell; dedupe `--dep`; give modsync a 60s timeout (default Console kill was 2s)
- Docs / remotedev cleanup: raise Console timeouts past the 2s default (`moddoc` 60s, `modcheckdoc` 30s, pip uninstall 60s)
- Frontend: deregister `$rootScope` watches/`$on` on destroy; do not replay stale Pico SDK done/failed toasts when re-entering the page; ignore duplicate `developer.sync.started` so blockUI refcount cannot stick open
- Release Download: do not treat browser download as a Promise (cancel/error left `loading` stuck and all buttons disabled)

## [3.3.1] - 2026-11-11

### Fixed

- Disable RPC static asset cache as soon as developer configures (and again on start) so core JS cannot stay stuck behind `max-age=3600` / fixed `?cleepversion`

### Changed

- Require `cleepcli==1.48.1` (asset bust after syncall / watch catch-up)

## [3.3.0] - 2026-11-11

### Changed

- Flatten config UI to three `config-tabs`: Develop, Quality, Release (drop nested Material nav + package file listings)
- Align developer copy and README with CleepDesktop SSH/rsync sync (no remotedev / VSCode-plugin-only wording)
- Defer RO remount for `moduleindev` to `_on_start` when the developer device already exists (shorter configure join)
- Update module info/help/bugs URLs to `cleepapp-developer`

### Added

- Analyze validates optional `firmwares/` Pico packages and surfaces count/errors in Release
- Watch sync feedback: block the UI as soon as cleep-cli detects source changes (`developer.sync.started` / `done` / `failed`)
- Add error banner after modcheckdoc command if any
- Add link to UI components showcase from Develop tab
- Showcase `config-table` in the UI components catalog

### Fixed

- Include breaking-change errors in Analyze even when the CLI exits non-zero
- Detect `modsync` failure when creating an application skeleton
- Preserve tests/docs stream lines when the payload is a single string
- Require a selected application before Quality/Release actions
- Use `module-padding` on the config page to match other apps’ layout
- Run source watch via durable `cleep-watch` (survives Cleep restarts; no more missed Desktop syncs)

### Changed

- Require `cleepcli==1.47.0` (`watchsvc` + watch catch-up + `syncall`)
- Stop spawning `cleep-cli watch` as a Cleep child process; ensure the unit with `cleep-cli watchsvc install|enable`

## [3.2.0] - 2026-09-25

### Added

- Check application documentation before generating release archive
- Add breaking changes detection feature

### Updated

- Change documentation tab using new doc core command
- Bump cleepcli to v1.43.9
- Improve UI
- Migrate to Cleep components

### Fixed

- When last coverage report button is clicked all buttons remain disabled
- Tests execution return_code is displayed instead of number in result output

## [3.1.0] - 2023-03-14

### Fixed

- Handle command failure (return code different from 0)
- Reset analyze error flag when running new analysis
- Improve code quality (black+lint)

### Changed

- Improve app creation: temporarily disable cleep-cli watch and add infos dialog
- Add some log messages

## [3.0.0] - 2021-10-16

### Added

- Full code coverage
- Review layout

### Fixed

- Small issues discovered during unit tests writing

### Removed

- Functionnalities deported to cleep-cli
- Logs display that already exists on core system app

## [2.2.0] - 2019-09-30

## Changed

- Update after core changes
- Fix some issues

## [2.1.0] - 2019-05-03

## Changed

- Update cleep-cli version
- Handle module tests
- Handle module documentationSome improvements: add notes, sort files list, update desc.json file generation

## [2.0.0] - 2019-04-22

## Changed

- Replace remotedev by cleep-cli usage. Simpler to use and to maintain
- Module documentation generation
- Module tests execution
- Some UI enhancements

## [1.0.2] - 2019-02-16

## Fixed

- Deep scan error during frontend files analysis
- Bug in list of selectable modules

## Changed

- Reset previous analysis content when restarting raspiot

## [1.0.1] - 2018-11-22

## Changed

- Fix install issues
- Fix small frontend issues

## [1.0.0] - 2019-10-07

## Changed

- First official release
