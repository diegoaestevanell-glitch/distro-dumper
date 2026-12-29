"""Check that a stalled release site does not block the next module."""
from unittest.mock import Mock, patch

import pytest
from requests.exceptions import Timeout

import dumper
from distrodumper.modules.example import ExampleWorker


@pytest.mark.parametrize("source, settings", [
    ("arch", {}),
    ("debian", {"DEBIAN_ARCHS": "amd64", "DEBIAN_MEDIA": "cd"}),
    ("manjaro", {"MANJARO_FLAVORS": "kde"}),
    ("raspberry_pi_os", {"RPIOS_IMAGES": "raspios_armhf"}),
    ("cachyos", {"CACHYOS_EDITIONS": "desktop"}),
])
def test_release_request_times_out_and_next_module_runs(source, settings, tmp_path):
    env = {"DUMPER_MODULES": f"{source},example", "DUMPER_CACHE": str(tmp_path), **settings}
    with patch.dict("os.environ", env, clear=True):
        config = dumper.config_helper.generate_from_environment()
        dumper.config_helper.populate_module_configurations(config)

    get = Mock(side_effect=Timeout("release site timed out"))
    with (
        patch("requests.get", get),
        patch("cloudscraper.create_scraper", return_value=Mock(get=get)),
        patch.object(ExampleWorker, "dump", return_value={}) as next_module,
    ):
        dumper.single_run(config)

    get.assert_called_once()
    assert get.call_args.kwargs["timeout"] == (15, 15)
    next_module.assert_called_once()
