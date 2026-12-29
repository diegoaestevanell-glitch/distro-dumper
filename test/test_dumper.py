"""Regression tests for startup and the main polling loop."""
from unittest.mock import Mock, call, patch

import pytest

import dumper


@pytest.fixture
def polling_loop(monkeypatch):
    config = dumper.Configuration(requested_modules=["example"], interval=17)
    monkeypatch.setattr(dumper.config_helper, "verify_environment", lambda: True)
    monkeypatch.setattr(dumper.config_helper, "generate_from_environment", lambda: config)

    calls = Mock()
    monkeypatch.setattr(dumper, "single_run", calls.single_run)
    monkeypatch.setattr(dumper, "sleep", calls.sleep)
    return config, calls


def assert_clean_shutdown() -> None:
    """Report an uncaught interrupt as a test failure instead of stopping pytest."""
    try:
        with pytest.raises(SystemExit) as exc:
            dumper.main()
    except KeyboardInterrupt:
        pytest.fail("KeyboardInterrupt escaped the polling loop")

    assert exc.value.code == 0


@pytest.mark.parametrize("env", [
    {"DUMPER_MODULES": "debian", "DEBIAN_ARCHS": "amd64"},
    {"DUMPER_MODULES": "arch", "ARCH_GET_ALL": "maybe"},
    {"DUMPER_MODULES": "arch,debian", "DEBIAN_ARCHS": "amd64", "DEBIAN_MEDIA": "usb"},
])
def test_invalid_module_settings_stop_startup(env):
    with (
        patch.dict("os.environ", env, clear=True),
        patch.object(
            dumper.config_helper, "populate_module_configurations",
            wraps=dumper.config_helper.populate_module_configurations,
        ) as configure,
        patch.object(dumper, "single_run", side_effect=KeyboardInterrupt) as run,
        pytest.raises(SystemExit) as exc,
    ):
        dumper.main()

    assert exc.value.code == 1
    configure.assert_not_called()
    run.assert_not_called()


def test_valid_module_settings_reach_polling_loop():
    env = {"DUMPER_MODULES": "arch,debian", "DEBIAN_ARCHS": "amd64", "DEBIAN_MEDIA": "cd"}
    with (
        patch.dict("os.environ", env, clear=True),
        patch.object(dumper, "single_run", side_effect=KeyboardInterrupt) as run,
    ):
        assert_clean_shutdown()

    run.assert_called_once()
    assert set(run.call_args.args[0].modules) == {"arch", "debian"}


@pytest.mark.parametrize("value, expected", [("True", True), ("TRUE", True), ("FaLsE", False)])
def test_boolean_settings_match_validation(value, expected):
    env = {
        "DUMPER_MODULES": "arch",
        "DUMPER_DEBUG": value,
        "ARCH_GET_ALL": value,
        "ARCH_GET_AVAILABLE": value,
    }
    with patch.dict("os.environ", env, clear=True):
        assert dumper.config_helper.verify_environment()
        config = dumper.config_helper.generate_from_environment()
        assert dumper.config_helper.verify_module_environments(config)
        dumper.config_helper.populate_module_configurations(config)

    arch, _ = config.modules["arch"]
    assert config.debug is expected
    assert arch.get_all is expected
    assert arch.get_available is expected


def test_interrupt_during_dump_exits_without_sleep(polling_loop):
    config, calls = polling_loop
    calls.single_run.side_effect = KeyboardInterrupt

    assert_clean_shutdown()

    assert calls.mock_calls == [call.single_run(config)]


def test_interrupt_during_sleep_exits_cleanly(polling_loop):
    config, calls = polling_loop
    calls.sleep.side_effect = KeyboardInterrupt

    assert_clean_shutdown()

    assert calls.mock_calls == [call.single_run(config), call.sleep(config.interval)]


def test_failed_run_waits_before_retrying(polling_loop):
    config, calls = polling_loop
    calls.single_run.side_effect = [RuntimeError("temporary failure"), KeyboardInterrupt]

    assert_clean_shutdown()

    assert calls.mock_calls == [
        call.single_run(config),
        call.sleep(config.interval),
        call.single_run(config),
    ]
