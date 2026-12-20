import logging
import os
import time
import unittest
from unittest.mock import DEFAULT, Mock, patch

from cleep.exception import (
    CommandError,
    InvalidParameter,
    MissingParameter,
    Unauthorized,
)
from cleep.libs.tests import session
from cleep.libs.tests.common import get_log_level

from backend.developer import Developer
from backend.developerbuildprogressevent import DeveloperBuildProgressEvent
from backend.developercheckprogressevent import DeveloperCheckProgressEvent
from backend.developerdocsoutputevent import DeveloperDocsOutputEvent
from backend.developerfirmwareoutputevent import DeveloperFirmwareOutputEvent
from backend.developerfrontendrestartevent import DeveloperFrontendRestartEvent
from backend.developerpicoprogressevent import DeveloperPicoProgressEvent
from backend.developerpublishrequestevent import DeveloperPublishRequestEvent
from backend.developersyncdoneevent import DeveloperSyncDoneEvent
from backend.developersyncfailedevent import DeveloperSyncFailedEvent
from backend.developersyncstartedevent import DeveloperSyncStartedEvent
from backend.developertestsoutputevent import DeveloperTestsOutputEvent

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
        self.module = self.session.setup(Developer, mock_on_start=mock_on_start, mock_on_stop=mock_on_stop)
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
        self.module._get_config_field = Mock(side_effect=self.mock_get_config_field({"moduleindev": "test"}))
        self.module._get_device_count = Mock(return_value=0)
        self.module._add_device = Mock()
        self.module.get_module_devices = Mock(return_value={"uuid": {"type": "developer"}})

        self.session.start_module(self.module)

        self.module.cleep_filesystem.enable_write.assert_called_with(root=True, boot=True)
        self.assertTrue(self.module._Developer__rw_enabled_during_configure)
        self.assertTrue(self.module._Developer__rw_enabled_for_dev)

    def test_configure_moduleindev_defers_rw_when_device_exists(self):
        """Usual reboot: remount is deferred to _on_start (join barrier)."""
        self.init(False, mock_on_start=False)
        devices = {"1234567890": {"type": "developer"}}
        self.module._get_config_field = Mock(side_effect=self.mock_get_config_field({"devices": devices, "moduleindev": "test"}))
        self.module._get_device_count = Mock(return_value=1)
        self.module.get_module_devices = Mock(return_value=devices)
        self.module._Developer__ensure_watch_service = Mock()
        self.module._Developer__ensure_core_repo = Mock()
        self.module._Developer__uninstall_legacy_remotedev = Mock()
        self.module._Developer__enable_dev_frontend_nocache = Mock()
        self.module._Developer__restore_last_application_build = Mock()
        self.module.cleep_filesystem.enable_write.reset_mock()

        self.module._configure()
        self.module.cleep_filesystem.enable_write.assert_not_called()
        self.module._Developer__enable_dev_frontend_nocache.assert_called()

        self.module._on_start()
        self.module.cleep_filesystem.enable_write.assert_called_with(root=True, boot=True)
        self.module._Developer__uninstall_legacy_remotedev.assert_called()
        self.module._Developer__ensure_core_repo.assert_called()
        self.module._Developer__ensure_watch_service.assert_called()
        self.module._Developer__restore_last_application_build.assert_called()

    def test_configure_add_device(self):
        self.init(False)
        devices = {
            "1234567890": {
                "type": "developer",
            }
        }
        self.module.get_module_devices = Mock(side_effect=[devices])
        self.module._get_config_field = Mock(side_effect=self.mock_get_config_field({"devices": devices, "moduleindev": None}))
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
        self.module._get_config_field = Mock(side_effect=self.mock_get_config_field({"devices": devices, "moduleindev": None}))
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

        console_mock.return_value.command.assert_called_with("/usr/local/bin/cleep-cli coreget", timeout=300.0)

    @patch("backend.developer.Console")
    def test_sync_core_sources(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": [],
            "stderr": [],
        }

        self.assertTrue(self.module.sync_core_sources())
        console_mock.return_value.command.assert_called_with("/usr/local/bin/cleep-cli coreget", timeout=300.0)

    @patch("backend.developer.Console")
    def test_sync_core_sources_failure(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": ["Pulling core repository..."],
            "stderr": ["fatal: something went wrong"],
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
        self.module._get_config_field = Mock(side_effect=self.mock_get_config_field({"moduleindev": "test"}))
        self.module._set_config_field = Mock()
        self.module._Developer__set_module_debug = Mock()
        self.module.cleep_filesystem.enable_write.reset_mock()

        self.module.select_application_for_development("dummy")

        self.module._Developer__set_module_debug.assert_any_call("test", False)
        self.module._Developer__set_module_debug.assert_any_call("dummy", True)
        self.module.cleep_filesystem.enable_write.assert_called_once_with(root=True, boot=True)
        self.module.cleep_filesystem.disable_write.assert_not_called()
        self.assertEqual(self.module._Developer__module_in_dev, "dummy")
        self.assertTrue(self.module._Developer__rw_enabled_for_dev)

    def test_select_application_for_development_no_double_enable(self):
        """Re-selecting another app must not bump the filesystem write refcount."""
        self.init()
        self.module._get_config_field = Mock(side_effect=self.mock_get_config_field({"moduleindev": "dummy"}))
        self.module._set_config_field = Mock()
        self.module._Developer__set_module_debug = Mock()
        self.module.cleep_filesystem.enable_write.reset_mock()

        self.module.select_application_for_development("dummy")
        self.module.cleep_filesystem.enable_write.reset_mock()
        self.module.select_application_for_development("other")

        self.module.cleep_filesystem.enable_write.assert_not_called()
        self.assertTrue(self.module._Developer__rw_enabled_for_dev)
        self.assertEqual(self.module._Developer__module_in_dev, "other")

    def test_select_application_for_development_disable_dev(self):
        self.init()
        self.module._get_config_field = Mock(side_effect=self.mock_get_config_field({"moduleindev": "test"}))
        self.module._set_config_field = Mock()
        self.module._Developer__set_module_debug = Mock()
        # Simulate RO already remounted for an active development session.
        self.module._Developer__rw_enabled_for_dev = True

        self.module.select_application_for_development(None)

        self.module._Developer__set_module_debug.assert_called_once()
        self.module.cleep_filesystem.enable_write.assert_not_called()
        self.module.cleep_filesystem.disable_write.assert_called_with(root=True, boot=True)
        self.assertFalse(self.module._Developer__rw_enabled_for_dev)
        self.assertIsNone(self.module._Developer__module_in_dev)

    def test_select_application_for_development_disable_without_prior_enable(self):
        """Clearing selection must not call disable_write if we never enabled."""
        self.init()
        self.module._get_config_field = Mock(side_effect=self.mock_get_config_field({"moduleindev": None}))
        self.module._set_config_field = Mock()
        self.module._Developer__set_module_debug = Mock()
        self.module.cleep_filesystem.disable_write.reset_mock()

        self.module.select_application_for_development(None)

        self.module.cleep_filesystem.disable_write.assert_not_called()

    def test_set_module_debug_enable(self):
        self.init()
        set_module_debug_cmd_mock = self.session.make_mock_command("set_module_debug")
        self.session.add_mock_command(set_module_debug_cmd_mock)
        self.module.set_debug = Mock()

        self.module._Developer__set_module_debug("test", True)

        self.session.command_called_with("set_module_debug", {"module": "test", "debug": True}, "system")
        self.module.set_debug.assert_not_called()

    def test_set_module_debug_disable(self):
        self.init()
        set_module_debug_cmd_mock = self.session.make_mock_command("set_module_debug")
        self.session.add_mock_command(set_module_debug_cmd_mock)
        self.module.set_debug = Mock()

        self.module._Developer__set_module_debug("test", False)

        self.session.command_called_with("set_module_debug", {"module": "test", "debug": False}, "system")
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
        self.session.add_mock_command(self.session.make_mock_command("register_local_module"))

        self.module.create_application("test")

        self.assertEqual(console_mock.return_value.command.call_count, 2)
        create_cmd = console_mock.return_value.command.call_args_list[0][0][0]
        self.assertIsInstance(create_cmd, list)
        self.assertIn("modcreate", create_cmd)
        self.assertEqual(create_cmd[create_cmd.index("--module") + 1], "test")
        self.assertNotIn("--dep", create_cmd)
        sync_call = console_mock.return_value.command.call_args_list[1]
        self.assertEqual(
            sync_call[0][0],
            ["/usr/local/bin/cleep-cli", "modsync", "--module=test"],
        )
        self.assertEqual(sync_call[1].get("timeout"), 60.0)
        self.module._Developer__stop_watch_service.assert_called()
        self.module._Developer__start_watch_service.assert_called_with(skip_catchup=True)
        self.session.command_called_with("register_local_module", {"module_name": "test"}, "update")

    @patch("backend.developer.Console")
    def test_create_application_with_deps(self, console_mock):
        self.init()
        self.module._Developer__stop_watch_service = Mock()
        self.module._Developer__start_watch_service = Mock()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": "stdout",
            "stderr": "stderr",
        }
        self.session.add_mock_command(self.session.make_mock_command("register_local_module"))

        self.module.create_application(
            "test",
            deps=["gpio", "Sensors!", "test", "", "gpio"],
        )

        create_cmd = console_mock.return_value.command.call_args_list[0][0][0]
        deps = [create_cmd[i + 1] for i, part in enumerate(create_cmd) if part == "--dep"]
        self.assertEqual(deps, ["gpio", "sensors"])

    @patch("backend.developer.Console")
    def test_create_application_with_infos(self, console_mock):
        self.init()
        self.module._Developer__stop_watch_service = Mock()
        self.module._Developer__start_watch_service = Mock()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": "stdout",
            "stderr": "stderr",
        }
        self.session.add_mock_command(self.session.make_mock_command("register_local_module"))

        self.module.create_application(
            "test",
            description='Short "summary"',
            long_description="Longer text",
            url="https://github.com/example/app",
        )

        create_cmd = console_mock.return_value.command.call_args_list[0][0][0]
        self.assertEqual(
            create_cmd[create_cmd.index("--description") + 1],
            'Short "summary"',
        )
        self.assertEqual(
            create_cmd[create_cmd.index("--long-description") + 1],
            "Longer text",
        )
        self.assertEqual(
            create_cmd[create_cmd.index("--url") + 1],
            "https://github.com/example/app",
        )

    @patch("backend.developer.Console")
    def test_create_application_with_firmware(self, console_mock):
        self.init()
        self.module._Developer__stop_watch_service = Mock()
        self.module._Developer__start_watch_service = Mock()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": "stdout",
            "stderr": "stderr",
        }
        self.session.add_mock_command(self.session.make_mock_command("register_local_module"))

        self.module.create_application("test", firmware="micropython")

        create_cmd = console_mock.return_value.command.call_args_list[0][0][0]
        self.assertEqual(create_cmd[create_cmd.index("--firmware") + 1], "micropython")

    @patch("backend.developer.Console")
    def test_create_application_with_firmware_legacy_bool(self, console_mock):
        self.init()
        self.module._Developer__stop_watch_service = Mock()
        self.module._Developer__start_watch_service = Mock()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": "stdout",
            "stderr": "stderr",
        }
        self.session.add_mock_command(self.session.make_mock_command("register_local_module"))

        self.module.create_application("test", with_firmware=True)

        create_cmd = console_mock.return_value.command.call_args_list[0][0][0]
        self.assertEqual(create_cmd[create_cmd.index("--firmware") + 1], "uf2")

    def test_create_application_invalid_firmware(self):
        self.init()
        with self.assertRaises(InvalidParameter):
            self.module.create_application("test", firmware="wasm")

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
        self.module._Developer__start_watch_service.assert_called_with(skip_catchup=True)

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
        self.module._Developer__start_watch_service.assert_called_with(skip_catchup=True)

    @patch("backend.developer.Console")
    def test_start_watch_service_skip_catchup(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": "",
            "stderr": "",
        }

        self.module._Developer__start_watch_service(skip_catchup=True)

        console_mock.return_value.command.assert_called_with("/usr/local/bin/cleep-cli watchsvc start --skip-catchup", 60.0)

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
    def test_cli_check_nonzero_with_json_keeps_report(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": ['{"errors": ["bad"], "warnings": []}'],
            "stderr": "stderr",
        }

        result = self.module._Developer__cli_check("a command", "an error")

        self.assertEqual(result, {"errors": ["bad"], "warnings": []})

    @patch("backend.developer.Console")
    def test_cli_check_nonzero_without_json_returns_synthetic_error(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": ["not json"],
            "stderr": "stderr",
        }

        result = self.module._Developer__cli_check("a command", "an error")

        self.assertEqual(result, {"errors": ["an error"], "warnings": []})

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

        self.assertEqual(str(cm.exception), "Error parsing check result. Check Cleep logs")

    def test_check_application(self):
        self.init()
        self.module._Developer__cli_check = Mock(
            side_effect=[
                {"errors": [], "warnings": [], "metadata": {"version": "1.0.0"}},
                {"errors": [], "warnings": []},
                {"errors": [], "warnings": []},
                {"errors": [], "warnings": []},
                {
                    "version": "1.0.0",
                    "changelog": "## [1.0.0]",
                    "unreleased": False,
                },
                {"errors": [], "warnings": [], "files": []},
                {"errors": [], "warnings": [], "skipped": False},
            ]
        )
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
                "backend": {
                    "errors": [],
                    "warnings": [],
                    "metadata": {"version": "1.0.0"},
                },
                "frontend": {"errors": [], "warnings": []},
                "scripts": {"errors": [], "warnings": []},
                "tests": {"errors": [], "warnings": []},
                "changelog": {
                    "version": "1.0.0",
                    "changelog": "## [1.0.0]",
                    "unreleased": False,
                    "errors": [],
                    "warnings": [],
                },
                "breaking_changes": {
                    "errors": [],
                    "warnings": [],
                    "breaking_changes": False,
                },
                "pragma": {"errors": [], "warnings": []},
                "filesystem": {"errors": [], "warnings": []},
                "firmwares": {
                    "errors": [],
                    "warnings": [],
                    "files": [],
                    "count": 0,
                },
            },
        )
        self.assertEqual(self.module._Developer__cli_check.call_count, 7)
        self.module.detect_breaking_changes.assert_called_once_with("dummy")
        self.module._Developer__check_firmwares.assert_called_once_with("dummy")
        self.assertEqual(self.session.event_call_count("developer.check.progress"), 10)
        last = self.session.get_last_event_params("developer.check.progress")
        self.assertEqual(last["step"], "done")
        self.assertEqual(last["percent"], 100)
        saved = self.module._get_config_field("lastcheck")
        self.assertEqual(saved["module"], "dummy")
        self.assertEqual(saved["data"]["backend"]["metadata"]["version"], "1.0.0")

    def test_check_application_changelog_unreleased_becomes_error(self):
        self.init()
        self.module._Developer__cli_check = Mock(
            side_effect=[
                {"errors": [], "warnings": [], "metadata": {"version": "1.0.0"}},
                {"errors": [], "warnings": []},
                {"errors": [], "warnings": []},
                {"errors": [], "warnings": []},
                {
                    "version": "1.0.0",
                    "changelog": "## [Unreleased]",
                    "unreleased": True,
                },
                {"errors": [], "warnings": [], "files": []},
                {"errors": [], "warnings": [], "skipped": False},
            ]
        )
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

        self.assertTrue(any("Unreleased" in err for err in result["changelog"]["errors"]))

    def test_check_application_changelog_version_mismatch_becomes_error(self):
        self.init()
        self.module._Developer__cli_check = Mock(
            side_effect=[
                {"errors": [], "warnings": [], "metadata": {"version": "2.0.0"}},
                {"errors": [], "warnings": []},
                {"errors": [], "warnings": []},
                {"errors": [], "warnings": []},
                {
                    "version": "1.0.0",
                    "changelog": "## [1.0.0]",
                    "unreleased": False,
                },
                {"errors": [], "warnings": [], "files": []},
                {"errors": [], "warnings": [], "skipped": False},
            ]
        )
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

        self.assertTrue(any("MODULE_VERSION" in err for err in result["changelog"]["errors"]))

    def test_check_application_changelog_missing_version_becomes_error(self):
        self.init()
        self.module._Developer__cli_check = Mock(
            side_effect=[
                {"errors": [], "warnings": [], "metadata": {"version": "1.0.0"}},
                {"errors": [], "warnings": []},
                {"errors": [], "warnings": []},
                {"errors": [], "warnings": []},
                {
                    "version": None,
                    "changelog": "## [Unreleased]",
                    "unreleased": True,
                },
                {"errors": [], "warnings": [], "files": []},
                {"errors": [], "warnings": [], "skipped": False},
            ]
        )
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

        self.assertTrue(any("Unreleased" in err for err in result["changelog"]["errors"]))
        self.assertTrue(any("keep-a-changelog" in err for err in result["changelog"]["errors"]))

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

        class FirmwareManifestError(Exception):
            pass

        load_mock = Mock(return_value={"version": "1.2.0", "kind": "uf2", "app": "dummy"})
        validate_mock = Mock()
        evaluate_mock = Mock(
            return_value={
                "status": "fresh",
                "message": "ok",
                "version": "1.2.0",
            }
        )
        self.module._Developer__import_firmware_manifest = Mock(
            return_value={
                "AUTHOR_MANIFEST_NAME": "firmware.manifest",
                "BUILD_DIR": ".build",
                "DIST_DIR": ".dist",
                "KIND_UF2": "uf2",
                "MANIFEST_EXT": ".manifest",
                "UF2_STATUS_FRESH": "fresh",
                "UF2_STATUS_NA": "n/a",
                "ZIP_EXT": ".zip",
                "FirmwareManifestError": FirmwareManifestError,
                "evaluate_uf2_build_status": evaluate_mock,
                "load_author_manifest": load_mock,
                "validate_source_layout": validate_mock,
            }
        )

        with (
            patch("backend.developer.os.path.isdir", return_value=True),
            patch("backend.developer.os.listdir", return_value=["led_blink"]),
        ):
            result = self.module._Developer__check_firmwares("dummy")

        self.assertEqual(result["count"], 1)
        self.assertEqual(result["errors"], [])
        self.assertTrue(result["uf2_ready"])
        self.assertEqual(result["files"][0]["slug"], "led_blink")
        self.assertEqual(result["files"][0]["version"], "1.2.0")
        self.assertEqual(result["files"][0]["kind"], "uf2")
        validate_mock.assert_called_once()
        load_mock.assert_called_once()

    def test_check_firmwares_manifest_error(self):
        self.init()

        class FirmwareManifestError(Exception):
            pass

        load_mock = Mock(side_effect=FirmwareManifestError("bad author manifest"))
        self.module._Developer__import_firmware_manifest = Mock(
            return_value={
                "AUTHOR_MANIFEST_NAME": "firmware.manifest",
                "BUILD_DIR": ".build",
                "DIST_DIR": ".dist",
                "KIND_UF2": "uf2",
                "MANIFEST_EXT": ".manifest",
                "UF2_STATUS_FRESH": "fresh",
                "UF2_STATUS_NA": "n/a",
                "ZIP_EXT": ".zip",
                "FirmwareManifestError": FirmwareManifestError,
                "evaluate_uf2_build_status": Mock(),
                "load_author_manifest": load_mock,
                "validate_source_layout": Mock(),
            }
        )

        with (
            patch("backend.developer.os.path.isdir", return_value=True),
            patch("backend.developer.os.listdir", return_value=["led_blink"]),
        ):
            result = self.module._Developer__check_firmwares("dummy")

        self.assertEqual(result["count"], 0)
        self.assertEqual(result["errors"], ['Firmware "led_blink": bad author manifest'])
        self.assertFalse(result["uf2_ready"])

    def test_check_firmwares_app_mismatch(self):
        self.init()

        class FirmwareManifestError(Exception):
            pass

        load_mock = Mock(return_value={"version": "1.0.0", "kind": "uf2", "app": "otherapp"})
        self.module._Developer__import_firmware_manifest = Mock(
            return_value={
                "AUTHOR_MANIFEST_NAME": "firmware.manifest",
                "BUILD_DIR": ".build",
                "DIST_DIR": ".dist",
                "KIND_UF2": "uf2",
                "MANIFEST_EXT": ".manifest",
                "UF2_STATUS_FRESH": "fresh",
                "UF2_STATUS_NA": "n/a",
                "ZIP_EXT": ".zip",
                "FirmwareManifestError": FirmwareManifestError,
                "evaluate_uf2_build_status": Mock(),
                "load_author_manifest": load_mock,
                "validate_source_layout": Mock(),
            }
        )

        with (
            patch("backend.developer.os.path.isdir", return_value=True),
            patch("backend.developer.os.listdir", return_value=["led_blink"]),
        ):
            result = self.module._Developer__check_firmwares("dummy")

        self.assertEqual(result["count"], 0)
        self.assertTrue(any("must match module name" in err for err in result["errors"]))

    def test_check_firmwares_import_error(self):
        self.init()
        self.module._Developer__import_firmware_manifest = Mock(side_effect=ImportError("missing"))

        with patch("backend.developer.os.path.isdir", return_value=True):
            result = self.module._Developer__check_firmwares("dummy")

        self.assertEqual(result["count"], 0)
        self.assertTrue(any("firmware_manifest" in err for err in result["errors"]))
        self.assertFalse(result["uf2_ready"])

    @patch("backend.developer.EndlessConsole")
    def test_build_application(self, endless_mock):
        self.init()
        task = Mock()
        endless_mock.return_value = task
        self.module._set_config_field = Mock()

        result = self.module.build_application("dummy")
        self.assertTrue(result["started"])
        task.start.assert_called_once()
        self.assertIsNotNone(self.module._Developer__build_task)
        self.module._set_config_field.assert_any_call("lastbuild", None)

        # Simulate successful CLI end with JSON on stdout
        self.module._Developer__build_stdout = [
            '{"package": "/tmp/x.zip", "sha256": "abc", "quality": 9.0, "confidence": 0.0}'
        ]
        self.module._Developer__module_sources_newest_mtime = Mock(return_value=123.0)
        self.module._Developer__build_end_callback(0, False)
        self.assertEqual(self.module._Developer__last_application_build["package"], "/tmp/x.zip")
        self.assertIsNone(self.module._Developer__build_task)
        self.module._set_config_field.assert_any_call(
            "lastbuild",
            {
                "module": "dummy",
                "package": "/tmp/x.zip",
                "sha256": "abc",
                "quality": 9.0,
                "confidence": 0.0,
                "sources_mtime": 123.0,
            },
        )

    def test_restore_last_application_build_when_zip_exists(self):
        self.init()
        self.module._Developer__module_in_dev = "dummy"
        last = {
            "module": "dummy",
            "package": "/tmp/cleepapp_dummy_v1.0.0.zip",
            "sha256": "deadbeef",
            "quality": 8.5,
            "confidence": 0.0,
        }
        self.module._get_config_field = Mock(side_effect=self.mock_get_config_field({"lastbuild": last}))
        with (
            patch("backend.developer.os.path.isfile", return_value=True),
            patch("backend.developer.os.path.getmtime", return_value=200.0),
            patch.object(self.module, "_Developer__module_sources_newest_mtime", return_value=100.0),
        ):
            self.assertTrue(self.module._Developer__restore_last_application_build())
        self.assertEqual(
            self.module._Developer__last_application_build["package"],
            "/tmp/cleepapp_dummy_v1.0.0.zip",
        )

    def test_restore_last_application_build_rejects_newer_sources(self):
        self.init()
        self.module._Developer__module_in_dev = "dummy"
        last = {
            "module": "dummy",
            "package": "/tmp/cleepapp_dummy_v1.0.0.zip",
            "sha256": "deadbeef",
            "sources_mtime": 100.0,
        }
        self.module._get_config_field = Mock(side_effect=self.mock_get_config_field({"lastbuild": last}))
        self.module._set_config_field = Mock()
        with (
            patch("backend.developer.os.path.isfile", return_value=True),
            patch("backend.developer.os.path.getmtime", return_value=90.0),
            patch.object(self.module, "_Developer__module_sources_newest_mtime", return_value=150.0),
        ):
            self.assertFalse(self.module._Developer__restore_last_application_build())
        self.assertIsNone(self.module._Developer__last_application_build)
        self.module._set_config_field.assert_not_called()

    def test_restore_last_application_build_clears_missing_zip(self):
        self.init()
        self.module._Developer__module_in_dev = "dummy"
        last = {
            "module": "dummy",
            "package": "/tmp/cleepapp_dummy_v1.0.0.zip",
            "sha256": "deadbeef",
        }
        self.module._get_config_field = Mock(side_effect=self.mock_get_config_field({"lastbuild": last}))
        self.module._set_config_field = Mock()
        with patch("backend.developer.os.path.isfile", return_value=False):
            self.assertFalse(self.module._Developer__restore_last_application_build())
        self.assertIsNone(self.module._Developer__last_application_build)
        self.module._set_config_field.assert_called_with("lastbuild", None)

    def test_is_last_build_reusable_rejects_other_module(self):
        self.init()
        last = {"module": "other", "package": "/tmp/x.zip"}
        with patch("backend.developer.os.path.isfile", return_value=True):
            self.assertFalse(self.module._Developer__is_last_build_reusable(last, "dummy"))

    def test_get_module_config_hides_lastbuild_when_not_restored(self):
        self.init()
        self.module._Developer__module_in_dev = "dummy"
        self.module._Developer__last_application_build = None
        self.module._Developer__restore_last_application_build = Mock(return_value=False)
        self.module._get_config = Mock(
            return_value={
                "moduleindev": "dummy",
                "lastbuild": {"module": "dummy", "package": "/tmp/x.zip"},
                "devices": {},
            }
        )

        config = self.module.get_module_config()

        self.assertIsNone(config.get("lastbuild"))
        self.assertFalse(config.get("lastbuild_stale"))
        self.assertNotIn("devices", config)

    def test_get_module_config_marks_stale_when_sources_changed(self):
        self.init()
        self.module._Developer__module_in_dev = "dummy"
        self.module._Developer__last_application_build = None
        self.module._Developer__restore_last_application_build = Mock(return_value=False)
        last = {
            "module": "dummy",
            "package": "/tmp/x.zip",
            "sources_mtime": 100.0,
        }
        self.module._get_config = Mock(
            return_value={
                "moduleindev": "dummy",
                "lastbuild": last,
                "devices": {},
            }
        )
        self.module._Developer__last_build_is_stale = Mock(return_value=True)

        config = self.module.get_module_config()

        self.assertIsNone(config.get("lastbuild"))
        self.assertTrue(config.get("lastbuild_stale"))
        self.assertNotIn("devices", config)

    def test_get_module_config_shapes_lastbuild_from_memory(self):
        self.init()
        self.module._Developer__module_in_dev = "dummy"
        self.module._Developer__last_application_build = {
            "package": "/tmp/cleepapp_dummy_v1.0.0.zip",
            "sha256": "abc",
            "quality": 9.0,
            "confidence": 0.0,
        }
        self.module._get_config = Mock(
            return_value={
                "moduleindev": "dummy",
                "lastbuild": {"module": "dummy", "package": "/tmp/old.zip"},
                "devices": {},
            }
        )

        config = self.module.get_module_config()

        self.assertEqual(config["lastbuild"]["package"], "/tmp/cleepapp_dummy_v1.0.0.zip")
        self.assertEqual(config["lastbuild"]["module"], "dummy")
        self.assertEqual(config["lastbuild"]["sha256"], "abc")
        self.assertNotIn("devices", config)

    def test_get_module_config_exposes_lastcheck_for_current_module(self):
        self.init()
        self.module._Developer__module_in_dev = "dummy"
        self.module._Developer__last_application_build = None
        self.module._Developer__restore_last_application_build = Mock(return_value=False)
        self.module._get_config = Mock(
            return_value={
                "moduleindev": "dummy",
                "lastbuild": None,
                "lastcheck": {
                    "module": "dummy",
                    "data": {"backend": {"errors": [], "warnings": []}},
                },
                "devices": {},
            }
        )

        config = self.module.get_module_config()

        self.assertEqual(config["lastcheck"]["module"], "dummy")
        self.assertEqual(config["lastcheck"]["data"]["backend"]["errors"], [])
        self.assertNotIn("devices", config)

    def test_get_module_config_hides_lastcheck_for_other_module(self):
        self.init()
        self.module._Developer__module_in_dev = "dummy"
        self.module._Developer__last_application_build = None
        self.module._Developer__restore_last_application_build = Mock(return_value=False)
        self.module._get_config = Mock(
            return_value={
                "moduleindev": "dummy",
                "lastcheck": {
                    "module": "other",
                    "data": {"backend": {"errors": [], "warnings": []}},
                },
                "devices": {},
            }
        )

        config = self.module.get_module_config()

        self.assertIsNone(config.get("lastcheck"))

    def test_get_module_config_hides_lastcheck_when_sources_newer(self):
        self.init()
        self.module._Developer__module_in_dev = "dummy"
        self.module._Developer__last_application_build = None
        self.module._Developer__restore_last_application_build = Mock(return_value=False)
        self.module._Developer__module_sources_newest_mtime = Mock(return_value=200.0)
        self.module._get_config = Mock(
            return_value={
                "moduleindev": "dummy",
                "lastcheck": {
                    "module": "dummy",
                    "sources_mtime": 100.0,
                    "data": {"backend": {"errors": [], "warnings": []}},
                },
                "devices": {},
            }
        )

        config = self.module.get_module_config()

        self.assertIsNone(config.get("lastcheck"))

    @patch("backend.developer.EndlessConsole")
    def test_build_application_failed(self, endless_mock):
        self.init()
        endless_mock.return_value = Mock()
        self.module.build_application("dummy")
        self.module._Developer__build_stderr = ["progress…", "Module not found: foobar"]
        self.module._Developer__build_end_callback(2, False)
        self.assertIsNone(self.module._Developer__last_application_build)

    @patch("backend.developer.EndlessConsole")
    def test_build_application_invalid_command_response(self, endless_mock):
        self.init()
        endless_mock.return_value = Mock()
        self.module.build_application("dummy")
        self.module._Developer__build_stdout = ['{hello: "world"}']
        self.module._Developer__build_stderr = ["invalid json from CLI"]
        self.module._Developer__build_end_callback(0, False)
        self.assertIsNone(self.module._Developer__last_application_build)

    @patch("backend.developer.EndlessConsole")
    def test_build_application_already_running(self, endless_mock):
        self.init()
        endless_mock.return_value = Mock()
        self.module.build_application("dummy")
        with self.assertRaises(CommandError):
            self.module.build_application("dummy")

    @patch("backend.developer.EndlessConsole")
    def test_cancel_build(self, endless_mock):
        self.init()
        task = Mock()
        endless_mock.return_value = task
        self.module.build_application("dummy")
        result = self.module.cancel_build()
        self.assertTrue(result["cancelled"])
        task.kill.assert_called_once()
        self.module._Developer__build_end_callback(None, True)
        self.assertIsNone(self.module._Developer__build_task)

    def test_cancel_build_not_running(self):
        self.init()
        with self.assertRaises(CommandError):
            self.module.cancel_build()

    def test_build_callback_updates_progress(self):
        self.init()
        self.module._Developer__build_percent = 10
        self.module._Developer__emit_build_progress = Mock()
        # EndlessConsole passes one string line per stream (not a list)
        self.module._Developer__build_callback("packing files…", "check ok")
        self.module._Developer__emit_build_progress.assert_called()
        self.assertEqual(self.module._Developer__build_stdout, ["packing files…"])
        self.assertEqual(self.module._Developer__build_stderr, ["check ok"])

    def test_build_callback_parses_build_step_markers(self):
        self.init()
        self.module._Developer__build_percent = 5
        self.module._Developer__emit_build_progress = Mock()
        self.module._Developer__build_callback(
            "CLEEP_BUILD_STEP:9/12:pylint:Check code quality\n=== [9/12] Check code quality ===",
            None,
        )
        self.module._Developer__emit_build_progress.assert_called_with(
            "pylint",
            "Check code quality",
            # (9-1)/12 * 100 = 66.67 → 67, capped at 95
            67,
        )
        self.assertEqual(self.module._Developer__build_stdout, [])

    def test_build_callback_ignores_step_headers_for_json_bucket(self):
        self.init()
        self.module._Developer__emit_build_progress = Mock()
        self.module._Developer__build_callback(
            "CLEEP_BUILD_STEP:12/12:done:Build complete\n{\"package\":\"/tmp/x.zip\"}",
            None,
        )
        self.assertEqual(self.module._Developer__build_stdout, ['{"package":"/tmp/x.zip"}'])
        self.module._Developer__emit_build_progress.assert_called_with("done", "Build complete", 95)

    def test_build_callback_does_not_split_string_into_chars(self):
        self.init()
        self.module._Developer__build_percent = 10
        self.module._Developer__emit_build_progress = Mock()
        self.module._Developer__build_callback(None, "Module not found: foobar")
        self.assertEqual(self.module._Developer__build_stderr, ["Module not found: foobar"])
        message = self.module._Developer__cli_failure_message(
            {"stdout": self.module._Developer__build_stdout, "stderr": self.module._Developer__build_stderr},
            "fallback",
        )
        self.assertEqual(message, "Module not found: foobar")

    def test_download_application(self):
        self.init()
        self.module._Developer__last_application_build = {"package": "/tmp/package/path/cleepapp_dummy.zip"}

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
        # Avoid immediate interval flush (last_flush=0) so size batching is testable.
        self.module._Developer__tests_last_flush = time.time()

        # stdout-only lines batch to BUFFER_SIZE then flush once
        for i in range(self.module.BUFFER_SIZE):
            self.module._Developer__tests_callback("line%s" % i, None)
        params = self.session.get_last_event_params("developer.tests.output")
        logging.debug("Params: %s" % params)

        self.assertEqual(self.session.event_call_count("developer.tests.output"), 1)
        self.assertEqual(
            params["messages"],
            ["line%s" % i for i in range(self.module.BUFFER_SIZE)],
        )

    def test_tests_callback_keeps_stdout_and_stderr_separate(self):
        self.init()
        self.module._Developer__tests_task = Mock()
        self.module._Developer__tests_last_flush = time.time()

        self.module._Developer__tests_callback("phase banner", "coverage row")

        self.assertEqual(
            self.module._Developer__tests_buffer,
            ["phase banner", "coverage row"],
        )

    def test_tests_callback_filters_coverage_ctracer_noise(self):
        self.init()
        self.module._Developer__tests_task = Mock()
        self.module._Developer__tests_last_flush = time.time()

        warn_line = (
            "coverage/core.py:93: CoverageWarning: Couldn't import C tracer: " "No module named 'coverage.tracer' (no-ctracer)"
        )
        src_line = '  warn(f"Couldn\'t import C tracer: {IMPORT_ERROR}", ' 'slug="no-ctracer", once=True)'
        self.module._Developer__tests_callback(warn_line, None)
        self.module._Developer__tests_callback(src_line, None)
        self.module._Developer__tests_callback("ok line", None)

        self.assertEqual(self.module._Developer__tests_buffer, ["ok line"])
        self.assertEqual(self.session.event_call_count("developer.tests.output"), 0)

    def test_tests_callback_flushes_on_interval(self):
        self.init()
        self.module._Developer__tests_task = Mock()
        self.module._Developer__tests_last_flush = 0.0

        self.module._Developer__tests_callback("line1", None)

        self.assertEqual(self.session.event_call_count("developer.tests.output"), 1)
        self.assertEqual(self.module._Developer__tests_buffer, [])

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
        self.assertEqual(params["messages"], "===== Tests execution crashes (return code: 1) =====")
        self.assertEqual(len(self.module._Developer__tests_buffer), 0)

    @patch("backend.developer.EndlessConsole")
    def test_launch_tests(self, endless_console_mock):
        self.init()

        self.module.launch_tests("dummy")

        endless_console_mock.return_value.start.assert_called()
        cmd = endless_console_mock.call_args[0][0]
        self.assertIn("modtests", cmd)
        # Coverage table printed once by modtestscov (not also via modtests --coverage).
        self.assertNotIn("--coverage", cmd)
        self.assertIn("modtestscov", cmd)
        self.assertIn("--threshold 7", cmd)
        self.assertNotIn("--functional", cmd)
        self.assertIn("Phase: unit tests", cmd)
        self.assertIn("Phase: coverage release gate", cmd)
        self.assertNotIn("Phase: functional tests", cmd)
        # stderr→stdout merge keeps phase banners ordered vs coverage logs
        self.assertTrue(cmd.strip().startswith("("))
        self.assertIn("2>&1", cmd)
        self.module._Developer__stop_tests_flush_timer()

    @patch("backend.developer.EndlessConsole")
    def test_launch_tests_with_functional(self, endless_console_mock):
        self.init()

        self.module.launch_tests("dummy", include_functional=True)

        cmd = endless_console_mock.call_args[0][0]
        self.assertIn("--functional", cmd)
        self.assertIn("modtestscov", cmd)
        self.assertIn("Phase: functional tests", cmd)
        self.assertIn("2>&1", cmd)
        self.module._Developer__stop_tests_flush_timer()

    def test_launch_tests_already_running(self):
        self.init()
        self.module._Developer__tests_task = Mock()

        with self.assertRaises(CommandError) as cm:
            self.module.launch_tests("dummy")
        self.assertEqual(str(cm.exception), "Tests are already running")

    def test_tests_end_callback_coverage_warning(self):
        self.init()
        self.module._Developer__tests_task = Mock()
        self.module._Developer__tests_end_callback(2, False)
        last = self.session.get_last_event_params("developer.tests.output")
        self.assertIn("Coverage below release threshold", last["messages"])
        self.assertIn("70%", last["messages"])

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
        self.assertEqual(
            params["messages"],
            ["stdoutstderr"] * self.module.BUFFER_SIZE,
        )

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

    def test_firmware_callback_drops_git_percent_noise(self):
        self.init()
        self.module._Developer__firmware_last_flush = time.time()

        self.module._Developer__firmware_callback(
            "Receiving objects:  45% (12/26), 1.2 MiB | 500 KiB/s",
            None,
        )
        self.module._Developer__firmware_callback("Cloning into pico-sdk…", None)

        self.assertEqual(
            self.module._Developer__firmware_buffer,
            ["Cloning into pico-sdk…"],
        )
        self.assertEqual(self.session.event_call_count("developer.firmware.output"), 0)

    def test_save_pico_sdk_status_clears_when_not_installed(self):
        self.init()
        self.module._set_config_field = Mock()

        self.assertIsNone(self.module._Developer__save_pico_sdk_status({"installed": False}))
        self.module._set_config_field.assert_called_with("picosdk", None)

    def test_save_pico_sdk_status_persists_snapshot(self):
        self.init()
        self.module._set_config_field = Mock()
        info = {
            "installed": True,
            "path": "/var/opt/cleep/pico-sdk",
            "revision": "abc",
            "version": "2.0.0",
            "updated_at": "2026-11-20",
            "toolchain_ok": True,
            "disk_free_bytes": 10,
            "disk_required_bytes": 1,
            "disk_ok": True,
            "extra": "ignored",
        }

        saved = self.module._Developer__save_pico_sdk_status(info)

        self.assertEqual(saved["installed"], True)
        self.assertEqual(saved["version"], "2.0.0")
        self.assertNotIn("extra", saved)
        self.module._set_config_field.assert_called_with("picosdk", saved)

    @patch("backend.developer.Console")
    def test_pico_sdk_info_persists_status(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "killed": False,
            "stdout": ['{"installed": true, "version": "2.0.0", "toolchain_ok": true}'],
            "stderr": [],
        }
        self.module._set_config_field = Mock()

        info = self.module.pico_sdk_info()

        self.assertTrue(info["installed"])
        self.assertEqual(info["pinned_version"], self.module.PICO_SDK_VERSION)
        self.module._set_config_field.assert_called()
        self.assertEqual(self.module._set_config_field.call_args[0][0], "picosdk")

    @patch.object(Developer, "_Developer__start_firmware_task")
    def test_pico_sdk_install_passes_pinned_version(self, start_mock):
        self.init()
        result = self.module.pico_sdk_install()
        self.assertEqual(result["version"], self.module.PICO_SDK_VERSION)
        cmd = start_mock.call_args[0][0]
        self.assertIn('--version "%s"' % self.module.PICO_SDK_VERSION, cmd)

    @patch("backend.developer.os.path.isdir", return_value=True)
    @patch("cleep.libs.internals.firmware_manifest.build_firmware_package")
    def test_pico_firmware_flash_publishes_and_emits(self, build_mock, _isdir_mock):
        self.init()
        build_mock.return_value = {
            "id": "hello_v1.0.0",
            "slug": "hello",
            "zip": "/tmp/hello_v1.0.0.zip",
            "manifest": "/tmp/hello_v1.0.0.manifest",
            "data": {
                "hash": "sha256:abc",
                "name": "Hello",
                "app": "demo",
                "version": "1.0.0",
                "kind": "uf2",
                "date": "2026-11-20",
                "targets": ["pico_w"],
                "description": None,
            },
        }

        result = self.module.pico_firmware_flash("demo", "hello")

        self.module.cleep_filesystem.mkdirs.assert_called()
        self.assertEqual(result["id"], "hello_v1.0.0")
        self.assertEqual(result["hash"], "sha256:abc")
        self.assertEqual(result["urls"]["zip"], "/firmware/demo/hello_v1.0.0.zip")
        self.assertEqual(self.session.event_call_count("update.module.firmware"), 1)
        params = self.session.get_last_event_params("update.module.firmware")
        self.assertEqual(params["module"], "demo")
        self.assertEqual(len(params["firmwares"]), 1)
        self.assertEqual(params["firmwares"][0]["id"], "hello_v1.0.0")

    def test_publish_application_emits_request(self):
        self.init()
        result = self.module.publish_application("christmastree", "1.2.3")
        self.assertTrue(result["started"])
        self.assertEqual(result["module"], "christmastree")
        self.assertEqual(result["version"], "1.2.3")
        self.assertEqual(self.session.event_call_count("developer.publish.request"), 1)
        params = self.session.get_last_event_params("developer.publish.request")
        self.assertEqual(params["module"], "christmastree")
        self.assertEqual(params["version"], "1.2.3")

    def test_publish_application_missing_module(self):
        self.init()
        with self.assertRaises(MissingParameter):
            self.module.publish_application(None)

    def test_pico_firmware_flash_missing_params(self):
        self.init()
        with self.assertRaises(MissingParameter):
            self.module.pico_firmware_flash(None, "hello")
        with self.assertRaises(MissingParameter):
            self.module.pico_firmware_flash("demo", None)

    @patch("backend.developer.os.path.isdir", return_value=False)
    def test_pico_firmware_flash_unknown_slug(self, _isdir_mock):
        self.init()
        with self.assertRaises(InvalidParameter):
            self.module.pico_firmware_flash("demo", "missing")

    def test_firmware_callback_flushes_on_buffer_size(self):
        self.init()
        self.module._Developer__firmware_last_flush = time.time()

        for _ in range(self.module.BUFFER_SIZE):
            self.module._Developer__firmware_callback("line", None)

        self.assertEqual(self.session.event_call_count("developer.firmware.output"), 1)
        params = self.session.get_last_event_params("developer.firmware.output")
        self.assertEqual(len(params["messages"]), self.module.BUFFER_SIZE)
        self.assertEqual(self.module._Developer__firmware_buffer, [])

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
        self.assertEqual(str(cm.exception), "API doc generation is running. Please wait end of it")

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

    def test_on_event_ignores_other_events(self):
        self.init()
        self.module._Developer__teardown_watch_service = Mock()
        self.module.on_event({"event": "update.module.install", "params": {}})
        self.module.on_event(
            {
                "event": "update.module.uninstall",
                "params": {"module": "audio", "status": 1},
            }
        )
        self.module.on_event(
            {
                "event": "update.module.uninstall",
                "params": {"module": "developer", "status": 0},
            }
        )
        self.module._Developer__teardown_watch_service.assert_not_called()

    @patch("backend.developer.Console")
    def test_uninstall_legacy_remotedev_argv(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": [],
            "stderr": [],
        }
        self.module._Developer__uninstall_legacy_remotedev()
        console_mock.return_value.command.assert_called_with(
            ["python3", "-m", "pip", "uninstall", "-y", "remotedev"],
            timeout=60.0,
        )

    @patch("backend.developer.Console")
    def test_ensure_watch_service_install_failure(self, console_mock):
        self.init()
        console_mock.return_value.command.side_effect = [
            {"returncode": 1, "stdout": ["install fail"], "stderr": []},
            {"returncode": 0, "stdout": [], "stderr": []},
            {"returncode": 0, "stdout": ["active"], "stderr": []},
        ]
        self.module._Developer__ensure_watch_service()
        self.assertEqual(console_mock.return_value.command.call_count, 3)

    @patch("backend.developer.Console")
    def test_ensure_watch_service_enable_failure(self, console_mock):
        self.init()
        console_mock.return_value.command.side_effect = [
            {"returncode": 0, "stdout": [], "stderr": []},
            {"returncode": 1, "stdout": [], "stderr": ["enable fail"]},
        ]
        self.module._Developer__ensure_watch_service()
        self.assertEqual(console_mock.return_value.command.call_count, 2)

    @patch("backend.developer.Console")
    def test_ensure_watch_service_inactive(self, console_mock):
        self.init()
        console_mock.return_value.command.side_effect = [
            {"returncode": 0, "stdout": [], "stderr": []},
            {"returncode": 0, "stdout": [], "stderr": []},
            {"returncode": 0, "stdout": ["inactive"], "stderr": []},
        ]
        self.module._Developer__ensure_watch_service()
        self.assertEqual(console_mock.return_value.command.call_count, 3)

    @patch("backend.developer.Console")
    def test_ensure_watch_service_active_on_stderr_legacy_cli(self, console_mock):
        """Old cleepcli logged status via logging.info → stderr; must not warn as inactive."""
        self.init()
        console_mock.return_value.command.side_effect = [
            {"returncode": 0, "stdout": [], "stderr": []},
            {"returncode": 0, "stdout": [], "stderr": []},
            {"returncode": 0, "error": True, "stdout": [], "stderr": ["active"]},
        ]
        with patch.object(self.module.logger, "warning") as warn_mock:
            self.module._Developer__ensure_watch_service()
        warn_mock.assert_not_called()
        self.assertEqual(console_mock.return_value.command.call_count, 3)

    @patch("backend.developer.os.path.isdir", return_value=False)
    @patch.object(Developer, "sync_core_sources", side_effect=CommandError("no pe"))
    def test_ensure_core_repo_swallows_command_error(self, _sync, _isdir):
        self.init()
        self.module._Developer__ensure_core_repo()

    @patch("backend.developer.Console")
    def test_sync_core_sources_failure(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": [],
            "stderr": ["coreget blew up"],
        }
        with self.assertRaises(CommandError) as cm:
            self.module.sync_core_sources()
        self.assertIn("coreget blew up", str(cm.exception))

    @patch("backend.developer.Console")
    def test_start_watch_service_logs_failure(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": ["no"],
            "stderr": ["fail"],
        }
        self.module._Developer__start_watch_service()
        console_mock.return_value.command.assert_called()

    @patch("backend.developer.Console")
    def test_kill_legacy_watchers(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": [],
            "stderr": [],
        }
        self.module._Developer__kill_legacy_watchers()
        console_mock.return_value.command.assert_called_with('/usr/bin/pkill -9 -f "cleep-cli watch"')

    def test_cli_failure_message_variants(self):
        self.assertEqual(
            Developer._Developer__cli_failure_message({"stderr": ["a", "b"], "stdout": ["x"]}, "fb"),
            "b",
        )
        self.assertEqual(
            Developer._Developer__cli_failure_message({"stderr": "", "stdout": "only-out"}, "fb"),
            "only-out",
        )
        self.assertEqual(
            Developer._Developer__cli_failure_message(None, "fallback"),
            "fallback",
        )

    def test_valid_json(self):
        self.assertTrue(Developer.valid_json('{"a":1}'))
        self.assertTrue(Developer.valid_json("[1]"))
        self.assertFalse(Developer.valid_json("nope"))

    @patch("backend.developer.Console")
    def test_cli_check_success_without_json_raises(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": ["not json"],
            "stderr": [],
        }
        with self.assertRaises(CommandError):
            self.module._Developer__cli_check("cmd", "boom")

    @patch("backend.developer.Console")
    def test_cli_check_failure_without_json_synthetic(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": ["not json"],
            "stderr": [],
        }
        result = self.module._Developer__cli_check("cmd", "synthetic err")
        self.assertEqual(result["errors"], ["synthetic err"])

    def test_emit_pico_progress_terminal_dedupe(self):
        self.init()
        self.module._Developer__emit_pico_progress("done", "ok", 4, 4, done=True)
        count = self.session.event_call_count("developer.pico.progress")
        self.module._Developer__emit_pico_progress("done", "ok again", 4, 4, done=True)
        self.assertEqual(self.session.event_call_count("developer.pico.progress"), count)
        self.module._Developer__pico_progress_terminal = False
        self.module._Developer__emit_pico_progress("step", "working", 0, 0, done=False)
        params = self.session.get_last_event_params("developer.pico.progress")
        self.assertEqual(params["percent"], 0)

    def test_emit_pico_progress_percent_cap(self):
        self.init()
        self.module._Developer__emit_pico_progress("x", "y", 99, 1, done=False)
        params = self.session.get_last_event_params("developer.pico.progress")
        self.assertEqual(params["percent"], 100)

    def test_is_console_noise(self):
        self.assertTrue(Developer._Developer__is_console_noise(""))
        self.assertTrue(Developer._Developer__is_console_noise("Receiving objects: 10%"))
        self.assertFalse(Developer._Developer__is_console_noise("real log"))

    def test_parse_cli_json_variants(self):
        self.init()
        self.assertEqual(
            self.module._Developer__parse_cli_json('{"a": 1}', "err"),
            {"a": 1},
        )
        self.assertEqual(
            self.module._Developer__parse_cli_json(["{", '"a": 1', "}"], "err"),
            {"a": 1},
        )
        with self.assertRaises(CommandError):
            self.module._Developer__parse_cli_json([], "empty")
        with self.assertRaises(CommandError):
            self.module._Developer__parse_cli_json(["not-json"], "bad")

    @patch.object(Developer, "_Developer__start_firmware_task")
    def test_pico_sdk_update_passes_pinned_version(self, start_mock):
        self.init()
        result = self.module.pico_sdk_update()
        self.assertEqual(result["version"], self.module.PICO_SDK_VERSION)
        cmd = start_mock.call_args[0][0]
        self.assertIn('--version "%s"' % self.module.PICO_SDK_VERSION, cmd)

    @patch("backend.developer.Console")
    def test_pico_firmware_status_missing_module(self, _console):
        self.init()
        with self.assertRaises(MissingParameter):
            self.module.pico_firmware_status(None)

    @patch("backend.developer.Console")
    def test_pico_firmware_status_cli_error_fallback(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "killed": False,
            "stdout": [],
            "stderr": ["old cli"],
        }
        self.module._Developer__check_firmwares = Mock(
            return_value={
                "uf2_ready": False,
                "uf2_blocking": ["need build"],
                "items": [],
                "count": 0,
            }
        )
        result = self.module.pico_firmware_status("demo")
        self.assertFalse(result["uf2_ready"])
        self.assertEqual(result["cli_error"], "old cli")

    @patch.object(Developer, "_Developer__start_firmware_task")
    def test_pico_firmware_build_variants(self, start_mock):
        self.init()
        with self.assertRaises(MissingParameter):
            self.module.pico_firmware_build(None)
        self.module.pico_firmware_build("demo")
        self.assertIn("pico build", start_mock.call_args[0][0])
        self.module.pico_firmware_build("demo", "hello")
        self.assertIn('--firmware "hello"', start_mock.call_args[0][0])

    @patch("backend.developer.EndlessConsole")
    def test_start_firmware_task_already_running(self, _endless):
        self.init()
        self.module._Developer__firmware_task = Mock()
        with self.assertRaises(CommandError):
            self.module._Developer__start_firmware_task("cmd", "msg")

    def test_firmware_end_callback_success_and_kill(self):
        self.init()
        self.module._Developer__firmware_task = Mock()
        self.module._Developer__firmware_task_kind = "firmware"
        self.module._Developer__firmware_buffer = ["line"]
        self.module._Developer__firmware_end_callback(0, False)
        self.assertIn(
            "Firmware command completed successfully",
            self.session.get_last_event_params("developer.firmware.output")["messages"],
        )
        self.module._Developer__firmware_task = Mock()
        self.module._Developer__firmware_task_kind = "pico_sdk"
        self.module._Developer__pico_progress_terminal = False
        self.module._Developer__firmware_end_callback(1, True)
        self.assertEqual(
            self.session.get_last_event_params("developer.pico.progress")["step"],
            "failed",
        )

    @patch("backend.developer.Console")
    def test_download_api_documentation_timeout(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": ["PATH=/tmp/docs.tgz"],
            "stderr": [],
        }
        self.module.download_api_documentation("dummy")
        self.assertEqual(console_mock.return_value.command.call_args[1].get("timeout"), 15.0)

    @patch("backend.developer.Console")
    def test_generate_documentation_timeouts(self, console_mock):
        self.init()
        console_mock.return_value.command.side_effect = [
            {
                "returncode": 0,
                "stdout": ['{"ok": true}'],
                "stderr": [],
            },
            {
                "returncode": 0,
                "stdout": ['{"data": {"commands": {}}}'],
                "stderr": [],
            },
        ]
        result = self.module.generate_documentation("dummy")
        self.assertIn("doc", result)
        timeouts = [
            c.kwargs.get("timeout") or (c[1].get("timeout") if c[1] else None)
            for c in console_mock.return_value.command.call_args_list
        ]
        # call_args: (args, kwargs)
        timeouts = [call.kwargs.get("timeout") for call in console_mock.return_value.command.call_args_list]
        self.assertEqual(timeouts, [60.0, 30.0])

    @patch("backend.developer.Console")
    def test_create_application_with_tags(self, console_mock):
        self.init()
        self.module._Developer__stop_watch_service = Mock()
        self.module._Developer__start_watch_service = Mock()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": "ok",
            "stderr": "",
        }
        self.session.add_mock_command(self.session.make_mock_command("register_local_module"))
        self.module.create_application("test", tags=[" IoT ", "", "home"])
        create_cmd = console_mock.return_value.command.call_args_list[0][0][0]
        tags = [create_cmd[i + 1] for i, part in enumerate(create_cmd) if part == "--tag"]
        self.assertEqual(tags, ["IoT", "home"])

    @patch("cleep.rpcserver.set_cache_control", side_effect=RuntimeError("boom"))
    def test_enable_dev_frontend_nocache_fallback(self, _set_cache):
        self.init()
        self.session.add_mock_command(self.session.make_mock_command("set_rpc_cache_control", data=True))
        self.module._Developer__enable_dev_frontend_nocache(restart_ui=True)
        self.assertTrue(self.session.command_called("set_rpc_cache_control"))
        self.assertEqual(self.session.event_call_count("developer.frontend.restart"), 1)

    @patch("cleep.rpcserver.set_cache_control", side_effect=RuntimeError("boom"))
    def test_enable_dev_frontend_nocache_fallback_command_fails(self, _set_cache):
        self.init()
        self.session.add_mock_command(self.session.make_mock_command("set_rpc_cache_control", fail=True))
        # Should log and not raise.
        self.module._Developer__enable_dev_frontend_nocache(restart_ui=False)

    @patch("backend.developer.Console")
    def test_stop_watch_service(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": [],
            "stderr": [],
        }
        self.module._Developer__stop_watch_service()
        self.assertTrue(any("watchsvc stop" in str(c.args[0]) for c in console_mock.return_value.command.call_args_list))

    def test_is_coverage_ctracer_noise_empty(self):
        self.init()
        self.assertFalse(self.module._Developer__is_coverage_ctracer_noise(""))
        self.assertFalse(self.module._Developer__is_coverage_ctracer_noise(None))

    def test_create_application_invalid_base_and_category(self):
        self.init()
        with self.assertRaises(MissingParameter):
            self.module.create_application("")
        with self.assertRaises(InvalidParameter):
            self.module.create_application("test", base_class="Nope")
        with self.assertRaises(InvalidParameter):
            self.module.create_application("test", category="NOPE")

    @patch("backend.developer.Console")
    def test_create_application_register_failure(self, console_mock):
        self.init()
        self.module._Developer__stop_watch_service = Mock()
        self.module._Developer__start_watch_service = Mock()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": "ok",
            "stderr": "",
        }
        self.session.add_mock_command(self.session.make_mock_command("register_local_module", fail=True))
        with self.assertRaises(CommandError):
            self.module.create_application("test")
        self.module._Developer__start_watch_service.assert_called_with(skip_catchup=True)

    @patch("backend.developer.Console")
    def test_create_application_unexpected_exception(self, console_mock):
        self.init()
        self.module._Developer__stop_watch_service = Mock()
        self.module._Developer__start_watch_service = Mock()
        console_mock.return_value.command.side_effect = RuntimeError("boom")
        with self.assertRaises(CommandError) as cm:
            self.module.create_application("test")
        self.assertIn("boom", str(cm.exception))

    def test_firmware_callback_pico_step_marker(self):
        self.init()
        self.module._Developer__firmware_last_flush = time.time()
        self.module._Developer__firmware_callback(
            "CLEEP_PICO_STEP:1/4:clone:Cloning SDK",
            None,
        )
        params = self.session.get_last_event_params("developer.pico.progress")
        self.assertEqual(params["step"], "clone")
        self.assertEqual(params["index"], 1)
        self.assertEqual(self.module._Developer__firmware_buffer, [])

    def test_firmware_end_callback_failed_code(self):
        self.init()
        self.module._Developer__firmware_task = Mock()
        self.module._Developer__firmware_task_kind = "pico_sdk"
        self.module._Developer__pico_progress_terminal = False
        self.module._Developer__firmware_end_callback(2, False)
        self.assertIn(
            "Firmware command failed",
            self.session.get_last_event_params("developer.firmware.output")["messages"],
        )
        self.assertEqual(
            self.session.get_last_event_params("developer.pico.progress")["step"],
            "failed",
        )

    @patch.object(Developer, "_Developer__read_pico_sdk_info", return_value={"installed": True})
    @patch.object(Developer, "_Developer__save_pico_sdk_status")
    def test_firmware_end_callback_pico_sdk_success(self, save_mock, _read):
        self.init()
        self.module._Developer__firmware_task = Mock()
        self.module._Developer__firmware_task_kind = "pico_sdk"
        self.module._Developer__pico_progress_terminal = False
        self.module._Developer__firmware_end_callback(0, False)
        self.assertEqual(
            self.session.get_last_event_params("developer.pico.progress")["done"],
            True,
        )
        save_mock.assert_called()

    @patch("backend.developer.EndlessConsole")
    def test_start_firmware_task_starts(self, endless_mock):
        self.init()
        self.module._Developer__start_firmware_task("cmd", "started", kind="firmware")
        endless_mock.return_value.start.assert_called()
        self.assertEqual(
            self.session.get_last_event_params("developer.firmware.output")["messages"],
            "started",
        )

    @patch("backend.developer.Console")
    def test_generate_documentation_cli_failure(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": ['{"error": true}'],
            "stderr": [],
        }
        with self.assertRaises(CommandError):
            self.module.generate_documentation("dummy")

    @patch("backend.developer.Console")
    def test_detect_breaking_changes(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "stdout": ['{"errors": ["e1"], "warnings": []}'],
            "stderr": [],
        }
        result = self.module.detect_breaking_changes("dummy")
        self.assertTrue(result["breaking_changes"])
        self.assertEqual(result["errors"], ["e1"])

    @patch("backend.developer.Console")
    def test_detect_breaking_changes_bad_json(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": ["not-json"],
            "stderr": [],
        }
        with self.assertRaises(CommandError):
            self.module.detect_breaking_changes("dummy")

    @patch("backend.developer.Console")
    def test_read_pico_sdk_info_failure(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "killed": False,
            "stdout": [],
            "stderr": ["no sdk"],
        }
        with self.assertRaises(CommandError):
            self.module._Developer__read_pico_sdk_info()

    @patch("backend.developer.Console")
    def test_pico_sdk_uninstall(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "killed": False,
            "stdout": ['{"installed": false}'],
            "stderr": [],
        }
        self.module._set_config_field = Mock()
        info = self.module.pico_sdk_uninstall()
        self.assertFalse(info["installed"])

    @patch("backend.developer.Console")
    def test_pico_sdk_uninstall_failure(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 1,
            "killed": False,
            "stdout": [],
            "stderr": ["fail"],
        }
        with self.assertRaises(CommandError):
            self.module.pico_sdk_uninstall()

    @patch("backend.developer.Console")
    def test_pico_firmware_status_ok(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "killed": False,
            "stdout": ['{"module": "demo", "count": 1}'],
            "stderr": [],
        }
        result = self.module.pico_firmware_status("demo")
        self.assertEqual(result["module"], "demo")

    @patch("backend.developer.os.path.isdir", return_value=True)
    @patch(
        "cleep.libs.internals.firmware_manifest.build_firmware_package",
        side_effect=OSError("disk"),
    )
    def test_pico_firmware_flash_oserror(self, _build, _isdir):
        self.init()
        with self.assertRaises(CommandError):
            self.module.pico_firmware_flash("demo", "hello")

    def test_parse_cli_json_malformed_one_liner_falls_through(self):
        self.init()
        # Starts/ends like JSON but is invalid → join path then fail.
        with self.assertRaises(CommandError):
            self.module._Developer__parse_cli_json(["{not json}"], "bad")

    def test_parse_cli_json_empty_string(self):
        self.init()
        with self.assertRaises(CommandError):
            self.module._Developer__parse_cli_json("", "empty")

    @patch("backend.developer.Console")
    def test_cli_check_non_object_json(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "stdout": ["[1, 2]"],
            "stderr": [],
        }
        with self.assertRaises(CommandError):
            self.module._Developer__cli_check("cmd", "boom")

    def test_emit_check_progress_percent_cap(self):
        self.init()
        self.module._Developer__emit_check_progress("x", "y", 99, 1)
        params = self.session.get_last_event_params("developer.check.progress")
        self.assertEqual(params["percent"], 100)
        self.module._Developer__emit_check_progress("done", "z", 0, 0)
        params = self.session.get_last_event_params("developer.check.progress")
        self.assertEqual(params["percent"], 100)

    def test_import_firmware_manifest(self):
        self.init()
        helpers = self.module._Developer__import_firmware_manifest()
        self.assertIn("AUTHOR_MANIFEST_NAME", helpers)
        self.assertIn("load_author_manifest", helpers)

    def test_check_firmwares_skips_noise_and_invalid_slug(self):
        self.init()

        class FirmwareManifestError(Exception):
            pass

        self.module._Developer__import_firmware_manifest = Mock(
            return_value={
                "AUTHOR_MANIFEST_NAME": "firmware.manifest",
                "BUILD_DIR": ".build",
                "DIST_DIR": ".dist",
                "KIND_UF2": "uf2",
                "MANIFEST_EXT": ".manifest",
                "UF2_STATUS_FRESH": "fresh",
                "UF2_STATUS_NA": "n/a",
                "ZIP_EXT": ".zip",
                "FirmwareManifestError": FirmwareManifestError,
                "evaluate_uf2_build_status": Mock(),
                "load_author_manifest": Mock(),
                "validate_source_layout": Mock(),
            }
        )

        def isdir(path):
            # Directories: firmwares root, hidden/build dirs, and BadSlug.
            base = os.path.basename(path)
            return base in ("firmwares", "BadSlug", ".hidden", ".dist", ".build")

        with (
            patch("backend.developer.os.path.isdir", side_effect=isdir),
            patch(
                "backend.developer.os.listdir",
                return_value=[
                    "noise.txt",
                    "pkg.zip",
                    "x.manifest",
                    ".gitkeep",
                    ".hidden",
                    ".dist",
                    ".build",
                    "BadSlug",
                ],
            ),
        ):
            result = self.module._Developer__check_firmwares("dummy")

        self.assertTrue(any("Unexpected file" in err for err in result["errors"]))
        self.assertTrue(any("invalid folder name" in err for err in result["errors"]))
        # Hidden / dist / build dirs are skipped silently (no error for them).
        self.assertFalse(any(".hidden" in err for err in result["errors"]))
        self.assertFalse(any(".dist" in err for err in result["errors"]))

    def test_check_firmwares_micropython_and_stale_uf2(self):
        self.init()

        class FirmwareManifestError(Exception):
            pass

        def load(path):
            if "mpy" in path:
                return {"version": "0.1.0", "kind": "micropython", "app": "dummy", "targets": []}
            return {
                "version": "0.1.0",
                "kind": "uf2",
                "app": "dummy",
                "targets": ["pico_w"],
            }

        evaluate_mock = Mock(
            return_value={
                "status": "stale",
                "message": "rebuild needed",
                "version": "0.1.0",
            }
        )
        self.module._Developer__import_firmware_manifest = Mock(
            return_value={
                "AUTHOR_MANIFEST_NAME": "firmware.manifest",
                "BUILD_DIR": ".build",
                "DIST_DIR": ".dist",
                "KIND_UF2": "uf2",
                "MANIFEST_EXT": ".manifest",
                "UF2_STATUS_FRESH": "fresh",
                "UF2_STATUS_NA": "n/a",
                "ZIP_EXT": ".zip",
                "FirmwareManifestError": FirmwareManifestError,
                "evaluate_uf2_build_status": evaluate_mock,
                "load_author_manifest": Mock(side_effect=load),
                "validate_source_layout": Mock(),
            }
        )

        with (
            patch("backend.developer.os.path.isdir", return_value=True),
            patch("backend.developer.os.listdir", return_value=["mpy_app", "led_blink"]),
        ):
            result = self.module._Developer__check_firmwares("dummy")

        kinds = {item["kind"] for item in result["items"]}
        self.assertIn("micropython", kinds)
        self.assertIn("uf2", kinds)
        self.assertFalse(result["uf2_ready"])
        self.assertTrue(any("UF2 build required" in w for w in result["warnings"]))

    def test_enrich_changelog_gate_edge_cases(self):
        self.init()
        # Non-dict → no-op
        self.module._Developer__enrich_changelog_gate(None, {})
        changelog = {"unreleased": False, "version": None, "errors": [], "warnings": []}
        self.module._Developer__enrich_changelog_gate(changelog, {"metadata": {}})
        self.assertTrue(any("Could not read a version" in e for e in changelog["errors"]))
        changelog = {
            "unreleased": False,
            "version": "1.0.0",
            "errors": [],
            "warnings": [],
        }
        self.module._Developer__enrich_changelog_gate(changelog, {"metadata": {}})
        self.assertTrue(any("MODULE_VERSION" in e for e in changelog["errors"]))

    def test_publish_application_uses_last_build_version(self):
        self.init()
        self.module._Developer__last_application_build = {"version": "9.9.9"}
        result = self.module.publish_application("demo", None)
        self.assertEqual(result["version"], "9.9.9")

    @patch("backend.developer.Console")
    def test_generate_documentation_check_without_data_key(self, console_mock):
        self.init()
        console_mock.return_value.command.side_effect = [
            {"returncode": 0, "stdout": ['{"ok": true}'], "stderr": []},
            {"returncode": 0, "stdout": ['{"commands": {}}'], "stderr": []},
        ]
        result = self.module.generate_documentation("dummy")
        self.assertEqual(result["check"], {"commands": {}})

    @patch.object(Developer, "_Developer__read_pico_sdk_info", side_effect=RuntimeError("x"))
    def test_firmware_end_callback_save_exception(self, _read):
        self.init()
        self.module._Developer__firmware_task = Mock()
        self.module._Developer__firmware_task_kind = "pico_sdk"
        self.module._Developer__pico_progress_terminal = False
        # Should not raise despite read failure after success.
        self.module._Developer__firmware_end_callback(0, False)

    @patch.object(
        Developer,
        "_Developer__read_pico_sdk_info",
        return_value=["not", "a", "dict"],
    )
    def test_pico_sdk_info_non_dict(self, _read):
        self.init()
        self.module._set_config_field = Mock()
        info = self.module.pico_sdk_info()
        self.assertEqual(info, ["not", "a", "dict"])

    @patch("backend.developer.Console")
    def test_pico_sdk_uninstall_invalid_json_defaults(self, console_mock):
        self.init()
        console_mock.return_value.command.return_value = {
            "returncode": 0,
            "killed": False,
            "stdout": ["not-json"],
            "stderr": [],
        }
        self.module._set_config_field = Mock()
        info = self.module.pico_sdk_uninstall()
        self.assertFalse(info["installed"])

    @patch("backend.developer.os.path.isdir", return_value=True)
    def test_pico_firmware_flash_import_error(self, _isdir):
        self.init()
        # Setting the module to None makes `from … import` raise ImportError.
        with patch.dict(
            "sys.modules",
            {"cleep.libs.internals.firmware_manifest": None},
        ):
            with self.assertRaises(CommandError) as cm:
                self.module.pico_firmware_flash("demo", "hello")
            self.assertIn("firmware_manifest", str(cm.exception))

    @patch("backend.developer.os.path.isdir", return_value=True)
    def test_pico_firmware_flash_manifest_error(self, _isdir):
        self.init()
        from cleep.libs.internals.firmware_manifest import FirmwareManifestError

        with patch(
            "cleep.libs.internals.firmware_manifest.build_firmware_package",
            side_effect=FirmwareManifestError("bad package"),
        ):
            with self.assertRaises(CommandError) as cm:
                self.module.pico_firmware_flash("demo", "hello")
            self.assertIn("bad package", str(cm.exception))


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


