"""Offline checks for delivery to a watched directory and subsequent cache hits."""

import os
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

import dumper
from distrodumper import Configuration, file_helper


NAME = "release.torrent"
URL = "https://example.invalid/release.torrent"
DATA = b"complete torrent contents"


@pytest.fixture
def config(tmp_path):
    cache = tmp_path / "cache"
    dump = tmp_path / "dump"
    cache.mkdir()
    dump.mkdir()
    return Configuration(requested_modules=[], cache_dir=str(cache), dump_dir=str(dump))


@pytest.fixture
def get(monkeypatch):
    scraper = Mock()
    scraper.get.return_value.content = DATA
    monkeypatch.setattr(file_helper.cloudscraper, "create_scraper", lambda: scraper)
    return scraper.get


def test_interrupted_download_is_retried_then_skipped_after_delivery(config, get):
    module = Mock()
    module.create_worker.return_value.dump.side_effect = lambda: {NAME: URL}
    config.modules = {"example": (None, module)}
    get.side_effect = [KeyboardInterrupt, Mock(content=DATA)]

    with pytest.raises(KeyboardInterrupt):
        dumper.single_run(config)

    assert not list(Path(config.cache_dir).iterdir())
    assert not list(Path(config.dump_dir).iterdir())
    dumper.single_run(config)
    assert Path(config.dump_dir, NAME).read_bytes() == DATA
    assert Path(config.cache_dir, NAME).read_bytes() == DATA

    # A watching client can consume the file between polls.
    Path(config.dump_dir, NAME).unlink()
    dumper.single_run(config)
    assert get.call_count == 2
    assert not Path(config.dump_dir, NAME).exists()


def test_legacy_empty_cache_entry_is_retryable(config, get):
    cached = Path(config.cache_dir, NAME)
    cached.touch()
    Path(config.cache_dir, "other.torrent").write_bytes(DATA)
    Path(config.cache_dir, "directory").mkdir()

    assert file_helper.get_files_in_cache(config) == {"other.torrent"}
    assert file_helper.download(config, NAME, URL)
    assert cached.read_bytes() == Path(config.dump_dir, NAME).read_bytes() == DATA


def test_cache_scan_continues_if_a_file_disappears(config):
    Path(config.cache_dir, NAME).write_bytes(DATA)
    with os.scandir(config.cache_dir) as entries:
        kept = next(entries)

    removed = Mock()
    removed.is_file.return_value = True
    removed.stat.side_effect = FileNotFoundError

    with patch.object(os, "scandir") as scan:
        scan.return_value.__enter__.return_value = [removed, kept]
        assert file_helper.get_files_in_cache(config) == {NAME}


def test_empty_response_does_not_count_as_delivery(config, get):
    get.return_value.content = b""
    assert not file_helper.download(config, NAME, URL)
    assert not list(Path(config.cache_dir).iterdir())
    assert not list(Path(config.dump_dir).iterdir())


def test_http_error_preserves_existing_files(config, get):
    cached = Path(config.cache_dir, NAME)
    delivered = Path(config.dump_dir, NAME)
    cached.write_bytes(b"cached")
    delivered.write_bytes(b"delivered")
    get.return_value.raise_for_status.side_effect = OSError("HTTP error")

    assert not file_helper.download(config, NAME, URL)
    assert cached.read_bytes() == b"cached"
    assert delivered.read_bytes() == b"delivered"


@pytest.mark.parametrize("error", [OSError("copy failed"), KeyboardInterrupt()])
def test_partial_copy_never_replaces_previous_delivery(config, get, monkeypatch, error):
    delivered = Path(config.dump_dir, NAME)
    delivered.write_bytes(b"previous delivery")
    visible_during_copy = []

    def partial_copy(source, target):
        Path(target).write_bytes(Path(source).read_bytes()[:3])
        visible_during_copy.append((delivered.read_bytes(), file_helper.get_files_in_cache(config)))
        raise error

    monkeypatch.setattr(file_helper.shutil, "copy", partial_copy)
    if isinstance(error, KeyboardInterrupt):
        with pytest.raises(KeyboardInterrupt):
            file_helper.download(config, NAME, URL)
    else:
        assert not file_helper.download(config, NAME, URL)

    assert visible_during_copy == [(b"previous delivery", set())]
    assert not list(Path(config.cache_dir).iterdir())
    assert list(Path(config.dump_dir).iterdir()) == [delivered]
    assert delivered.read_bytes() == b"previous delivery"


@pytest.mark.parametrize("failed_dir", ["dump", "cache"])
def test_failed_rename_leaves_no_cache_marker(config, get, monkeypatch, failed_dir):
    cache = Path(config.cache_dir)
    dump = Path(config.dump_dir)
    replace = os.replace

    def fail_rename(source, target):
        if Path(target).parent.name == failed_dir:
            raise OSError("rename failed")
        replace(source, target)

    monkeypatch.setattr(file_helper.os, "replace", fail_rename)
    assert not file_helper.download(config, NAME, URL)
    assert not list(cache.iterdir())
    if failed_dir == "cache":
        # Once delivered, a file may already have been consumed. Never roll it back.
        assert (dump / NAME).read_bytes() == DATA
    else:
        assert not list(dump.iterdir())

    monkeypatch.setattr(file_helper.os, "replace", replace)
    assert file_helper.download(config, NAME, URL)
    assert (cache / NAME).read_bytes() == (dump / NAME).read_bytes() == DATA


def test_shared_cache_and_dump_directory(config, get):
    config.dump_dir = config.cache_dir
    assert file_helper.download(config, NAME, URL)
    assert Path(config.dump_dir, NAME).read_bytes() == DATA
    assert file_helper.get_files_in_cache(config) == {NAME}
