#!/usr/bin/env python
# -*- coding: utf-8 -*-

import os
import inspect
import json
from cleep.core import CleepModule
from cleep.libs.internals.console import Console, EndlessConsole
from cleep.exception import CommandError, MissingParameter, InvalidParameter


__all__ = ["Developer"]


class Developer(CleepModule):
    """
    Developer module: this module is only useful for developers.
    It installs remote Cleep development environment. You can find more information directly on cleepapp-developer github page

    Note:
        https://github.com/CleepDevice/cleepapp-developer/wiki
    """

    MODULE_AUTHOR = "Cleep"
    MODULE_VERSION = "3.3.1"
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
    DEFAULT_CONFIG = {"moduleindev": None}

    BUFFER_SIZE = 10

    PATH_MODULE_TESTS = "/root/cleep/modules/%(MODULE_NAME)s/tests/"
    PATH_MODULE_FRONTEND = "/root/cleep/modules/%(MODULE_NAME)s/frontend/"

    CLI = "/usr/local/bin/cleep-cli"
    CLI_SYNC_MODULE_CMD = CLI + " modsync --module=%s"
    CLI_WATCHSVC_CMD = CLI + " watchsvc %s"
    CLI_COREGET_CMD = CLI + " coreget"
    # Developer workspace root (cleep-cli REPO_DIR). Created once; Desktop sync owns it after.
    REPO_DIR = "/root/cleep-dev"
    CLI_TESTS_CMD = '%s modtests --module "%s" --coverage'
    # coverage no-ctracer noise (warning line + source line re-logged by cleep-cli)
    COVERAGE_CTRACER_NOISE_MARKERS = (
        "no-ctracer",
        "Couldn't import C tracer",
    )
    CLI_TESTS_COV_CMD = '%s modtestscov --module "%s" --missing'
    CLI_NEW_APPLICATION_CMD = '%s modcreate --module "%s"'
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
    CLI_BUILD_APP_CMD = '%s modbuild --module "%s"'
    CLI_PICO_SDK_INFO_CMD = "%s pico sdk info --json"
    CLI_PICO_SDK_INSTALL_CMD = "%s pico sdk install"
    CLI_PICO_SDK_UPDATE_CMD = "%s pico sdk update"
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
        self.__tests_task = None
        self.__tests_buffer = []
        self.__docs_task = None
        self.__docs_buffer = []
        self.__firmware_task = None
        self.__firmware_buffer = []
        self.__module_in_dev = None
        self.__rw_enabled_during_configure = False

        # events
        self.tests_output_event = self._get_event("developer.tests.output")
        self.docs_output_event = self._get_event("developer.docs.output")
        self.firmware_output_event = self._get_event("developer.firmware.output")
        self.frontend_restart_event = self._get_event("developer.frontend.restart")
        self.sync_started_event = self._get_event("developer.sync.started")
        self.sync_done_event = self._get_event("developer.sync.done")
        self.sync_failed_event = self._get_event("developer.sync.failed")

    def _configure(self):
        """
        Configure module
        """
        self.__module_in_dev = self._get_config_field("moduleindev")
        self.logger.debug("Module in development: %s", self.__module_in_dev)

        # Remount RW only when configure must write (first device create).
        # Usual reboot with moduleindev: defer remount to _on_start to keep
        # the join barrier short (~remount cost).
        need_device = self._get_device_count() == 0
        if self.__module_in_dev and need_device:
            self.logger.info(
                'Module "%s" is in development, disable RO feature',
                self.__module_in_dev,
            )
            self.cleep_filesystem.enable_write(root=True, boot=True)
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
        for (device_uuid, device) in devices.items():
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
            self.cleep_filesystem.enable_write(root=True, boot=True)
        # Belt-and-suspenders if configure raced, then durable watch.
        self.__enable_dev_frontend_nocache(restart_ui=False)
        self.__uninstall_legacy_remotedev()
        self.__ensure_core_repo()
        self.__ensure_watch_service()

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
            resp = self.send_command(
                "set_rpc_cache_control", "inventory", {"cache_enabled": False}
            )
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
        active = "".join(status.get("stdout") or []).strip()
        if active != "active":
            self.logger.error(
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
        console.command("python3 -m pip uninstall -y remotedev")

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
            msg = self.__cli_failure_message(
                res, "Failed to sync core sources from the Cleep repository"
            )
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
            self.logger.info(
                "Starting cleep-watch via cleep-cli (skip catch-up)"
            )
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

    def select_application_for_development(self, module_name):
        """
        Select application for development. It save in config the module, and enable debug.
        It also disables debug on previous module in debug if any.

        Args:
            module_name (string): module to enable development on, None to disable development mode
        """
        self.__last_application_build = None

        # disable debug on old module
        old_module = self._get_config_field("moduleindev")
        if old_module:
            self.__set_module_debug(old_module, False)

        # save new module in dev
        self._set_config_field("moduleindev", module_name)

        # enable or disable dev mode
        if module_name:
            self.__set_module_debug(module_name, True)
            self.logger.info(
                'Application "%s" is in development, disable RO feature', module_name
            )
            self.cleep_filesystem.enable_write(root=True, boot=True)
        else:
            self.logger.info("No application in development, enable RO feature")
            self.cleep_filesystem.disable_write(root=True, boot=True)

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
        with_firmware=False,
    ):
        """
        Create new application skel

        Args:
            module_name (string): module name
            base_class (string): core base class
            category (string): market category
            tags (list): optional MODULE_TAGS
            with_firmware (bool): scaffold firmwares/<module>/ UF2 sources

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

        self.__stop_watch_service()

        cmd = self.CLI_NEW_APPLICATION_CMD % (self.CLI, module_name)
        cmd += ' --base-class "%s" --category "%s"' % (base_class, category)
        for tag in tags or []:
            tag = str(tag).strip()
            if tag:
                cmd += ' --tag "%s"' % tag.replace('"', "")
        if with_firmware:
            cmd += " --firmware"
        self.logger.debug("Create app cmd: %s", cmd)

        try:
            console = Console()
            res = console.command(cmd, 30.0)
            self.logger.info(
                "Create app cmd result: %s %s", res["stdout"], res["stderr"]
            )
            if res["returncode"] != 0:
                msg = self.__cli_failure_message(
                    res, 'Failed to create application "%s"' % module_name
                )
                self.logger.error("Create app failed: modcreate: %s", msg)
                raise CommandError(msg)

            # sync new app content
            sync_res = console.command(self.CLI_SYNC_MODULE_CMD % module_name)
            if sync_res["returncode"] != 0:
                msg = self.__cli_failure_message(
                    sync_res, 'Failed to sync application "%s"' % module_name
                )
                self.logger.error("Create app failed: modsync: %s", msg)
                raise CommandError(msg)

            # register application via update (owns install lifecycle)
            resp = self.send_command(
                "register_local_module",
                "update",
                {"module_name": module_name},
            )
            if resp.error:
                msg = resp.message or (
                    'Failed to register application "%s"' % module_name
                )
                self.logger.error("Create app failed: register: %s", msg)
                raise CommandError(msg)

        except CommandError:
            raise
        except Exception as error:
            raise CommandError(
                str(error) or "Error during application creation."
            ) from error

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
        Execute cleep-cli check specified by command

        Args:
            command (str): cli command to execute
            error_message (str): error message to throw if error occured
            timeout (float): timeout value

        Returns:
            dict: command output
        """
        console = Console()
        res = console.command(command, timeout)
        self.logger.debug(
            'Cli command "%s" output: %s | %s', command, res["stdout"], res["stderr"]
        )
        if res["returncode"] != 0:
            self.logger.error('Command "%s" failed: %s', command, res)
            raise CommandError(error_message)

        try:
            valid_json = filter(Developer.valid_json, res["stdout"])
            return json.loads("".join(valid_json))
        except Exception as error:
            self.logger.exception('Error parsing command "%s" output', command)
            raise CommandError(
                "Error parsing check result. Check Cleep logs"
            ) from error

    @staticmethod
    def __import_firmware_manifest():
        """
        Import firmware_manifest helpers (lazy for older Cleep cores).

        Returns:
            tuple: (FirmwareManifestError, scan_firmware_sources, firmwares_uf2_readiness)
        """
        from cleep.libs.internals.firmware_manifest import (
            FirmwareManifestError,
            firmwares_uf2_readiness,
            scan_firmware_sources,
        )

        return FirmwareManifestError, scan_firmware_sources, firmwares_uf2_readiness

    def __check_firmwares(self, module_name):
        """
        Validate optional ``firmwares/<slug>/`` sources and UF2 build freshness.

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
            (
                FirmwareManifestError,
                scan_firmware_sources,
                firmwares_uf2_readiness,
            ) = self.__import_firmware_manifest()
        except ImportError:
            out["errors"].append(
                "Unable to import cleep.libs.internals.firmware_manifest "
                "(is Cleep core available?)"
            )
            out["uf2_ready"] = False
            out["uf2_blocking"] = ["firmware_manifest unavailable"]
            return out

        try:
            sources = scan_firmware_sources(firmwares_path)
            readiness = firmwares_uf2_readiness(firmwares_path)
        except FirmwareManifestError as error:
            out["errors"].append(str(error))
            out["uf2_ready"] = False
            out["uf2_blocking"] = [str(error)]
            return out

        out["count"] = len(sources)
        out["uf2_ready"] = readiness.get("uf2_ready", True)
        out["uf2_blocking"] = readiness.get("uf2_blocking") or []
        out["items"] = readiness.get("items") or []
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
        if out["uf2_blocking"]:
            out["warnings"].extend(
                ["UF2 build required: %s" % msg for msg in out["uf2_blocking"]]
            )
        return out

    def check_application(self, module_name):
        """
        Check application content

        Args:
            module_name (string): module name

        Returns:
            dict: check results for backend/frontend/scripts/tests/changelog/
                breaking_changes/firmwares
        """
        # check parameters
        if module_name is None or len(module_name) == 0:
            raise MissingParameter('Parameter "module_name" is missing')
        module_path = os.path.join(
            self.cleep_path, "modules", module_name, module_name + ".py"
        )
        if not os.path.exists(module_path):
            raise InvalidParameter(f'Module "{module_name}" does not exist')

        # execute checks
        backend_result = self.__cli_check(
            self.CLI_CHECK_BACKEND_CMD % (self.CLI, module_name),
            "Backend source code check failed",
        )
        frontend_result = self.__cli_check(
            self.CLI_CHECK_FRONTEND_CMD % (self.CLI, module_name),
            "Frontend source code check failed",
        )
        scripts_result = self.__cli_check(
            self.CLI_CHECK_SCRIPTS_CMD % (self.CLI, module_name),
            "Scripts check failed",
        )
        tests_result = self.__cli_check(
            self.CLI_CHECK_TESTS_CMD % (self.CLI, module_name),
            "Tests check failed",
        )
        changelog_result = self.__cli_check(
            self.CLI_CHECK_CHANGELOG_CMD % (self.CLI, module_name),
            "Changelog check failed",
        )
        # Breaking-changes CLI exits 1 when issues exist — still parse JSON.
        breaking_changes_result = self.detect_breaking_changes(module_name)
        firmwares_result = self.__check_firmwares(module_name)

        return {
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
            "firmwares": firmwares_result,
        }

    def build_application(self, module_name):
        """
        Build application archive (zip format)
        Archive is not protected by password

        Args:
            module_name (string): module name

        Raises:
            Exception: if build failed
        """
        cmd = self.CLI_BUILD_APP_CMD % (self.CLI, module_name)
        self.logger.debug("Build app cmd: %s", cmd)

        console = Console()
        res = console.command(cmd, 60.0)
        self.logger.info("Build app result: %s | %s", res["stdout"], res["stderr"])
        if res["returncode"] != 0:
            raise CommandError("Error building application. Check Cleep logs.")

        try:
            self.__last_application_build = json.loads(res["stdout"][0])
        except Exception as error:
            self.logger.exception('Error parsing app build command "%s" output', cmd)
            raise CommandError(
                "Error building application. Check Cleep logs."
            ) from error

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
            raise CommandError("Please build application first")

        return {
            "filepath": self.__last_application_build["package"],
            "filename": os.path.basename(self.__last_application_build["package"]),
        }

    def __tests_callback(self, stdout, stderr):
        """
        Tests cli outputs

        Args:
            stdout (list): stdout message
            stderr (list): stderr message
        """
        message = (stdout if stdout is not None else "") + (
            stderr if stderr is not None else ""
        )
        if self.__is_coverage_ctracer_noise(message):
            self.logger.debug("Drop coverage C-tracer noise: %s", message)
            return
        self.logger.debug('Receive tests cmd message: "%s"', message)
        self.__tests_buffer.append(message)
        # send every 10 lines to prevent bus from dropping messages
        if len(self.__tests_buffer) % self.BUFFER_SIZE == 0:
            self.tests_output_event.send(
                params={"messages": self.__tests_buffer[: self.BUFFER_SIZE]},
                to="rpc",
                render=False,
            )
            del self.__tests_buffer[: self.BUFFER_SIZE]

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
        self.tests_output_event.send(
            params={"messages": self.__tests_buffer[: self.BUFFER_SIZE]},
            to="rpc",
            render=False,
        )
        del self.__tests_buffer[: self.BUFFER_SIZE]
        self.__tests_task = None

        if return_code == 0:
            self.tests_output_event.send(
                params={"messages": "===== Done ====="}, to="rpc", render=False
            )
        else:
            self.tests_output_event.send(
                params={
                    "messages": f"===== Tests execution crashes (return code: {return_code}) ====="
                },
                to="rpc",
                render=False,
            )

    def launch_tests(self, module_name):
        """
        Launch unit tests

        Args:
            module_name (string): module name
        """
        if self.__tests_task:
            raise CommandError("Tests are already running")

        cmd = self.CLI_TESTS_CMD % (self.CLI, module_name)
        self.logger.debug("Test cmd: %s", cmd)
        self.__tests_task = EndlessConsole(
            cmd, self.__tests_callback, self.__tests_end_callback
        )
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
        self.__tests_task = EndlessConsole(
            cmd, self.__tests_callback, self.__tests_end_callback
        )
        self.__tests_task.start()

    def __docs_callback(self, stdout, stderr):
        """
        Docs cli outputs

        Args:
            stdout (list): stdout message
            stderr (list): stderr message
        """
        message = (stdout if stdout is not None else "") + (
            stderr if stderr is not None else ""
        )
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
        self.__docs_task = EndlessConsole(
            cmd, self.__docs_callback, self.__docs_end_callback
        )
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
        res = console.command(cmd)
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
        doc = console.command(cmd)
        self.logger.debug("Doc cmd %s response: %s", cmd, doc)
        doc_output = "".join(filter(Developer.valid_json, doc["stdout"]))
        if doc["returncode"] != 0:
            self.logger.error("Unable to generate doc: %s", doc_output)
            raise CommandError("Unable to generate doc")

        cmd = self.CLI_CHECK_DOC_CMD % (self.CLI, module_name)
        check = console.command(cmd)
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
            raise CommandError(
                "Error parsing breaking changes result. Check Cleep logs"
            ) from error

        return {
            "errors": breaking_json.get("errors") or [],
            "warnings": breaking_json.get("warnings") or [],
            "breaking_changes": breaking["returncode"] != 0,
        }

    def __firmware_callback(self, stdout, stderr):
        message = (stdout if stdout is not None else "") + (
            stderr if stderr is not None else ""
        )
        self.__firmware_buffer.append(message)
        if len(self.__firmware_buffer) % self.BUFFER_SIZE == 0:
            self.firmware_output_event.send(
                params={"messages": self.__firmware_buffer[: self.BUFFER_SIZE]},
                to="rpc",
                render=False,
            )
            del self.__firmware_buffer[: self.BUFFER_SIZE]

    def __firmware_end_callback(self, return_code, killed):
        self.logger.info(
            'Firmware command terminated with return code "%s" (killed=%s)',
            return_code,
            killed,
        )
        if self.__firmware_buffer:
            self.firmware_output_event.send(
                params={"messages": self.__firmware_buffer[: self.BUFFER_SIZE]},
                to="rpc",
                render=False,
            )
            del self.__firmware_buffer[: self.BUFFER_SIZE]
        if killed:
            self.firmware_output_event.send(
                params={"messages": "Firmware command was killed"},
                to="rpc",
                render=False,
            )
        elif return_code != 0:
            self.firmware_output_event.send(
                params={
                    "messages": "Firmware command failed (code %s)" % return_code
                },
                to="rpc",
                render=False,
            )
        else:
            self.firmware_output_event.send(
                params={"messages": "Firmware command completed successfully"},
                to="rpc",
                render=False,
            )
        self.__firmware_task = None

    def __start_firmware_task(self, cmd, started_message):
        if self.__firmware_task:
            raise CommandError("A firmware command is already running")
        self.__firmware_buffer = []
        self.logger.debug("Firmware cmd: %s", cmd)
        self.__firmware_task = EndlessConsole(
            cmd, self.__firmware_callback, self.__firmware_end_callback
        )
        self.__firmware_task.start()
        self.firmware_output_event.send(
            params={"messages": started_message},
            to="rpc",
            render=False,
        )

    def pico_sdk_info(self):
        """
        Return Pico SDK install metadata (cleep-cli pico sdk info).

        Returns:
            dict: SDK info
        """
        console = Console()
        cmd = self.CLI_PICO_SDK_INFO_CMD % self.CLI
        result = console.command(cmd, 30.0)
        if result.get("killed") or result.get("returncode") != 0:
            raise CommandError(
                "Unable to read Pico SDK info: %s"
                % ("\n".join(result.get("stderr") or []) or "cli error")
            )
        raw = "".join(filter(Developer.valid_json, result.get("stdout") or []))
        try:
            return json.loads(raw)
        except Exception as error:
            raise CommandError("Invalid Pico SDK info JSON") from error

    def pico_sdk_install(self):
        """Install Pico SDK (streamed console output)."""
        self.__start_firmware_task(
            self.CLI_PICO_SDK_INSTALL_CMD % self.CLI,
            "Installing Pico SDK. Please wait...",
        )
        return {"started": True}

    def pico_sdk_update(self):
        """Update Pico SDK (streamed console output)."""
        self.__start_firmware_task(
            self.CLI_PICO_SDK_UPDATE_CMD % self.CLI,
            "Updating Pico SDK. Please wait...",
        )
        return {"started": True}

    def pico_sdk_uninstall(self):
        """
        Uninstall Pico SDK.

        Returns:
            dict: SDK info after uninstall
        """
        console = Console()
        cmd = self.CLI_PICO_SDK_UNINSTALL_CMD % self.CLI
        result = console.command(cmd, 60.0)
        if result.get("killed") or result.get("returncode") != 0:
            raise CommandError(
                "Unable to uninstall Pico SDK: %s"
                % ("\n".join(result.get("stderr") or []) or "cli error")
            )
        raw = "".join(filter(Developer.valid_json, result.get("stdout") or []))
        try:
            return json.loads(raw) if raw else {"installed": False}
        except Exception as error:
            raise CommandError("Invalid Pico SDK uninstall JSON") from error

    def pico_firmware_status(self, module_name):
        """
        Return UF2 build status for module firmwares.

        Args:
            module_name (str): module name

        Returns:
            dict: status payload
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
        raw = "".join(filter(Developer.valid_json, result.get("stdout") or []))
        try:
            return json.loads(raw)
        except Exception as error:
            raise CommandError("Invalid pico status JSON") from error

    def pico_firmware_build(self, module_name, firmware=None):
        """
        Build UF2 firmwares for a module (streamed console output).

        Args:
            module_name (str): module name
            firmware (str): optional firmware slug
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
