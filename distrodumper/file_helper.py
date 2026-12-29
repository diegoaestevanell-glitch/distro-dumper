""" Module containing useful(?) file related things. """

# System imports.
import os
import shutil

from logging import LoggerAdapter
from pathlib import Path
from tempfile import TemporaryDirectory

# 3rd-party imports.
import cloudscraper

# Custom imports.
from distrodumper import Configuration, HTTP_TIMEOUT
from distrodumper.logging import get_logger


####################################################################################################
###                                                                                              ###
###                                 Constants & Global Variables                                 ###
###                                                                                              ###
####################################################################################################


# Logger to handle console out.
_LOGGER: LoggerAdapter = get_logger("FILE_HELPER")


####################################################################################################
###                                                                                              ###
###                                         Data Classes                                         ###
###                                                                                              ###
####################################################################################################


def get_files_in_cache(config: Configuration) -> set[str]:
    """
    Get filenames of non-empty files in the cache directory.

    ### Arguments
    - config : Configuration
      Basic program configuration to get the cache directory from.

    ### Returns:
    - set[str]: A set of filenames to skip on this run.
    """

    # Older versions could leave empty files behind when a download was interrupted.
    cached = set()
    with os.scandir(config.cache_dir) as entries:
        for entry in entries:
            try:
                if entry.is_file() and entry.stat().st_size:
                    cached.add(entry.name)
            except FileNotFoundError:
                # The file was removed while we were scanning.
                continue
    return cached


def _deliver(config: Configuration, filename: str, content: bytes) -> None:
    """Publish a complete file to the watched directory before marking it as cached."""
    cache = Path(config.cache_dir)
    dump = Path(config.dump_dir)

    # Stage on each destination filesystem so each rename is atomic, even across mounts.
    with TemporaryDirectory(dir=cache, prefix=".dumper-") as cache_stage:
        pending = Path(cache_stage) / "payload"
        pending.write_bytes(content)

        if not cache.samefile(dump):
            with TemporaryDirectory(dir=dump, prefix=".dumper-") as dump_stage:
                delivery = Path(dump_stage) / "payload"
                shutil.copy(pending, delivery)
                delivery.replace(dump / filename)

        # A failed cache rename may cause a retry. Never remove an already delivered file.
        pending.replace(cache / filename)


def download(config: Configuration, filename: str, url: str) -> bool:
    """
    Download a file from a specified url to a specified filename.
    The directory the file will be placed in is pulled from the supplied Configuration object.

    ### Arguments
    - config : Configuration
      An initialized configuration object that can supply the cache- and dump-directories to use.
    - filename : str
      The name of the file to download the data into.
    - url : str
      The url to fetch the file data from.

    ### Returns:
    - bool: `True` if the file was delivered and cached, `False` otherwise.
    """

    _LOGGER.debug(f"Downloading {url} as {filename}")

    try:
        scraper = cloudscraper.create_scraper()
        resp = scraper.get(url, allow_redirects=True, timeout=HTTP_TIMEOUT)
        resp.raise_for_status()
        if not resp.content:
            _LOGGER.error(f"Empty response when downloading {url}")
            return False

        _LOGGER.debug(f"File-length: {len(resp.content)}")
        _deliver(config, filename, resp.content)
    except Exception as exc:  # pylint: disable=broad-exception-caught
        _LOGGER.error(f"Failed to download or deliver {filename} from {url}: {exc!r}", exc_info=exc)
        return False

    return True
