#!/usr/bin/env python
# -*- coding: utf-8 -*-

import inspect
import json
import os
import re
import time
from threading import Timer

from cleep.core import CleepModule
from cleep.exception import CommandError, InvalidParameter, MissingParameter
from cleep.libs.internals.console import Console, EndlessConsole

__all__ = ["Developer"]


class Developer(CleepModule):
    """
    Developer module: this module is only useful for developers.
    It installs remote Cleep development environment. You can find more information directly on cleepapp-developer github page

    Note:
        https://github.com/CleepDevice/cleepapp-developer/wiki
    """

    MODULE_AUTHOR = "Cleep"
    MODULE_VERSION = "4.0.0"
    MODULE_DEPS = []
    MODULE_DESCRIPTION = "Helps you to develop Cleep applications."
    MODULE_LONGDESCRIPTION = "Developer module helps you to develop on Cleep installing \
        and preconfiguring sync tools. It also provides a full page that helps you to \
        check and build your own application.<br/>This module will provide the official way to \
        publish your module on Cleep market.<br/><br/>Lot of resources are available \
        on developer module wiki, have a look and start enjoying Cleep!"
    MODULE_TAGS = [
        "developer",
        "python",
        "cleepos",
        "module",
        "angularjs",
        "cleep",
        "cli",
        "test",
        "documentation",
        "pico",
        "firmware",
    ]
    MODULE_CATEGORY = "APPLICATION"
    MODULE_COUNTRY = None
    MODULE_URLINFO = "https://github.com/CleepDevice/cleepapp-developer"
    MODULE_URLHELP = "https://github.com/CleepDevice/cleepapp-developer/wiki"
    MODULE_URLSITE = None
    MODULE_URLBUGS = "https://github.com/CleepDevice/cleepapp-developer/issues"

    MODULE_CONFIG_FILE = "developer.conf"
    DEFAULT_CONFIG = {
        "moduleindev": None,
        # Last known Pico SDK snapshot (None when not installed).
        "picosdk": None,
        # Mirror of PICO_SDK_VERSION for the UI (kept in sync on configure).
        "picosdkversion": "2.1.1",
        # Last successful modbuild.
        # {module, package, sha256, quality, confidence, sources_mtime}
        "lastbuild": None,
        # Last Analyze report for the module in development.
        # {module, data, sources_mtime}
        "lastcheck": None,
    }

    # Batch console lines before RPC fan-out (queue max is 100 per client).
    BUFFER_SIZE = 40
    # Also flush firmware console on a timer so the UI stays responsive without
    # one-event-per-line storms.
    FIRMWARE_FLUSH_INTERVAL_S = 0.5
    # Same for tests console (pytest can be quiet for long stretches between lines).
    TESTS_FLUSH_INTERVAL_S = 0.5
    # cleep-cli pico sdk install/update step markers (stdout)
    PICO_STEP_RE = re.compile(r"^CLEEP_PICO_STEP:(\d+)/(\d+):([^:]+):(.*)$")
    # cleep-cli modbuild step markers (stdout) — require cleepcli>=1.50.22
    BUILD_STEP_RE = re.compile(r"^CLEEP_BUILD_STEP:(\d+)/(\d+):([^:]+):(.*)$")
    # Ignore generated/cache dirs when comparing source mtimes to a built zip.
    _SOURCE_MTIME_SKIP_DIRS = frozenset(
        {
            ".git",
            "__pycache__",
            ".build",
            ".dist",
            "node_modules",
            ".pytest_cache",
            ".tox",
            ".mypy_cache",
            "htmlcov",
        }
    )
    _SOURCE_MTIME_SKEW_S = 1.0

    # Drop git/apt percent redraws that survived quiet CLI flags (and other tools).
    CONSOLE_NOISE_RE = re.compile(
        r"(?:"
        r"Receiving objects:\s*\d+%|"
        r"Resolving deltas:\s*\d+%|"
        r"Counting objects:\s*\d+%|"
        r"Compressing objects:\s*\d+%|"
        r"Unpacking objects:\s*\d+%|"
        r"Remote:\s+Compressing objects:\s*\d+%|"
        r"Progress:\s*\d+"
        r")",
        re.IGNORECASE,
    )

    PATH_MODULE_TESTS = "/root/cleep/modules/%(MODULE_NAME)s/tests/"
    PATH_MODULE_FRONTEND = "/root/cleep/modules/%(MODULE_NAME)s/frontend/"

    CLI = "/usr/local/bin/cleep-cli"
    CLI_SYNC_MODULE_CMD = CLI + " modsync --module=%s"
    CLI_WATCHSVC_CMD = CLI + " watchsvc %s"
    CLI_COREGET_CMD = CLI + " coreget"
    # Developer workspace root (cleep-cli REPO_DIR). Created once; Desktop sync owns it after.
    REPO_DIR = "/root/cleep-dev"
    # No --coverage here: the release-gate modtestscov step prints the report once.
    CLI_TESTS_CMD = '%s modtests --module "%s"'
    CLI_TESTS_FUNCTIONAL_CMD = '%s modtests --module "%s" --functional'
    # Coverage score is 0–10 (70% => 7). Exit 2 from modtestscov means below gate.
    COVERAGE_RELEASE_THRESHOLD = 7
    CLI_TESTS_COV_THRESHOLD_CMD = '%s modtestscov --module "%s" --threshold %s'
    # coverage no-ctracer noise (warning line + source line re-logged by cleep-cli)
    COVERAGE_CTRACER_NOISE_MARKERS = (
        "no-ctracer",
        "Couldn't import C tracer",
    )
    CLI_TESTS_COV_CMD = '%s modtestscov --module "%s" --missing'
    APP_BASE_CLASSES = (
        "CleepModule",
        "CleepResources",
        "CleepRenderer",
        "CleepExternalBus",
        "CleepRemoteAccessModule",
    )
    APP_CATEGORIES = (
        "APPLICATION",
        "MOBILE",
        "DRIVER",
        "HOMEAUTOMATION",
        "MEDIA",
        "SERVICE",
        "HOBBY",
    )
    APP_FIRMWARE_KINDS = (
        "uf2",
        "micropython",
    )
    CLI_API_DOC_CMD = '%s modapidoc --module "%s" --preview'
    CLI_API_DOC_ZIP_PATH_CMD = '%s modapidocpath --module "%s"'
    CLI_DOC_CMD = '%s moddoc --module "%s"'
    CLI_CHECK_BACKEND_CMD = '%s modcheckbackend --module "%s" --json'
    CLI_CHECK_FRONTEND_CMD = '%s modcheckfrontend --module "%s" --json'
    CLI_CHECK_SCRIPTS_CMD = '%s modcheckscripts --module "%s" --json'
    CLI_CHECK_TESTS_CMD = '%s modchecktests --module "%s" --json'
    CLI_CHECK_CODE_CMD = '%s modcheckcode --module "%s" --threshold 7 --json'
    CLI_CHECK_CHANGELOG_CMD = '%s modcheckchangelog --module "%s" --json'
    CLI_CHECK_DOC_CMD = '%s modcheckdoc --module "%s" --json'
    CLI_CHECK_BREAKING_CHANGES_CMD = '%s modcheckbreakingchanges --module "%s" --json'
    CLI_CHECK_PRAGMA_CMD = '%s modcheckpragma --module "%s" --json'
    CLI_CHECK_FILESYSTEM_CMD = '%s modcheckfilesystem --module "%s" --json'
    CLI_BUILD_APP_CMD = '%s modbuild --module "%s"'
    # Pico SDK git tag/ref pinned by this developer release (not master).
    # Bump via a new cleepapp-developer publication after validating on CleepOs.
    PICO_SDK_VERSION = "2.1.1"
    CLI_PICO_SDK_INFO_CMD = "%s pico sdk info --json"
    CLI_PICO_SDK_INSTALL_CMD = '%s pico sdk install --version "%s"'
    CLI_PICO_SDK_UPDATE_CMD = '%s pico sdk update --version "%s"'
    CLI_PICO_SDK_UNINSTALL_CMD = "%s pico sdk uninstall --json"
    CLI_PICO_STATUS_CMD = '%s pico status --module "%s" --json'
    CLI_PICO_BUILD_CMD = '%s pico build --module "%s"'
    CLI_PICO_BUILD_SLUG_CMD = '%s pico build --module "%s" --firmware "%s"'
    MODULES_SRC = "/root/cleep-dev/modules"

    def __init__(self, bootstrap, debug_enabled):
        """
        Constructor

        Args:
            bootstrap (dict): bootstrap objects
            debug_enabled (bool): flag to set debug level to logger
        """
        CleepModule.__init__(self, bootstrap, debug_enabled)

        # members
        self.__developer_uuid = None
        self.cleep_path = os.path.dirname(inspect.getfile(CleepModule))
        self.__last_application_build = None
        self.__build_module_name = None
        self.__build_task = None
        self.__build_stdout = []
        self.__build_stderr = []
        self.__build_percent = 0
        self.__tests_task = None
        self.__tests_buffer = []
        self.__tests_last_flush = 0.0
        self.__tests_flush_timer = None
        self.__docs_task = None
        self.__docs_buffer = []
        self.__firmware_task = None
        self.__firmware_task_kind = None
        self.__firmware_buffer = []
        self.__firmware_last_flush = 0.0
        self.__pico_progress_terminal = False
        self.__module_in_dev = None
        # Own one enable_write/disable_write pair for development RO remount.
        # Re-selecting apps must not bump the filesystem write refcount.
        self.__rw_enabled_for_dev = False
        self.__rw_enabled_during_configure = False

        # events
        self.tests_output_event = self._get_event("developer.tests.output")
        self.docs_output_event = self._get_event("developer.docs.output")
        self.firmware_output_event = self._get_event("developer.firmware.output")
        self.frontend_restart_event = self._get_event("developer.frontend.restart")
        self.sync_started_event = self._get_event("developer.sync.started")
        self.sync_done_event = self._get_event("developer.sync.done")
        self.sync_failed_event = self._get_event("developer.sync.failed")
        self.check_progress_event = self._get_event("developer.check.progress")
        self.build_progress_event = self._get_event("developer.build.progress")
        self.pico_progress_event = self._get_event("developer.pico.progress")
        # Same bus event as Update after install — CleepDesktop listens for it.
        self.module_firmware_event = self._get_event("update.module.firmware")
        self.publish_request_event = self._get_event("developer.publish.request")

    def _configure(self):
        """
        Configure module
        """
        self.__module_in_dev = self._get_config_field("moduleindev")
        self.logger.debug("Module in development: %s", self.__module_in_dev)
        # Keep UI pin in sync with this developer release.
        if self._get_config_field("picosdkversion") != self.PICO_SDK_VERSION:
            self._set_config_field("picosdkversion", self.PICO_SDK_VERSION)

        # Remount RW only when configure must write (first device create).
        # Usual reboot with moduleindev: defer remount to _on_start to keep
        # the join barrier short (~remount cost).
        need_device = self._get_device_count() == 0
        if self.__module_in_dev and need_device:
            self.logger.info(
                'Module "%s" is in development, disable RO feature',
                self.__module_in_dev,
            )
            self.__enable_dev_write()
            self.__rw_enabled_during_configure = True

        # add dummy device
        self.logger.debug("device_count=%d", self._get_device_count())
        if need_device:
            self.logger.debug("Add default devices")
            developer = {"type": "developer", "name": "Developer"}
            self._add_device(developer)

        # store device uuids for events
        devices = self.get_module_devices()
        self.logger.debug("devices: %s", devices)
        for device_uuid, device in devices.items():
            if device["type"] == "developer":
                self.__developer_uuid = device_uuid

        # Earliest possible: before HTTP serves the SPA, so the first paint
        # after boot never gets max-age=3600 core JS.
        self.__enable_dev_frontend_nocache(restart_ui=False)

    def _on_start(self):
        """
        Module starts
        """
        if self.__module_in_dev and not self.__rw_enabled_during_configure:
            self.logger.info(
                'Module "%s" is in development, disable RO feature',
                self.__module_in_dev,
            )
            self.__enable_dev_write()
        # Belt-and-suspenders if configure raced, then durable watch.
        self.__enable_dev_frontend_nocache(restart_ui=False)
        self.__uninstall_legacy_remotedev()
        self.__ensure_core_repo()
        self.__ensure_watch_service()
        self.__restore_last_application_build()

    def on_event(self, event):
        """
        Tear down durable watcher before developer uninstall removes cleep-cli.
        """
        if event.get("event") != "update.module.uninstall":
            return
        params = event.get("params") or {}
        if params.get("module") != "developer":
            return
        # STATUS_PROCESSING == 1 (update.install.Install)
        if params.get("status") != 1:
            return
        self.__teardown_watch_service()

    def __enable_dev_frontend_nocache(self, restart_ui=False):
        """
        Disable RPC static cache + mint asset bust (perfect local→Pi DX).

        Args:
            restart_ui (bool): when True, ask the browser to hard-reload
        """
        try:
            from cleep import rpcserver

            rpcserver.set_cache_control(False)
            self.logger.info(
                "Frontend static cache disabled (developer mode, bust=%s)",
                rpcserver.asset_cache_bust,
            )
        except Exception:
            self.logger.exception("Unable to disable frontend static cache")
            # Fallback via bus once inventory is reachable
            resp = self.send_command("set_rpc_cache_control", "inventory", {"cache_enabled": False})
            if not resp or resp.error:
                self.logger.error(
                    "Unable to disable frontend static cache via inventory: %s",
                    getattr(resp, "message", resp),
                )

        if restart_ui:
            self.frontend_restart_event.send(to="rpc")

    def _on_stop(self):
        """
        Custom stop: stop running CLI tasks.

        Do not stop cleep-watch.service here: it must survive Cleep restarts so
        Desktop writes during a backend restart are still applied.
        """
        if self.__tests_task:
            self.__tests_task.stop()
        if self.__docs_task:
            self.__docs_task.stop()
        if self.__build_task:
            self.__build_task.stop()

    def __watchsvc(self, action, timeout=60.0, extra_args=""):
        """
        Run ``cleep-cli watchsvc <action>`` (CLI owns the systemd unit).

        Args:
            action (str): watchsvc action (install, start, stop, ...)
            timeout (float): command timeout
            extra_args (str): optional flags appended after the action
                (e.g. ``--skip-catchup``)

        Returns:
            dict: Console.command result
        """
        console = Console()
        cmd = self.CLI_WATCHSVC_CMD % action
        if extra_args:
            cmd = "%s %s" % (cmd, extra_args.strip())
        self.logger.debug("watchsvc cmd: %s", cmd)
        return console.command(cmd, timeout)

    def __ensure_watch_service(self):
        """
        Ensure the durable watcher is installed and running via cleep-cli.

        Do not pkill ``cleep-cli watch`` here: that pattern matches the durable
        unit ExecStart and SIGKILLs it every Cleep boot (systemd Restart=always
        → catch-up → restart Cleep forever).
        """
        self.logger.info("Ensuring cleep-watch service via cleep-cli watchsvc")
        # install only (no --restart-if-active): CLI restarts watch when the unit
        # changed or the on-disk cleep-cli binary is newer than the running process.
        # Forced bounce on every Cleep boot would catch-up → restart Cleep forever.
        install = self.__watchsvc("install")
        if install.get("returncode", 1) != 0:
            self.logger.error(
                "cleep-cli watchsvc install failed: %s %s",
                install.get("stdout"),
                install.get("stderr"),
            )
        enable = self.__watchsvc("enable")
        if enable.get("returncode", 1) != 0:
            self.logger.error(
                "cleep-cli watchsvc enable failed: %s %s",
                enable.get("stdout"),
                enable.get("stderr"),
            )
            return
        status = self.__watchsvc("status", timeout=10.0)
        # Prefer stdout (cleepcli>=1.50.23). Older CLI logged status via logging.info → stderr.
        active = "".join(status.get("stdout") or []).strip()
        if active != "active":
            for line in status.get("stderr") or []:
                text = str(line).strip()
                if text in (
                    "active",
                    "inactive",
                    "failed",
                    "activating",
                    "deactivating",
                    "not-installed",
                    "unknown",
                ):
                    active = text
                    break
        if active != "active":
            self.logger.warning(
                "cleep-watch is not active after enable (status=%s)",
                active or status,
            )

    def __teardown_watch_service(self):
        """
        Remove durable watcher before cleep-cli is uninstalled with the app.
        """
        self.logger.info("Tearing down cleep-watch via cleep-cli watchsvc uninstall")
        self.__watchsvc("uninstall")
        self.__kill_legacy_watchers()

    def __uninstall_legacy_remotedev(self):
        """
        Drop the old remotedev package if still present (replaced by cleep-cli).
        """
        console = Console()
        console.command(
            ["python3", "-m", "pip", "uninstall", "-y", "remotedev"],
            timeout=60.0,
        )

    def __ensure_core_repo(self):
        """
        First-boot only: clone the Cleep workspace if missing.

        Does not pull/update an existing ``/root/cleep-dev`` — Desktop (or a
        manual Helpers sync) owns that tree after the first clone. Running
        ``coreget`` every start would overwrite local sources and desync the
        device from the developer workstation.
        """
        if os.path.isdir(self.REPO_DIR):
            self.logger.debug(
                "Cleep workspace already present at %s; skip coreget",
                self.REPO_DIR,
            )
            return
        try:
            self.sync_core_sources()
        except CommandError as error:
            self.logger.warning("%s", error)

    def sync_core_sources(self):
        """
        Clone or pull official Cleep core into ``/root/cleep-dev`` then coresync.

        Warning: ``cleep-cli coreget`` pulls the remote and syncs into execution
        folders — local edits under the workspace can be overwritten.

        Returns:
            bool: True on success

        Raises:
            CommandError: if cleep-cli coreget failed
        """
        console = Console()
        self.logger.info("Syncing core sources via cleep-cli coreget")
        res = console.command(self.CLI_COREGET_CMD, timeout=300.0)
        if res.get("returncode", 1) != 0:
            msg = self.__cli_failure_message(res, "Failed to sync core sources from the Cleep repository")
            self.logger.error("coreget failed: %s", msg)
            raise CommandError(msg)
        return True

    def __stop_watch_service(self):
        """
        Temporarily stop the watch unit (e.g. during app skeleton creation).
        """
        self.logger.info("Stopping cleep-watch via cleep-cli")
        self.__watchsvc("stop")

    def __start_watch_service(self, skip_catchup=False):
        """
        Start the watch unit.

        Args:
            skip_catchup (bool): when True, resume inotify without catch-up
                sync/restart (create-app already ran ``modsync``; keep the
                create dialog visible until the user restarts Cleep manually).
                Default False: catch-up runs on ExecStart.
        """
        if skip_catchup:
            self.logger.info("Starting cleep-watch via cleep-cli (skip catch-up)")
            start = self.__watchsvc("start", extra_args="--skip-catchup")
        else:
            self.logger.info("Starting cleep-watch via cleep-cli")
            start = self.__watchsvc("start")
        if start.get("returncode", 1) != 0:
            self.logger.error(
                "cleep-cli watchsvc start failed: %s %s",
                start.get("stdout"),
                start.get("stderr"),
            )

    def __kill_legacy_watchers(self):
        """
        Kill old developer-module child watchers (pre systemd unit).

        Only safe after the durable unit is uninstalled: otherwise
        ``pkill -f "cleep-cli watch"`` matches ExecStart and SIGKILLs
        cleep-watch.service.
        """
        console = Console()
        console.command('/usr/bin/pkill -9 -f "cleep-cli watch"')

    def __is_coverage_ctracer_noise(self, message):
        """
        True for coverage's missing C-tracer warning (and its source line echo).
        """
        if not message:
            return False
        text = message if isinstance(message, str) else str(message)
        return any(marker in text for marker in self.COVERAGE_CTRACER_NOISE_MARKERS)

    def get_module_devices(self):
        """
        Return module devices
        """
        devices = super().get_module_devices()
        data = {}
        self.__developer_uuid = list(devices.keys())[0]
        devices[self.__developer_uuid].update(data)

        return devices

    def restart_frontend(self):
        """
        Send event to restart frontend
        """
        self.logger.debug("Sending restart event to frontend")
        self.frontend_restart_event.send(to="rpc")

    def notify_sync_started(self):
        """
        Tell the UI a source sync is starting (cleep-cli watch).
        """
        self.logger.debug("Sending sync started event to frontend")
        self.sync_started_event.send(to="rpc")

    def notify_sync_done(self):
        """
        Tell the UI a source sync finished without restarting Cleep.
        """
        self.logger.debug("Sending sync done event to frontend")
        self.sync_done_event.send(to="rpc")

    def notify_sync_failed(self):
        """
        Tell the UI a source sync failed.
        """
        self.logger.debug("Sending sync failed event to frontend")
        self.sync_failed_event.send(to="rpc")

    def __enable_dev_write(self):
        """Enable root+boot write once for the current development session."""
        if self.__rw_enabled_for_dev:
            return
        self.cleep_filesystem.enable_write(root=True, boot=True)
        self.__rw_enabled_for_dev = True

    def __disable_dev_write(self):
        """Disable root+boot write if this module enabled it."""
        if not self.__rw_enabled_for_dev:
            return
        self.cleep_filesystem.disable_write(root=True, boot=True)
        self.__rw_enabled_for_dev = False

    def __module_sources_newest_mtime(self, module_name):
        """
        Newest mtime under ``MODULES_SRC/<module>`` (freshness check).

        Desktop ``rsync -a`` preserves source mtimes, so an unchanged tree keeps
        the snapshot taken at Analyze/Build. Cache/build dirs are skipped.

        Returns:
            float|None: newest mtime, or None if the tree is missing/empty
        """
        root = os.path.join(self.MODULES_SRC, module_name)
        if not os.path.isdir(root):
            return None
        newest = 0.0
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [name for name in dirnames if name not in self._SOURCE_MTIME_SKIP_DIRS]
            for filename in filenames:
                if filename.endswith(".pyc") or filename == ".coverage":
                    continue
                path = os.path.join(dirpath, filename)
                try:
                    newest = max(newest, os.path.getmtime(path))
                except OSError:
                    continue
        return newest or None

    def __sources_unchanged_since(self, module_name, stored_mtime, fallback_mtime=None):
        """
        True when module sources are not newer than the stored snapshot.

        Args:
            module_name (str): module under ``MODULES_SRC``
            stored_mtime (float|None): mtime saved at Analyze/Build
            fallback_mtime (float|None): zip mtime when snapshot is missing
        """
        newest = self.__module_sources_newest_mtime(module_name)
        if newest is None:
            return True
        reference = stored_mtime if stored_mtime is not None else fallback_mtime
        if reference is None:
            return True
        try:
            reference = float(reference)
        except (TypeError, ValueError):
            return False
        return newest <= (reference + self._SOURCE_MTIME_SKEW_S)

    def __is_last_build_reusable(self, lastbuild, module_name=None):
        """
        True when ``lastbuild`` points at an existing zip for the module
        and sources have not been modified since that build.

        Args:
            lastbuild (dict|None): persisted build record
            module_name (str|None): require this module when set
        """
        if not isinstance(lastbuild, dict):
            return False
        module = lastbuild.get("module")
        package = lastbuild.get("package")
        if not module or not package:
            return False
        if module_name and module != module_name:
            return False
        if not os.path.isfile(package):
            return False
        zip_mtime = None
        try:
            zip_mtime = os.path.getmtime(package)
        except OSError:
            return False
        return self.__sources_unchanged_since(
            module,
            lastbuild.get("sources_mtime"),
            zip_mtime,
        )

    def __restore_last_application_build(self):
        """
        Reload ``__last_application_build`` from config when the zip still exists.

        Returns:
            bool: True when a package was restored
        """
        last = self._get_config_field("lastbuild")
        if self.__is_last_build_reusable(last, self.__module_in_dev):
            self.__last_application_build = {
                "package": last["package"],
                "sha256": last.get("sha256"),
                "quality": last.get("quality"),
                "confidence": last.get("confidence"),
            }
            self.logger.info(
                'Restored last package for "%s": %s',
                self.__module_in_dev,
                last["package"],
            )
            return True

        self.__last_application_build = None
        if not isinstance(last, dict):
            return False

        reason = "invalid lastbuild"
        if not self.__module_in_dev:
            reason = "no module in development"
        elif last.get("module") != self.__module_in_dev:
            reason = 'lastbuild module "%s" != moduleindev "%s"' % (
                last.get("module"),
                self.__module_in_dev,
            )
        elif not last.get("package"):
            reason = "missing package path"
        elif not os.path.isfile(last.get("package")):
            reason = 'package missing on disk: %s' % last.get("package")
        else:
            reason = "sources newer than last build"

        self.logger.warning("Unable to restore lastbuild (%s)", reason)
        if last.get("module") == self.__module_in_dev and (
            not last.get("package") or not os.path.isfile(last.get("package"))
        ):
            # Drop pointer only when the zip is gone; keep it when sources changed
            # so the UI can explain why a rebuild is required.
            self._set_config_field("lastbuild", None)
        return False

    def __last_build_is_stale(self, lastbuild, module_name=None):
        """
        True when a previous zip still exists but sources changed since the build.
        """
        if not isinstance(lastbuild, dict):
            return False
        module = lastbuild.get("module")
        package = lastbuild.get("package")
        if not module or not package:
            return False
        if module_name and module != module_name:
            return False
        if not os.path.isfile(package):
            return False
        return not self.__is_last_build_reusable(lastbuild, module_name)

    def get_module_config(self):
        """
        Return module config; only advertise ``lastbuild`` when a package is usable.

        Prefer in-memory build, then restore from conf+zip. Shape ``lastbuild``
        from memory so the UI always gets a consistent module/package pair.
        """
        # Lazy restore in case config is read before ``_on_start`` finished.
        if not self.__last_application_build:
            self.__restore_last_application_build()
        config = CleepModule.get_module_config(self)
        lastcheck = config.get("lastcheck")
        if not (
            isinstance(lastcheck, dict)
            and lastcheck.get("module")
            and lastcheck.get("module") == self.__module_in_dev
            and isinstance(lastcheck.get("data"), dict)
            and self.__sources_unchanged_since(
                self.__module_in_dev,
                lastcheck.get("sources_mtime"),
            )
        ):
            config["lastcheck"] = None
        if not self.__last_application_build:
            raw_lastbuild = config.get("lastbuild")
            config["lastbuild"] = None
            config["lastbuild_stale"] = self.__last_build_is_stale(
                raw_lastbuild,
                self.__module_in_dev,
            )
            return config
        last = config.get("lastbuild") if isinstance(config.get("lastbuild"), dict) else {}
        config["lastbuild"] = {
            "module": last.get("module") or self.__module_in_dev,
            "package": self.__last_application_build.get("package"),
            "sha256": self.__last_application_build.get("sha256"),
            "quality": self.__last_application_build.get("quality"),
            "confidence": self.__last_application_build.get("confidence"),
        }
        config["lastbuild_stale"] = False
        return config

    def __save_last_application_build(self, payload):
        """Persist successful modbuild result for post-restart Download/Publish."""
        module = self.__build_module_name or self.__module_in_dev
        package = (payload or {}).get("package")
        if not module or not package:
            return
        record = {
            "module": module,
            "package": package,
            "sha256": payload.get("sha256"),
            "quality": payload.get("quality"),
            "confidence": payload.get("confidence"),
            "sources_mtime": self.__module_sources_newest_mtime(module),
        }
        self.__last_application_build = {
            "package": record["package"],
            "sha256": record["sha256"],
            "quality": record["quality"],
            "confidence": record["confidence"],
        }
        self._set_config_field("lastbuild", record)

    def select_application_for_development(self, module_name):
        """
        Select application for development. It save in config the module, and enable debug.
        It also disables debug on previous module in debug if any.

        Args:
            module_name (string): module to enable development on, None to disable development mode
        """
        # disable debug on old module
        old_module = self._get_config_field("moduleindev")
        if old_module:
            self.__set_module_debug(old_module, False)

        # save new module in dev
        self._set_config_field("moduleindev", module_name)
        self.__module_in_dev = module_name

        # enable or disable dev mode (single RW remount ownership)
        if module_name:
            self.__set_module_debug(module_name, True)
            self.logger.info('Application "%s" is in development, disable RO feature', module_name)
            self.__enable_dev_write()
        else:
            self.logger.info("No application in development, enable RO feature")
            self.__disable_dev_write()

        # Reuse last zip for this module after Cleep restart when archive still exists.
        self.__restore_last_application_build()

    def __set_module_debug(self, module_name, debug):
        """
        Enable or disable debug on specified module

        Args:
            module_name (string): module name
            debug (bool): True to enable debug, False otherwise
        """
        try:
            if module_name == "developer":
                self.set_debug(debug)
            elif len(module_name) > 0:
                self.send_command(
                    "set_module_debug",
                    "system",
                    {"module": module_name, "debug": debug},
                )
        except Exception:
            # module may not exists anymore
            self.logger.exception("Unable to change debug status")

    def create_application(
        self,
        module_name,
        base_class="CleepModule",
        category="APPLICATION",
        tags=None,
        deps=None,
        description=None,
        long_description=None,
        url=None,
        firmware=None,
        with_firmware=False,
    ):
        """
        Create new application skel

        Args:
            module_name (str): module name
            base_class (str, optional): core base class. Defaults to CleepModule.
            category (str, optional): market category. Defaults to APPLICATION.
            tags (list, optional): MODULE_TAGS. Defaults to None::

                [
                    tag (str): market tag,
                    ...
                ]

            deps (list, optional): MODULE_DEPS (other Cleep apps). Defaults to None::

                [
                    module (str): dependency module name,
                    ...
                ]

            description (str, optional): MODULE_DESCRIPTION. Defaults to None.
            long_description (str, optional): MODULE_LONGDESCRIPTION. Defaults to None.
            url (str, optional): MODULE_URLSITE. Defaults to None.
            firmware (str, optional): firmware kind (``uf2`` or ``micropython``). Defaults to None.
            with_firmware (bool, optional): deprecated alias for ``firmware="uf2"``. Defaults to False.

        Raises:
            CommandError: if command failed
            InvalidParameter: if options are invalid
        """
        if not module_name:
            raise MissingParameter("Parameter module_name is missing")
        if base_class not in self.APP_BASE_CLASSES:
            raise InvalidParameter('Unsupported base_class "%s"' % base_class)
        category = (category or "APPLICATION").upper()
        if category not in self.APP_CATEGORIES:
            raise InvalidParameter('Unsupported category "%s"' % category)
        if firmware is None and with_firmware:
            firmware = "uf2"
        if firmware:
            firmware = str(firmware).strip().lower()
            if firmware not in self.APP_FIRMWARE_KINDS:
                raise InvalidParameter('Unsupported firmware "%s"' % firmware)

        self.__stop_watch_service()

        # Argv list (not a shell string) so user text cannot break quoting.
        cmd = [
            self.CLI,
            "modcreate",
            "--module",
            module_name,
            "--base-class",
            base_class,
            "--category",
            category,
        ]
        for tag in tags or []:
            tag = str(tag).strip()
            if tag:
                cmd.extend(["--tag", tag])
        seen_deps = set()
        for dep in deps or []:
            dep = re.sub(r"[^0-9a-zA-Z]+", "", str(dep)).lstrip("0123456789").lower()
            if dep and dep != module_name and dep not in seen_deps:
                seen_deps.add(dep)
                cmd.extend(["--dep", dep])
        description = str(description or "").strip()
        if description:
            cmd.extend(["--description", description])
        long_description = str(long_description or "").strip()
        if long_description:
            cmd.extend(["--long-description", long_description])
        url = str(url or "").strip()
        if url:
            cmd.extend(["--url", url])
        if firmware:
            cmd.extend(["--firmware", firmware])
        self.logger.debug("Create app cmd: %s", cmd)

        try:
            console = Console()
            res = console.command(cmd, 30.0)
            self.logger.info("Create app cmd result: %s %s", res["stdout"], res["stderr"])
            if res["returncode"] != 0:
                msg = self.__cli_failure_message(res, 'Failed to create application "%s"' % module_name)
                self.logger.error("Create app failed: modcreate: %s", msg)
                raise CommandError(msg)

            # sync new app content (rsync can exceed Console default 2s)
            sync_res = console.command(
                [self.CLI, "modsync", "--module=%s" % module_name],
                timeout=60.0,
            )
            if sync_res["returncode"] != 0:
                msg = self.__cli_failure_message(sync_res, 'Failed to sync application "%s"' % module_name)
                self.logger.error("Create app failed: modsync: %s", msg)
                raise CommandError(msg)

            # register application via update (owns install lifecycle)
            resp = self.send_command(
                "register_local_module",
                "update",
                {"module_name": module_name},
            )
            if resp.error:
                msg = resp.message or ('Failed to register application "%s"' % module_name)
                self.logger.error("Create app failed: register: %s", msg)
                raise CommandError(msg)

        except CommandError:
            raise
        except Exception as error:
            raise CommandError(str(error) or "Error during application creation.") from error

        finally:
            # Resume watcher without catch-up: modsync already applied files;
            # catch-up would restart Cleep and kill the create-app dialog.
            self.__start_watch_service(skip_catchup=True)

    @staticmethod
    def __cli_failure_message(result, fallback):
        """
        Build a user-facing message from cleep-cli console output.

        Prefers the last non-empty stdout/stderr line (progress lines come first,
        the real error last).

        Args:
            result (dict): Console.command result
            fallback (str): message when output is empty

        Returns:
            str: error message for the UI
        """

        def _lines(key):
            value = (result or {}).get(key)
            if isinstance(value, (list, tuple)):
                return [str(line).strip() for line in value if str(line).strip()]
            if value:
                return [str(value).strip()]
            return []

        stderr_lines = _lines("stderr")
        if stderr_lines:
            return stderr_lines[-1]
        stdout_lines = _lines("stdout")
        if stdout_lines:
            return stdout_lines[-1]
        return fallback

    @staticmethod
    def valid_json(string):
        """
        Return True if string seems to be valid json. Useful to filter command output

        Args:
            string (str): string to check

        Returns:
            bool: True if string seems to be valid json
        """
        return string.startswith(("{", "["))

    def __cli_check(self, command, error_message, timeout=15.0):
        """
        Execute cleep-cli check specified by command.

        Like detect_breaking_changes: always try to parse --json output even when
        the CLI exits non-zero (validation findings). Only raise when JSON is
        missing on a successful exit; on failure without JSON, return a synthetic
        errors list so Analyze can still show a partial report.

        Args:
            command (str): cli command to execute
            error_message (str): error message used when the CLI fails without JSON
            timeout (float): timeout value

        Returns:
            dict: command output
        """
        console = Console()
        res = console.command(command, timeout)
        self.logger.debug('Cli command "%s" output: %s | %s', command, res["stdout"], res["stderr"])

        try:
            valid_json = filter(Developer.valid_json, res["stdout"])
            parsed = json.loads("".join(valid_json))
            if not isinstance(parsed, dict):
                raise ValueError("CLI JSON output is not an object")
            if res["returncode"] != 0:
                self.logger.warning(
                    'Command "%s" exited %s with JSON payload (keeping report)',
                    command,
                    res["returncode"],
                )
            return parsed
        except Exception as error:
            if res["returncode"] != 0:
                self.logger.error('Command "%s" failed without JSON: %s', command, res)
                return {
                    "errors": [error_message],
                    "warnings": [],
                }
            self.logger.exception('Error parsing command "%s" output', command)
            raise CommandError("Error parsing check result. Check Cleep logs") from error

    def __emit_check_progress(self, step, label, index, total):
        """
        Notify UI of Analyze progress (developer.check.progress).

        Args:
            step (str): step id (backend, frontend, …, done)
            label (str): human-readable label for the progress bar
            index (int): 0-based step index (total when done)
            total (int): number of check steps
        """
        percent = 100 if total <= 0 else int(round(100.0 * index / total))
        if percent > 100:
            percent = 100
        self.check_progress_event.send(
            params={
                "step": step,
                "label": label,
                "index": index,
                "total": total,
                "percent": percent,
            },
            to="rpc",
            render=False,
        )

    @staticmethod
    def __import_firmware_manifest():
        """
        Import firmware_manifest helpers (lazy for older Cleep cores).

        Returns:
            dict: helpers keyed by name
        """
        from cleep.libs.internals.firmware_manifest import (
            AUTHOR_MANIFEST_NAME,
            BUILD_DIR,
            DIST_DIR,
            KIND_UF2,
            MANIFEST_EXT,
            UF2_STATUS_FRESH,
            UF2_STATUS_NA,
            ZIP_EXT,
            FirmwareManifestError,
            evaluate_uf2_build_status,
            load_author_manifest,
            validate_source_layout,
        )

        return {
            "AUTHOR_MANIFEST_NAME": AUTHOR_MANIFEST_NAME,
            "BUILD_DIR": BUILD_DIR,
            "DIST_DIR": DIST_DIR,
            "KIND_UF2": KIND_UF2,
            "MANIFEST_EXT": MANIFEST_EXT,
            "UF2_STATUS_FRESH": UF2_STATUS_FRESH,
            "UF2_STATUS_NA": UF2_STATUS_NA,
            "ZIP_EXT": ZIP_EXT,
            "FirmwareManifestError": FirmwareManifestError,
            "evaluate_uf2_build_status": evaluate_uf2_build_status,
            "load_author_manifest": load_author_manifest,
            "validate_source_layout": validate_source_layout,
        }

    def __check_firmwares(self, module_name):
        """
        Validate optional ``firmwares/<slug>/`` content and UF2 build freshness.

        Checks author ``firmware.manifest``, source layout (CMake + C/C++ for uf2,
        ``files/*.py`` for micropython), ``app`` matching the module name, and
        UF2 freshness. Collects every slug error instead of stopping at the first.

        Returns:
            dict: errors, warnings, files, count, uf2_ready, uf2_blocking, items
        """
        firmwares_path = os.path.join(self.MODULES_SRC, module_name, "firmwares")
        out = {
            "errors": [],
            "warnings": [],
            "files": [],
            "count": 0,
            "uf2_ready": True,
            "uf2_blocking": [],
            "items": [],
        }
        if not os.path.isdir(firmwares_path):
            return out

        try:
            fw = self.__import_firmware_manifest()
        except ImportError:
            out["errors"].append("Unable to import cleep.libs.internals.firmware_manifest " "(is Cleep core available?)")
            out["uf2_ready"] = False
            out["uf2_blocking"] = ["firmware_manifest unavailable"]
            return out

        FirmwareManifestError = fw["FirmwareManifestError"]
        author_manifest_name = fw["AUTHOR_MANIFEST_NAME"]
        build_dir = fw["BUILD_DIR"]
        dist_dir = fw["DIST_DIR"]
        manifest_ext = fw["MANIFEST_EXT"]
        zip_ext = fw["ZIP_EXT"]
        kind_uf2 = fw["KIND_UF2"]
        status_fresh = fw["UF2_STATUS_FRESH"]
        status_na = fw["UF2_STATUS_NA"]
        load_author_manifest = fw["load_author_manifest"]
        validate_source_layout = fw["validate_source_layout"]
        evaluate_uf2_build_status = fw["evaluate_uf2_build_status"]

        slug_re = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
        sources = []
        for entry in sorted(os.listdir(firmwares_path)):
            source_dir = os.path.join(firmwares_path, entry)
            if not os.path.isdir(source_dir):
                if entry.endswith(zip_ext) or entry.endswith(manifest_ext):
                    continue
                if entry in (".gitkeep", dist_dir, build_dir):
                    continue
                out["errors"].append('Unexpected file in firmwares/: "%s" ' "(use one folder per firmware)" % entry)
                continue
            if entry.startswith(".") or entry in (dist_dir, build_dir):
                continue

            slug_prefix = 'Firmware "%s": ' % entry
            if not slug_re.match(entry):
                out["errors"].append(slug_prefix + "invalid folder name (use lowercase [a-z][a-z0-9_]*)")
                continue

            manifest_path = os.path.join(source_dir, author_manifest_name)
            try:
                data = load_author_manifest(manifest_path)
                validate_source_layout(source_dir, data["kind"])
            except FirmwareManifestError as error:
                out["errors"].append(slug_prefix + str(error))
                continue

            manifest_app = (data.get("app") or "").strip()
            if manifest_app and manifest_app != module_name:
                out["errors"].append(slug_prefix + 'manifest app "%s" must match module name "%s"' % (manifest_app, module_name))
                continue

            sources.append(
                {
                    "slug": entry,
                    "source_dir": source_dir,
                    "manifest_path": manifest_path,
                    "data": data,
                }
            )

        out["count"] = len(sources)
        out["files"] = [
            {
                "id": source.get("slug"),
                "slug": source.get("slug"),
                "manifest": source.get("manifest_path"),
                "version": (source.get("data") or {}).get("version"),
                "kind": (source.get("data") or {}).get("kind"),
            }
            for source in sources
        ]

        # Freshness only on valid sources (avoid re-scan that aborts on a bad sibling)
        items = []
        blocking = []
        for source in sources:
            data = source["data"]
            kind = data.get("kind")
            targets = list(data.get("targets") or [])
            board = targets[0] if targets else None
            if kind != kind_uf2:
                items.append(
                    {
                        "slug": source["slug"],
                        "kind": kind,
                        "status": status_na,
                        "message": "No UF2 compile required",
                        "version": data.get("version"),
                        "targets": targets,
                        "board": board,
                    }
                )
                continue
            status = evaluate_uf2_build_status(source["source_dir"], data)
            items.append(
                {
                    "slug": source["slug"],
                    "kind": kind,
                    "status": status["status"],
                    "message": status["message"],
                    "version": status["version"],
                    "targets": targets,
                    "board": board,
                }
            )
            if status["status"] != status_fresh:
                blocking.append("%s: %s" % (source["slug"], status["message"]))

        out["items"] = items
        out["uf2_blocking"] = blocking
        out["uf2_ready"] = len(blocking) == 0 and not out["errors"]
        if blocking:
            out["warnings"].extend(["UF2 build required: %s" % msg for msg in blocking])
        return out

    def __enrich_changelog_gate(self, changelog_result, backend_result):
        """
        Turn Unreleased / version mismatch into changelog errors for the report.

        Args:
            changelog_result (dict): modcheckchangelog JSON (mutated)
            backend_result (dict): modcheckbackend JSON
        """
        if not isinstance(changelog_result, dict):
            return
        errors = list(changelog_result.get("errors") or [])
        warnings = list(changelog_result.get("warnings") or [])
        backend_version = (backend_result.get("metadata") or {}).get("version")
        changelog_version = changelog_result.get("version")

        if changelog_result.get("unreleased"):
            errors.append("Changelog top section is still Unreleased — publish a versioned " "entry before build")
        if not changelog_version:
            errors.append("Could not read a version from the changelog top section " "(expected keep-a-changelog ## [x.y.z])")
        elif not backend_version:
            errors.append("Could not read MODULE_VERSION from the backend check")
        elif changelog_version != backend_version:
            errors.append('Changelog version "%s" does not match MODULE_VERSION "%s"' % (changelog_version, backend_version))

        changelog_result["errors"] = errors
        changelog_result["warnings"] = warnings

    def check_application(self, module_name):
        """
        Check application content

        Args:
            module_name (str): module name

        Returns:
            dict: check results for backend/frontend/scripts/tests/changelog/
            breaking_changes/pragma/filesystem/firmwares
        """
        # check parameters
        if module_name is None or len(module_name) == 0:
            raise MissingParameter('Parameter "module_name" is missing')
        module_path = os.path.join(self.cleep_path, "modules", module_name, module_name + ".py")
        if not os.path.exists(module_path):
            raise InvalidParameter(f'Module "{module_name}" does not exist')

        steps = (
            ("backend", "Checking backend…"),
            ("frontend", "Checking frontend…"),
            ("scripts", "Checking scripts…"),
            ("tests", "Checking tests layout…"),
            ("changelog", "Checking changelog…"),
            ("breaking_changes", "Detecting breaking changes…"),
            ("pragma", "Checking pragma: no cover budget…"),
            ("filesystem", "Checking unmanaged filesystem writes…"),
            ("firmwares", "Checking firmwares…"),
        )
        total = len(steps)

        self.__emit_check_progress(steps[0][0], steps[0][1], 0, total)
        backend_result = self.__cli_check(
            self.CLI_CHECK_BACKEND_CMD % (self.CLI, module_name),
            "Backend source code check failed — run: cleep-cli modcheckbackend --module " f'"{module_name}"',
        )

        self.__emit_check_progress(steps[1][0], steps[1][1], 1, total)
        frontend_result = self.__cli_check(
            self.CLI_CHECK_FRONTEND_CMD % (self.CLI, module_name),
            "Frontend source code check failed — run: cleep-cli modcheckfrontend --module " f'"{module_name}"',
        )

        self.__emit_check_progress(steps[2][0], steps[2][1], 2, total)
        scripts_result = self.__cli_check(
            self.CLI_CHECK_SCRIPTS_CMD % (self.CLI, module_name),
            "Scripts check failed — run: cleep-cli modcheckscripts --module " f'"{module_name}"',
        )

        self.__emit_check_progress(steps[3][0], steps[3][1], 3, total)
        tests_result = self.__cli_check(
            self.CLI_CHECK_TESTS_CMD % (self.CLI, module_name),
            "Tests layout check failed — run: cleep-cli modchecktests --module " f'"{module_name}"',
        )

        self.__emit_check_progress(steps[4][0], steps[4][1], 4, total)
        changelog_result = self.__cli_check(
            self.CLI_CHECK_CHANGELOG_CMD % (self.CLI, module_name),
            "Changelog check failed — run: cleep-cli modcheckchangelog --module " f'"{module_name}"',
        )

        self.__emit_check_progress(steps[5][0], steps[5][1], 5, total)
        # Breaking-changes CLI exits 1 when issues exist — still parse JSON.
        breaking_changes_result = self.detect_breaking_changes(module_name)

        self.__emit_check_progress(steps[6][0], steps[6][1], 6, total)
        pragma_result = self.__cli_check(
            self.CLI_CHECK_PRAGMA_CMD % (self.CLI, module_name),
            "Pragma budget check failed — run: cleep-cli modcheckpragma --module "
            f'"{module_name}" (max 1 "# pragma: no cover" per 150 source lines)',
        )

        self.__emit_check_progress(steps[7][0], steps[7][1], 7, total)
        filesystem_result = self.__cli_check(
            self.CLI_CHECK_FILESYSTEM_CMD % (self.CLI, module_name),
            "Filesystem check failed — run: cleep-cli modcheckfilesystem --module "
            f'"{module_name}" (use self.cleep_filesystem for writes under APP_*)',
        )

        self.__emit_check_progress(steps[8][0], steps[8][1], 8, total)
        firmwares_result = self.__check_firmwares(module_name)

        self.__enrich_changelog_gate(changelog_result, backend_result)
        self.__emit_check_progress("done", "Analysis complete", total, total)

        result = {
            "backend": backend_result,
            "frontend": frontend_result,
            "scripts": scripts_result,
            "tests": tests_result,
            "changelog": changelog_result,
            "breaking_changes": {
                "errors": breaking_changes_result.get("errors") or [],
                "warnings": breaking_changes_result.get("warnings") or [],
                "breaking_changes": breaking_changes_result.get("breaking_changes", False),
            },
            "pragma": {
                "errors": pragma_result.get("errors") or [],
                "warnings": pragma_result.get("warnings") or [],
            },
            "filesystem": {
                "errors": filesystem_result.get("errors") or [],
                "warnings": filesystem_result.get("warnings") or [],
            },
            "firmwares": firmwares_result,
        }
        self._set_config_field(
            "lastcheck",
            {
                "module": module_name,
                "data": result,
                "sources_mtime": self.__module_sources_newest_mtime(module_name),
            },
        )
        return result

    def __emit_build_progress(
        self,
        step,
        label,
        percent,
        done=False,
        success=False,
        cancelled=False,
        error=None,
        module=None,
        package=None,
    ):
        """
        Notify UI of application package build progress (developer.build.progress).
        """
        if percent < 0:
            percent = 0
        if percent > 100:
            percent = 100
        self.__build_percent = percent
        self.build_progress_event.send(
            params={
                "step": step,
                "label": label,
                "percent": percent,
                "done": done,
                "success": success,
                "cancelled": cancelled,
                "error": error,
                "module": module,
                "package": package,
            },
            to="rpc",
            render=False,
        )

    def __build_callback(self, stdout, stderr):
        """
        Capture modbuild stdout/stderr and refresh progress from CLEEP_BUILD_STEP.

        EndlessConsole delivers one string line per stream (or None), not a list.
        Step markers and ``=== [i/n] … ===`` headers stay out of the JSON buckets.
        """
        saw_step = False
        fallback_label = None
        for stream, bucket in ((stdout, self.__build_stdout), (stderr, self.__build_stderr)):
            if not stream:
                continue
            text = stream if isinstance(stream, str) else str(stream)
            lines = text.splitlines() or [text]
            for line in lines:
                stripped = line.strip()
                if not stripped:
                    continue
                match = self.BUILD_STEP_RE.match(stripped)
                if match:
                    index = int(match.group(1))
                    total = int(match.group(2))
                    step_id = match.group(3)
                    label = match.group(4).strip()
                    if step_id == "done" or total <= 0:
                        percent = 95 if step_id == "done" else 0
                    else:
                        # Index is 1-based "current step"; show progress into that step.
                        percent = int(round(100.0 * max(index - 1, 0) / total))
                        percent = min(95, max(5, percent))
                    self.__emit_build_progress(step_id, label, percent)
                    saw_step = True
                    continue
                if stripped.startswith("=== [") and stripped.endswith(" ==="):
                    continue
                bucket.append(stripped)
                fallback_label = stripped
        if not saw_step and fallback_label:
            # Older cleep-cli without BUILD_STEP markers: heuristic bump.
            percent = min(90, max(15, self.__build_percent + 5))
            label = fallback_label
            if len(label) > 120:
                label = label[:117] + "…"
            self.__emit_build_progress("running", label, percent)

    def __build_end_callback(self, return_code, killed):
        """
        Handle modbuild termination (success, failure, or cancel).
        """
        self.logger.info(
            'Build command terminated with return code "%s" (killed=%s)',
            return_code,
            killed,
        )
        self.__build_task = None

        if killed:
            self.__emit_build_progress(
                "cancelled",
                "Build cancelled",
                0,
                done=True,
                cancelled=True,
            )
            return

        if return_code != 0:
            fake_res = {
                "returncode": return_code,
                "stdout": list(self.__build_stdout),
                "stderr": list(self.__build_stderr),
            }
            self.logger.error(
                "Build failed (code=%s). stdout=%s stderr=%s",
                return_code,
                self.__build_stdout,
                self.__build_stderr,
            )
            message = self.__cli_failure_message(
                fake_res,
                "Error building application. Check Cleep logs.",
            )
            self.__emit_build_progress(
                "failed",
                message,
                0,
                done=True,
                error=message,
            )
            return

        try:
            # modbuild prints a single JSON object on stdout
            payload = None
            for line in reversed(self.__build_stdout):
                try:
                    payload = json.loads(line)
                    break
                except Exception:
                    continue
            if payload is None:
                raise ValueError("No JSON package info in build stdout")
            self.__save_last_application_build(payload)
        except Exception:
            self.logger.exception("Error parsing app build stdout")
            message = self.__cli_failure_message(
                {
                    "returncode": return_code,
                    "stdout": list(self.__build_stdout),
                    "stderr": list(self.__build_stderr) or ["Invalid build JSON"],
                },
                "Error building application. Check Cleep logs.",
            )
            self.__emit_build_progress(
                "failed",
                message,
                0,
                done=True,
                error=message,
            )
            return

        self.__emit_build_progress(
            "done",
            "Application built successfully",
            100,
            done=True,
            success=True,
            module=(self.__build_module_name or self.__module_in_dev),
            package=(payload or {}).get("package"),
        )

    def build_application(self, module_name):
        """
        Start building the application archive (zip) asynchronously.

        Progress and completion are published on ``developer.build.progress``.
        Use :meth:`cancel_build` to stop a running build.

        Args:
            module_name (string): module name

        Returns:
            dict: ``{started (bool)}``

        Raises:
            CommandError: if a build is already running
        """
        if self.__build_task:
            raise CommandError("A build is already running")

        cmd = self.CLI_BUILD_APP_CMD % (self.CLI, module_name)
        self.logger.debug("Build app cmd: %s", cmd)

        # modbuild purges previous zips for this module — drop the restored pointer.
        self.__build_module_name = module_name
        self.__last_application_build = None
        self._set_config_field("lastbuild", None)

        self.__build_stdout = []
        self.__build_stderr = []
        self.__build_percent = 0
        self.__emit_build_progress("starting", "Starting build…", 5)
        self.__build_task = EndlessConsole(cmd, self.__build_callback, self.__build_end_callback)
        self.__build_task.start()
        return {"started": True}

    def cancel_build(self):
        """
        Cancel the running application build if any.

        Returns:
            dict: ``{cancelled (bool)}``
        """
        if not self.__build_task:
            raise CommandError("No build in progress")
        self.__emit_build_progress("cancelling", "Cancelling build…", self.__build_percent or 5)
        self.__build_task.kill()
        return {"cancelled": True}

    def download_application(self):
        """
        Download latest generated application package

        Returns:
            dict: archive infos::

                {
                    filepath (string): filepath
                    filename (string): filename
                }

        """
        self.logger.debug("Download application archive")
        if not self.__last_application_build:
            self.__restore_last_application_build()
        if not self.__last_application_build:
            raise CommandError("Please build application first")

        return {
            "filepath": self.__last_application_build["package"],
            "filename": os.path.basename(self.__last_application_build["package"]),
        }

    def publish_application(self, module_name, version=None):
        """
        Ask CleepDesktop to open the market publish flow for an application.

        Emits ``developer.publish.request`` (propagated). Desktop shows either
        a market confirm dialog (when a Cleep website API URL is configured) or
        an interest / Discord info dialog otherwise.

        Args:
            module_name (str): module name
            version (str, optional): version string (MODULE_VERSION). Defaults to None.

        Returns:
            dict: publish request acknowledgment::

                {
                    started (bool): True when the Desktop publish request was emitted,
                    module (str): module name,
                    version (str): version string (may be empty),
                }
        """
        if not module_name:
            raise MissingParameter('Parameter "module_name" is missing')

        version_str = version or ""
        if not version_str and self.__last_application_build:
            version_str = str(self.__last_application_build.get("version") or "")

        self.publish_request_event.send(params={"module": module_name, "version": version_str})
        self.logger.info(
            'Offered publish request for "%s" (%s) to CleepDesktop',
            module_name,
            version_str or "?",
        )
        return {"started": True, "module": module_name, "version": version_str}

    def __flush_tests_buffer(self):
        if not self.__tests_buffer:
            return
        self.tests_output_event.send(
            params={"messages": list(self.__tests_buffer)},
            to="rpc",
            render=False,
        )
        del self.__tests_buffer[:]
        self.__tests_last_flush = time.time()

    def __maybe_flush_tests_buffer(self, force=False):
        if not self.__tests_buffer:
            return
        due = (
            force
            or len(self.__tests_buffer) >= self.BUFFER_SIZE
            or (time.time() - self.__tests_last_flush >= self.TESTS_FLUSH_INTERVAL_S)
        )
        if due:
            self.__flush_tests_buffer()

    def __stop_tests_flush_timer(self):
        timer = self.__tests_flush_timer
        self.__tests_flush_timer = None
        if timer is not None:
            try:
                timer.cancel()
            except Exception:
                pass

    def __start_tests_flush_timer(self):
        self.__stop_tests_flush_timer()
        self.__tests_last_flush = time.time()

        def _tick():
            self.__tests_flush_timer = None
            if self.__tests_task is None:
                return
            self.__maybe_flush_tests_buffer()
            self.__tests_flush_timer = Timer(self.TESTS_FLUSH_INTERVAL_S, _tick)
            self.__tests_flush_timer.daemon = True
            self.__tests_flush_timer.start()

        self.__tests_flush_timer = Timer(self.TESTS_FLUSH_INTERVAL_S, _tick)
        self.__tests_flush_timer.daemon = True
        self.__tests_flush_timer.start()

    def __tests_callback(self, stdout, stderr):
        """
        Tests cli outputs

        Args:
            stdout (list): stdout message
            stderr (list): stderr message
        """
        # EndlessConsole may deliver one stdout and one stderr line in the same
        # tick — never concatenate (that glued phase banners into coverage rows).
        for message in (stdout, stderr):
            if not message:
                continue
            if self.__is_coverage_ctracer_noise(message):
                self.logger.debug("Drop coverage C-tracer noise: %s", message)
                continue
            self.logger.debug('Receive tests cmd message: "%s"', message)
            self.__tests_buffer.append(message)
        self.__maybe_flush_tests_buffer()

    def __tests_end_callback(self, return_code, killed):
        """
        Tests cli ended

        Args:
            return_code (int): command return code
            killed (bool): True if command killed
        """
        self.logger.info(
            'Tests command terminated with return code "%s" (killed=%s)',
            return_code,
            killed,
        )
        self.__stop_tests_flush_timer()
        self.__tests_task = None
        self.__flush_tests_buffer()

        if return_code == 0:
            self.tests_output_event.send(params={"messages": "===== Done ====="}, to="rpc", render=False)
        elif return_code == 2:
            # modtestscov exit 2: coverage below release threshold (not a hard crash)
            self.tests_output_event.send(
                params={
                    "messages": (
                        "===== Coverage below release threshold "
                        f"({int(self.COVERAGE_RELEASE_THRESHOLD * 10)}%) — "
                        "improve unit tests before publishing ====="
                    )
                },
                to="rpc",
                render=False,
            )
        else:
            self.tests_output_event.send(
                params={"messages": f"===== Tests execution crashes (return code: {return_code}) ====="},
                to="rpc",
                render=False,
            )

    def launch_tests(self, module_name, include_functional=False):
        """
        Launch unit tests, then coverage threshold check, optionally functional tests.

        Args:
            module_name (string): module name
            include_functional (bool): also run ``modtests --functional`` after unit tests
        """
        if self.__tests_task:
            raise CommandError("Tests are already running")

        unit_cmd = self.CLI_TESTS_CMD % (self.CLI, module_name)
        cov_cmd = self.CLI_TESTS_COV_THRESHOLD_CMD % (
            self.CLI,
            module_name,
            self.COVERAGE_RELEASE_THRESHOLD,
        )
        # Preserve exit 2 from coverage gate; continue to functional when requested.
        # shell: unit fail → exit its code; cov 1 → hard fail; cov 2 remembered; functional fail → exit its code.
        parts = [
            'echo "===== Phase: unit tests (Cleep test helpers + optional tests/requirements.txt) ====="',
            f"{unit_cmd} || exit $?",
            'echo "===== Phase: coverage release gate (>=70%) ====="',
            f"{cov_cmd}; cov_rc=$?",
            'if [ "$cov_rc" -eq 1 ]; then exit 1; fi',
        ]
        if include_functional:
            func_cmd = self.CLI_TESTS_FUNCTIONAL_CMD % (self.CLI, module_name)
            parts.extend(
                [
                    'echo "===== Phase: functional tests ====="',
                    f"{func_cmd} || exit $?",
                ]
            )
        parts.append('exit "${cov_rc:-0}"')
        # Merge stderr into stdout so phase echoes (stdout) and cleep-cli logs
        # (coverage table on stderr) stay in chronological order for EndlessConsole.
        cmd = "( " + " ; ".join(parts) + " ) 2>&1"
        self.logger.debug("Test cmd: %s", cmd)
        self.__tests_buffer = []
        self.__tests_task = EndlessConsole(cmd, self.__tests_callback, self.__tests_end_callback)
        self.__start_tests_flush_timer()
        self.__tests_task.start()
        self.tests_output_event.send(
            params={"messages": "Tests execution started. Please wait..."},
            to="rpc",
            render=False,
        )

    def get_last_coverage_report(self, module_name):
        """
        Return last coverage report

        Args:
            module_name (string): module name
        """
        if self.__tests_task:
            raise CommandError("Tests are running. Please wait end of it")

        cmd = self.CLI_TESTS_COV_CMD % (self.CLI, module_name)
        self.logger.debug("Test cov cmd: %s", cmd)
        self.__tests_buffer = []
        self.__tests_task = EndlessConsole(cmd, self.__tests_callback, self.__tests_end_callback)
        self.__start_tests_flush_timer()
        self.__tests_task.start()

    def __docs_callback(self, stdout, stderr):
        """
        Docs cli outputs

        Args:
            stdout (list): stdout message
            stderr (list): stderr message
        """
        message = (stdout if stdout is not None else "") + (stderr if stderr is not None else "")
        self.logger.debug('Receive docs cmd message: "%s"', message)
        self.__docs_buffer.append(message)
        # send every 10 lines to prevent bus from dropping messages
        if len(self.__docs_buffer) % self.BUFFER_SIZE == 0:
            self.logger.debug("Send docs output event")
            self.docs_output_event.send(
                params={"messages": self.__docs_buffer[: self.BUFFER_SIZE]},
                to="rpc",
                render=False,
            )
            del self.__docs_buffer[: self.BUFFER_SIZE]

    def __docs_end_callback(self, return_code, killed):
        """
        Docs cli ended

        Args:
            return_code (int): command return code
            killed (bool): True if command killed
        """
        self.logger.info(
            'Docs command terminated with return code "%s" (killed=%s)',
            return_code,
            killed,
        )
        self.docs_output_event.send(
            params={"messages": self.__docs_buffer[: self.BUFFER_SIZE]},
            to="rpc",
            render=False,
        )
        del self.__docs_buffer[: self.BUFFER_SIZE]
        self.__docs_task = None

    def generate_api_documentation(self, module_name):
        """
        Generate API documentation

        Args:
            module_name (string): module name
        """
        if self.__docs_task:
            raise CommandError("API doc generation is running. Please wait end of it")

        cmd = self.CLI_API_DOC_CMD % (self.CLI, module_name)
        self.logger.debug("Doc generation cmd: %s", cmd)
        self.__docs_task = EndlessConsole(cmd, self.__docs_callback, self.__docs_end_callback)
        self.__docs_task.start()
        self.docs_output_event.send(
            params={"messages": "API documentation generation started. Please wait..."},
            to="rpc",
            render=False,
        )

    def download_api_documentation(self, module_name):
        """
        Download API documentation (html as archive tar.gz)

        Args:
            module_name (string): module name

        Returns:
            dict: archive infos::

                {
                    data: filepath
                    filename: new filename
                }

        Raises:
            CommandError: command failed error

        """
        self.logger.info("Download API documentation html archive")

        cmd = self.CLI_API_DOC_ZIP_PATH_CMD % (self.CLI, module_name)
        self.logger.debug("Doc zip path cmd: %s", cmd)
        console = Console()
        res = console.command(cmd, timeout=15.0)
        if res["returncode"] != 0:
            raise CommandError("".join(res["stdout"]))

        zip_path = res["stdout"][0].split("=")[1]
        self.logger.debug('Module "%s" docs path "%s"', module_name, zip_path)
        return {"filepath": zip_path, "filename": os.path.basename(zip_path)}

    def generate_documentation(self, module_name):
        """
        Generate documentation of specified module

        Args:
            module_name (str): module name

        Returns:
            dict: documentation and check results::

                {
                    valid (bool): True if general documentation is valid, False otherwise
                    doc (dict): documentation output
                    check (dict): per-command check results (errors/warnings), not CLI envelope
                }

        """
        console = Console()

        cmd = self.CLI_DOC_CMD % (self.CLI, module_name)
        doc = console.command(cmd, timeout=60.0)
        self.logger.debug("Doc cmd %s response: %s", cmd, doc)
        doc_output = "".join(filter(Developer.valid_json, doc["stdout"]))
        if doc["returncode"] != 0:
            self.logger.error("Unable to generate doc: %s", doc_output)
            raise CommandError("Unable to generate doc")

        cmd = self.CLI_CHECK_DOC_CMD % (self.CLI, module_name)
        check = console.command(cmd, timeout=30.0)
        self.logger.debug("Check doc cmd %s response: %s", cmd, check)
        check_output = "".join(filter(Developer.valid_json, check["stdout"]))
        # modcheckdoc --json wraps results in {error, message, data}; UI expects data only
        check_json = json.loads(check_output)
        check_data = check_json.get("data") if isinstance(check_json, dict) else None
        if not isinstance(check_data, dict):
            check_data = check_json if isinstance(check_json, dict) else {}

        return {
            "valid": check["returncode"] == 0,
            "doc": json.loads(doc_output),
            "check": check_data,
        }

    def detect_breaking_changes(self, module_name):
        """
        Compute and return breaking changes

        Args:
            module_name (str): module name

        Returns:
            dict: breaking changes::

                {
                    errors (list): list of breaking changes,
                    warnings (list): list of warnings,
                    breaking_changes (bool): True if breaking changes detected,
                }

        """
        console = Console()

        cmd = self.CLI_CHECK_BREAKING_CHANGES_CMD % (self.CLI, module_name)
        breaking = console.command(cmd, 20.0)
        self.logger.debug("Breaking changes cmd %s response: %s", cmd, breaking)
        breaking_output = "".join(filter(Developer.valid_json, breaking["stdout"]))
        try:
            breaking_json = json.loads(breaking_output)
        except Exception as error:
            self.logger.exception("Error parsing breaking changes output")
            raise CommandError("Error parsing breaking changes result. Check Cleep logs") from error

        return {
            "errors": breaking_json.get("errors") or [],
            "warnings": breaking_json.get("warnings") or [],
            "breaking_changes": breaking["returncode"] != 0,
        }

    def __emit_pico_progress(self, step, label, index, total, done=False):
        """
        Notify UI of Pico SDK install/update progress (developer.pico.progress).

        Args:
            step (str): step id
            label (str): human-readable label
            index (int): 1-based step index (total when done)
            total (int): number of steps
            done (bool): True when finished successfully
        """
        if done:
            percent = 100
        elif total <= 0:
            percent = 0
        else:
            # Index is 1-based "current step"; show progress into that step.
            percent = int(round(100.0 * max(index - 1, 0) / total))
        if percent > 100:
            percent = 100
        # Avoid duplicate terminal events (CLI done marker + end callback).
        if done or step == "failed":
            if self.__pico_progress_terminal:
                return
            self.__pico_progress_terminal = True
        self.pico_progress_event.send(
            params={
                "step": step,
                "label": label,
                "index": index,
                "total": total,
                "percent": percent,
                "done": bool(done),
            },
            to="rpc",
            render=False,
        )

    @classmethod
    def __is_console_noise(cls, line):
        """True for git/apt percent redraw lines that should not hit the RPC bus."""
        text = (line or "").strip()
        if not text:
            return True
        return bool(cls.CONSOLE_NOISE_RE.search(text))

    def __flush_firmware_buffer(self):
        if not self.__firmware_buffer:
            return
        self.firmware_output_event.send(
            params={"messages": list(self.__firmware_buffer)},
            to="rpc",
            render=False,
        )
        del self.__firmware_buffer[:]
        self.__firmware_last_flush = time.time()

    def __maybe_flush_firmware_buffer(self, force=False):
        if not self.__firmware_buffer:
            return
        due = (
            force
            or len(self.__firmware_buffer) >= self.BUFFER_SIZE
            or (time.time() - self.__firmware_last_flush >= self.FIRMWARE_FLUSH_INTERVAL_S)
        )
        if due:
            self.__flush_firmware_buffer()

    def __firmware_callback(self, stdout, stderr):
        message = (stdout if stdout is not None else "") + (stderr if stderr is not None else "")
        # Split so step markers mid-chunk are still detected.
        lines = message.splitlines() or [message]
        console_lines = []
        flush_now = False
        for line in lines:
            match = self.PICO_STEP_RE.match(line.strip())
            if match:
                index = int(match.group(1))
                total = int(match.group(2))
                step_id = match.group(3)
                label = match.group(4).strip()
                done = step_id == "done"
                self.__emit_pico_progress(step_id, label, index, total, done=done)
                flush_now = True
                # Keep markers out of the console; human === headers remain.
                continue
            if self.__is_console_noise(line):
                continue
            console_lines.append(line)

        if console_lines:
            # Preserve trailing newline behavior for the viewer.
            self.__firmware_buffer.append("\n".join(console_lines))
        self.__maybe_flush_firmware_buffer(force=flush_now)

    def __firmware_end_callback(self, return_code, killed):
        self.logger.info(
            'Firmware command terminated with return code "%s" (killed=%s)',
            return_code,
            killed,
        )
        task_kind = self.__firmware_task_kind
        self.__flush_firmware_buffer()
        if killed:
            self.firmware_output_event.send(
                params={"messages": "Firmware command was killed"},
                to="rpc",
                render=False,
            )
            if task_kind == "pico_sdk":
                self.__emit_pico_progress("failed", "Interrupted", 0, 0, done=False)
        elif return_code != 0:
            self.firmware_output_event.send(
                params={"messages": "Firmware command failed (code %s)" % return_code},
                to="rpc",
                render=False,
            )
            if task_kind == "pico_sdk":
                self.__emit_pico_progress("failed", "Failed (code %s)" % return_code, 0, 0, done=False)
        else:
            self.firmware_output_event.send(
                params={"messages": "Firmware command completed successfully"},
                to="rpc",
                render=False,
            )
            if task_kind == "pico_sdk":
                # Ensure bar reaches 100% even if the CLI done marker was missed.
                self.__emit_pico_progress("done", "Complete", 1, 1, done=True)
                try:
                    self.__save_pico_sdk_status(self.__read_pico_sdk_info())
                except Exception:
                    self.logger.exception("Unable to persist Pico SDK status after install/update")
        self.__firmware_task = None
        self.__firmware_task_kind = None

    def __start_firmware_task(self, cmd, started_message, kind="firmware"):
        if self.__firmware_task:
            raise CommandError("A firmware command is already running")
        self.__firmware_buffer = []
        self.__firmware_last_flush = 0.0
        self.__pico_progress_terminal = False
        self.__firmware_task_kind = kind
        self.logger.debug("Firmware cmd: %s", cmd)
        self.__firmware_task = EndlessConsole(cmd, self.__firmware_callback, self.__firmware_end_callback)
        self.__firmware_task.start()
        self.firmware_output_event.send(
            params={"messages": started_message},
            to="rpc",
            render=False,
        )

    def __save_pico_sdk_status(self, info):
        """
        Persist last Pico SDK snapshot in module config.

        Stores ``None`` when the SDK is not installed so the UI can enable
        Install immediately without a Refresh round-trip.
        """
        if not isinstance(info, dict) or not info.get("installed"):
            self._set_config_field("picosdk", None)
            return None
        snapshot = {
            "installed": True,
            "path": info.get("path"),
            "revision": info.get("revision"),
            "version": info.get("version"),
            "requested_version": info.get("requested_version") or self.PICO_SDK_VERSION,
            "updated_at": info.get("updated_at"),
            "toolchain_ok": info.get("toolchain_ok"),
            "disk_free_bytes": info.get("disk_free_bytes"),
            "disk_required_bytes": info.get("disk_required_bytes"),
            "disk_ok": info.get("disk_ok"),
        }
        self._set_config_field("picosdk", snapshot)
        return snapshot

    def __read_pico_sdk_info(self):
        """Read live Pico SDK info from cleep-cli (raises CommandError)."""
        console = Console()
        cmd = self.CLI_PICO_SDK_INFO_CMD % self.CLI
        result = console.command(cmd, 30.0)
        if result.get("killed") or result.get("returncode") != 0:
            raise CommandError("Unable to read Pico SDK info: %s" % ("\n".join(result.get("stderr") or []) or "cli error"))
        return self.__parse_cli_json(result.get("stdout"), "Invalid Pico SDK info JSON")

    @staticmethod
    def __parse_cli_json(stdout_lines, error_message):
        """
        Parse JSON from cleep-cli stdout (one-line or pretty-printed).

        Args:
            stdout_lines (list|str): Console.command stdout
            error_message (str): CommandError message on failure

        Returns:
            dict|list: parsed JSON

        Raises:
            CommandError: if JSON cannot be parsed
        """
        if isinstance(stdout_lines, (list, tuple)):
            chunks = [str(line) for line in stdout_lines]
        elif stdout_lines:
            chunks = [str(stdout_lines)]
        else:
            chunks = []
        # Prefer a single line that looks like a full JSON value.
        for line in chunks:
            stripped = line.strip()
            if stripped.startswith(("{", "[")) and stripped.endswith(("}", "]")):
                try:
                    return json.loads(stripped)
                except Exception:
                    pass
        joined = "".join(chunks).strip()
        if not joined:
            raise CommandError(error_message)
        try:
            return json.loads(joined)
        except Exception as error:
            raise CommandError(error_message) from error

    def pico_sdk_info(self):
        """
        Return Pico SDK install metadata (cleep-cli pico sdk info).

        Also persists the snapshot in module config for the next UI load.

        Returns:
            dict: SDK info::

                {
                    installed (bool): True if Pico SDK is installed,
                    path (str): SDK install path,
                    revision (str): git revision,
                    version (str): reported SDK version,
                    requested_version (str): version requested at install,
                    pinned_version (str): version pinned by this developer app,
                    updated_at (str): last update timestamp,
                    toolchain_ok (bool): True if apt toolchain looks complete,
                    disk_free_bytes (int): free disk space in bytes,
                    disk_required_bytes (int): required disk space in bytes,
                    disk_ok (bool): True if free space is sufficient,
                }
        """
        info = self.__read_pico_sdk_info()
        if isinstance(info, dict):
            info["pinned_version"] = self.PICO_SDK_VERSION
        saved = self.__save_pico_sdk_status(info)
        if saved is not None:
            saved["pinned_version"] = self.PICO_SDK_VERSION
            return saved
        return info

    def pico_sdk_install(self):
        """Install Pico SDK at the pinned ref (streamed console + step progress)."""
        version = self.PICO_SDK_VERSION
        self.__emit_pico_progress(
            "starting",
            "Starting Pico SDK install (%s)…" % version,
            0,
            4,
            done=False,
        )
        self.__start_firmware_task(
            self.CLI_PICO_SDK_INSTALL_CMD % (self.CLI, version),
            "Installing Pico SDK %s (often 10+ minutes). Follow steps + console below…" % version,
            kind="pico_sdk",
        )
        return {"started": True, "version": version}

    def pico_sdk_update(self):
        """Update Pico SDK to the pinned ref (streamed console + step progress)."""
        version = self.PICO_SDK_VERSION
        self.__emit_pico_progress(
            "starting",
            "Starting Pico SDK update to %s…" % version,
            0,
            4,
            done=False,
        )
        self.__start_firmware_task(
            self.CLI_PICO_SDK_UPDATE_CMD % (self.CLI, version),
            "Updating Pico SDK to %s. Follow steps + console below…" % version,
            kind="pico_sdk",
        )
        return {"started": True, "version": version}

    def pico_sdk_uninstall(self):
        """
        Uninstall Pico SDK.

        Returns:
            dict: SDK info after uninstall::

                {
                    installed (bool): False after a successful uninstall,
                }
        """
        console = Console()
        cmd = self.CLI_PICO_SDK_UNINSTALL_CMD % self.CLI
        result = console.command(cmd, 60.0)
        if result.get("killed") or result.get("returncode") != 0:
            raise CommandError("Unable to uninstall Pico SDK: %s" % ("\n".join(result.get("stderr") or []) or "cli error"))
        try:
            info = self.__parse_cli_json(result.get("stdout"), "Invalid Pico SDK uninstall JSON")
        except CommandError:
            info = {"installed": False}
        self.__save_pico_sdk_status(info)
        return info if isinstance(info, dict) else {"installed": False}

    def pico_firmware_status(self, module_name):
        """
        Return UF2 build status for module firmwares.

        Args:
            module_name (str): module name

        Returns:
            dict: status payload::

                {
                    module (str): module name,
                    uf2_ready (bool): True when all UF2 firmwares are built,
                    uf2_blocking (list): blocking firmware slugs,
                    items (list): per-firmware status items,
                    count (int): firmware count,
                    cli_error (str): CLI error message when falling back locally,
                }
        """
        if not module_name:
            raise MissingParameter('Parameter "module_name" is missing')
        console = Console()
        cmd = self.CLI_PICO_STATUS_CMD % (self.CLI, module_name)
        result = console.command(cmd, 30.0)
        if result.get("killed") or result.get("returncode") != 0:
            # Fall back to in-process readiness when CLI is older / unavailable
            firmwares = self.__check_firmwares(module_name)
            return {
                "module": module_name,
                "uf2_ready": firmwares.get("uf2_ready", True),
                "uf2_blocking": firmwares.get("uf2_blocking") or [],
                "items": firmwares.get("items") or [],
                "count": firmwares.get("count", 0),
                "cli_error": "\n".join(result.get("stderr") or []) or None,
            }
        return self.__parse_cli_json(result.get("stdout"), "Invalid pico status JSON")

    def pico_firmware_build(self, module_name, firmware=None):
        """
        Build UF2 firmwares for a module (streamed console output).

        Args:
            module_name (str): module name
            firmware (str, optional): firmware slug under ``firmwares/``. Defaults to None.
        """
        if not module_name:
            raise MissingParameter('Parameter "module_name" is missing')
        if firmware:
            cmd = self.CLI_PICO_BUILD_SLUG_CMD % (self.CLI, module_name, firmware)
            started = 'Building firmware "%s". Please wait...' % firmware
        else:
            cmd = self.CLI_PICO_BUILD_CMD % (self.CLI, module_name)
            started = "Building all UF2 firmwares. Please wait..."
        self.__start_firmware_task(cmd, started)
        return {"started": True}

    def pico_firmware_flash(self, module_name, firmware):
        """
        Package one firmware and offer it to CleepDesktop for flashing.

        Builds zip+manifest under ``APP_FIRMWARE_ROOT/<module>/``, then emits
        ``update.module.firmware`` (propagated). Desktop downloads via
        ``/firmware/...`` and opens Flash Pico — the Pico must be plugged into
        the PC running CleepDesktop.

        Args:
            module_name (str): module name
            firmware (str): firmware folder slug under ``firmwares/``

        Returns:
            dict: published firmware descriptor::

                {
                    id (str): firmware package id,
                    hash (str): package hash,
                    name (str): display name,
                    app (str): module name,
                    version (str): firmware version,
                    firmware_version (str): firmware version alias,
                    kind (str): firmware kind (uf2/micropython/…),
                    date (str): build date,
                    targets (list): target board ids,
                    requires_bootsel (bool): True when BOOTSEL flash is required,
                    description (str): firmware description,
                    urls (dict): download urls for zip and manifest,
                }
        """
        if not module_name:
            raise MissingParameter('Parameter "module_name" is missing')
        if not firmware:
            raise MissingParameter('Parameter "firmware" is missing')

        source_dir = os.path.join(self.MODULES_SRC, module_name, "firmwares", firmware)
        if not os.path.isdir(source_dir):
            raise InvalidParameter('Firmware "%s" not found under firmwares/ for module "%s"' % (firmware, module_name))

        try:
            from cleep.libs.internals.firmware_manifest import (
                FirmwareManifestError,
                build_firmware_package,
            )
        except ImportError as error:
            raise CommandError("Unable to import firmware_manifest (is Cleep core available?)") from error

        output_dir = os.path.join(CleepModule.APP_FIRMWARE_ROOT, module_name)
        try:
            self.cleep_filesystem.mkdirs(output_dir)
            built = build_firmware_package(source_dir, output_dir)
        except FirmwareManifestError as error:
            raise CommandError(str(error)) from error
        except OSError as error:
            raise CommandError("Unable to publish firmware package: %s" % error) from error

        data = built.get("data") or {}
        firmware_id = built["id"]
        version = data.get("version")
        kind = data.get("kind") or "uf2"
        requires_bootsel = kind not in ("micropython", "micropython-app")
        descriptor = {
            "id": firmware_id,
            "hash": data["hash"],
            "name": data.get("name") or firmware,
            "app": data.get("app") or module_name,
            "version": version,
            "firmware_version": version,
            "kind": kind,
            "date": data.get("date"),
            "targets": data.get("targets") or [],
            "requires_bootsel": data.get("requires_bootsel", requires_bootsel),
            "description": data.get("description"),
            "urls": {
                "zip": "/firmware/%s/%s.zip" % (module_name, firmware_id),
                "manifest": "/firmware/%s/%s.manifest" % (module_name, firmware_id),
            },
        }

        self.module_firmware_event.send(params={"module": module_name, "firmwares": [descriptor]})
        self.logger.info(
            'Offered firmware "%s" (%s) to CleepDesktop for flash',
            firmware,
            firmware_id,
        )
        return descriptor
