"""Bot lane shuffle across year folders."""

import subprocess
import sys
import threading
from pathlib import Path

import pytest

from hexclack import config
from hexclack.music import actions, applescript, bot, browse


def test_shuffle_asks_music_for_the_whole_lane(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, tuple[str, ...]]] = []

    def fake(script: str, *args: str) -> str:
        calls.append((script, args))
        return ""

    monkeypatch.setattr(bot, "osascript", fake)
    bot.play_bot("Discovery", "shuffle")
    assert calls == [(applescript.SHUFFLE_FOLDER, ("Discovery", "Bot"))]


def test_shuffle_releases_lock_after_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    from hexclack.music.errors import MusicError

    def fail(*_args: str) -> str:
        raise MusicError("boom")

    monkeypatch.setattr(bot, "osascript", fail)
    with pytest.raises(MusicError, match="boom"):
        bot.play_bot("Discovery", "shuffle")
    monkeypatch.setattr(bot, "osascript", lambda *_args: "")
    t = threading.Thread(target=bot.play_bot, args=("Discovery", "shuffle"), daemon=True)
    t.start()
    t.join(timeout=2)
    assert not t.is_alive()


@pytest.mark.skipif(sys.platform != "darwin", reason="AppleScript compiler is macOS only")
def test_shuffle_script_compiles(tmp_path: Path) -> None:
    # Compiling checks the playlist reference syntax without touching Music.
    result = subprocess.run(
        ["/usr/bin/osacompile", "-o", str(tmp_path / "shuffle.scpt"), "-"],
        input=applescript.SHUFFLE_FOLDER,
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr


LISTING = "\n".join(
    [
        "\thexclack Shuffle",
        "\thexclack Shuffle favourites",
        "\tRoot playlist",
        "Bot/2026/Discovery\tDiscovery Kiri 2026 December 25",
    ]
)


@pytest.mark.parametrize("saved", [{}, {"blacklist_names": ["Extra"]}])
def test_saved_explore_hides_scratch_shuffle(saved: dict[str, list[str]], monkeypatch: pytest.MonkeyPatch) -> None:
    raw = {
        "pages": ["home"],
        "screens": {
            "home": {
                "kind": "page",
                "keys": {"1,1": {"music": {"action": "explore", "source": "saved"}}},
            }
        },
        "music": {"saved": saved},
    }
    cfg = config.parse(raw)
    action = cfg.screens["home"].keys["1,1"].action
    assert action is not None
    monkeypatch.setattr(browse, "list_playlists", lambda _source: browse.parse_folder_list(LISTING))
    result = actions.run(action.fields)
    assert result is not None
    groups = result["category_list"]
    assert isinstance(groups, dict)
    names = [p["name"] for items in groups["groups"].values() for p in items]
    assert names == ["hexclack Shuffle favourites", "Root playlist"]


def test_cli_saved_explore_hides_scratch_shuffle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from hexclack.music import cli

    path = tmp_path / "config.toml"
    path.write_text('pages = ["home"]\n[screens.home]\nkind = "page"\n')
    monkeypatch.setattr(browse, "list_playlists", lambda _source: browse.parse_folder_list(LISTING))
    cli.run(cli.parse_args(["--config", str(path), "explore", "saved"]))
    assert capsys.readouterr().out == "  2  Other\n"
