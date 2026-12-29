"""Bot playlists: dated playlists inside lane folders under Music's Bot/<Year> folders."""

import re
import threading
from datetime import date, datetime
from typing import Literal

from hexclack.music.applescript import (
    BOT_CATEGORIES,
    BOT_CATEGORY_PLAYLISTS,
    PLAY_LATEST,
    RENAME_PLAYLIST,
    SHUFFLE_FOLDER,
    osascript,
)
from hexclack.music.errors import MusicError

BOT_FOLDER = "Bot"
# Different lanes share one scratch playlist, so rebuild and play one shuffle at a time.
_SHUFFLE_LOCK = threading.Lock()
# Bot playlists end in a date such as "2026 October 2".
DATED = re.compile(r" (\d{4} [A-Z][a-z]+ \d{1,2})$")
# Same convention but year omitted: "October 2" — repaired by inserting a year.
_MONTH = "January|February|March|April|May|June|July|August|September|October|November|December"
MONTH_DAY = re.compile(rf" ({_MONTH}) (\d{{1,2}})$")


def playlist_date(name: str) -> date | None:
    """Return the date at the end of a Bot playlist name, if it has one."""
    match = DATED.search(name)
    if match is None:
        return None
    try:
        return datetime.strptime(match.group(1), "%Y %B %d").date()
    except ValueError:
        return None


def playlist_extra(name: str) -> str | None:
    """Text between the category (first word) and the date suffix, if any.

    'Jazz DNA 2026 September 28' → 'DNA'; 'Beats 2026 October 23' → None.
    """
    match = DATED.search(name)
    if match is None:
        return None
    prefix = name[: match.start()].strip()
    parts = prefix.split(None, 1)
    return parts[1] if len(parts) > 1 else None


EXTRA_MAX = 12  # metadata row character cap (ellipsis if longer)


def clip_extra(extra: str, max_chars: int = EXTRA_MAX) -> str:
    """Cap the metadata line so long names do not shrink the date/year rows."""
    if max_chars < 1:
        return ""
    if len(extra) <= max_chars:
        return extra
    if max_chars == 1:
        return "…"
    return extra[: max_chars - 1].rstrip() + "…"


def playlist_rows(name: str) -> tuple[str | None, str, str] | None:
    """Split a dated playlist name into (metadata|None, 'Oct 2', '2026') for key rows."""
    d = playlist_date(name)
    if d is None:
        return None
    day = f"{d.strftime('%b')} {d.day}"
    year = str(d.year)
    extra = playlist_extra(name)
    return (clip_extra(extra) if extra else None, day, year)


def playlist_label(name: str) -> str:
    """Single-line label for tests/logs: 'DNA 2026 Sep 28' or '2026 Oct 2'."""
    rows = playlist_rows(name)
    if rows is None:
        return name
    extra, day, year = rows
    return f"{extra} {year} {day}" if extra else f"{year} {day}"


def name_with_year(name: str, year: int) -> str | None:
    """Insert year before a trailing 'Month D' suffix. None if the name is not that shape."""
    if playlist_date(name) is not None:
        return None
    match = MONTH_DAY.search(name)
    if match is None:
        return None
    return f"{name[: match.start()]} {year} {match.group(1)} {match.group(2)}"


def repair_missing_year(name: str, year: int | None = None) -> str | None:
    """Rename a Music playlist that ends in Month D so it includes year. Returns the new name."""
    new_name = name_with_year(name, year if year is not None else date.today().year)
    if new_name is None:
        return None
    osascript(RENAME_PLAYLIST, name, new_name)
    return new_name


def bot_categories() -> list[tuple[str, int]]:
    """Lane folders under Music's Bot/<Year> folders (plus legacy lanes directly under Bot).

    Sorted by name, with playlist counts across all years. A lane present in several years is listed once.
    """
    names = sorted({n for n in osascript(BOT_CATEGORIES, BOT_FOLDER).splitlines() if n}, key=str.casefold)
    return [(n, len([p for p in osascript(BOT_CATEGORY_PLAYLISTS, n, BOT_FOLDER).splitlines() if p])) for n in names]


def dated_playlists(category: str, *, repair_year: int | None = None) -> list[str]:
    """Dated playlists in Bot/<Year>/<category> across all years, newest first.

    Same-date ties prefer the lexicographically greater name (matches the old
    max((date, name)) pick used by latest_playlist).

    Names that end in Month D without a year are renamed in Music to insert
    repair_year (default: today's year), then included. Only playlists in that
    Bot lane (in any year folder) are considered, so a yearless name elsewhere is left alone.
    """
    names = osascript(BOT_CATEGORY_PLAYLISTS, category, BOT_FOLDER).splitlines()
    year = repair_year if repair_year is not None else date.today().year
    dated: list[tuple[date, str]] = []
    for name in names:
        if not name:
            continue
        d = playlist_date(name)
        if d is not None:
            dated.append((d, name))
            continue
        repaired = repair_missing_year(name, year)
        if repaired is not None and (d := playlist_date(repaired)) is not None:
            dated.append((d, repaired))
    dated.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [name for _d, name in dated]


def page_items[T](names: list[T], page: int, capacity: int) -> tuple[list[T], bool]:
    """Slice items for one deck page.

    capacity is how many content slots exist when Next takes a chrome slot.
    free = capacity + 1 slots after Home can hold items or Next. A last page
    with remaining <= free shows all remaining and has_next False.
    """
    if capacity < 1 or page < 0:
        return [], False
    free = capacity + 1
    start = 0
    current = 0
    while True:
        remaining = len(names) - start
        if remaining <= 0:
            return [], False
        if remaining <= free:
            items, has_next = names[start:], False
        else:
            items, has_next = names[start : start + capacity], True
        if current == page:
            return items, has_next
        if not has_next:
            return [], False
        start += capacity
        current += 1


def page_category_items[T](
    categories: list[T],
    page: int,
    *,
    first_capacity: int,
    later_capacity: int,
) -> tuple[list[T], bool]:
    """Page explore/saved categories: first page reserves an Any slot, later pages do not."""
    if page < 0 or first_capacity < 1 or later_capacity < 1:
        return [], False
    first_free = first_capacity + 1
    n = len(categories)
    if n <= first_free:
        return (categories, False) if page == 0 else ([], False)
    if page == 0:
        return categories[:first_capacity], True
    return page_items(categories[first_capacity:], page - 1, later_capacity)


def latest_playlist(category: str) -> str:
    """Return the newest dated playlist in Bot/<Year>/<category>, across all years."""
    names = dated_playlists(category)
    if not names:
        raise MusicError(f"No dated playlists for {category!r}")
    return names[0]


def play_bot(category: str, mode: Literal["latest", "shuffle"]) -> None:
    if mode == "latest":
        osascript(PLAY_LATEST, latest_playlist(category))
    else:
        with _SHUFFLE_LOCK:
            osascript(SHUFFLE_FOLDER, category, BOT_FOLDER)
