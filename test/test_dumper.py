"""Regression tests for the main polling loop."""
from unittest.mock import Mock, call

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
