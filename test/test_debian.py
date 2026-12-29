"""Offline checks for Debian release indexes."""
from unittest.mock import Mock, patch

from distrodumper.modules.debian import DebianConfiguration, DebianWorker


def test_debian_skips_anchors_without_links_and_keeps_matching_torrents():
    filename = "debian-13.0.0-amd64-netinst.iso.torrent"
    html = (
        '<a id="releases"></a>'
        '<a href="../">Parent Directory</a>'
        f'<a href="{filename}">Download</a>'
        '<a href="debian-edu-13.0.0-amd64-netinst.iso.torrent">Education</a>'
    )
    worker = DebianWorker(DebianConfiguration(["amd64"], ["cd"]))
    with patch("requests.get", return_value=Mock(text=html)):
        assert worker.dump() == {
            filename: f"https://cdimage.debian.org/debian-cd/current/amd64/bt-cd/{filename}",
        }


def test_debian_continues_to_next_index_after_empty_page():
    filename = "debian-13.0.0-arm64-netinst.iso.torrent"
    pages = [Mock(text=""), Mock(text=f'<a href="{filename}">Download</a>')]
    worker = DebianWorker(DebianConfiguration(["amd64", "arm64"], ["cd"]))
    with patch("requests.get", side_effect=pages):
        assert worker.dump() == {
            filename: f"https://cdimage.debian.org/debian-cd/current/arm64/bt-cd/{filename}",
        }
