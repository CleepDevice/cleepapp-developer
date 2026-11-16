# Changelog

## [Unreleased]

### Changed

- Create-app dialog: 780×600 (fits Name step / four tabs; not 70vh empty); raised Cancel/Back; space between Back and Next
- Install scripts: `postinst.json` / `postuninst.json` (pip only); drop legacy `postinst.sh` / `postuninst.sh`
- Require `cleepcli==1.49.4` (modcreate wizard options + `watchsvc start --skip-catchup`)
- Create-app wizard (name, type, firmware, build) replaces the inline name field
- Create-app wizard uses `config-tabs` / `config-select` / `config-comment` (no custom step bar or type radios)
- Create-app wizard: `config-tabs` fills the dialog content area; lock-ahead via `cl-disabled-tabs`
- Components showcase groups each component in an `md-card` (instead of `config-section` headers)
- Move CleepDesktop tip above the app selector; friendlier wording; hide the tip when already embedded in Desktop
- Tabs: Firmware, Tests, Documentation, Breaking changes, Release, Guidelines, Helpers (restore doc/breaking tabs; Quality → Tests; Develop → Guidelines; Helpers last)
- Boot `coreget` only when `/root/cleep-dev` is missing (no pull every start — avoids overwriting Desktop-synced sources)
- Guidelines: Pico wiki link; drop Develop Pico shortcut section
- Firmware console is a fixed-height `<pre>` (scroll only when output overflows); drop SDK info note
- Rename create action to “Create a new empty application”; require ≥3 chars and normalize lowercase
- Guidelines links are always visible (no collapse) with short explanatory subtitles
- Pico firmwares Analyze checks `firmwares/<slug>/` author sources + UF2 freshness; Release Build blocked until UF2 is built (Firmware tab)
- Rewrite Pico wiki draft: sources-only UF2 (CMake), Firmware tab / `pico build`, kinds `uf2` / `micropython`; list all allowed `targets`
- Create-app Build step: always-visible progress under the ready card; error/success notes below; success asks to restart Cleep and refreshes the system need-restart toolbar

### Added

- Application creation assistant modal with category, tags, core base class and optional Pico firmware skeleton
- Firmware tab: Pico SDK install/update/uninstall + UF2 build with streamed console (`developer.firmware.output`)
- Helpers tab: manual “Sync core sources from Cleep repository” (`sync_core_sources` / cleep-cli coreget) with overwrite warning
- Draft wiki page for Pico firmwares (`docs/wiki-raspberry-pi-pico.md`) to paste on [Cleep wiki — Raspberry Pi Pico](https://github.com/CleepDevice/cleep/wiki/Raspberry-pi-Pico)

### Fixed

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
