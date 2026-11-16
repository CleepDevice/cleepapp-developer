import unittest
import logging
import time

from backend.developer import Developer
from backend.developerdocsoutputevent import DeveloperDocsOutputEvent
from backend.developertestsoutputevent import DeveloperTestsOutputEvent
from backend.developerfrontendrestartevent import DeveloperFrontendRestartEvent
from backend.developersyncstartedevent import DeveloperSyncStartedEvent
from backend.developersyncdoneevent import DeveloperSyncDoneEvent
from backend.developersyncfailedevent import DeveloperSyncFailedEvent
from cleep.exception import (
    InvalidParameter,
    MissingParameter,
    CommandError,
    Unauthorized,
)
from cleep.libs.tests import session
from cleep.libs.tests.common import get_log_level
from unittest.mock import Mock, DEFAULT, patch

LOG_LEVEL = get_log_level()


class TestDeveloper(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        with open("test.log", "a") as fd:
            fd.write("%s\n" % self.id())

    def tearDown(self):
        self.session.clean()

    def init(self, start_module=True, mock_on_start=True, mock_on_stop=True):
        self.module = self.session.setup(
            Developer, mock_on_start=mock_on_start, mock_on_stop=mock_on_stop
        )
        if start_module:
            self.session.start_module(self.module)

    def mock_get_config_field(self, mock_by_fields):
        if "devices" not in mock_by_fields:
            mock_by_fields["devices"] = {}

        def my_mock(field):
            logging.debug("Request _get_config_field(%s)" % field)
            if field in mock_by_fields:
                return mock_by_fields[field]
            return DEFAULT

        return my_mock

    def test_configure_moduleindev(self):
        """First configure with no device must remount RW before writing."""
        self.init(False)
        self.module._get_config_field = Mock(
            side_effect=self.mock_get_config_field({"moduleindev": "test"})
        )
        self.module._get_device_count = Mock(return_value=0)
        self.module._add_device = Mock()
        self.module.get_module_devices = Mock(
            return_value={"uuid": {"type": "developer"}}
        )

        self.session.start_module(self.module)

        self.module.cleep_filesystem.enable_write.assert_called_with(
            root=True, boot=True
        )
        self.assertTrue(self.module._Developer__rw_enabled_during_configure)

    def test_configure_moduleindev_defers_rw_when_device_exists(self):
        """Usual reboot: remount is deferred to _on_start (join barrier)."""
        self.init(False, mock_on_start=False)
        devices = {"1234567890": {"type": "developer"}}
        self.module._get_config_field = Mock(
            side_effect=self.mock_get_config_field(
                {"devices": devices, "moduleindev": "test"}
            )
        )
        self.module._get_device_count = Mock(return_value=1)
        self.module.get_module_devices = Mock(return_value=devices)
        self.module._Developer__ensure_watch_service = Mock()
        self.module._Developer__ensure_core_repo = Mock()
        self.module._Developer__uninstall_legacy_remotedev = Mock()
        self.module._Developer__enable_dev_frontend_nocache = Mock()
        self.module.cleep_filesystem.enable_write.reset_mock()

        self.module._configure()
        self.module.cleep_filesystem.enable_write.assert_not_called()
        self.module._Developer__enable_dev_frontend_nocache.assert_called()

        self.module._on_start()
        self.module.cleep_filesystem.enable_write.assert_called_with(
            root=True, boot=True
        )
        self.module._Developer__uninstall_legacy_remotedev.assert_called()
        self.module._Developer__ensure_core_repo.assert_called()
        self.module._Developer__ensure_watch_service.assert_called()

    def test_configure_add_device(self):
        self.init(False)
        devices = {
            "1234567890": {
                "type": "developer",
            }
        }
        self.module.get_module_devices = Mock(side_effect=[devices])
        self.module._get_config_field = Mock(
            side_effect=self.mock_get_config_field(
                {"devices": devices, "moduleindev": None}
            )
        )
        self.module._get_device_count = Mock(return_value=0)
        self.module._add_device = Mock()

        self.session.start_module(self.module)

        self.assertTrue(self.module._add_device.called)
        self.assertIsNotNone(self.module._Developer__developer_uuid)

    def test_configure_device_already_exists(self):
        self.init(False)
        devices = {
            "1234567890": {
                "type": "developer",
            }
        }
        self.module.get_module_devices = Mock(side_effect=[devices])
        self.module._get_config_field = Mock(
            side_effect=self.mock_get_config_field(
                {"devices": devices, "moduleindev": None}
            )
        )
        self.module._get_device_count = Mock(return_value=1)
        self.module._add_device = Mock()

        self.session.start_module(self.module)

        self.assertFalse(self.module._add_device.called)
        self.assertIsNotNone(self.module._Developer__developer_uuid)

    def test_on_start(self):
        self.init(False, mock_on_start=False)
        self.module._Developer__ensure_watch_service = Mock()
        self.module._Developer__ensure_core_repo = Mock()
        self.module._Developer__uninstall_legacy_remotedev = Mock()
        self.module._Developer__enable_dev_frontend_nocache = Mock()

        self.session.start_module(self.module)

        self.assertTrue(self.module._Developer__uninstall_legacy_remotedev.called)
        self.assertTrue(self.module._Developer__ensure_core_repo.called)
        self.assertTrue(self.module._Developer__ensure_watch_service.called)
        self.module._Developer__enable_dev_frontend_nocache.assert_called()

    @patch("cleep.rpcserver.set_cache_control")
    def test_enable_dev_frontend_nocache(self, set_cache_control_mock):
        self.init()
        self.module.frontend_restart_event = Mock()

        self.module._Developer__enable_dev_frontend_nocache(restart_ui=True)

        set_cache_control_mock.assert_called_with(False)
        self.module.frontend_restart_event.send.assert_called_with(to="rpc")

    def test_on_stop_keeps_watch_service(self):
        self.init(False, mock_on_start=False, mock_on_stop=False)
        self.module._Developer__tests_task = Mock()
        self.module._Developer__docs_task = Mock()
        self.module._Developer__ensure_watch_service = Mock()
        self.module._Developer__ensure_core_repo = Mock()
        self.module._Developer__uninstall_legacy_remotedev = Mock()
        self.module._Developer__stop_watch_service = Mock()

        self.session.start_module(self.module)
        self.module._on_stop()

        self.module._Developer__stop_watch_service.assert_not_called()
        self.assertTrue(self.module._Developer__tests_task.stop.called)
        self.assertTrue(self.module._Developer__docs_task.stop.called)

    @patch("backend.developer.Console")
    def test_ensure_watch_service(self, console_mock):
        self.init()
        console_mock.return_value.command.side_effect = [
            {"returncode": 0, "stdout": "", "stderr": ""},  # watchsvc install
            {"returncode": 0, "stdout": "", "stderr": ""},  # watchsvc enable
            {"returncode": 0, "stdout": ["active"], "stderr": ""},  # watchsvc status
        ]

        self.module._Developer__ensure_watch_service()

        calls = [c.args[0] for c in console_mock.return_value.command.call_args_list]
        self.assertFalse(any("pkill" in c for c in calls))
        self.assertIn("/usr/local/bin/cleep-cli watchsvc install", calls)
        self.assertFalse(any("restart-if-active" in c for c in calls))
        self.assertTrue(any("watchsvc enable" in c for c in calls))
        self.assertTrue(any("watchsvc status" in c for c in calls))

    @patch("backend.developer.os.path.isdir", return_value=True)
    @patch("backend.developer.Console")
    def test_ensure_core_repo_skips_when_workspace_exists(self, console_mock, _isdir):
        self.init()

        self.module._Developer__ensure_core_repo()

        console_mock.return_value.command.assert_not_called()

    @patch("backend.developer.os.path.isdir", return_value=False)
    @patch("backend.developer.Console")
    def test_ensure_core_repo_runs_coreget_when_missing(self, console_mock, _isdir):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": [],
            "stderr": [],
        }

        self.module._Developer__ensure_core_repo()

        console_mock.return_value.command.assert_called_with(
            "/usr/local/bin/cleep-cli coreget", timeout=300.0
        )

    @patch("backend.developer.Console")
    def test_sync_core_sources(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": [],
            "stderr": [],
        }

        self.assertTrue(self.module.sync_core_sources())
        console_mock.return_value.command.assert_called_with(
            "/usr/local/bin/cleep-cli coreget", timeout=300.0
        )

    @patch("backend.developer.Console")
    def test_sync_core_sources_failure(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": ["Pulling core repository..."],
            "stderr": ['fatal: something went wrong'],
        }

        with self.assertRaises(CommandError) as cm:
            self.module.sync_core_sources()
        self.assertIn("fatal: something went wrong", str(cm.exception))

    def test_get_module_devices(self):
        self.init(True)

        devices = self.module.get_module_devices()
        logging.debug("Devices: %s" % devices)

        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[list(devices.keys())[0]]["type"], "developer")

    def test_restart_frontend(self):
        self.init()

        self.module.restart_frontend()

        self.session.assert_event_called("developer.frontend.restart")

    def test_notify_sync_started(self):
        self.init()

        self.module.notify_sync_started()

        self.session.assert_event_called("developer.sync.started")

    def test_notify_sync_done(self):
        self.init()

        self.module.notify_sync_done()

        self.session.assert_event_called("developer.sync.done")

    def test_notify_sync_failed(self):
        self.init()

        self.module.notify_sync_failed()

        self.session.assert_event_called("developer.sync.failed")

    def test_select_application_for_development(self):
        self.init()
        self.module._get_config_field = Mock(
            side_effect=self.mock_get_config_field({"moduleindev": "test"})
        )
        self.module._set_config_field = Mock()
        self.module._Developer__set_module_debug = Mock()

        self.module.select_application_for_development("dummy")

        self.module._Developer__set_module_debug.assert_any_call("test", False)
        self.module._Developer__set_module_debug.assert_any_call("dummy", True)
        self.module.cleep_filesystem.enable_write.assert_any_call(root=True, boot=True)
        self.module.cleep_filesystem.disable_write.assert_not_called()

    def test_select_application_for_development_disable_dev(self):
        self.init()
        self.module._get_config_field = Mock(
            side_effect=self.mock_get_config_field({"moduleindev": "test"})
        )
        self.module._set_config_field = Mock()
        self.module._Developer__set_module_debug = Mock()

        self.module.select_application_for_development(None)

        self.module._Developer__set_module_debug.assert_called_once()
        self.module.cleep_filesystem.enable_write.assert_not_called()
        self.module.cleep_filesystem.disable_write.assert_called_with(
            root=True, boot=True
        )

    def test_set_module_debug_enable(self):
        self.init()
        set_module_debug_cmd_mock = self.session.make_mock_command("set_module_debug")
        self.session.add_mock_command(set_module_debug_cmd_mock)
        self.module.set_debug = Mock()

        self.module._Developer__set_module_debug("test", True)

        self.session.command_called_with(
            "set_module_debug", {"module": "test", "debug": True}, "system"
        )
        self.module.set_debug.assert_not_called()

    def test_set_module_debug_disable(self):
        self.init()
        set_module_debug_cmd_mock = self.session.make_mock_command("set_module_debug")
        self.session.add_mock_command(set_module_debug_cmd_mock)
        self.module.set_debug = Mock()

        self.module._Developer__set_module_debug("test", False)

        self.session.command_called_with(
            "set_module_debug", {"module": "test", "debug": False}, "system"
        )
        self.module.set_debug.assert_not_called()

    def test_set_module_debug_enable_developer(self):
        self.init()
        set_module_debug_cmd_mock = self.session.make_mock_command("set_module_debug")
        self.session.add_mock_command(set_module_debug_cmd_mock)
        self.module.set_debug = Mock()

        self.module._Developer__set_module_debug("developer", True)

        self.assertFalse(self.session.command_called("set_module_debug"))
        self.module.set_debug.assert_called()

    def test_set_module_debug_exception(self):
        self.init()
        self.module.send_command = Mock(side_effect=Exception("Test exception"))
        self.module.logger = Mock()

        try:
            self.module._Developer__set_module_debug("test", True)
        except:
            self.fail("Should handle exception")
        self.module.logger.exception.assert_called_with("Unable to change debug status")

    @patch("backend.developer.Console")
    def test_create_application(self, console_mock):
        self.init()
        self.module._Developer__stop_watch_service = Mock()
        self.module._Developer__start_watch_service = Mock()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": "stdout",
            "stderr": "stderr",
        }
        self.session.add_mock_command(
            self.session.make_mock_command("register_local_module")
        )

        self.module.create_application("test")

        self.assertEqual(console_mock.return_value.command.call_count, 2)
        self.module._Developer__stop_watch_service.assert_called()
        self.module._Developer__start_watch_service.assert_called_with(
            skip_catchup=True
        )
        self.session.command_called_with(
            "register_local_module", {"module_name": "test"}, "update"
        )

    @patch("backend.developer.Console")
    def test_create_application_exception(self, console_mock):
        self.init()
        self.module._Developer__stop_watch_service = Mock()
        self.module._Developer__start_watch_service = Mock()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": [
                'Creating module "test" in "/root/cleep-dev/modules/test"',
                'Module "test" already exists in "/root/cleep-dev/modules/test"',
            ],
            "stderr": [],
        }

        with self.assertRaises(CommandError) as cm:
            self.module.create_application("test")
        self.assertIn("already exists", str(cm.exception))
        self.module._Developer__start_watch_service.assert_called_with(
            skip_catchup=True
        )

    @patch("backend.developer.Console")
    def test_create_application_modsync_failure(self, console_mock):
        self.init()
        self.module._Developer__stop_watch_service = Mock()
        self.module._Developer__start_watch_service = Mock()
        console_mock.return_value.command.side_effect = [
            {"returncode": 0, "stdout": "ok", "stderr": ""},
            {"returncode": 1, "stdout": ["syncing..."], "stderr": ["modsync failed"]},
        ]

        with self.assertRaises(CommandError) as cm:
            self.module.create_application("test")
        self.assertEqual(str(cm.exception), "modsync failed")
        self.module._Developer__start_watch_service.assert_called_with(
            skip_catchup=True
        )

    @patch("backend.developer.Console")
    def test_start_watch_service_skip_catchup(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": "",
            "stderr": "",
        }

        self.module._Developer__start_watch_service(skip_catchup=True)

        console_mock.return_value.command.assert_called_with(
            "/usr/local/bin/cleep-cli watchsvc start --skip-catchup", 60.0
        )

    @patch("backend.developer.Console")
    def test_cli_check(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": ['{"hello": "world"}'],
            "stderr": "stderr",
        }

        result = self.module._Developer__cli_check("a command", "an error")
        logging.debug("Result: %s" % result)

        self.assertEqual(result, {"hello": "world"})

    @patch("backend.developer.Console")
    def test_cli_check_invalid_command_failed(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": ['{"hello": "world"}'],
            "stderr": "stderr",
        }

        with self.assertRaises(CommandError) as cm:
            self.module._Developer__cli_check("a command", "an error")

        self.assertEqual(str(cm.exception), "an error")

    @patch("backend.developer.Console")
    def test_cli_check_invalid_json(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": ['{hello: "world"}'],
            "stderr": "stderr",
        }

        with self.assertRaises(CommandError) as cm:
            self.module._Developer__cli_check("a command", "an error")

        self.assertEqual(
            str(cm.exception), "Error parsing check result. Check Cleep logs"
        )

    def test_check_application(self):
        self.init()
        self.module._Developer__cli_check = Mock(return_value="result")
        self.module.detect_breaking_changes = Mock(
            return_value={
                "errors": [],
                "warnings": [],
                "breaking_changes": False,
            }
        )
        self.module._Developer__check_firmwares = Mock(
            return_value={
                "errors": [],
                "warnings": [],
                "files": [],
                "count": 0,
            }
        )

        with patch("backend.developer.os.path.exists") as os_path_exists:
            os_path_exists.return_value = True
            result = self.module.check_application("dummy")
            logging.debug("Result: %s" % result)

        self.assertEqual(
            result,
            {
                "backend": "result",
                "frontend": "result",
                "scripts": "result",
                "tests": "result",
                "changelog": "result",
                "breaking_changes": {
                    "errors": [],
                    "warnings": [],
                    "breaking_changes": False,
                },
                "firmwares": {
                    "errors": [],
                    "warnings": [],
                    "files": [],
                    "count": 0,
                },
            },
        )
        self.assertEqual(self.module._Developer__cli_check.call_count, 5)
        self.module.detect_breaking_changes.assert_called_once_with("dummy")
        self.module._Developer__check_firmwares.assert_called_once_with("dummy")

    def test_check_application_invalid_params(self):
        self.init()

        with patch("backend.developer.os.path.exists") as os_path_exists:
            os_path_exists.return_value = False
            with self.assertRaises(InvalidParameter) as cm:
                self.module.check_application("dummy")
            self.assertEqual(str(cm.exception), 'Module "dummy" does not exist')

        with self.assertRaises(MissingParameter) as cm:
            self.module.check_application("")
        self.assertEqual(str(cm.exception), 'Parameter "module_name" is missing')

    def test_check_firmwares_missing_dir(self):
        self.init()
        with patch("backend.developer.os.path.isdir", return_value=False):
            result = self.module._Developer__check_firmwares("dummy")
        self.assertEqual(result["count"], 0)
        self.assertEqual(result["errors"], [])

    def test_check_firmwares_valid_sources(self):
        self.init()
        sources = [
            {
                "slug": "led_blink",
                "source_dir": "/root/cleep-dev/modules/dummy/firmwares/led_blink",
                "manifest_path": (
                    "/root/cleep-dev/modules/dummy/firmwares/led_blink/firmware.manifest"
                ),
                "data": {"version": "1.2.0", "kind": "uf2"},
            }
        ]
        scan_mock = Mock(return_value=sources)
        readiness_mock = Mock(
            return_value={
                "uf2_ready": True,
                "uf2_blocking": [],
                "items": [
                    {
                        "slug": "led_blink",
                        "kind": "uf2",
                        "status": "fresh",
                        "message": "ok",
                        "version": "1.2.0",
                    }
                ],
                "count": 1,
            }
        )
        self.module._Developer__import_firmware_manifest = Mock(
            return_value=(Exception, scan_mock, readiness_mock)
        )

        with patch("backend.developer.os.path.isdir", return_value=True):
            result = self.module._Developer__check_firmwares("dummy")

        self.assertEqual(result["count"], 1)
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["uf2_ready"])
        self.assertEqual(result["files"][0]["slug"], "led_blink")
        self.assertEqual(result["files"][0]["version"], "1.2.0")
        self.assertEqual(result["files"][0]["kind"], "uf2")
        scan_mock.assert_called_once_with("/root/cleep-dev/modules/dummy/firmwares")

    def test_check_firmwares_manifest_error(self):
        self.init()

        class FirmwareManifestError(Exception):
            pass

        scan_mock = Mock(side_effect=FirmwareManifestError("bad author manifest"))
        readiness_mock = Mock()
        self.module._Developer__import_firmware_manifest = Mock(
            return_value=(FirmwareManifestError, scan_mock, readiness_mock)
        )

        with patch("backend.developer.os.path.isdir", return_value=True):
            result = self.module._Developer__check_firmwares("dummy")

        self.assertEqual(result["count"], 0)
        self.assertEqual(result["errors"], ["bad author manifest"])
        self.assertFalse(result["uf2_ready"])

    def test_check_firmwares_import_error(self):
        self.init()
        self.module._Developer__import_firmware_manifest = Mock(
            side_effect=ImportError("missing")
        )

        with patch("backend.developer.os.path.isdir", return_value=True):
            result = self.module._Developer__check_firmwares("dummy")

        self.assertEqual(result["count"], 0)
        self.assertTrue(any("firmware_manifest" in err for err in result["errors"]))
        self.assertFalse(result["uf2_ready"])

    @patch("backend.developer.Console")
    def test_build_application(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": ['{"hello": "world"}'],
            "stderr": "stderr",
        }

        try:
            self.module.build_application("dummy")
        except:
            self.fail("It should not fails")

    @patch("backend.developer.Console")
    def test_build_application_failed(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 2,
            "stdout": ['{"hello": "world"}'],
            "stderr": "stderr",
        }

        with self.assertRaises(CommandError) as cm:
            self.module.build_application("dummy")
        self.assertEqual(
            str(cm.exception), "Error building application. Check Cleep logs."
        )

    @patch("backend.developer.Console")
    def test_build_application_invalid_command_response(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": ['{hello: "world"}'],
            "stderr": "stderr",
        }

        with self.assertRaises(CommandError) as cm:
            self.module.build_application("dummy")
        self.assertEqual(
            str(cm.exception), "Error building application. Check Cleep logs."
        )

    def test_download_application(self):
        self.init()
        self.module._Developer__last_application_build = {
            "package": "/tmp/package/path/cleepapp_dummy.zip"
        }

        result = self.module.download_application()

        self.assertEqual(
            result,
            {
                "filepath": "/tmp/package/path/cleepapp_dummy.zip",
                "filename": "cleepapp_dummy.zip",
            },
        )

    def test_download_application_no_build(self):
        self.init()
        self.module._Developer__last_application_build = None

        with self.assertRaises(CommandError) as cm:
            self.module.download_application()
        self.assertEqual(str(cm.exception), "Please build application first")

    def test_tests_callback(self):
        self.init()
        self.module._Developer__tests_task = Mock()

        for i in range(self.module.BUFFER_SIZE):
            self.module._Developer__tests_callback("stdout", "stderr")
        params = self.session.get_last_event_params("developer.tests.output")
        logging.debug("Params: %s" % params)

        self.assertEqual(self.session.event_call_count("developer.tests.output"), 1)
        self.assertEqual(params["messages"], ["stdoutstderr"] * 10)

    def test_tests_callback_filters_coverage_ctracer_noise(self):
        self.init()
        self.module._Developer__tests_task = Mock()

        warn_line = (
            "coverage/core.py:93: CoverageWarning: Couldn't import C tracer: "
            "No module named 'coverage.tracer' (no-ctracer)"
        )
        src_line = (
            '  warn(f"Couldn\'t import C tracer: {IMPORT_ERROR}", '
            'slug="no-ctracer", once=True)'
        )
        self.module._Developer__tests_callback(warn_line, None)
        self.module._Developer__tests_callback(src_line, None)
        self.module._Developer__tests_callback("ok line", None)

        self.assertEqual(self.module._Developer__tests_buffer, ["ok line"])
        self.assertEqual(self.session.event_call_count("developer.tests.output"), 0)

    @patch("backend.developer.Console")
    def test_on_event_uninstall_tears_down_watch(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": "",
            "stderr": "",
        }

        self.module.on_event(
            {
                "event": "update.module.uninstall",
                "params": {"module": "developer", "status": 1},
            }
        )

        calls = [c.args[0] for c in console_mock.return_value.command.call_args_list]
        self.assertTrue(any("watchsvc uninstall" in c for c in calls))

    def test_tests_end_callback(self):
        self.init()
        self.module._Developer__tests_task = Mock()
        self.module._Developer__tests_buffer = ["stdout"] * 5

        self.module._Developer__tests_end_callback(0, False)
        params = self.session.get_last_event_params("developer.tests.output")
        logging.debug("Params: %s" % params)

        self.assertEqual(self.session.event_call_count("developer.tests.output"), 2)
        self.assertEqual(params["messages"], "===== Done =====")
        self.assertEqual(len(self.module._Developer__tests_buffer), 0)

    def test_tests_end_callback_failed(self):
        self.init()
        self.module._Developer__tests_task = Mock()
        self.module._Developer__tests_buffer = ["stdout"] * 5

        self.module._Developer__tests_end_callback(1, False)
        params = self.session.get_last_event_params("developer.tests.output")
        logging.debug("Params: %s" % params)

        self.assertEqual(self.session.event_call_count("developer.tests.output"), 2)
        self.assertEqual(
            params["messages"], "===== Tests execution crashes (return code: 1) ====="
        )
        self.assertEqual(len(self.module._Developer__tests_buffer), 0)

    @patch("backend.developer.EndlessConsole")
    def test_launch_tests(self, endless_console_mock):
        self.init()

        self.module.launch_tests("dummy")

        endless_console_mock.return_value.start.assert_called()

    def test_launch_tests_already_running(self):
        self.init()
        self.module._Developer__tests_task = Mock()

        with self.assertRaises(CommandError) as cm:
            self.module.launch_tests("dummy")
        self.assertEqual(str(cm.exception), "Tests are already running")

    @patch("backend.developer.EndlessConsole")
    def test_get_last_coverage_report(self, endless_console_mock):
        self.init()

        self.module.get_last_coverage_report("dummy")

        endless_console_mock.return_value.start.assert_called()

    def test_get_last_coverage_report_tests_running(self):
        self.init()
        self.module._Developer__tests_task = Mock()

        with self.assertRaises(CommandError) as cm:
            self.module.get_last_coverage_report("dummy")
        self.assertEqual(str(cm.exception), "Tests are running. Please wait end of it")

    def test_docs_callback(self):
        self.init()
        self.module._Developer__docs_task = Mock()

        for i in range(self.module.BUFFER_SIZE):
            self.module._Developer__docs_callback("stdout", "stderr")
        params = self.session.get_last_event_params("developer.docs.output")
        logging.debug("Params: %s" % params)

        self.assertEqual(self.session.event_call_count("developer.docs.output"), 1)
        self.assertEqual(params["messages"], ["stdoutstderr"] * 10)

    def test_docs_end_callback(self):
        self.init()
        self.module._Developer__docs_task = Mock()
        self.module._Developer__docs_buffer = ["stdout"] * 5

        self.module._Developer__docs_end_callback(0, False)
        params = self.session.get_last_event_params("developer.docs.output")
        logging.debug("Params: %s" % params)

        self.assertEqual(self.session.event_call_count("developer.docs.output"), 1)
        self.assertEqual(params["messages"], ["stdout"] * 5)
        self.assertEqual(len(self.module._Developer__docs_buffer), 0)

    @patch("backend.developer.EndlessConsole")
    def test_generate_api_documentation(self, endless_console_mock):
        self.init()

        self.module.generate_api_documentation("dummy")

        endless_console_mock.return_value.start.assert_called()

    def test_generate_api_documentation_already_running(self):
        self.init()
        self.module._Developer__docs_task = Mock()

        with self.assertRaises(CommandError) as cm:
            self.module.generate_api_documentation("dummy")
        self.assertEqual(
            str(cm.exception), "API doc generation is running. Please wait end of it"
        )

    @patch("backend.developer.Console")
    def test_download_api_documentation(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": ["DOC_ARCHIVE=/tmp/cleep/documentation/dummy.zip"],
            "stderr": [""],
        }

        result = self.module.download_api_documentation("dummy")
        logging.debug("Result: %s" % result)

        self.assertEqual(
            result,
            {
                "filepath": "/tmp/cleep/documentation/dummy.zip",
                "filename": "dummy.zip",
            },
        )

    @patch("backend.developer.Console")
    def test_download_api_documentation_failed(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": ["error"],
            "stderr": [""],
        }

        with self.assertRaises(CommandError) as cm:
            self.module.download_api_documentation("dummy")
        self.assertEqual(str(cm.exception), "error")


class TestsDeveloperDocsOutputEvent(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(DeveloperDocsOutputEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["messages"])


class TestsDeveloperTestsOutputEvent(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(DeveloperTestsOutputEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["messages"])


class TestsDeveloperFrontendRestartEvent(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(DeveloperFrontendRestartEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, [])


class TestsDeveloperSyncStartedEvent(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(DeveloperSyncStartedEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, [])


class TestsDeveloperSyncDoneEvent(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(DeveloperSyncDoneEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, [])


class TestsDeveloperSyncFailedEvent(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(DeveloperSyncFailedEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, [])


if __name__ == "__main__":
    # coverage run --omit="*/lib/python*/*","test_*" --concurrency=thread test_developer.py; coverage report -m -i
    unittest.main()
