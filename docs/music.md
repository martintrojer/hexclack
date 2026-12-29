# Apple Music

Deck actions and `sd-music` share the same music implementation. Music playback uses AppleScript; the daemon's live widget also uses ScriptingBridge and macOS notifications.

## CLI

```sh
sd-music playlist 'Example Playlist'
sd-music --config ~/.config/hexclack/config.toml station mine
sd-music --config ~/.config/hexclack/config.toml list
sd-music --config ~/.config/hexclack/config.toml explore curated
sd-music --config ~/.config/hexclack/config.toml explore saved
sd-music bot Jazz latest
sd-music bot Jazz shuffle
sd-music stale --years 2
```

`station`, `list`, and `explore` use the `[music]` tables in the selected config. There are no built-in personal station IDs. The other commands do not require a deck layout/config file. See [config.md](config.md) for stations, favourites, and browse blacklists.

## Music pad

Typical Music page (after Home): **Stations**, **Favourites**, **Mine**, **Bot**, **Curated**.

| Key | Behaviour |
| --- | --- |
| Stations | Hardcoded `[music.stations]` aliases |
| Favourites | Opens an ephemeral list of `[music.curated].favourites` (tap a name to play) |
| Mine | Browse **user** playlists by top-level folder (blacklist) |
| Bot | Dated Bot category folders (tap latest / hold shuffle / double list). Hand-wired per-category keys, or one `music = { action = "bot_lanes" }` key that lists the lane folders under the `Bot/<Year>` folders when pressed, so a new lane needs no config change |
| Curated | Browse **subscription** (Apple curated) playlists already in the library by top-level folder |

Playlist names refer to your Music library. Bot playlists live in `Bot/<Year>/<Lane>` (for example `Bot/2026/Jazz`); a lane folder left directly under `Bot` still works. Bot actions treat a four-digit folder directly under `Bot` as a year folder and gather each lane across all years; `latest` selects the newest playlist with a trailing date such as `Jazz 2026 October 2`, `shuffle` plays that lane's tracks across all years, and `list` queries Music for dated playlists in that lane across all years and opens an ephemeral deck page (newest first; keys show metadata / month-day / year on separate rows, metadata capped; Next when needed; Home clears it). A name that ends in `Month D` without a year is renamed in Music to insert the current year, then listed.

When only one folder holds the lane, `shuffle` plays that folder directly. When the lane exists in several years (or also in the old layout), hexclack refills one reusable `hexclack Shuffle` playlist at the top level of the Music library, outside `Bot`, with the tracks from all of that lane's folders and plays it with shuffle on. Copying into this playlist does not add duplicates to the library. hexclack recognizes its playlist by the description it sets and refuses to clear another playlist with the same name.

Favourites and Bot list pages share the same ephemeral chrome (Home, items, Next). Curated/Mine open a page of **pre-picked** playlists (Home; on the first page only, one pick from the full pool labeled **Any**; then one pick per top-level folder; Next). Each category key shows the playlist name with the category in a smaller row under it; **tap** plays the pick, **double** replaces the page with that folder’s full playlist list (alphabetical, same Home/Next chrome; no second Music query). Folder-list keys use **stable per-name tints** (hash of the playlist name); Favourites stay plain; Bot lists keep per-open shuffled colours. Any is tap-only. Home from the folder list exits to the deck home; re-open Mine/Curated for another folder or a new roll. Busy-dim covers the AppleScript wait; after 1 s a still-busy key also shows an hourglass. Defaults blacklist Apple's weekly personal mixes (curated names), and the `Bot` folder and `hexclack Shuffle` playlist (saved); put `Demo`, `Now/History`, and similar in config.

`stale` ranks Apple-curated playlists by the share of dated tracks released within the selected number of calendar years, then median year. It skips weekly personal mixes. Missing/zero years are ignored. Library names and years are read locally and are not sent to hexclack services.

## Live widgets

- `now-playing` shows artwork while playing and a dimmed cover while paused.
- `now-playing-love` follows the current track's favourite state.
- Action feedback is displayed immediately, then reconciled with Music's real state.
- Notifications are debounced; a settle read corrects transient transport state.
- Polling should not launch Music. Timeouts and automation failures become action errors rather than terminating the daemon.

macOS may ask for Automation permission to control Music. Artwork is fetched at runtime and is not distributed in this repository.
