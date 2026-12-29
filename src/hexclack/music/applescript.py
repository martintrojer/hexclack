"""AppleScript sources and the osascript runner. Values reach scripts through argv, so names never need quoting."""

import subprocess

from hexclack.music.errors import MusicError

TIMEOUT_S = 10  # Music can hang on a modal dialog; a stuck worker would otherwise leak

PLAY_PLAYLIST = """
on run argv
    tell application "Music" to play playlist (item 1 of argv)
end run
"""

OPEN_URL = """
on run argv
    open location (item 1 of argv)
end run
"""

# Year folders: a folder directly under Bot whose name is four digits (Bot/<Year>/<Lane>).
# A lane folder directly under Bot (the old Bot/<Lane> layout) still counts as a lane.
IS_YEAR_NAME = """
on isYearName(n)
	if length of n is not 4 then return false
	repeat with c in characters of n
		if c is not in "0123456789" then return false
	end repeat
	return true
end isYearName
"""

# Lane folder names: lanes inside every Bot/<Year> folder, plus legacy lanes directly under Bot.
BOT_CATEGORIES = (
    IS_YEAR_NAME
    + """
on run argv
	set botName to item 1 of argv
	set AppleScript's text item delimiters to linefeed
	set out to {}
	tell application "Music"
		set botIds to {}
		repeat with b in (every folder playlist whose name is botName)
			set end of botIds to persistent ID of b
		end repeat
		set yearIds to {}
		repeat with f in (every folder playlist)
			try
				if (persistent ID of parent of f) is in botIds then
					if my isYearName(name of f) then
						set end of yearIds to persistent ID of f
					else
						set end of out to name of f
					end if
				end if
			end try
		end repeat
		repeat with f in (every folder playlist)
			try
				if (persistent ID of parent of f) is in yearIds then set end of out to name of f
			end try
		end repeat
	end tell
	return out as text
end run
"""
)

# Playlists inside Bot/<Year>/<Lane> for every year, plus a legacy Bot/<Lane> folder.
BOT_CATEGORY_PLAYLISTS = (
    IS_YEAR_NAME
    + """
on run argv
	set laneName to item 1 of argv
	set botName to item 2 of argv
	set AppleScript's text item delimiters to linefeed
	set out to {}
	tell application "Music"
		set botIds to {}
		repeat with b in (every folder playlist whose name is botName)
			set end of botIds to persistent ID of b
		end repeat
		set yearIds to {}
		repeat with f in (every folder playlist)
			try
				if (persistent ID of parent of f) is in botIds then
					if my isYearName(name of f) then set end of yearIds to persistent ID of f
				end if
			end try
		end repeat
		set laneIds to {}
		repeat with f in (every folder playlist whose name is laneName)
			try
				set pid to persistent ID of parent of f
				if pid is in yearIds or pid is in botIds then set end of laneIds to persistent ID of f
			end try
		end repeat
		if laneIds is {} then return ""
		-- Prefilter by name prefix (Bot names start with their lane) so we don't walk the whole library.
		repeat with p in (every user playlist whose name starts with laneName)
			try
				if (persistent ID of parent of p) is in laneIds then set end of out to name of p
			end try
		end repeat
	end tell
	return out as text
end run
"""
)

PLAY_LATEST = """
on run argv
    tell application "Music"
        set shuffle enabled to false
        play user playlist (item 1 of argv)
    end tell
end run
"""

RENAME_PLAYLIST = """
on run argv
    tell application "Music"
        set name of user playlist (item 1 of argv) to (item 2 of argv)
    end tell
end run
"""

SCRATCH_SHUFFLE_NAME = "hexclack Shuffle"
_SCRATCH_DESCRIPTION = "Temporary playlist rebuilt by hexclack to shuffle a Bot lane across all years."