class TestsDeveloperCheckProgressEvent(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(DeveloperCheckProgressEvent)

    def test_event_params(self):
        self.assertCountEqual(
            self.event.EVENT_PARAMS,
            ["step", "label", "index", "total", "percent"],
        )


class TestsDeveloperBuildProgressEvent(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(DeveloperBuildProgressEvent)

    def test_event_params(self):
        self.assertCountEqual(
            self.event.EVENT_PARAMS,
            [
                "step",
                "label",
                "percent",
                "done",
                "success",
                "cancelled",
                "error",
                "module",
                "package",
            ],
        )


class TestsDeveloperFirmwareOutputEvent(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(DeveloperFirmwareOutputEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["messages"])


class TestsDeveloperPicoProgressEvent(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(DeveloperPicoProgressEvent)

    def test_event_params(self):
        self.assertCountEqual(
            self.event.EVENT_PARAMS,
            ["step", "label", "index", "total", "percent", "done"],
        )


class TestsDeveloperPublishRequestEvent(unittest.TestCase):
    def setUp(self):
        logging.basicConfig(
            level=LOG_LEVEL,
            format="%(asctime)s %(name)s:%(lineno)d %(levelname)s : %(message)s",
        )
        self.session = session.TestSession(self)
        self.event = self.session.setup_event(DeveloperPublishRequestEvent)

    def test_event_params(self):
        self.assertCountEqual(self.event.EVENT_PARAMS, ["module", "version"])


if __name__ == "__main__":
    # coverage run --omit="*/lib/python*/*","test_*" --concurrency=thread test_developer.py; coverage report -m -i
    unittest.main()