# One lane folder plays directly. Several (across Bot/<Year> folders, or a legacy Bot/<Lane>)
# are combined into one reusable root playlist, since Music can only play one playlist or folder.
SHUFFLE_FOLDER = (
    IS_YEAR_NAME
    + """
on run argv
	set laneName to item 1 of argv
	set botName to item 2 of argv
	set scratchName to "__SCRATCH_NAME__"
	set scratchDescription to "__SCRATCH_DESCRIPTION__"
	tell application "Music"
		set botIds to {}
		repeat with b in (every folder playlist whose name is botName)
			set end of botIds to persistent ID of b
		end repeat
		set laneIds to {}
		repeat with f in (every folder playlist whose name is laneName)
			try
				set par to parent of f
				set pid to persistent ID of par
				if pid is in botIds then
					set end of laneIds to persistent ID of f
				else if my isYearName(name of par) and (persistent ID of parent of par) is in botIds then
					set end of laneIds to persistent ID of f
				end if
			end try
		end repeat
		if laneIds is {} then error "No folder " & botName & "/<year>/" & laneName
		if (count of laneIds) is 1 then
			set target to first folder playlist whose persistent ID is (item 1 of laneIds)
		else
			-- Only clear a root playlist that hexclack created, never a playlist of the user's own.
			set scratchId to ""
			set candidates to every playlist whose name is scratchName
			if (count of candidates) > 1 then error "More than one playlist is named " & scratchName
			if (count of candidates) is 1 then
				set candidate to item 1 of candidates
				set owned to false
				if (class of candidate) is user playlist then
					set isRoot to false
					try
						get persistent ID of parent of candidate
					on error
						set isRoot to true
					end try
					if isRoot and (smart of candidate is false) then
						if (description of candidate) is scratchDescription then set owned to true
					end if
				end if
				if not owned then error "Playlist " & scratchName & " is not the hexclack scratch playlist"
				set scratchId to persistent ID of candidate
			else
				set created to make new user playlist with properties {name:scratchName, description:scratchDescription}
				set scratchId to persistent ID of created
			end if
			set target to first user playlist whose persistent ID is scratchId
			if (count of tracks of target) > 0 then delete every track of target
			repeat with laneId in laneIds
				set laneFolder to first folder playlist whose persistent ID is (contents of laneId)
				if (count of tracks of laneFolder) > 0 then
					duplicate (every track of laneFolder) to target
				end if
			end repeat
		end if
		set shuffle mode to songs
		set shuffle enabled to true
		play target
	end tell
end run
"""
)
SHUFFLE_FOLDER = SHUFFLE_FOLDER.replace("__SCRATCH_NAME__", SCRATCH_SHUFFLE_NAME).replace(
    "__SCRATCH_DESCRIPTION__", _SCRATCH_DESCRIPTION
)

_FOLDER_PATH = """
            set folderPath to ""
            try
                set folderPath to name of parent of p
                try
                    set folderPath to name of parent of parent of p & "/" & folderPath
                end try
            end try
"""

# Play the playlist whose name and folder path both match (user or subscription).
PLAY_PLAYLIST_IN_FOLDER = f"""
on run argv
    set playlistName to item 1 of argv
    set wantFolder to item 2 of argv
    tell application "Music"
        repeat with p in (every user playlist whose name is playlistName)
{_FOLDER_PATH}
            if folderPath is wantFolder then
                play p
                return
            end if
        end repeat
        repeat with p in (every subscription playlist whose name is playlistName)
{_FOLDER_PATH}
            if folderPath is wantFolder then
                play p
                return
            end if
        end repeat
    end tell
    error "No playlist " & playlistName & " in folder " & wantFolder
end run
"""

# One line per playlist: folderPath \\t name (subscription = Apple curated).
LIST_SUBSCRIPTION_FOLDERS = f"""
on run argv
    set out to ""
    tell application "Music"
        repeat with p in (every subscription playlist)
{_FOLDER_PATH}
            set out to out & folderPath & tab & name of p & linefeed
        end repeat
    end tell
    return out
end run
"""

# One line per user playlist: folderPath \\t name.
LIST_USER_FOLDERS = f"""
on run argv
    set out to ""
    tell application "Music"
        repeat with p in (every user playlist)
{_FOLDER_PATH}
            set out to out & folderPath & tab & name of p & linefeed
        end repeat
    end tell
    return out
end run
"""

# One line per Apple-curated playlist: folder path, name, then comma-separated track years.
SUBSCRIPTION_YEARS = f"""
on run argv
    set out to ""
    tell application "Music"
        repeat with p in (every subscription playlist)
{_FOLDER_PATH}
            set AppleScript's text item delimiters to ","
            set out to out & folderPath & tab & name of p & tab & ((year of every track of p) as text) & linefeed
        end repeat
    end tell
    return out
end run
"""


def osascript(script: str, *args: str, timeout: float = TIMEOUT_S) -> str:
    """Run an AppleScript with positional arguments and return its output. Raises MusicError."""
    try:
        result = subprocess.run(
            ["/usr/bin/osascript", "-", *args],
            input=script,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as err:
        raise MusicError("osascript timed out") from err
    if result.returncode != 0:
        raise MusicError(f"osascript failed: {result.stderr.strip()}")
    return result.stdout.strip()
