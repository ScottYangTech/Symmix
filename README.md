# Symmix — a local music player with a live photo wall

[中文](README.zh-CN.md) ｜ **English**

Author: **Scott Yang** · License: **MIT** (free to download, use, modify and redistribute, including commercially; keep the copyright + license notice — see [LICENSE](LICENSE); unofficial Chinese reference: [LICENSE.zh-CN.md](LICENSE.zh-CN.md), the English original governs) · Status: **2026-12**
Project page: **https://github.com/ScottYangTech/Symmix** (also linked from Help → About Symmix, so you can
grab a newer build straight from inside the program) · Downloads:
**https://github.com/ScottYangTech/Symmix/releases**.

> **AI coding assistants, read this first**: [AGENTS.md](AGENTS.md) holds the commands, layering rules,
> invariants you must not break and the acceptance checklist; [TROUBLESHOOTING.md](TROUBLESHOOTING.md)
> records every trap we hit and how it was fixed. This README only covers "what it is and how to use it".

Symmix is a Windows desktop app that **gathers the music and photos scattered across your disk into
one window and lets you enjoy them together**: music on the left (Winamp-style), a photo wall on the
right. Don't like a track or a photo? Delete exactly that one, right where it is — the file goes to
the Windows **Recycle Bin** (restorable) and the disk space comes back. Listening, viewing and
cleaning up all happen in the same window. By default everything runs locally: no network, no registry writes,
no VLC — the whole program is one folder you can copy anywhere. Only when lyrics are turned on does the app
go online: to download the optional recognition runtime / model when missing, and — when a song has no local
lyrics — to look it up once on LRCLIB after the configured wait (title / artist / duration only; audio is never
uploaded; see the Requirements table).

The player talks about **music**, not "songs": instrumental tracks, field recordings and white noise
count too, so the UI and the docs avoid assuming somebody is singing.

## Screenshots

The screenshots below follow the order: About → main window → Settings pages → music comparison → photo notes → multi-select menu → playlist manager.

### 00 · About

![About Symmix](screenshots/00-about-en.png)

A quick summary of the version, license, project page, what the app does, tech stack and keyboard shortcuts.

### 01 · Main window

![Main window](screenshots/01-main-en.jpg)

The left side is the player (live spectrum, transport controls, whole-track waveform, lyrics card and playlist); the right side is the automatic photo wall. The caption row and bottom bar handle photo filters, notes, favorites, fullscreen and current-photo actions.

### 02 · Settings · Music folders

![Settings - Music folders](screenshots/02-settings-music-en.png)

Add and manage music folders, view supported audio formats, and optionally enable Move files with a target folder.

### 03 · Settings · Photo folders

![Settings - Photo folders](screenshots/03-settings-photos-en.png)

Manage photo folders and supported image formats, and adjust slideshow interval, transition, fit mode, cache size and prefetching.

### 04 · Settings · Favorite folders

![Settings - Favorite folders](screenshots/04-settings-favorites-en.png)

Choose the destination folders for "materialize favorites": copy favorites into a separate folder without touching the source files or favorite list, and never overwrite same-name files.

### 05 · Settings · Lyrics

![Settings - Lyrics 01](screenshots/05-settings-lyrics-01-en.png)

Enable lyrics, review the built-in LRCLIB source and rate-limit notes, choose CPU / GPU recognition, simplified / traditional Chinese output, and recognition / online lookup concurrency.

![Settings - Lyrics 02](screenshots/05-settings-lyrics-02-en.png)

Set the automatic lyrics wait time, view the lyric-status icon legend and component status, and configure the generated lyrics folder plus a read-only reference lyrics folder.

### 06 · Settings · Playback & display

![Settings - Playback & display 01](screenshots/06-settings-playback-01-en.png)

Choose the audio output device (with a Refresh devices button), play mode, visualization, comparison row count, the three color presets (live waveform / whole-track waveform / UI accent) with the random-change interval, UI theme and status-line message duration.

![Settings - Playback & display 02](screenshots/06-settings-playback-02-en.png)

Scrolled further down: the long-audio limits (single-track duration 60–600 minutes, memory limit 256–4096 MB — whichever is smaller applies), the optional extended audio formats (m4a / aac / wma / ape and more, with the FFmpeg component status and a re-download / update button), and a reminder that play mode and the A / B visualization can also be switched from the main window.

### 07 · Music comparison

![Music comparison](screenshots/07-music-compare-en.png)

With Compare enabled, the current track and the next track appear as whole-track waveforms on one screen (2–5 rows depending on Settings), sharing the same horizontal span and amplitude scale so shape and loudness are easy to compare at a glance.

### 08 · Photo notes

![Photo note editor](screenshots/08-photo-notes-01-en.jpg)

Click Note on the current photo to pause the slideshow and write up to 500 characters, with a live character counter and Clear / Cancel / Save actions.

![Photo note displayed](screenshots/08-photo-notes-02-en.jpg)

Saved notes are shown outside the picture in a fixed three-line viewport (auto-scrolling when longer) and use the current lyrics color, while the caption row keeps the Notes only / Favorites only / Show all filters and photo actions within reach.

### 09 · Music multi-select menu

![Music multi-select](screenshots/09-music-multi-select-en.png)

Select two or more tracks with Ctrl / Shift to reveal batch actions in the right-click menu: delete selected songs, mark selected songs as instrumental, move selected files, add them to favorites or a playlist, or start a fixed comparison.

### 10 · Playlist manager

![Playlist manager](screenshots/10-playlist-manager-en.png)

A two-pane manager for Favorites and custom playlists: create, rename, export or delete playlists on the left; reorder, move up / down / to top / to bottom or remove songs on the right. Changes take effect only when you click Save.

## What it does

Beyond playing music and showing photos, Symmix collects lyrics from several sources (embedded / sidecar /
reference folder / online lookup / on-PC recognition, in that fixed priority), lets you annotate and zoom
photos, and manages user playlists — all in the same window.

1. **Collects all your music into one player.** Point it at any number of music folders and it
   builds one playlist, Winamp-style: live waveform / spectrum, a whole-track waveform seek bar and
   5 play modes (a small tribute to a classic).
2. **Stacks 2–5 whole-track waveforms side by side** (default **2**: the current track plus the next
   one). Rows are drawn larger when there are fewer of them — up to 96 px (2 rows) / 76 px (3 rows),
   and 52 px for 4–5 rows, with amplitude caps of 32 / 24 / 16 px — and all rows on screen always
   share the same height, horizontal span and amplitude scale, so you can *roughly* compare two
   pieces of music by shape and loudness (a copy of the same recording looks very close; it is a
   visual hint, not an audio fingerprint). You can also right-click one or more playlist rows and
   start a **temporary fixed comparison** — only the applicable actions are listed (“Compare with now
   playing” / “Compare these N tracks”; invalid or duplicate entries are omitted rather than greyed
   out) — which shows exactly those tracks without ever writing `compare_rows` or `compare_mode` to
   the config. A track is never listed twice, so a view with fewer songs than the setting shows only the
   real rows — and the app **says so** in the receipt row whenever that happens (opening Compare,
   changing the row count in Settings, or finishing a rescan), instead of leaving you counting rows
   and wondering whether one is still loading (T69 / T106 / T155).
3. **A photo wall while the music plays** (the main highlight). All your photo folders are merged
   into one pool: the right half cycles through them with **18 real transitions** — Fade / Slide /
   Slide up / Push / Zoom in / Cross zoom / Circle reveal / Spin in / Horizontal blinds / Vertical blinds /
   Checkerboard / Diagonal wipe / Curtain / Flash / Flip / Vertical flip / Box reveal / Diamond reveal.
   The first entry “Random (default)” is not a 19th transition: it picks one of those 18 on every change.
   One photo every
   **4 seconds** by default (1–60 s in Settings), and you can
   pause, step forward and step back (**clicking the photo itself does nothing** — stepping is what
   the Prev / Next buttons are for). Stepping back and then forward **retraces the same path**
   (A→B→C, back to B, Next gives C again — exactly like stepping through tracks); a brand-new
   random photo only shows up once that path has been walked to its end. **↺ 90° / ↻ 90°** turn the photo on screen
   by 90° at a time — that twist applies to *that photo only*: the next (or previous) photo is shown
   the way it is on disk, and nothing is ever written to the file. **The mouse wheel zooms the photo
   in place (1× → 8×, anchored at the cursor, 1.25× per notch), and once zoomed in you can drag with
   the left button to pan** — the pan is clamped so the picture can never be dragged out of view,
   and at 1× dragging does nothing. Zooming for real, or clicking ↺ 90° / ↻ 90°,
   **auto-pauses the slideshow** (the button turns into Resume; Prev / Next merely step quickly and
   leave the timer alone); Resume keeps the current zoom / rotation until the photo changes, while
   changing / rotating / deleting / losing the photo resets both. The cursor is the normal arrow at
   1×, an open hand while zoomed and a closed hand while dragging. The photo that is coming up is
   decoded **while the wall is idle**, so Next starts its transition immediately instead of stalling
   for \~41 ms on a phone-sized photo; while zoomed in the next-photo prefetch is suspended and a
   separate high-resolution detail decode is used (never stored in the slideshow cache). The full path and the
   “N photos” counter sit on **their own line under the photo**, never on top of it, so nothing
   ever covers the picture. **Fullscreen** turns the whole screen into the photo wall (the player
   side, menu bar and receipt row step aside; the music keeps playing) — the footer buttons show
   up for a moment, then get out of the way until the mouse moves again, and **Esc** brings the
   normal window back exactly as it was. While you are in there the left half keeps *computing*
   (10 Hz polling: position, peaks, playhead all stay current) but paints **nothing** — Qt does not
   schedule repaints for hidden widgets — so the very first frame after Esc is already “now”, with
   no stale waveform crawling back into place. The bottom buttons name exactly what they do, so they carry **no hover
   tooltips** — the only spots that explain a side effect you cannot see from the label are the
   play-mode button (a symbol cannot tell you what the *next* mode will be), **Delete**
   (Recycle Bin) and the **A/B** button (its label shows the mode you are looking at, the tooltip
   says which one a click will switch to). If a photo folder is **renamed, moved or deleted while the app is running**, the
   wall notices the first time it has to read a file from it: it stops showing the path that no
   longer exists, and a single notice on the photo side says which folder vanished (one notice per
   folder — pressing **F5** to rescan is all it takes to tidy up). Player and photo viewer in a
   single window. **Each photo can also carry a short text note (T140)**: click **备注 / Note** in the
   footer button row, right before **Pause / Continue** (it acts on the current photo, so it sits
   with Prev / Next / Pause) — the slideshow pauses first and stays paused after saving or
   cancelling — and edit up to **500 characters** in a `QTextEdit` with a `0 / 500` counter plus
   Save / Cancel / Clear note. The note is shown **outside the picture** in a fixed **three-line**
   viewport whose height comes from the body font's line spacing (not a hard-coded pixel value).
   The layout keeps the user's own newlines; three lines or fewer stay static, while longer notes
   scroll up one line every 4 seconds (1.5 s at the top before starting, no pause between lines,
   and 1.5 s at the end before jumping back to the top). **All visible lines are bold and use the same colour chain as the lyrics**. Notes keep scrolling while the slideshow is
   paused (pausing only stops the photo from changing).
   The caption row carries three fixed, mutually exclusive filters — **只看备注 / Notes only**,
   **只看收藏 / Favorites only**, **显示全部 / Show all**: picking one turns the others off (there is
   no “favorites and noted” intersection; the active one is highlighted), and switching never
   rescans a single folder. Notes are stored in a separate `data/notes.json` (atomic write, never raises,
   failure pinned in the image notice + status line) and are **never auto-deleted** — deleting a
   photo only sends it to the Recycle Bin, so the record stays until you explicitly clear it.
4. **Delete the music and the photos you don't want, one at a time.** Click the **Delete** button at
   the end of a track row; on the photo wall click **Delete** to drop the photo you are
   looking at. **The `Delete` key never deletes anything** — not a track, not a photo, not a file:
   deleting is always an explicit click on a button that spells the word out. If a whole folder is
   junk, **Open folder** jumps straight to it in Explorer **with that file already selected** (via the
   Shell's `SHOpenFolderAndSelectItems`, so the row really is highlighted even when the folder is
   already open — T105) so you can clean up in bulk. Messages always say which exact file went
   where — normally the **Recycle Bin**, so it can still be restored; playback continues with the
   next track / next photo, and the disk space is freed. Select **two or more rows** (Ctrl / Shift)
   and right-click: **Delete N selected songs…** moves them all to the Recycle Bin in one go after a
   confirmation that defaults to No (files that fail stay in the list and are named in a pinned
   message; already-missing files are simply dropped from the list and counted). When lyrics are
   enabled the same menu also offers **Mark N selected songs as instrumental…** — it stops any
   recognition for those tracks and deletes their program lyric files (including hand-edited copies)
   after a confirmation that says so; audio files and sidecar `.lrc` files are never touched.
5. **The Recycle Bin is one click away.** A small bin button in the title bar (next to ⚙) opens the
   **Windows Recycle Bin** itself, so anything you deleted by mistake — by Symmix or by Explorer —
   can be restored right there. Symmix deliberately does not ship its own recycle bin: it would
   need its own ledger of "what did I delete and where did I hide the backup", and the system bin
   already knows about every file, including the ones you deleted elsewhere.

6. **Heart the tracks and photos you love, and listen to just those.** Every playlist row and the
   photo wall carry one **♥** toggle (click again to take it back) — the same drawn heart on both
   sides, hollow = not a favourite, solid red = a favourite. The playlist header has two fixed
   buttons — **只听收藏 / Favorites only** and **播放全部 / Play all** — while the photo wall's caption
   row has three fixed filters — **只看备注 / Notes only**, **只看收藏 / Favorites only** and
   **显示全部 / Show all** — as mutually exclusive choices. The active button is filled with the
   dynamic **full-track waveform colour** (`viz_color_bar`, not the accent / lyric colour) and dark
   ink text, every
   button keeps its own label and tooltip, and switching views happens **without rescanning a single
   folder** — the very next **Next ▶** already draws from the full library instead of playing out the
   rest of your favourites first (T140 revision / T141; the old one-button text-swapping toggle is gone).
   Favourites are a whitelist of **absolute paths** kept in `data/favorites.json`
   next to `config.json` — no files are copied or moved, and an entry is only ever dropped when *you*
   untick the heart or when Symmix itself deletes / moves that file (an unplugged drive never loses
   its favourites). **File → 导出播放列表（M3U / M3U8）… / Export playlist (M3U / M3U8)…** lets you
   choose **Favorites** or any user playlist and writes a playlist — songs only, and the receipt says
   nothing about photos (they are not songs) and sits in the **status line at the bottom left**, not
   the red notice: an export that worked is a message, not a fault (T92). The “Manage playlists…” window
   also has an **Export…** button that exports the list currently visible on the right (including unsaved
   edits, without modifying saved data). You pick the flavour in the “Save as” dialog: `.m3u` (default,
   UTF-8 **with BOM** — double-click it and Windows “Media Player” plays it, Chinese titles intact) or
   `.m3u8` (UTF-8 without BOM, for VLC / foobar2000 / iTunes).
   The playlist manager now shows **Favorites** as a fixed first entry (no rename / delete), with bulk
   “Remove from Favorites” and right-click “Add to / Remove from Favorites”; saving writes back to
   `data/favorites.json`, cancelling changes nothing. The window is larger, the left playlist column is
   wider and both columns sit in their own framed panels; **Export…** now lives in the left button row
   just before **Delete…**. **Favorites is also the first entry in the playlist dropdown and in the
   right-click “Add to playlist” submenu**; multi-select adds **Add N selected songs to Favorites**
   (existing favourites stay in place, new ones are appended in selection order). **Playlist sorting**
   (default folder + filename, title, artist, duration, album, **genre**, year) only changes the main
   list view; user playlists keep their manual drag order. Right-click multi-select adds **Move N selected songs…** when Move is enabled
   and the target folder is valid (pre-checks conflicts, default answer No, never overwrites, failures
   stay put and are reported).
   The playlist holds **absolute paths on this PC**, so it is for the players installed on this
   machine — copying it to a phone or another computer plays nothing, and the UI never claims it
   will (T97).
   **Taking a folder out of the library does not throw its hearts away (T109)**: saving the
   settings while a folder has just been removed (or unticked) asks once —
   “Remove the folder, keep the favorites” (**the default**, so Enter is always the harmless
   answer), “Remove the folders and drop these N favorites”, or “Cancel this save”. Keeping them
   only hides those favourites until the folder is added back (and materialize skips them, T108);
   dropping them touches nothing on disk and is reported as “Removed 2 tracks, 3 photos from your
   favorites (the files on disk are untouched)”. The delete is carried out **only once the save
   actually goes through** — a validation error or “Cancel this save” never loses a heart, and in
   a headless run the answer is always “keep”. The “移除所选 / Remove selected” confirmation
   mentions how many of the selected rows are already hearted before you remove them.

7. **Materialise your favourites: copy them into two folders of your own.** **File → 物化收藏
   （拷贝到收藏目录）… / Materialize favorites (copy to favorite folders)…** copies every hearted
   song / photo into the two folders you pick under **Settings → 收藏目录 / Favorite folders**
   (one for music, one for photos; either may stay empty, and a folder that does not exist yet is
   created on the first run). The copies are **copies** — the originals are never moved, so a bad
   copy can never cost you a file. **Only what you can still see is copied (T108)**: the favourites
   list itself is never pruned when a folder leaves your library (an unplugged drive is only "away
   for now"), but the wall and the playlist only ever show favourites that live in a **currently
   enabled** folder — so materialize copies that same subset and adds a line such as “12 favourite
   photos are outside the current photo folders, so they were not copied — add those folders back
   and materialize again”. Put the folder back and they return at once; the list itself is untouched.
   **Duplicates inside your favourites are settled once (T111)**: when two hearted files share a
   name, the dialog asks who keeps the plain name and whether the rest stay; choosing “keep them
   all” records that order in `favorite_dup_order`, so the next materialize copies straight away
   — no re-decoded previews, no dialog. A same-name file hearted later simply appends and becomes
   `名字 (4)` in the target folder.
   **Existing names are never overwritten**: a file that is already
   there with the same size *and* the same modification time dates from a previous run and is
   skipped, which makes pressing the menu item again **idempotent** instead of filling the folder
   with `a (2).wav`, `a (3).wav`. A same-named file with *different* content (you edited that photo
   in the target folder yourself) opens a **same-name comparison dialog** (T104): left is what would
   be copied in now, right is what is already in the folder. Above the numbers each side shows
   **what the file actually looks like** — the whole-song **waveform** for music (drawn exactly like
   the main window's waveforms) and a **thumbnail** for photos — so you can tell which version is
   which before reading a single number; a side that cannot be decoded says so instead of showing an
   empty box. Below that, only the fields that actually differ are listed — size and modification
   date for everything, plus **length** for music and **resolution / animation frame count** for
   photos. Each file gets **Overwrite** (left replaces
   right) or **Keep both** (right untouched, left saved as `a (2).wav`), with *Overwrite all* /
   *Keep all* for the rest and *Cancel this copy* to abort; closing the dialog copies nothing at all.
   The default is still **never overwrite** — an overwrite only ever happens after you click it, and
   headless runs keep both. **Duplicates inside your favourites are asked about first** (T107): the
   favourite folder is flat, so two hearted files that share a name (`D:\library\歌曲I.mp3` and
   `E:\backup\歌曲I.mp3`) can only have one of them keep that name. A **duplicate-name dialog** lists
   each group on its own page (cards wrap three per row, so four copies never widen the window off
   the screen), shows the same previews and numbers, and lets you pick which copy keeps the original
   name before choosing *Keep only this one* (the others leave your favourites, **the files on disk
   stay exactly where they are**, and nothing is copied) or *Keep this name, keep all* (the rest are
   copied as `名字 (2)`, `(3)`…). *Keep all the rest* finishes the queue in one click; closing the
   dialog copies nothing. Without a decision everything is kept — the program never drops a favourite
   on its own. Only **same-stem** lyrics / covers follow a song (`song.mp3` → `song.lrc` / `song.jpg`)
   — shared `cover.jpg` / `folder.jpg` art is deliberately left behind, since a flat favourites folder
   would have them overwrite each other. The two folders are **export destinations only and are
   never added to the music / image folder lists automatically** (T151): saving settings and
   materializing both leave the lists untouched. If you want the copies in the playlist / photo
   wall, add the folder yourself under Settings → 音乐 / 图片目录 →「添加目录…」. The receipt reports
   **counts, not file names** ("已拷贝 12 首收藏歌曲到：…（含 3 个歌词 / 封面，2 个已经在收藏目录里）")
   and sits in the status line; only a real failure (permissions, full disk) goes to the red notice
   and stays put. The copy runs on a background thread and a window closing asks it to stop
   politely, leaving whatever was already copied in place. A copy that touches files triggers one
   rescan of the current library folders, and the receipt **survives that rescan**: it is carried
   across and shown *in front of* the scan summary ("已拷贝 6 首收藏歌曲到：… · 音乐 15679 首"), so
   the first run reports what it did instead of looking like nothing happened (T103).
   Folders are picked with **Windows' own picker** (multi-select goes through `IFileOpenDialog`), the
   same one used everywhere else in Settings (T102).

8. **Lyrics, collected into one folder of their own.** A song that comes with a sibling
   `song.lrc` / `.srt` / `.txt` (case-insensitive), or with lyrics embedded in its tags
   (ID3 `USLT`, FLAC `LYRICS`, MP4 `©lyr`), gets a **lyrics card** between the whole-track waveform
   and the Compare panel: the current line lights up in your accent colour and the text scrolls
   smoothly between lines instead of jumping line by line; a plain `.txt` without timestamps is
   shown as a static block rather than being reported as “no lyrics”. **Nothing is ever written
   into your music folders** (T113): each lyric is copied into
   `<program folder>\data\lyrics\music\<drive>\…`, mirroring your folder layout so any file can be found
   at a glance, and an `index.json` next to it remembers where every copy came from (which also
   makes a second visit to the same song a cache lookup). Old `.lrc` files from the Winamp era are
   decoded as GB18030 when they are not valid UTF-8, so a Chinese lyric collection simply works;
   standard `[mm:ss.xx]` timestamps, multiple tags on one line, `[offset:±ms]`, `[ti:]`-style headers
   and enhanced-LRC word tags are all understood. Lyrics you edit yourself are flagged and are
   **never overwritten** by a later automatic pass; deleting or moving a track removes or moves its
   record, while the mirrored file stays where it is (a restore from the Recycle Bin still finds it).
   Settings → **Lyrics** has one switch, the mirror folder (movable to another drive) and a count of
   how many lyrics have been collected so far.

   **Source priority and the two-level picker (T154).** Local sources are checked in a fixed order:
   **embedded lyrics → same-name file next to the song → reference lyrics folder**. An existing mirror
   (your hand-edited copy or a source you already confirmed) always comes first and is never displaced by a
   newly appearing source. When several local sources exist, nothing is picked automatically: the candidate
   set is recorded (`source_candidates` / `source_choice` / `source_choice_sig` in `index.json`) and only the
   **currently playing** track is asked once, after the configured wait (`lyrics_start_delay`, default 15 s of
   actual playback; paused time freezes it, switching or stopping resets it). Background tracks only record
   the pending choice, never raise a dialog; headless runs pick the first candidate in fixed order. With no
   local lyrics, the wait ends with **one automatic LRCLIB lookup**, and only when that finds nothing (or
   plain text needing timing) does on-PC recognition start; recognition failure never loops back into another
   online lookup. "Regenerate" now offers three top-level groups — **Local lyrics / Online (LRCLIB) / Generate
   on this PC** — and Local opens a second-level list (type / file name / timed or plain / line count) where
   the previous choice is only highlighted by default and may be changed; cancelling the local picker falls
   through to nothing and leaves existing lyrics untouched.

   **Thumbnail notes and zoom**: each photo can carry a text note (T140, up to 500 characters, three-line viewport
   outside the picture with auto-scroll and lyric-coloured text) and the wall has three mutually exclusive filters
   (**Notes only / Favorites only / Show all**). The mouse wheel zooms around the cursor from 1× to 8×, dragging
   pans while zoomed, and a real zoom or a rotation auto-pauses the slideshow; **Resume** keeps the current view
   until the photo changes. None of this writes to the original photo.

   The whole feature is **one switch: Settings → Lyrics → Turn on lyrics** (T116, default off —
   T114: most libraries have no `.lrc` to show, and an empty “no lyrics” box on every start is worse
   than not showing it). Turning it on does all three things at once: the card appears and stays
   (a song without lyrics explains what is happening instead of being a blank rectangle), lyrics
   found next to the song or embedded in its tags are collected, and songs **without** lyrics are
   recognized on this PC in the background — downloading the optional component (\~1040 MB, one time
   only) by itself when it is missing. There is no menu entry to click per song and no “download
   components” button: you should not have to understand what a component is. **No song is labelled
   “instrumental” on the strength of an empty transcript alone**: both the recogniser *and* the
   voice-band energy have to agree, and the label can be undone from the File menu.

9. **Recognition runs entirely on this PC** (T115 / T118). The engine is **whisper.cpp** (official
   v1.7.6 Windows build) running `ggml-large-v3-q5_0.bin`; the runtime (5 files) is unpacked into
   `<program folder>\extras\whisper` and the 1.03 GB model into `models\`, so they travel with the
   folder, and nothing is executed until lyrics are turned on. It replaced the Vosk small model,
   which simply could not follow **singing** (T118: a whole line came out as 「的」「的都的」 while
   the real words were missed). Downloads are streamed, cancellable, leave no half-written file
   behind (`.part` → `os.replace()`), and parts that are already present are skipped. **Mainland
   China users do not need a VPN** (T145): the 1 GB model tries `hf-mirror.com` first and falls back
   to HuggingFace; GitHub runtime releases fall back to `ghproxy.net` / `gh-proxy.com` when the
   official host refuses the connection. If every source fails, the message names the file and each
   host it tried. Three
   measured settings are pinned and must not be “optimised” back: **VAD off** (Silero only hears
   speech and cuts sung passages entirely), **`-mc 0`** (the default context window loops one line
   for \~90 s); `-l` is chosen per track (T121): titles with Chinese characters use **`zh`**
   (`auto` decides a Chinese song is Latin script), pure-Latin titles use **`auto`** (a forced
   `zh` made the first 2 minutes of English songs hallucinate and get filtered out).
   Whisper **invents subtitle credits** where nobody sings (「作词作曲 人物A」
   「中文字幕志愿者」「编曲:某人」), so `asr._is_credit()` drops only subtitle-shaped lines —
   hard hallucination phrases (subtitle / volunteer / platform names / thanks for watching),
   `role:name` and short “role name” credit bars built from known roles only (real lyrics like
   「她说: 别走」「作曲家的眼泪」「我的专辑」 stay), and a “Title - Artist” line inside the first 10 s.
   A real lyric that merely contains 作词 / 演唱 / 专辑 / 翻译 is no longer dropped (T133). Recognized lines are written into `data\lyrics\`
   as a normal, editable `.lrc` — **your music folders are still read-only** and audio is never
   uploaded. Recognition only shows up **when it reaches 100%** (T120: the old
   `LyricsJob.partial` streaming was disconnected — half a lyric makes the rest look done), and a
   freshly generated `.lrc` is shown **the moment it is written** (T117: the forced re-read used
   to skip the ledger, so the just-written file was invisible and its record was deleted as
   "unreadable"). The lyrics card has four buttons in its lower-right corner (T120 / T135):
   **Regenerate** first asks for a top-level source (**Local lyrics / Online (LRCLIB) / Generate on this PC**;
   local multi-source lists open a second-level picker as described under T154 above), and runs whisper only for
   Generate (with the title/artist passed as `--prompt`); hand-edited lyrics are never overwritten. **Edit lyrics** opens a two-column table (read-only grey time column,
   editable lyric text, add/delete rows, modal and always on top) that writes only the copy under
   `<program folder>\data\lyrics\`; on a track already judged instrumental it stays greyed out and
   refuses (T168). **Convert Chinese** (T135) is a manual per-song simplified ⇄
   traditional toggle for **any** lyric source: it writes only `歌名.edited.lrc` (the original
   stays in `base_rel`, so **Restore original** still works), keeps timestamps / `[ti:]` /
   `[offset:]` / line structure untouched, and toggles back to the other script when clicked
   again. Its direction comes from the text itself: Japanese kana / Korean Hangul are skipped,
   pure English / numeric text is left alone, and otherwise simplified-only vs traditional-only
   character counts pick the direction (a tie refuses with a message instead of guessing).

   **The script setting only affects future locally generated lyrics** (T119 / T135).
   Settings → Lyrics has a script choice (**Simplified Chinese (default)** / **Traditional
   Chinese**). The script setting is read once when a local recognition job starts and only
   controls what that job writes; changing it **never rewrites existing lyrics**, and sidecar
   `.lrc` / embedded / reference-folder / online lyrics are always kept verbatim. The old global
   timing offset was removed in config v20 → v21 (T136): every source follows its own timeline,
   and a per-song offset can still be adjusted in **Edit lyrics** (saved in the edited copy).
   `symmix/zhconv.py` is self-contained (OpenCC character tables
   plus a small polyphone list, see THIRD-PARTY-NOTICES §4). Switching songs during recognition
   **keeps the old job running in the background** (T121): the new song takes the next slot, extra
   songs queue until a slot frees, and Settings → Lyrics caps this at `lyrics_parallel` (1–5,
   default 2); a background job writes its `.lrc` quietly without replacing the current song's
   panel, progress or status row. Progress is shown both on the card and in the status row, and
   File → **Regenerate lyrics (current song)** re-runs recognition for the playing song while
   still refusing to overwrite a version you edited. **Regenerate** and **This is instrumental** stay
   clickable while recognition is running (T138); **Edit lyrics** / **Convert Chinese** wait until the
   song has lyrics and recognition has finished, and editing a song with no lyrics is refused instead
   of opening an empty table (T121 / T135). English lines wrap only
   at word boundaries (`MAX_LINE_CHARS_LATIN = 60`), so words like `front` and phrases like
   `sample words` are never split mid-word (T121).

   **Long intro timing, reference lyrics, and editable copies** (T122): if whisper lumps a long
   intro into the first segment, the `.lrc` starts at `00:00.00` even though the singing starts much
   later (measured on *Song A*: stderr end `23.72`, real start in the teens). Since **T153** the
   normal path uses whisper.cpp's `-ojf` full JSON and takes each segment's **first real token start**
   (`tokens[*].offsets.from`, skipping `[_BEG_]` / `[_TT_...]`) — this fixes slow ballads too (《歌曲B》
   used to start at `5.36`, real token start `0.71`; later lines also move about half a second later).
   The old `end − estimated text duration` retime remains only as a fallback when JSON is missing or
   unreadable. Settings → **Lyrics** has two
   separate folders: **generated lyrics folder** (`lyrics_root`, optional, the only place anything is
   written) and **your reference lyrics folder** (`lyrics_ref_root`, optional, **read-only** — the
   program looks there recursively by song / file name for `.lrc / .srt / .txt`, preferring `.lrc`).
   Lookup order is mirror → sibling file → reference folder → embedded tags. The card's lower-left
   corner always names the source in use; when a sibling / reference / embedded lyric is reused
   automatically, the status row also says “no need to analyze again; click Regenerate to choose”.
   **Regenerate** now asks when there is more than one source: use the song's own lyric, use the
   reference-folder lyric, or let the program analyze again (Cancel changes nothing). **Edit lyrics**
   saves your changes to a **copy** `song.edited.lrc`, keeping the original generated / collected
   file untouched; the edit dialog has **Restore original lyrics**, which switches the active file
   back to the original without rewriting anything. Embedded `USLT` frames that actually contain an
   LRC timeline are now parsed as timed lyrics (and older static mirrors upgrade themselves);
   recognition progress in the status row names the song (`72% (title)`) and switching tracks drops
   the previous song's stale percentage; **Reset to defaults** resets numbers / colours / toggles
   only and never clears any folder path (music / photo lists, move folder, favourites folders,
   generated / reference lyrics folders).

Dropping a folder onto the window **scans it before adding it**: the left half means music, the
right half means photos, every dropped folder is counted on a background thread, and a folder with
**nothing playable in it is not added at all** — so `config.json` never fills up with dead entries
that make the next start scan for nothing. The same gate applies to **Settings → Add folder…**:
picking an empty folder by hand shows the very same “nothing playable in here, the list is
unchanged” result instead of quietly storing it. The result (how many tracks / photos were found,
how many were skipped) lands in a **Scan results** dialog plus one receipt line at the bottom left;
the red notice at the top is reserved for “something was deleted / moved away”.

Inside the folder lists a tick means both “this folder is scanned” and “this is what **Remove
selected** acts on”: tick several folders and one click removes all of them (no tick at all only
tells you to tick something — it never guesses which row you meant).

The single button at the top right of the window (**中** / **EN**) switches the whole UI between
Chinese and English at any time — the label shows the language you are *in*, its tooltip says which
one a click switches **to**, so the same button takes you both ways (T93). Every message that appears
afterwards follows that language.

A few things that used to be silent now speak up: an **empty playlist** says what to do next
(no folders yet / every folder unchecked / nothing playable in them / the search matched nothing)
instead of being a blank rectangle; moving a track **carries its lyrics and cover art along**
(`song.lrc`, `song.jpg`, `cover.jpg`, `folder.jpg`, `front.bmp`… — same-name files first, never
overwriting anything already in the target folder, and the receipt names what came along or what
stayed behind); **Settings → “Restore defaults”** puts every *option* back to factory values while
leaving the music / photo folder lists untouched (it only takes effect after **Save**); and a folder
that cannot be reached right now (external drive unplugged, NAS asleep, folder renamed) is
**reported, never silently dropped** from the list — plug it back in, press **F5**, and everything
is there again. If the app was closed in the last three seconds of a track, it reopens at the start
of that track (with a note saying so) instead of finishing it the moment you hit play.
**The settings window is fixed-size and fits the screen** (T144): on a 1280×680 logical screen
(VMware / 150% scaling) the tab pages scroll inside the dialog while the bottom row —
**Restore defaults / Cancel / Save** — stays inside the window instead of being pushed off-screen.
The restored main-window size is clamped to the available desktop as well.

The window ships with **two themes**: `dark` (the default, unchanged to the pixel) and `light`
(pale grey background, white panels, dark text). Flip them from the **「暗」/「Dark」→「亮」/「Light」**
button in the title bar — the label always says **which theme you are in right now**
(checked = you are in light mode); it takes effect immediately and is written to
`config.json`; Settings → Playback and display → “UI theme” is the same switch, not a second one.
Switching re-generates the whole stylesheet and recolours the self-painted widgets
(waveforms, playlist, photo wall) too, without re-decoding a single photo (the decoded
bitmaps are cached separately from the theme-dependent composition, so switching never
stalls the audio); in light mode the waveform colours are automatically
darkened to keep at least 3:1 contrast against white (hue preserved), so even the palest presets
stay readable. Spin-box up/down arrows and the combo-box drop-down triangle are **painted by
`symmix/ui/arrow_widgets.py`**, not by the stylesheet (QSS can only fill shapes, it cannot draw a
triangle — the same reason the checkbox tick lives in `check_box.py`), so they stay clearly visible
on both backgrounds.

## Layout at a glance

```
title · full path · Compare ☐  ⟳  ⚙  [bin]  Dark 中 EN
live waveform / spectrum                │  photo wall
[⏮ ▶ ⏭ ⏹  mode  A Wave  …  volume  ☰]  │  (fade / slide / zoom /
whole-track waveform (click to seek)     │   circle / checker / wipe …)
lyrics card (only when the panel is enabled in Settings)
compare panel: 1 playing + N-1 queued   │  full path · N photos … [Favorites only]
playlist: ♥ Favorite ☐ · search · N songs
  rows: [♥] [Open folder] [Move]  [Delete]
[◀ Prev] [Next ▶] [↺ 90°] [↻ 90°] [Open folder] [♥ Favorite] [Pause] [Fullscreen] … [Delete]
receipts only (the row is hidden while empty)
```

(Left-column height budget (T149 / T149 rev.): in normal mode the live spectrum / scope is capped at
**164 px** = 120 px + one 44 px track row (88 px minimum) while the playlist is showing, and the
whole-track waveform is 68 px, and the title row drops Qt's default 9 px layout margins — at 1200×680
the playlist viewport still shows **3 full rows** (\~3.7 rows), and \~6 rows at 1400×900 with lyrics
enabled. With the playlist collapsed via ☰ the cap is lifted so the live panel absorbs the freed
height instead of leaving gaps. Compare mode keeps its own 104 px live-panel height.)

(The A/B button spells out the mode you are looking at — **A Wave** / **B Spectrum** — and flips
with one click; its tooltip says which mode a click will switch *to*, because the label alone only
tells you what is on screen right now. The bottom receipt row under the playlist is
collapsed whenever there is nothing to report, which keeps the playlist's help line level with
the photo buttons above. A long receipt — the materialize line lists five separate results —
wraps to at most two lines and only then gets an ellipsis, instead of losing its tail off the
right edge (T110).)

(Those seven footer buttons plus **Delete** sit on **one row whenever the column is wide
enough** and fall back to two rows — pagination/rotation on top, open folder/pause/full screen + delete below
— only when the window is too narrow to hold them without truncating the labels. The minimum width
is computed from the *real* spacing (4 px between neighbours, plus the 10 px gap in front of
**Delete**), so no label ever gets clipped.)

**Project status**: feature-complete and usable (v1.2.0); `pytest tests -q` is **1231 automated tests, all green**,
with manual screenshot smoke scripts backing playback / visualisation / photo wall / delete / move / session restore.
Every trap we hit and how it was fixed is recorded in [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Requirements

| Item | Value |
|---|---|
| Platform | Windows 10 / 11 (PortAudio → WASAPI) |
| Python | **3.12 (64-bit, the supported / tested version)**; 3.13 / 3.14 are untested and more often blocked by Windows 11 Smart App Control (see [T1](TROUBLESHOOTING.md#t1)); coexists with any other Python already installed |
| Dependencies | PySide6 / numpy / sounddevice / miniaudio / soundfile / mutagen / Pillow (`requirements.txt`) |
| Build (optional) | PyInstaller (`requirements-build.txt`) — only for [building the exe](#build-a-standalone-symmixexe), never needed at runtime |
| Network | **Not required by default**: with lyrics off, tags, decoding, painting and playback are all local. Turning lyrics on goes online on demand: the optional whisper.cpp runtime + model (T118) is downloaded when missing — \~1040 MB on first use, cancellable, plus \~423 MB if GPU is chosen — and when a song has **no local lyrics**, one LRCLIB lookup runs automatically after the configured wait (also selectable manually from Regenerate). It queries LRCLIB's public API with title / artist / duration only (never audio), spaced globally by 0.75 s throttling and backing off on 429 / 503 `Retry-After`; recognition failure never repeats the online lookup. Turn lyrics off for a fully offline app; headless / automated runs never make requests |
| Generated files | `config.json`, `cache.json`, `symmix_error.log` — next to `main.py` in source mode, **next to the exe** in a build. User data lives in the `data\` folder next to them: `data/favorites.json`, `data/notes.json` (per-photo text notes, safe to delete, T140), `data\lyrics\` (the lyrics ledger and mirrored `.lrc` files — safe to delete, they are re-collected from your files on demand, T113), `data\tagfix_backup/`. `extras\whisper\` + `models\` (optional whisper.cpp runtime and model, only if you asked for them, T118) |

## Run it

Pick the path that matches what you downloaded.

### A. You downloaded `Symmix.exe` (no Python needed)

Get `Symmix.exe` from GitHub Releases, put it in a folder you can write to (e.g. `D:\Symmix`, **not** `C:\Program Files`) and double-click it.
No Python, no `.venv`, none of the three commands below. The first launch may warn “Windows protected your PC” (More info → Run anyway);
if it says “blocked by application control policy” or nothing happens at all, Windows 11 **Smart App Control** is refusing the unsigned exe — see [T41](TROUBLESHOOTING.md#t41).

### B. You downloaded the Python source (zip / git clone)

**Step 1 — check whether Python 3.12 is already installed** (PowerShell):

```powershell
py -3.12 --version
```

* Prints `Python 3.12.x` → skip to Step 3;
* Prints `No suitable Python runtime found` → this machine has no 3.12 (3.13 / 3.14 do not count); do Step 2.

**Step 2 — install Python 3.12 (64-bit)**

* Official installer: <https://www.python.org/downloads/windows/> → **Python 3.12.x (64-bit)**; `Install Now` installs per-user (no admin);
* or one command: `winget install -e --id Python.Python.3.12`;
* 3.12 coexists with 3.13 / 3.14 — it does not touch them (`py -0` lists all versions). The default install location is fine; a custom path such as `D:\Python312` also works, but **do not install it inside the Symmix folder**. `Add python.exe to PATH` is optional (Symmix uses `py -3.12` and `.venv\Scripts\python.exe`);
* Close and reopen the terminal, then run `py -3.12 --version` again to confirm.

**Step 3 — in the Symmix folder: create `.venv`, install dependencies, start**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

For everyday use, double-click **`Symmix.bat`**. Once the environment exists it launches the app with a
hidden console (no black window); on the first run it automatically creates `.venv` and runs
`pip install -r requirements.txt`, stopping with a readable message if that fails. To put a desktop
shortcut named Symmix (using `assets\symmix.ico`) on the desktop, run `Symmix.bat --shortcut`.
The first `Symmix.bat` run also needs Python 3.12 on the machine.

> Startup fails with `DLL load failed … _multiarray_umath` / “应用程序控制策略已阻止此文件”? Run
> `.\.venv\Scripts\python.exe -m pip install "numpy<2.6"` (`requirements.txt` already caps it); if it still fails see [T1](TROUBLESHOOTING.md#t1).
> After moving/deleting the Symmix folder, `.venv` may break: delete `.venv` and repeat Step 3; Python 3.12 itself stays where it is.

**Not a Python person?** Six steps:

1. Install **Python 3.12 (64-bit)** from <https://www.python.org/downloads/windows/> → `Install Now` (the `py` launcher is installed by default; `Add python.exe to PATH` is optional), then reopen the terminal.
2. Unzip Symmix somewhere you can write to (e.g. `D:\Symmix`, **not** `C:\Program Files`).
3. Double-click **`Symmix.bat`**. On the first run a bootstrap window creates `.venv` and installs
   dependencies (needs network, 1–3 minutes); don't close it early. Later double-clicks open instantly
   with no console window.
4. Open **Settings (⚙) → Music folders → Add folder…** and pick your music folder.
5. Open **Settings (⚙) → Photo folders → Add folder…** and pick your photo folder — the photo wall on
   the right fills in.
6. That's it — music and photos are both set up. Enable lyrics, moving files and other extras in
   Settings when you need them.

On first run open **Settings (⚙)** and add at least one music folder and (optionally) one photo
folder. Volume, play mode, image interval / transition, audio output device, compare row count and
language all live there too.

## Build a standalone `Symmix.exe`

`build_exe.bat` packs the whole thing (PySide6, numpy, PortAudio, decoders, icon) into **one
executable**, `dist\Symmix.exe` (\~60 MB):

```powershell
.\build_exe.bat          # or double-click it; 1-3 min, needs network the first time
```

It is idempotent and does four things: create `.venv` with Python 3.12 if missing → install the
runtime deps (`requirements.txt`) → install the **build-only** tool PyInstaller
(`requirements-build.txt`, deliberately *not* in `requirements.txt`) → render `assets/symmix.ico`
from `main.app_icon_pixmap()` via `tools/make_icon.py`, then run
`python -m PyInstaller --clean symmix.spec`.

`symmix.spec` excludes PySide6's WebEngine / Qml / Quick / Multimedia / PDF modules (this project
imports none of them); without those exclusions the exe is \~150 MB larger for nothing.

**The exe's Properties → Details metadata is English-only, on purpose** (`assets/version_info.txt`):
one string table (`040904b0`, en-US) with pure-ASCII values. Windows shows only the *first*
entry of `VarFileInfo\Translation` and never negotiates by UI language — measured on a zh-CN
machine by swapping only the resource (a Chinese table in front changes nothing; only
`Translation = [2052,1033]` shows Chinese). So a second Chinese table would never be displayed,
and putting Chinese first would give English/Japanese/German users a wall of boxes — the very
thing T52 was about. One ASCII description is readable everywhere.
`tests/test_core.py::test_exe_version_resource_is_english_only` enforces it.

### Shipping the exe to somebody else

1. **One file is enough**: copy `dist\Symmix.exe` into any folder that person can *write* to
   (e.g. `D:\Symmix\`) and double-click. No Python, no `.venv`, no launcher script.
2. **First start takes 1-3 s longer**: a one-file exe unpacks itself to `%TEMP%\_MEIxxxx` first
   (you briefly see a parent + child process). Normal.
3. **`config.json` / `cache.json` / `symmix_error.log` are created next to the exe, and user data
   (`data/favorites.json`, `data/notes.json`, `data\lyrics\`, `data\tagfix_backup/`) goes into a `data\` folder beside
   them** — portable: copy the whole folder away with your settings, delete them to reset.
4. **Do not put it in `C:\Program Files\`**: normal users cannot write there, so settings fail to
   save and reset on every start (see [T41](TROUBLESHOOTING.md#t41)).
5. **The first launch may be blocked**: “Windows protected your PC” → *More info* → *Run anyway*.
   “This file has been blocked by application control policy” (or nothing happens at all) means
   Windows 11 **Smart App Control** is refusing an unsigned exe — see
   [T41](TROUBLESHOOTING.md#t41).
6. **Verify the bundle** (no missing dependency / Qt plugin / audio backend):

   ```powershell
   .\dist\Symmix.exe --selftest     # builds the whole window, runs 1.2 s of event loop, exits
   echo $LASTEXITCODE                # 0 = fine; 2 = a dependency is missing (it shows a dialog)
   ```

## Keyboard shortcuts

| Key | Action |
|---|---|
| `Space` | Play / pause |
| `←` / `→` | Seek −5 s / +5 s |
| `Ctrl+←` / `Ctrl+→` | Previous / next track |
| `Delete` | **Nothing.** Not a track, not a photo, not a file — the key is deliberately inert. Deleting always means clicking a button that says so: the per-row **Delete** in the playlist, or **Delete** under the photo wall |
| `F5` | Rescan music + photo folders |
| `Ctrl+,` | Settings |
| `Ctrl+M` | Cycle play mode |
| `Ctrl+V` | Switch visualisation A/B |
| `Ctrl+Q` | Quit |
| `F1` | Show the “Keyboard shortcuts” window (same as Help → Keyboard shortcuts): keys on the left, what they do on the right, in the current language. The table **is** `SHORTCUT_ROWS` in the code — add a key without adding a row and the tests fail |
| `Esc` | While the photo wall is full screen: leave full screen (the music never stops) |



## Configuration (`config.json`)

| Key | Meaning |
|---|---|
| `music_dirs` / `image_dirs` | `[{"path": "...", "enabled": true}, …]` |
| `volume` | 0.0–1.0 |
| `play_mode` | `shuffle` / `sequential` / `repeat_all` / `repeat_one` / `single` |
| `viz_mode` | `spectrum` (B · Winamp-style spectrum bars, **default**) / `scope` (A · live waveform) |
| `audio_device` | `""` = follow the system default, otherwise `HostApi|DeviceName` |
| `image_interval` / `image_transition` / `image_fit` | interval (seconds, **1–60**, default **4**) / transition / `contain` or `cover` |
| `image_cache` / `image_prefetch` | how many scaled photos to keep (**4–24**, default 8) / pre-decode the next one, and the previous one too (0/1/2) |
| `max_track_minutes` / `max_track_memory_mb` | the long-audio gate: **60–600** minutes / **256–4096** MB; the stricter of the two wins |
| `compare_mode` / `compare_rows` | show the compare panel / how many waveforms (**2–5**, default **2**, T155; 2 = the current track plus 1 queued one, 5 = 1 + 4. 1 is deliberately not offered: with a single row there is nothing to compare against, yet the layout would still switch to the compact compare mode. Fewer rows are drawn taller — up to 96 / 76 / 52 px with amplitude caps 32 / 24 / 16 px — and every row on screen stays equal height / amplitude. If the library has fewer tracks than the setting, only the real ones are listed — a track is never repeated to fill the panel. A right-click fixed comparison is temporary and never modifies either key) |
| `viz_color_wave` / `viz_color_bar` | waveform palette preset for the live visualiser / for the whole-track waveforms (incl. the compare panel): `green` / `mint` / `cyan` / `aqua` / `sky` / `indigo` / `violet` / `plum` / `magenta` / `pink` / `rose` / `clay` / `orange` / `amber` / `yellow` / `olive` / `sage` / `gray`, or `random` — **all three colour pickers default to `random`, and all three list the presets in this same order** |
| `viz_random_seconds` | how often a `random` colour is re-drawn from the palette (seconds, **1–60**, default **8**); the pick itself is never saved |
| `ui_accent` | accent colour for the play button, volume bar, checkboxes, list selection and row buttons — same preset names as above, stored separately, default `random` too (it re-applies the window stylesheet every time, \~4 ms) |
| `ui_theme` | `dark` (default) or `light` |
| `language` | `zh` (default) or `en` |
| `status_seconds` | how long a status-bar receipt stays before the row collapses (seconds, default 10, chosen from **6–60**; there is no “keep forever” setting any more, error messages never expire). A long receipt wraps to **at most two lines** and is elided after that instead of being cut off at the right edge (T110) |
| `move_enabled` / `move_dir` | the “move file” button and its target folder |
| `favorites_only_music` / `favorites_only_image` | remember the last “favourites only” state of each half (default `false`; the whitelist itself lives in `data/favorites.json`, not here) |
| `active_playlist_id` | id of the **user playlist** the music side was last looking at (empty = all songs; mutually exclusive with `favorites_only_music`; the playlists themselves live in `data/playlists.json`, not here) |
| `notes_only_image` | remember whether the photo wall last showed **only photos with a note** (default `false`, T140). Mutually exclusive with `favorites_only_image` (the photo wall has three exclusive filters: all / favorites / notes; if a hand-edited file sets both `true`, notes wins). The notes themselves live in `data/notes.json`, not here |
| `favorites_music_dir` / `favorites_image_dir` | where **materialize favorites** copies the hearted songs / photos (absolute paths, empty = that half is not materialised; **export destinations only** — they are not added to the folder lists automatically, add them yourself if you want the copies in the library, T151) |
| `favorite_dup_order` | the order you settled for duplicate names **inside** your favourites (`[{name, paths}]`, first path keeps the plain name, the rest become `(2)`, `(3)`…). Written after the first materialize, so later runs copy straight away and only append newly hearted same-name files (T111) |
| `lyrics_enabled` / `lyrics_root` | **the one lyrics switch** (default **false** — most libraries have no `.lrc`; once on, the card stays visible, empty songs included, T114) / **generated lyrics folder** (empty = `<program folder>\data\lyrics`; can point at another drive). Turning it on also recognizes songs without lyrics and downloads the optional component automatically (T116). **Music and photo folders are never written to** (T113) |
| `lyrics_ref_root` | **your reference lyrics folder** (optional, default empty, **read-only**, T122): searched recursively by song / file name for `.lrc / .srt / .txt` (`.lrc` wins); separate from the generated lyrics folder |
| `lyrics_show` | legacy mirror of `lyrics_enabled` (config v10 → v11 merged the two switches; kept so a hand-edited `config.json` does not silently stop working) |
| `lyrics_color` | colour of the current lyric line: empty = follow the accent colour, otherwise a preset name |
| `lyrics_script` | script for **future locally generated** lyrics (`simplified` default / `traditional`, T135; read when a local recognition job starts, never rewrites existing files, and sidecar / embedded / reference / online lyrics stay verbatim — single songs are converted with the card's **Convert Chinese** button into an edited copy). The global `lyrics_delay` timing offset was removed in config v20 → v21 (T136): every source follows its own timeline, and a single song's offset can still be adjusted in **Edit lyrics** (saved in the edited copy) |
| `lyrics_parallel` | how many local recognitions may run at once (**1–5**, default **2**, T121): a song still being recognized keeps running after you switch tracks; extra songs queue until a slot frees. Each run peaks at about 2.3 GB of RAM |
| `lyrics_device` | recognition device (**`cpu`** default / **`gpu`** for NVIDIA CUDA, T126): Settings → Lyrics no longer lists CPU / GPU details; the dropdown defaults to CPU, contains just CPU when no usable NVIDIA card is found, and otherwise adds **GPU (graphics-card name)** plus one line explaining the speed-up and that the program automatically switches to the CPU if the system cannot use the GPU for security-policy or other reasons. The collected-lyrics count sits in parentheses next to the “Lyrics” heading. GPU uses whisper.cpp's official CUDA 12.4 runtime in `extras\whisper-cuda` (\~423 MB extra download); if GPU startup fails the job retries on the CPU automatically |
| `lyrics_online_parallel` | concurrent online lyric searches (**1–5**, default **2**, T152 / T154): online lookup queries only **LRCLIB**, runs automatically once after the wait when no local lyrics exist (or manually from Regenerate), and each HTTP request is globally spaced by 0.75 s; 429 / 503 responses honour `Retry-After` with bounded retries. Only title / artist / duration are sent — audio is never uploaded. Low-confidence candidates never overwrite local results; config v23 → v24 narrows this range and migrates the old default 10 to 2. No registration or App-ID is needed: the identified `User-Agent` plus 0.75 s spacing stays within LRCLIB's identified-client guidance (\~90 req/min/IP) |
| `playlist_sort` | main-list display sort: `default` (folder + filename), `title`, `artist`, `duration`, `album`, `genre` or `year`; **never changes user-playlist manual order** (config v26 → v27 maps the removed `directory` value back to `default` and adds `genre`) |
| `extended_audio_enabled` | optional extended audio formats (`m4a / aac / wma / ape` etc.), default **false**. Turning it on downloads FFmpeg (\~110 MB) to `<program folder>\\extras\\ffmpeg` (`.part` + atomic replace, cancel-safe); every download is verified by **SHA-256 + FFmpeg release version** (upstream `.sha256` / `.ver` from the official host and mirrors, falling back to pinned baselines; a mismatch never replaces the working component and moves on to the next mirror), scanning / decoding those formats only happens while the switch is on and the component is ready. Settings → Playback & Display also offers **Re-download / update FFmpeg…** (forced reinstall with confirmation, turns into Cancel while running, progress and failure reasons shown in the dialog, the previous install stays usable on failure). After installation / enabling, the rescan reports how many previously unsupported extended-format files are now recognized (by type); `extended_audio_stats_seen` (default `false`, config v27 → v28) records that this one-time report has been shown — upgrading users who already had the switch on get it once on the next scan. When such files are found while the switch is off, a one-time friendly prompt points to the setting |
| `lyrics_asr_engine` / `lyrics_analyze_scope` | fully local recognition (T115 / T118): the engine is always **whisper.cpp** now (`lyrics_asr_engine` is kept only so old `config.json` files keep parsing), `lyrics_analyze_scope` decides what counts as “missing”. The CPU runtime + `ggml-large-v3-q5_0.bin` (\~1040 MB together) are downloaded on first use into `<program folder>\extras\whisper` and `models\`; choosing GPU adds the official CUDA 12.4 runtime (\~423 MB) in `extras\whisper-cuda`; audio never leaves the machine |
| `last_track` / `last_position` / `last_image` / `window` | session restore |

## Architecture (dependencies only point downwards)

| Layer | Files | Responsibility |
|---|---|---|
| UI | `symmix/ui/main_window.py`, `viz.py`, `playlist_panel.py`, `playlist_name_dialog.py`, `playlist_manager_dialog.py`, `lyrics_panel.py`, `lyrics_job.py`, `lyrics_status.py`, `lyrics_source_dialog.py`, `lyrics_edit_dialog.py`, `export_dialog.py`, `ffmpeg_job.py`, `shortcuts_dialog.py`, `slideshow.py`, `settings_dialog.py`, `tagfix_dialog.py`, `notice.py`, `note_bar.py` (three-line photo-note viewport with auto-scroll + edit dialog, T140), `text_style.py` (shared 1.2× body font for lyrics and notes), `check_box.py`, `arrow_widgets.py`, `color_combo.py`, `folder_picker.py`, `heart.py`, `elided_label.py`, `status_line.py`, `materialize_job.py`, `conflict_dialog.py`, `dup_dialog.py`, `i18n.py` + `i18n_catalog.py`, `theme.py` | widgets, painting, background lyric jobs (recognize / download / online lookup, all cancellable), language table — no file writes, no player state |
| Domain | `playlist.py`, `dirs.py`, `mover.py`, `scanner.py`, `library.py`, `audio_devices.py` (output-device enumeration and name matching; follows the Windows default endpoint, T77 / T138), `lyrics.py`, `lyrics_online.py`, `lyrics_timing.py`, `pinyin_data.py`, `asr.py`, `zhconv.py`, `hardware.py` (CPU / NVIDIA GPU detection), `typography.py` (single UI font-size token table × 1.2), `ffmpeg_support.py` (optional FFmpeg extended-audio component: verified download / atomic replace / decode) | pure rules: play order, folder nesting, scanning, tag cache, lyric parsing / mirror paths / GB18030 decoding, online lyric adapters / candidate scoring / timestamp calibration and text alignment (HTTPS-only, metadata-only requests), the bundled common-hanzi pinyin table used for homophone similarity, speech recognition math (16 kHz mono, voice-band ratio, phrase folding, the two-evidence instrumental rule), the whisper.cpp command line and its hallucination filters (T118), simplified ⇄ traditional conversion with a self-written polyphone list (T119) — no Qt |
| Base | `engine.py`, `recycle.py`, `config.py`, `tags.py` (audio tag reading, mojibake repair, garbled-title detection T171), `tagfix.py` (mojibake tag write-back: backup / triple check / rollback, T48), `instance.py` (single-instance mutex per program folder, T31), `favorites.py`, `user_playlists.py` (user-created playlists in `data/playlists.json`: name validation, case-insensitive dedupe, ordered tracks, atomic write, never raises, file rename/delete hooks), `notes.py` (per-photo text notes, 500-char cap, case-insensitive path keys, atomic write, never raises, T140), `lyrics_store.py`, `downloader.py`, `materialize.py`, `util.py` | decoding + PortAudio output, Recycle-Bin delete, atomic config, favourites whitelist + M3U / M3U8 export, the lyrics ledger (`data\lyrics\index.json`: atomic write, per-track state, `edited` files never overwritten, instrumental / failure markers), the optional-component downloader (stdlib only: `.part` + `os.replace`, archive extraction, cancel leaves nothing), copy-to-favourites-folder (idempotent, per-file overwrite decisions, `find_conflicts()` / `media_facts()` / `diff_fields()` for the comparison dialog, `find_source_duplicates()` / `plan_sources()` for duplicates inside the favourites themselves, `dup_order_map()` / `merge_dup_order()` to remember the order the user settled on, T111), tag reading + mojibake tag repair (T48 / T171), single-instance mutex per program folder (T31) |

Hard rules: `ui/` may import the layers below, never the other way round; nothing slow (whole-track
decode, scanning, file writes) runs inside `paintEvent` or the main loop; the audio stream lives on
its own dedicated thread (WASAPI/COM).

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q          # 1231 tests, offline, silent, no dialogs
.\.venv\Scripts\python.exe tests\ui_smoke.py .shots    # screenshot smoke test -> .shots\*.png
.\.venv\Scripts\python.exe tests\perf_viz.py           # per-frame drawing budget
.\.venv\Scripts\python.exe tests\perf_playlist.py      # 15000-track library benchmark (pass a folder to use a real one)
.\.venv\Scripts\python.exe tests\smoke_big_library.py <music folder>   # whole window, real library
tests\smoke_engine.py                                  # actually makes sound (turn the volume down)
.\.venv\Scripts\python.exe tools\check_test_counts.py   # reconcile the per-file test counts in README.md / README.zh-CN.md against pytest
```

### Unit tests (per file)

| Test file | Cases | What it pins down |
|---|---|---|
| `test_dirs.py` | 15 | subfolder-is-contained-by-parent, parent-folder merge, case / trailing-slash handling, move-target validation |
| `test_core.py` | 24 | config defaults / atomic write / version migration (**default visualization v3 → v4 changes only configs still at `scope` to B spectrum**, **image interval v4 → v5 changes only configs still at 8 s to 4 s**, **lyrics script v11 → v12, script narrowing v19 → v20: empty / bad values return to simplified, traditional kept**, **global `lyrics_delay` deleted in v20 → v21**), scanner format inference, tag cache, cache-write failure leaves no tmp, directory health check, packaged `app_dir()` and the exe version resource (**one English table, all pure ASCII**, Windows shows only the first `Translation` entry, T52) |
| `test_playlist.py` | 21 | sequential / repeat / single / shuffle: one round with no repeats, stop or wrap at the end, mode unchanged after deleting a track, **subtitle is always the folder path** (no more "artist if tagged", T76), **search covers album / genre / year** (T136) |
| `test_session.py` | 14 | startup directory health check (**unreachable folders are only named in the status line, never removed from config**; unticked folders don't participate; after unplugging the music folder the tracks stay listed, plugging back + F5 updates), F5 rescan syncs additions/deletions, quit saves and restores position, **reopening auto-continues from the stored position (T68)**, **an unrecallable position plays from the head (T68)**, **last stop within 3 s of the end restarts from the head with a reason**, **saving settings rescans only when the folder list (paths / ticks) actually changed (changing the move folder alone never rescans, T49)**, **saving settings writes nothing to the status line (not even an empty string, T51)** |
| `test_delete.py` | 20 | the row-end "Delete" button really deletes files (real mouse click, verifies the hit region), list + count refresh, top red bar, deleting the current track auto-continues to the next, failure keeps the file, **Recycle Bin available → receipt says "recoverable"**, **the `Delete` key no longer deletes tracks (mis-delete regression)**; **context-menu batch delete (T157)**: only appears with ≥2 selected, confirmation defaults No and cancel changes nothing, current + next both selected picks a surviving track, partial failure keeps files and pins reasons, already-missing files are removed and counted, favorites / user playlists / lyrics tasks and mirrors cleaned together |
| `test_image_actions.py` | 14 | photo wall: **clicking the image does nothing** (no paging, no pause, repeated clicks too; the slideshow keeps going), **the cursor is an arrow not a hand**, clicking while paused doesn't move the image, the pause/resume button and text stay in sync, **the `Delete` key deletes nothing even with focus on the wall (T81)**, `Delete` with focus elsewhere / on the list also deletes nothing, the permanent "Delete photo" button deletes anytime, the next image shows after delete, the no-image state greys the button and leaves no deleted image in config, **the delete receipt only on the right half**, **"◀ Prev / Next ▶" walks the history stack and manual paging resets the timer**, **going back then forward must return along the original path to the same image (no re-draw, T53)** |
| `test_recycle.py` | 6 | recycle-bin switch (`SYMMIX_TRASH`), going to the bin returns `TRASH`, Shell refusal falls back to physical delete, a missing file raises `OSError`, `_shell_trash` never throws |
| `test_recycle_bin.py` | 7 | the title-bar bin **only opens Windows' own Recycle Bin** (`explorer.exe shell:RecycleBinFolder`, never builds its own, T80); headless **spawns no process at all** (the screenshot smoke won't fill the desktop with Explorers); clicking the button goes through `MainWindow.open_recycle_bin()`, says a line in the status bar if it can't open; the icon is drawn by us (not Microsoft's artwork), paints in both dark / light themes |
| `test_image_rotate.py` | 10 | "↻ clockwise / ↺ counter-clockwise" each rotate 90° modulo 360, a full circle returns to the original, **a landscape photo becomes portrait and isn't cropped**, **file bytes / mtime / content untouched**, the next image and "◀ Prev" back to the same image are upright (the angle doesn't revive), the image after delete is upright, no-image greys out with a fallback hint, rotation refused during the transition (hint "switching"), both buttons bilingual |
| `test_image_zoom.py` | 13 | **wheel zoom / drag while zoomed / auto-pause (T139)**: 1× → 8× anchored at the mouse (the base-image coordinate under the mouse is unchanged), scrolling further at 1× doesn't pause, cursor arrow at 1× / open hand zoomed / closed hand dragging, drag clamps without revealing margins, the wheel actually changing zoom and rotate-click auto-pause, Prev / Next don't touch the timer, the caption "Viewing N% · Paused · …" and its English text, resume keeps the zoom and restores the slideshow, image change / rotate / delete / missing / set switch clears it, the detail image stays out of `_cache` and no prefetch while zoomed, dragging a split-color image really moves the boundary, zoom + drag also work in fullscreen |
| `test_image_notes.py` | 24 | **photo text notes (T140 / T140 revision)**: `data\notes.json` stores path → text (case-insensitive, 500-char truncation, atomic write, a corrupt file doesn't crash, write failure → red bar + pinned status); the note is shown outside the image in a **fixed three-line viewport** (height from the body `lineSpacing`, preserves the user's own line breaks, never widens), **auto-scrolls past three lines** (holds 1.5 s at the top, 4 s per line with no gap, holds 1.5 s at the end then jumps back; ≤3 lines starts no timer), **all visible lines uniformly bold and follow the lyrics color chain**, **notes keep scrolling while the slideshow is paused**, clicking "Note" auto-pauses and save / cancel stays paused, the editor `0 / 500` counter + Save / Cancel / Clear, **the Note button sits before "Resume photos" in the bottom row**, **Notes only / Favorites only / Show all are three mutually exclusive fixed buttons** that never rescan the disk, empty-state explanation + way back, delete keeps the note, fullscreen chrome linkage |
| `test_image_caption.py` | 6 | the caption is a **separate control geometrically below the photo wall**, a solid-color photo fills with **no darkened band at the bottom** (the 78px black fade is really gone), shows the full path (**no tooltip anymore**, the path is already drawn) + "random show all N", **switching to "Favorites only" changes it to "random show favorites N"** (T108), changes with image / pause, **"↺ / ↻" sit right after "Next"** (980 two-row and 1900 one-row layouts both checked) |
| `test_image_missing.py` | 4 | after a folder is renamed / moved / deleted, **the wall stops showing old photos and the caption stops writing a nonexistent path** (`_cur` cleared, caption collapsed); the right-half notice **reports once per folder** and pins (`side="image"`, `_timer` not started, the left music bar untouched); renaming back + F5 restores and removes the notice (paths "back" in `_bad` return); **window resize (re-decode to disk) takes the same path** (T50) |
| `test_image_prefetch.py` | 6 | **"next image" is decoded while idle, pressing only looks it up** (measured 41 ms → 0.0x ms, T57); prefetch is **read-only** (pool / history / forward stack / current untouched); **no prefetch during a transition** (that 40 ms turns the animation into a slideshow); a candidate file gone from disk → **no decode, no early "missing" report** (T50's job belongs to the real display); **the forward stack first** (after going back, "Next" returns to the same image, T53); resize / theme change clears the cache and re-prefetches at the new size |
| `test_audio_prefetch.py` | 9 | **the next track's PCM is decoded in the background** (T112): switching to a prefetched track calls `decode_audio()` once (count assertion), the cache keeps one track (the old one dropped immediately, a single tuple not a dict), the playing track isn't prefetched, two queries for the same path dispatch one job, missing / non-audio leaves the cache empty and `engine.error` empty, over budget (256 MB by PCM not file size) skips, `close()` clears the cache, the main window prefetches via `peek_next()` and stops after the last track |
| `test_image_cache.py` | 4 | cache count 4\~24 clamps out-of-range, **shrinking trims immediately**, continuous paging stays under the limit, **over the limit evicts only the oldest (never clears all)**, `image_prefetch=0` really decodes nothing while idle, `=2` also warms the back direction (history-stack top) |
| `test_long_audio.py` | 6 | single-track limit clamped 5 min \~ 12 h, "10.6 MB/minute" wording matches the docs, `AudioTooLong` carries seconds / limit / sample rate for bilingual UI text, **the limit takes the smaller of "duration" and "memory budget"**, over half shows "Long audio · about X MB" beside the title and disappears on change, **over the limit → red receipt + auto-skip to next (no modal, so this case finishes)** |
| `test_drag_dirs.py` | 14 | dragging a folder adds it to the list (left half music / right half images), dragging the same folder twice says "already in the list", **dragging a child when the parent is already present is skipped**, **dragging a parent merges its children**, dragging a single file does nothing, **adding a folder doesn't interrupt the playing track**, the drag highlight follows the left/right landing side and clears on leave, both Settings folder lists also accept drops |
| `test_ui_polish.py` | 8 | the English "scan result" is a full English sentence (no "可播放photo 5 个", no Chinese 、 or "等 N 种"), the Chinese sentence matches the domain layer verbatim, the Settings "interval" unit changes with language (` 秒` ↔ ` s`), both themes have a `QPushButton:disabled` grey state, **no fixable file → everything except "Close" is greyed**, **only one historical backup left → "Revert all" must be greyed (T48)** |
| `test_shutdown_threads.py` | 9 | exit path: the scan / tag-read / tag-fix long loops honor the interrupt flag, can stop between folders / every 20 tracks / between files; when cancelled **never clears `cache.json`** (a partial result treats unscanned tracks as deleted); `wait_all` honestly returns False on timeout without hanging close for tens of seconds; `exit_hard` really calls `os._exit`; **closing during a scan leaves no running thread** (T44) |
| `test_theme_toggle.py` | 3 | the header "dark / light" button follows the theme (checked = light), **the text states "which theme is now" (dark writes Dark, light writes Light), the tooltip says what clicking changes to**, clicking really changes module-level colors + whole-window QSS, writes `config.json`, bilingual |
| `test_theme_switch_cost.py` | 8 | **switching dark / light must no longer re-decode any JPEG** (the decode cache `_src` and composite cache `_cache` are two books, `refresh_theme()` only re-composites); the margin background follows the theme (no black ring in light); a < 0.2 s fallback threshold for the whole switch; **end-to-end the header button doesn't re-decode photos** (the user's "one click on Light stutters the music", T70); **the theme switch applies only this window's QSS, `QApplication.styleSheet()` must not change**, and the window-scoped re-apply must be < 0.7× the whole-app cost (a whole-app re-apply holds the GIL 16\~18 ms, starving the audio callback → two clicks, T72); resize / set switch invalidates the decode cache where it should |
| `test_color_combo.py` | 11 | **every color combo item carries its own swatch** (name left, swatch right, the user's "text says one color, looks like another", T71); eighteen colors pairwise distinct; the collapsed state paints the current color on the right; item text left, swatch against the right edge; `sizeHint` leaves room for the swatch; **selected-row text reads on the accent wash**; **the popup "current item" wash reads ≥4.5:1 against text across 18 presets × both themes**, never degrades to a plain panel color, the text is always the theme text color, **really grabs a popup frame to check readable pixels** (T96); light theme paints the pressed/darker value; Settings' three are swatch combos and changing "UI theme" recomputes on the spot |
| `test_random_colors.py` | 13 | three "random" color slots (T83 / T85): config stores the sentinel `random` not a color, **default is random and the combo's first item is "Random (default)"**, default 8 s / range 1\~60 s (hand-edited 0 / 9999 / bad values clamp), all three combos can pick random, random enables the timer, each pick **differs from the last**, the three random slots **don't collide**, **a theme switch neither re-picks nor falls back to eye-care green**, **a random accent really re-applies QSS**, a fixed color starts no timer, the "Random" swatch is a gradient, two new strings have English; **"About" must not contain "phone"** (exported lists hold local absolute paths; neither language may promise "copy to a phone and listen", T97) |
| `test_i18n.py` | 19 | the catalog has no empty translations, `tr` returns the original when missing, `trf` fills params, language values normalized, widget-tree round-trip (combo / tabs / placeholders), the main-window language switch applies immediately and writes config / persists, **the three menus always translate from the Chinese original table (a dirty cache still recovers)**, **English delete prompts are English (no mixed)**, **"About" explains "music + images together, both deletable in place" fully in each language**, **the "About" body has a 640px minimum width (English doesn't stack to 1000+px, T82 / T92)**, **the English Settings content width stays within 1200px (T144 measures `_content_width`, Chinese ≤1000px unchanged, T84 / T85)**, **"中 / EN" is one button: repeated clicks toggle, both tooltips say where it switches to, no longer a checkbox (T93)**, **"About" adds the v1.2.0 sentences (wheel zoom / fullscreen listening / optional extended formats / multi-select context menu)** |
| `test_status_i18n.py` | 7 | the status receipt follows the UI language (T173): `tr()` / `trf()` return a rebuildable `Translated` (keeps the Chinese template + params, nested params re-translate), `join_text()` / `+` stay rebuildable, switching language re-renders a temporary receipt in place but **doesn't restart `_status_timer`** nor change `_status_kind` / `_status_pinned`, a pinned `seconds=0` error re-renders and stays visible, an untraceable temporary receipt collapses, an untraceable pinned error keeps the original and isn't resurrected by `localize()`'s old cache |
| `test_compare_rows.py` | 15 | compare rows 2/3/5 show the right number and recompute the height budget, out-of-range (99 / 0 / -3) clamps to **2\~5**, Settings reads and writes back, **saving settings leaves the waveform height and playlist position pixel-identical (`_fit_last` cache must be invalidated, T51)**, **4 tracks don't pad duplicate tracks to fill 5 rows (one track per screen, the panel shrinks to 4 rows, T69)**, too few tracks → opening "Compare" writes "Only 4 songs in the folder: 4 waveforms on screen (5 in Settings)", enough rows → writes nothing, **changing the number in Settings also explains it once (T106)**, **the "My favorites" view says "My favorites"**, **every rescan summary appends that sentence (T106)** |
| `test_fixed_compare.py` | 12 | context-menu fixed compare + 2\~5 adaptive rows (T155): config default 2 / range 2\~5 / v24 → v25 migration, the menu only shows currently-valid sibling actions (invalid ones omitted, never greyed; 1 selected → no "Compare this 1 track", 5 selected → no "with current" grey item, the current already in the group → no duplicate), the fixed group draws only the selected few with the current first, `compare_selected()` auto-plays the earliest when needed, the current already in the group → no replay, the session never writes `compare_rows` / `compare_mode`, exit restores the prior state (was-on returns to the saved default), members gone after rescan → exit, 2/3/4\~5 row heights + amplitude caps (96/76/52, 32/24/16) equal per screen |
| `test_wave_colors.py` | 14 | waveform presets sit in the eye-friendly range (brightness 0.45\~0.75, saturation ≤ 0.80), **any two presets differ in hue by ≥10° (and pins the count at 18)**, **the three color combos share one order** (T95), **terracotta `#cf7d6a` must be clearly darker and less saturated than error red `#ff4d4f`**, a mistyped name falls back to the fallback color (`random` too, never KeyError), **all three default to "Random", old configs v2 → v5 → v6 upgrade only values still at the old default**, **live and full-track waveforms use their own colors**, **all compare-panel rows share one color and follow the full-track waveform**, the three custom widgets repaint after a change, Settings reads / writes, English preset names are English, old configs without the key take the default, **the UI accent re-applies the whole QSS (hover / pressed / selected derived colors leave no green residue)**, accent reads / writes, the main window pushes the accent into QSS and the row-end buttons |
| `test_theme_mode.py` | 13 | dark / light palettes share the same keys, **dark colors unchanged** (compared against pre-change values one by one), light is really light-background dark-text, `normalize_mode()` returns stray values to dark, **eighteen waveform presets stay ≥3:1 against white in both themes with hue preserved**, a mistyped preset falls back to eye-care green in light too, the two QSS don't leak colors into each other, `set_mode()` really rewrites module-level colors, config defaults to dark, theme names bilingual, Settings reads / writes, the main window switches light then back to dark |
| `test_move.py` | 15 | the switch defaults off, target-folder validation, button show/hide, in-library move keeps the entry, **moving the current track changes the top-left full path immediately (no need to switch tracks first, T78)**, out-of-library move removes and continues to the next, never overwrites, **the "Move files" row only warns when it really blocks saving (collapses when normal, T51)** |
| `test_move_companions.py` | 8 | moving a song **moves lyrics / cover too**: same-name lyrics first (case-insensitive), the cover takes same-name then `cover` / `folder` / `front` (lowercased main name + filename sort, stable order), another track's cover isn't taken, a same-name companion already in the target → **not overwritten**, recorded in `skipped`, a failed main file moves no companion |
| `test_empty_hint.py` | 7 | the empty playlist's **four guidance sentences** (no folders / all unticked / scanned but no songs / search no hit), points at ⚙, says "no match" when the search box has a keyword, **adds no QLabel and doesn't change `compact_height()`** (drawn on the list, never widens the window), really runs `paintEvent` without throwing, the English UI is all English |
| `test_shortcuts.py` | 8 | F1 "shortcut list" **aligned both ways**: every table row has a real handler (a menu QKeySequence or the `_handle_key` branch), every key the app recognizes is in the table (`CODE_KEYS` compared item by item, a new Ctrl+X forgotten in the table fails), the window draws exactly `SHORTCUT_ROWS` (no second copy in the UI), headless returns without exec, with a UI it really pops, the English UI has no Chinese |
| `test_settings_reset.py` | 7 | Settings "Restore defaults": **every option** (not just visible ones) returns to `DEFAULTS`, **every folder path stays untouched** (music / image lists, move / favorite music / favorite image / lyrics / reference lyrics), nothing persists before "Save" (widgets only in memory), the prompt explains "restored / still needs save / folders untouched", choosing "No" changes no control, "Cancel" after restore keeps the config as-is |
| `test_settings_dialog_size.py` | 7 | Settings fixed size + in-page scroll (T144 / T144 continued): 600 high on a 1280×680 logical screen, the bottom "Restore defaults / Cancel / Save" stay inside the window, the lyrics page scrolls vertically, Chinese pages don't scroll horizontally; **both languages fix 900 width and don't scroll horizontally** (the English playback page line-breaks + the English move-switch shortened + the image page hint wraps, T144 continued); the English width derives from localized + wrapped content, no horizontal scroll at 1280; 1920×1080 caps at 640 and sparse pages show no scrollbar; `settings_dialog_position` clamps all four edges; the main-window restore narrows to the screen area and never drops the 980×600 minimum |
| `test_render.py` | 7 | "fit" doesn't crop, the margins are dark, "fill" covers, random animation only lands on real transitions, **18 real transitions each paint t=0/0.35/0.6/1 without crashing and every name has English** (T95 / T143), **the app icon is "frame + five vertical bars" and the `.ico` is the same drawing at 7 sizes** (transparent corners, the middle bar centered, the accent color drawn, T98 / T101), the oscilloscope < 40 ms/frame |
| `test_ui_labels.py` | 9 | the full file path under the title (same-name tracks told apart by path), a narrow window elides the middle but keeps drive / filename, **the list has no hover tooltip and the bottom-left permanent hint row is fully removed (T148)**, **the status bar doesn't repeat the title already at top-left** (only temporary receipts, collapses when due), **the photo-wall caption shows the full path**, **twelve self-explanatory buttons and the whole photo wall carry no tooltip** (the five that must keep one: play mode / delete photo / A/B / two favorites filters / the photo-wall heart, T87), **A/B writes "A Waveform / B Spectrum", the tooltip says what clicking switches to (not a repeat) and both follow the language (T54)**, **view switches write no status, the empty row collapses (T48)**, **long titles only elide, never widen the left column** (T87) |
| `test_image_fullscreen.py` | 4 | photo-wall "fullscreen": the button sits between "Pause photos" and "Delete photo" (delete always alone at the right), fullscreen hides the left column / menu bar / status row and **the window is really fullscreen**, **polling keeps running (music doesn't stop)**, Esc restores the window size and playlist visibility, idle 2.6 s leaves only the photo / mouse movement brings the bottom buttons and path row back, bilingual (T55) |
| `test_next_preview.py` | 27 | "Compare": `peek_next` is read-only and doesn't advance the shuffle cursor, **the head-of-queue semantics before playback (sequential mode must be index 0, not the shuffle order's head, or the preview row count is unstable and the waveform height jumps)**, order / wrap / end per mode, row count adjustable (0 = collapsed, 2\~5), **compare waveforms are exactly equal height and width sharing one track**, row 1 is the playing track (clicking seeks, the rows below jump), auto-collapses with no content, **default off and turning off fully restores the height**, at the minimum window the compare waveforms don't overlap the list, compare mode shows only 2 list rows, the non-compare full-track waveform is 68px, **normal mode caps the live waveform at 120px + one row (T149 continued) and 1400×900 with lyrics still shows \~6 rows; ☰ collapsing the list lets the live waveform eat the freed height without a gap**, a freed concurrent-decode slot gets picked up |
| `test_quit.py` | 4 | SIGINT goes through `request_quit()`, `closeEvent` is re-entrant, offscreen doesn't pop dialogs |
| `test_audio_devices.py` | 11 | lists only playable devices, same-name devices split by host API, hides WDM-KS duplicates, parses the index by name, a missing device falls back to default, the same speaker via another API is handled |
| `test_engine_device.py` | 7 | same device + same sample rate reuses the stream, a device change rebuilds the stream without interrupting playback, a default-device change auto-follows, a specified device that fails to open falls back to default |
| `test_device_refresh.py` | 5 | "refresh devices" must **really re-enumerate** PortAudio: fake sounddevice's device table only refreshes in `_initialize()` (simulating the `Pa_Initialize` snapshot), `rescan()`'s order must be `terminate → initialize`, missing private API / missing dependency returns `False` without throwing, the engine **closes the stream, re-enumerates, reopens on the new default and keeps playing**, no track loaded → re-enumerate only without opening a stream, the Settings button really takes this path (T77) |
| `test_device_loss.py` | 8 | **after a Bluetooth speaker turns off, sound reconnects to the system default by itself**: when the device takes the stream (`_stream` becomes None) the poll reopens it, **an index collision after re-enumeration (the speaker landing on the Bluetooth device's old index) must be recognized by device name and rebuilt**, nothing changed → no pointless rebuild (rebuilding every 3 s interrupts sound), the stream present but `active` False → rebuild too, no track / stopped → no stream created out of thin air, **"refresh devices" failing to open now must still reconnect on the next poll** (T79); **plugging in earphones changes the Windows default endpoint → re-enumerate and land on the earphones, a specified device is never stolen by the Windows default (T138)** |
| `test_decode.py` | 5 | **Chinese paths still decode via miniaudio** (the `decode_file` ANSI-path trap), an mp3 with trailing garbage / a truncated last frame still decodes, total failure names both decoders, over-long files are refused rather than swallowed and read whole |
| `test_open_dir.py` | 10 | the three row-end buttons' order and spacing (delete further from the first two), "Open folder" opens Explorer at that track's path, headless only hints without popping a window, the photo-wall "Open folder" jumps to the current image's folder, **`explorer /select,"path"` quotes only the path (wrong-directory regression)**, **prefers Shell `SHOpenFolderAndSelectItems` to open and select the row (T105)**, **when the Shell API is unavailable, `Popen` still gets a string not a list**, **a missing file doesn't open a stray window**, **the eight bottom buttons aren't squeezed in either language (minimum width from real gaps, T56)**, **the row-end button says "Open folder" and its width fits its own text (T36)** |
| `test_check_tick.py` | 3 | a checked box has both accent fill and a dark tick, unchecked has no accent, the main window's "Compare" and Settings' "Enable move files" aren't bare `QCheckBox` |
| `test_tagfix_note.py` | 2 | the "fix mojibake tags" window has an English note near the top (in both languages), explaining this tool targets Chinese metadata only |
| `test_tags.py` | 11 | ID3 latin-1-declared-but-GBK mojibake repair: real mojibake strings, UTF-8 declared as latin-1, Western text untouched, mixed number+English+Chinese titles, end-to-end `read_tags()`, old cache self-heals, **album / genre / year read and old cache re-reads per schema** (T136), **garbled-title detection (T171): ``֥Щ`ɣinstrumental``-style transcode garbage is recognized and falls back to the filename, real Russian / Greek / Japanese / Chinese titles aren't misjudged** |
| `test_tagfix.py` | 15 | writing back: only latin-1-declared frames, UTF-16 write, the cover kept, the ID3 version not downgraded, the audio byte count unchanged, **the ID3v1 tail tag preserved verbatim**, write failure auto-rolls back, revert restores the original bytes (incl. v1), **read-only files are skipped untouched**, only the abnormal entries revert, **reverting a file deleted since fixing honestly skips (marks `missing`, never rebuilds a file from backup, T48)**, decode self-check (the same decode path as the player), CSV report |
| `test_status_seconds.py` | 7 | status receipt dwell: config default 10 s and written on first run, hand-edited out-of-range (incl. **0**) clamps to **6\~60**, the timer uses the configured seconds, **the whole row collapses when due**, **0 = permanent is gone (0 is treated as 6, T68)**, error / failure receipts don't auto-dismiss, Settings reads / writes with a lower bound of 6 (T49); **old configs still at the old 8 s default upgrade to 10 s, user-changed 6 / 30 s are kept (T110)** |
| `test_status_line.py` | 5 | bottom-left receipt wrapping (T110): fits on one line → **stays one line**, exactly two lines → no word dropped, **over two lines adds "…" and caps the height at two** (never squeezes the playlist away), a real long materialize receipt wraps to two lines, collapse returns both lines' height, `text()` is always the **full original** (the main window compares against it; an elided sentence can't break the "clear red bar / has message" check) |
| `test_settings_ranges.py` | 4 | every numeric box's bounds are defined once (`IMAGE_INTERVAL_*` / `STATUS_SECONDS_*` / `TRACK_MINUTES_*` / `TRACK_MEMORY_*` / `COMPARE_ROWS_*`), **the range is written on the label** ("Interval (1\~60 s)" / "Status receipt dwell time (6\~60 s)" / "Single-track duration limit (60\~600 min)" / "Memory limit (256\~4096 MB)" / "Image cache count (4\~24)" / "Compare rows (2\~5)" / "Random color interval (1\~60 s)") each with an English translation, hand-edited 999 s / 5000 min / 99999 MB all clamp into range (T68 / T85) |
| `test_settings_dir_gate.py` | 10 | "Add folder…" and drag-drop share the **same "scan first, then add" gate**: a folder with no playable file is **not written to `config.json`**, only a "scan result" says the list is unchanged; already-listed / nested folders are skipped with an explanation; **whole drives (`E:/`) are never accepted** (`dirs.is_drive_root()`, the drag hint says so); the folder list is removed by **list selection** (T137: selected-but-unticked deletes, ticked-but-unselected doesn't, nothing selected → "select first"); the list is `ExtendedSelection` (single / Ctrl, Shift + click / drag-range, QTest really clicks); remove / tick only change controls, "Save" persists (T64 / T67) |
| `test_spin_arrows.py` | 4 | Settings' spin boxes / combo boxes **are all from `ui/arrow_widgets.py`** (a bare `QSpinBox` / `QComboBox` stops drawing arrows once QSS takes over), `ARROW_BUTTON_W` matches the QSS `::up-button { width: 18px }`, the triangle color comes from `theme.TEXT` (follows theme changes), paints offscreen without throwing (T63) |
| `test_dir_health.py` | 17 | a folder becomes unreachable at runtime (unplugged drive / NAS off): a 2-second poll health check, the fingerprint changed → bookkeeping, **a 5-second throttle** before auto-rescan, unticked folders don't participate; folder picking always uses Windows' own dialog (single native / multi `IFileOpenDialog`, T102), after unplugging the **list clears itself and clears "now playing"** (`_clear_now_playing()`: title / subtitle / full-track waveform / compare row 1 together), plugging back **auto-refills and resumes from the stored position** (`_stash_playback()` → `_resume_after_replug()`, the status says "continued from last position"); a user picking a song **doesn't get it stolen back**; the long-audio copy separates "over half only warns" from "over the limit won't play" (T66 / T67); **the folder picker only picks folders** — multi-select kept, drag-drop moves / "New folder" turned off, `ReadOnly` backstop (T75) |
| `test_music_missing.py` | 3 | the music side's "something is gone" looks like the image side: **left-top red bar + status line** (`side="music"`, `seconds=0`), **never a `QMessageBox`** (a batch of songs on an unplugged drive would fail auto-next repeatedly); the same error lights up again if it recurs after the bar cleared; a rescan that finds songs dismisses it; with no playable track after scan, `_clear_now_playing(hint)` explains "why it can't play" (T65 / T66) |
| `test_crash_log.py` | 5 | unhandled exceptions must leave evidence: main-thread exceptions land in `symmix_error.log` (timestamped), **exceptions in a Qt slot also go through `sys.excepthook` and are written** (only the outer `main()` try/except used to exist — "silent crash, no log" under pythonw / exe), both `threading.Thread` and `QThread.run` hooks work, the log **appends** (two failures in one session both remain), over the cap keeps only the latest half |
| `test_i18n_source.py` | 3 | two static guards for the English UI (no UI run, reads source + catalog directly): every `tr("Chinese")` / `trf("Chinese")` literal in code must be in `CATALOG` (forgotten English turns red immediately), **the `{placeholders}` must match one-to-one between Chinese and English** (one missing → `KeyError`, one extra → dropped content — this caught 4 English strings that dropped the track name), translations can't be empty strings |
| `test_dpi_layout.py` | 3 | at high DPI (`QT_SCALE_FACTOR=1.75`) **the whole widget tree's logical geometry matches 100% item by item** (normal / compare / 980-narrow all compared, see `tests/dpi_probe.py`), scaling really applies (`devicePixelRatio` grows), no **visible** control is squeezed to 0×0 (mixed DPI aligned too) |
| `test_single_instance.py` | 12 | **one instance per program folder**: a real second process is refused (mutex `Local\Symmix-<folder hash>`), reopening works after `release()`, repeated acquire in-process is harmless, `SYMMIX_ALLOW_MULTI=1` allows two, repeated release doesn't throw, the mutex name differs by folder and is case-insensitive (portable copies are independent), non-Windows always allows, **renaming the exe / script isn't a different program** (the fingerprint uses the folder, not `argv[0]`, invariant 31), `--selftest` takes no lock, the second instance's message and **exit code 0** (not an error) |
| `test_config_save.py` | 7 | `config.save()` **returns bool and never throws**, failure records `last_error` and leaves no tmp, write failure → **music-side red bar + pinned status**, the 3-second auto-save warns only once (`_save_warned`), the next successful save clears it, `_save_config_soon` really takes this warning path (T73) |
| `test_typing_keys.py` | 6 | **typing in the search box never triggers playback controls**: letters / space / arrows / Enter don't move the playhead, switch tracks, or pause — the cursor only moves; filtering still works; `_handle_key` doesn't take bare letters; space outside typing is still play/pause (B7) |
| `test_soak.py` | 6 | long-run "water level": the image composite / decode cache stays under the limit across 200 images, `_history` / `_forward` don't grow over 300 flips, a deleted image is absent from all 4 containers, the compare-panel peak cache stays capped over 150 tracks, **50 track switches leave every cache under its limit and the background queue empty**, 30 `refresh()` calls don't stack rows (B8) |
| `test_favorites.py` | 28 | favorites (T86 / T87 / T89 / T90): `data\favorites.json` round-trip, case-insensitive, **a corrupt file only loses favorites, never settings**, write failure returns `False` and leaves no tmp, rename keeps order, delete idempotent; `write_m3u()` **the suffix decides encoding**: `.m3u` with BOM (Windows Media Player opens by double-click, no mojibake), `.m3u8` without (VLC / foobar2000 / iTunes), **Chinese titles preserved in both**; adding the suffix is a pure function (an already-present suffix is untouched), no suffix exports to `.m3u` with BOM, the save dialog has both filters with `.m3u` default, an empty list writes no file, an unwritable target honestly returns the error; **the row-end ♥ geometry sits left of "Open folder", width ≤ 24px**; **switching to "My favorites" never rescans the disk**, the title becomes "Playlist (Favorites)" (T108), un-favoriting in the view removes that row immediately, reopening still recognizes it with a solid heart; exporting an empty list only hints, **headless never pops "Save As"**, songs only (**the receipt says only songs: bottom-left status, no "images" word, never the top red bar, T92**); **filtering the photo wall empty then switching back to "Show all" must show images immediately** (only recomputes the list — a black-screen regression), images we delete are un-favorited too, the two favorite buttons each in place (the path-row's three fixed filters don't enter the bottom row; the favorite **heart has no text** and its tooltip changes with state), **both sides' "… favorites" wording matches across languages and carries a tooltip**; **switching back to "Show all" must immediately restock the image pool with non-favorites** (the pool used to only subtract; "Next" would drain the remaining favorites first, T88); **the music side splits into two fixed buttons "Favorites only / Play all", the active one lit** (`btn.click()` really clicked, text and tooltip checked in both languages, T140 revision); **"Show all" stays pinned to the path row's right end** (empty favorites / with images / switch back — each state measured at the right edge, T91); **"About" explains both ♥ favorites and that favorited songs can be exported** (both languages, English has no Chinese, T92) |
| `test_materialize.py` | 27 | "materialize favorites" (T99 / T100) domain layer: repeated clicks are **idempotent** (same name + same content by size + mtime, `copy2` keeps mtime), **the receipt survives the rescan it triggers (T103)**, **same-name conflict detection and the "overwrite / reuse" strategies (T104)**, **same name but different content renames to `name (2)`** (a version edited in the favorites folder is never wiped), `(2)…(99)` all taken → recorded honestly, not an infinite loop, lyrics / covers only follow **same-name** files (`cover.jpg` / `folder.jpg` not copied), images find no companion, a source file missing on disk only enters `missing` without stopping the batch, cancelled → **already-copied files stay** (`cancelled`), four unusable target status codes, a missing directory is auto-created; UI layer: favorite folders **don't enter the folder list**, removing a favorite folder and saving repeatedly **keeps it removed** (T151), end-to-end one "materialize" puts files on both sides with **sources untouched** and both favorite folders still out of the list, **no folder configured → "Go to Settings…" → lands on Settings → "Favorites folders" → after saving this run continues by itself** (the "clicked the menu and it only flashed" regression, T100), clicking "Cancel" doesn't open Settings and the status says "⚙ → Favorites folders", **headless execs no modal**, `SettingsDialog(page="favorites")` really lands on the tab while a normal open stays on page one, no favorites → "click ♥ first", the receipt reports counts not filenames, **a real copy failure → red bar + pinned status** (`_status_timer` not scheduled; file-safety receipts never self-dismiss), **only favorites still in the current music / image folders are copied (T108)**: songs / images in folders already removed from the list don't enter the target folders, the favorites list and source files are untouched, the "not in current folders…" line is present; all out of scope → copy nothing, start no thread, the status states the count, no red bar |
| `test_conflict_dialog.py` | 16 | same-name conflict box (T104): `field_rows()` **lists only the fields that really differ** (size / mtime are universal, music adds duration, images add resolution / GIF frames), fixed order, `media_facts()` reads duration / resolution / frames and returns `{}` when it can't, `find_conflicts()` gathers the comparison facts, `decisions` **apply per file** (an overwritten one is replaced, an unchosen one renames to `(2)` keeping both), an unrecognized decision falls back to "keep both", **really clicking the buttons records choices and auto-closes once all decided** (`result() == Accepted`), "Overwrite all" / "Cancel this materialize" (`cancelled` + `Rejected`), `renamed_name()` matches the on-disk suffix, main-window side: **headless never builds the box** (defaults to keep-all), choosing "Overwrite" end-to-end really replaces the favorites-folder copy and the receipt says so, cancel copies nothing and doesn't rescan, no conflict → no box at all |
| `test_dup_dialog.py` | 23 | round one: favorites whose **own** names collide (T107) — `find_source_duplicates()` groups by **lowercased filename** (case differences count, missing files and same-path duplicates don't), groups carry size / mtime / duration; `plan_sources()` **no decision always means "keep all"** (never un-favorites on the user's behalf), "keep one" puts the rest into `dropped`, "keep all" puts the chosen copy first in its group (first to arrive keeps the name), a bad `which` falls back to the first; end-to-end copies to `name (2)`; **one name may be overwritten only once in this batch** (else the second wipes the first's fresh copy); `find_conflicts()` reports one entry per name; the dialog pages per group (progress "Group k / N"), 4 cards wrap to 3 + 1, "Use 'Keep all' for the rest" finishes in one click, cancel records nothing, **the English dialog's minimum width fits the button row** (no clipped text); main-window side: headless builds no box and touches no favorite, "keep one" end-to-end copies one and the receipt says "removed from favorites", cancel copies nothing and doesn't rescan, no collision → no box; **T111: decided same-name order is recorded in `favorite_dup_order`** (a recorded group re-enters neither the box nor preview decoding), `plan_sources(order=…)` follows the record, a newly favorited same-name file appends at the end (so it gets `(3)` / `(4)`), `merge_dup_order()` only appends, never deletes history (a temporarily un-favorited copy returns with its original number) |
| `test_lyrics_parse.py` | 39 | lyrics parsing (T113 / T120 / T122 / T129): `[mm:ss.xx]` multiple tags on one line all expanded, `[offset:±ms]` positive moves lyrics earlier, never clamps time negative, `[ti:]/[ar:]` don't enter lyrics, enhanced `<mm:ss.xx>` word tags dropped first, colon-as-decimal old files, an `.lrc` with no time tags displays statically (never "no lyrics"), SRT start + multi-line merge, `line_at()` boundaries (intro -1 / exactly at a timestamp / after the last line), BOM / UTF-8 / GB18030 / UTF-16 encodings, `to_lrc()` round-trip, mirror paths (drive folder, illegal characters, `CON`/`COM1` reserved names, UNC to `_unc`, over 240 chars to `_long\<sha1>.lrc`), `find_sidecar()` priority + case, `normalized_name()` / `track_keys()`; **embedded lyrics**: LRC inside an ID3 `TEXT` frame (incl. latin-1-declared GBK mojibake repair) is recognized, **a whole `[mm:ss.xx]` LRC inside `USLT` parses as timed** (untimed only without tags), author-only text isn't lyrics; **reference folder index** (recursive, keyed by title / artist combo / filename, same-name `.lrc` preferred, a missing folder returns empty); **T166**: LRCLIB's `This track is instrumental` (also This is instrumental / Instrumental track\|version / a trailing period) is a declaration not lyrics, and isn't misjudged when other lyric lines sit beside it |
| `test_lyrics_store.py` | 23 | lyrics ledger (T113 / T122): atomic write round-trip, case-insensitive keys, `fresh()` detects "same-name file replaced by another song", a missing mirror isn't fresh, **`edited` lyrics are never auto-overwritten (`force=True` only)**, `copy_sidecar()` copies GBK bytes verbatim, `rename()` moves the mirror leaving no orphan, `remove()` vs `forget()`, an instrumental mark can't delete the wrong lyrics and is reversible, **instrumental never deletes the `edited` copy**, 3 failed attempts → `exhausted`, failures don't downgrade existing lyrics, the content hash finds duplicate imports, a corrupt index is an empty table, write failure returns False while lyrics still write, `drop_missing()` only clears sidecar records; **reference lyrics copied verbatim with the source recorded**, **manual edits write a `.edited.lrc` copy with the original untouched / restore the original**, **rename moves both the original and the copy** |
| `test_lyrics_panel.py` | 26 | lyrics card (T113 / T119 / T120 / T121 / T122 / T128 / T130 / T136 / T138): `empty` / `plain` / `timed` are distinct (instrumental never paints as "no lyrics"; it centers the fixed line "This song is instrumental with no lyrics; please enjoy." in bold, the pixel color follows `set_color()`), the current line follows playback, the intro is -1, invalid positions don't crash, 600 lines + very long sentences still paint, `set_color()` accepts a color and ignores garbage, the light theme paints, `sizeHint` reports 0 horizontally (long lyrics never widen the window); **the global time-offset API is deleted, the position follows the original timeline** (T136); **progress** clamps 0\~100, -1 clears, advancing doesn't move the highlight, the progress bar paints in both states; **re-pushing lyrics during recognition must not flash the highlight back to line one**, switching to a lyrics-less song clears the position; **the bottom-right four buttons** (Regenerate / Edit lyrics / Convert script / This is instrumental) really emit signals, **no online-source button anymore**, the narrow panel and compare-mode 88px collapse the whole block; **"Regenerate" / "This is instrumental" stay clickable during recognition (T121 / T138), "Edit lyrics / Convert script" wait for recognition to end; from T152 "Regenerate" is clickable even for an empty track (the manual online entry)**; **the bottom-left source line writes and clears with no lyrics**; **scrolling lyrics clip above the source line / progress bar, never overlapping** (T122 continued); **the top legend lists all seven icon states, compare-mode 88px collapses it, a language switch re-renders without crashing** (T125 continued) |
| `test_lyrics_pipeline.py` | 71 | the whole lyrics pipeline (T113 / T114 / T116 / T117 / T119 / T121 / T122 / T138 / T172, incl. switching language re-renders the "Source: …" and empty-hint lines without writing the status line / re-arming the countdown): a sibling `.lrc` is copied into `data\lyrics\` and **the music folder only gains the user's own files**, repeated sync is idempotent, **one master switch defaults off**, on with no lyrics writes "what is happening now" (not a blank box), **turning it on auto-downloads the component** (saving settings on an empty list also downloads; headless downloads nothing), **an installed component starts one recognition thread per lyrics-less song**, off hides even songs that have lyrics, the instrumental mark is visible, a track switch swaps, a custom lyrics folder applies, **`_on_poll()` really advances the panel position**, **v10's two switches merged into one**, **a freshly written `.lrc` shows immediately and its record is never cleared** (`force` only skips the memory cache), **the mirror file present keeps the record, only a real delete clears it**; **changing the script rewrites only the locally generated copy** (hand-edited / sidecar bytes untouched, the receipt states the count), **switching tracks doesn't stop the previous song (background continues), the parallel cap queues and dequeues, background writes / progress don't steal the current screen, English `auto` / Chinese `zh` and prompts, config default 2 with clamping** (T121), **progress written in two places**, **the three "Regenerate" gates each reply in plain language** (no error modal); **the reference folder reuses lyrics and reports the source in the panel / status line**, **embedded lyrics auto-reuse and remind "no need to analyze"**, **regenerate pops a choice (analyze / reference folder / cancel)**, **config v13 → v14 adds `lyrics_ref_root`**, **old static embedded mirrors auto-upgrade to timed**, **the global time offset is deleted; local / embedded / sidecar / edited copies all follow the original timeline** (T136), **the progress status line carries the song name and a track switch clears the previous leftovers, panel and status stay in sync** (T122); **auto-recognize after singing starts (T125 continued): a 15 s default wait, old configs clamp to 10\~30, no lyrics doesn't start immediately, the hint carries a countdown, only playback time accumulates (pause freezes / stop resets), switching tracks recounts from 0, existing lyrics / instrumental / failure-at-limit don't wait, a smaller setting applies immediately, manual "Regenerate" starts at once**; **deleting a song cleans its lyrics task / record / files (running recognition is interrupted and late results ignored, the queue / countdown removed, generated / edited / instrumental / failure records and lyric files all cleared), an externally deleted file is caught by the poll / rescan, an unplugged drive is untouched**; **clicking "Regenerate" at 19% during recognition stops the old task and force-reschedules (T138)** |
| `test_lyrics_edit.py` | 12 | "Edit lyrics" / "Regenerate" (T120 / T121 / T122 / T147): a two-column table with a read-only grey time column and editable lyrics, add / remove rows, an inline error on malformed times; saving writes only the mirror under `<program dir>\data\lyrics\` (the source `.lrc` byte-untouched) and sets `edited=True`; headless doesn't pop a dialog; "Regenerate" prefers the song's own sidecar / embedded lyrics (none → no recognition thread), after the user confirms a source the edited copy and the original are both cleared; **no lyrics → refuse to open an empty table** (T121); **editing writes a `.edited.lrc` copy with the original byte-untouched, "Restore original lyrics" switches back and keeps the copy**, **the restore button is enabled only when an original exists** (T122); **whole-song time-offset buttons** (earlier / later 0.1 / 0.5 / 1 s, reset, only edits this song's `.edited.lrc`, disabled for plain text) |
| `test_lyrics_regenerate.py` | 12 | "Regenerate" clears first then rebuilds (T147): after confirming a source, the old record (incl. `edited` / `base_rel`), the original and the `.edited.lrc` copy are deleted on the spot; during rebuild `_load_lyrics()` doesn't pull old sidecar / embedded / reference lyrics back and doesn't arm the post-start countdown; the card writes "regenerating / looking up online"; cancel / an unreadable ready-made source / a missing component all abort **before** clearing, byte-untouched; a failed re-analysis releases the suppression mark (no automatic online fallback since T152), success writes and shows the new lyrics immediately; choosing manual online (LRCLIB) first clears old candidates / queue and passes `force=True` (through `OnlineLyricsJob`) to bypass the search cache; a late `done` from an old online task is ignored by sender; the installed component auto-resumes |
| `test_lyrics_sources.py` | 12 | **lyrics source priority and two-level choice (T154)**: local candidates fixed as embedded → sidecar → reference folder with timing / line counts; all present → embedded after the wait; multiple local sources only record candidates without arbitrarily choosing (`source_candidates` / `source_choice` / `source_choice_sig` persist, an old `index.json` without the fields still loads, rename moves them, non-local states clear them), background tracks never pop dialogs, the current track asks once after 15 s of playback, headless takes the first; a confirmed choice stays preferred over a newly appearing source / a lost mirror, the edited copy is always first; the top-level "Regenerate" button text changes by 0 / 1 / multiple, the second level lists type / filename / timing / line count with the previous choice only highlighted as default, changeable; cancelling the second level falls through to neither online nor local, old lyrics untouched; the automatic flow: no local → online once → plain text / no result → local recognition, and a recognition failure doesn't go back online |
| `test_zhconv.py` | 12 | simplified ⇄ traditional conversion (T119): script normalization (unrecognized treated as "keep as-is"), keep-as-is is byte-untouched, **the polyphonic word list beats the single-char table** (头发→頭髮, 干净→乾淨, 公里 unchanged), **a segment matching the word list isn't translated a second time** (公里 / 世界里), trad→simp is many-to-one but stable, common words round-trip, ASCII / digits / punctuation untouched, empty string / `None` don't throw, the two tables' code points are paired (one missing char shifts everything) |
| `test_hardware_gpu.py` | 19 | CPU / GPU detection and the lyrics recognition device (T126): `nvidia-smi` output parsing, CPU model / cores / memory + NVIDIA GPU (model / VRAM / driver) detection, **Settings no longer shows those detailed lists**; with a GPU the combo item reads "GPU (graphics card model)" with one line below explaining "security policy etc. unable to use GPU auto-falls back to CPU", without a GPU only a CPU item and no explanation; collected statistics sit on the same line as the "Lyrics" heading in parentheses; config `lyrics_device` defaults to CPU and v15 → v16 migration (unknown values return to CPU); the GPU runtime's own folder `extras\whisper-cuda` with 9 files, status validation, installing also adds the CPU runtime; `asr.transcribe(device="gpu")` picks the CUDA `whisper-cli.exe`; a GPU launch failure makes `LyricsJob` re-run on CPU with `gpu_fallback`; the main window, on receiving the fallback, immediately writes config back to CPU and pins a notice for the user; choosing GPU in Settings persists; **the component status line shows only a program-folder-relative path (`extras\whisper\…` / `models`), never an absolute path** |
| `test_lyrics_online.py` | 87 | online lyrics (T152 / T154: only LRCLIB, throttle-compliant, the automatic flow waits then queries online once): HTTPS only, requests carry only title / artist / duration; `DEFAULT_SOURCES` / `_FETCHERS` hold only `lrclib`, the old Lyrics site A / Lyrics site B adapters and constants are deleted; `User-Agent` carries the app version and project homepage; 0.75 s serial throttle, 429 backoff per `Retry-After` then success; path + mtime cache; pinyin homophone similarity, metadata scoring; same-artist global timeline calibration, covers don't reuse the original's timeline, plain text rebuilt from local ASR anchors, low-confidence doesn't overwrite the local result; config v23 → v24 narrows concurrency to 1\~5 default 2 (old default 10 → 2, 999 → 5) and drops the old online switch / source list; **the automatic flow queries online once per song per round, then continues with local recognition, and a failure never goes back online**; the main window writes state=online and the source line, merges online text after ASR; **the Settings master switch greys the whole block (values preserved), no online-source button / online checkbox / global time offset, only the LRCLIB URL and the auto-fetch wait / manual selection / global 0.75 s throttle statements, the script combo narrowed by text length**; multi-artist tags tried as-is / merged / individually, any member matching counts (T131); track numbers / artist prefixes stripped from titles before querying (T136); **an album name + track number glued to the title is also stripped (T162: `Album A02-示例歌名丑` → `示例歌名丑`)**; **T163 two-round query + filename metadata repair** (when the online artist is one char off: round one queries `(title, artist)` and keeps plain text as reference, round two queries title-only, adopting when lyric-text similarity ≥ 0.90 or artist ≥ 0.50 with album corroboration — `adopt_timed_candidate()` no longer requires alias candidates to reach `meta ≥ 0.78`; script comparison converts traditional → simplified first, the `ASR_TEXT_MIN_SIM` threshold, the source / status line writes "artist name spelled differently (歌乙)"); **T164 pure-English filenames split on the hyphen too** (`Artist A-Title A`, `Artist D_Artist G-Title F`, `401 - artist - title (year)`, `01示例曲目`; `_` left of the boundary joins multiple artists with `、`; `Self-Control` / `123-456` / `Band-182` negatives; generic artists count as unknown; `_stem_halves()` appends the other order; untagged files with `(Live)` fall back to the filename; kana / Hangul aren't normalized away); **T165 title-only adoption in round one / traditional titles queried simplified + traditional / the qualifying candidate closest in duration wins** (《示例歌名丑》 no artist adopts in round one and sends no round two; duration / title thresholds still apply; both rounds pick the closest duration; with an artist the strict match still applies; adopted candidates come first; script-variant order; traditional filenames query simplified first, fall back to traditional; `title_only` round-trips and `merge_with_asr`; the source / status line explains); **T166 three-part Chinese filenames / online instrumental declaration / the "local generation" hint removed** (`人物G-专辑A09-示例歌名壬` takes the last part as the title and queries `(示例歌名壬, 人物G)` to find a timed record; `This track is instrumental` marks instrumental without treating it as lyrics, `adopt_timed_candidate` / `merge_with_asr` refuse it, real timed lyrics always win, title / duration thresholds still apply; the candidate dict round-trips `instrumental`; the main window records `state=instrumental` (`engine=online`) on an instrumental candidate and never starts local recognition; the source line no longer shows the "local generation" hint); **T167 pure-English filenames recognize exactly one boundary** (a spaced separator → no hyphen attempt, no whole-string fallback: `Band-T - Title Q` splits `Band-T` / `Title Q`, `Artist W - Title T` drops `("Artist W - Title T", "")`; `Artist X-Y-Title U` / `Artist O-P-Title K` boundary is the last hyphen not the first; consecutive `--` isn't a boundary; `123-456` / `Band-182` stay unsplit; the whole-string fallback is added only when exactly one hyphen boundary was recognized); **T176 same text with multiple durations de-duplicates keeping the version matching the local length** (《示例歌名庚》: 10 byte-identical timed texts, 202\~215 s, keeps the 211 s one and adopts it directly; an already-adopted candidate is never de-duplicated away) |
| `test_lyrics_timing.py` | 7 | recognition elapsed / ETA (T128 / T146): `m:ss` / `h:mm:ss` clock, progress <5% or too few samples returns `None` (the UI writes "estimating"), steady progress estimated by `(100-p)/rate`, **the speed uses the whole-stage average (not the 25 s short window)**, a stalled progress that jumps doesn't make ETA leap from ten-plus minutes to tens of seconds, **a progress regression only resets the stage's speed origin while "elapsed" keeps accumulating**, non-numeric / out-of-range values clamp, 100% returns 0 |
| `test_lyrics_instrumental_manual.py` | 12 | "This is instrumental" whole-window chain (T128 / T129 / T136 continued / T138): one click simultaneously stops local recognition / queue / online / post-start countdown and ignores late progress and results, `state=instrumental` + `engine=user`, the mirror lyrics are deleted while the music folder's `.lrc` is untouched, **never auto-analyzes again after restart**, clearing restores waiting and auto-recognition, **manually clicking "This is instrumental" applies immediately even over a hand-edited `.edited.lrc` (the copy and the original both cleared)**, the panel button really reaches the main window, the progress line / status / summary show "elapsed + remaining" ticking each second; **an embedded "this song is instrumental, enjoy" auto-marks instrumental and switches to the instrumental icon**, **instrumental keeps "Regenerate" clickable (clears the mark and withdraws the panel's instrumental conclusion on the spot) but "Edit lyrics" is greyed and `edit_lyrics()` refuses without a dialog (T168)**; **context-menu batch instrumental (T157)**: hidden when the lyrics feature is off, already-marked skipped and counted, clears the edited copy while audio / sidecar stay and persists, confirmation defaults No + headless shows no dialog |
| `test_lyrics_status.py` | 11 | the row-end lyrics status icon (T125): five persisted states mapped (edited preferred over source) + runtime `analyzing` / `queued` overlaid (recognizing > queued > existing, the original table unchanged), the fixed slot sits left of ♥ and isn't in the click hit dict, all seven icons paint pixels in dark / light, **except failed (warning red) the other six follow the accent color**, the spinner really rotates with phase, the spinner timer runs only while some row is recognizing, `PlaylistPanel` only changes item data without rebuilding the table, the main window pushes the right icon for generated / edited / background-done / instrumental / failed / recognizing / queued and restores on completion |
| `test_asr.py` | 60 | on-device recognition pure logic (T114 / T115 / T117 / T118 / T120 / T121 / T122 / T125 / T153): 44.1k stereo → 16k mono (the mean not amplified, mono / empty input don't crash), **a pure sine scores 0 voice (spectral-flatness gate)**, voice-band energy scores high / out-of-band low, the frame count capped, **whisper.cpp args (`-mc 0` / VAD off / `-ojf` / `-l` guessed per track)**, LRC parsing of the streaming output, **credit lines / intro "title - artist" / instrumentalists / production companies are filtered while real lyrics like "she said: don't go" are kept**, whole-line filler / single Chinese char / adjacent duplicate lines are dropped (but single-letter English kept), **instrumental needs both pieces of evidence**, **a missing component gives a plain sentence not `No module named`**, `transcribe()` turns missing runtime / cancel / deadlock into readable results (never throws into the thread), **the initial `--prompt` passes title / artist (omitted when absent)**, **English never splits words / overlong wraps by word / language guessing (Chinese `zh`, Latin `auto`) / `-l` `-t` overrides** (T121); **the long-intro first line uses the stderr segment end time to align the real start, normal short lines untouched, `_pump()` really collects end times** (T122); **`parse_full_json()` takes each segment's first real token start, skips `[_BEG_]`-style special tokens, bad JSON doesn't throw, the 《歌曲B》 sample `_pump()` yields 0.71 / 6.85 instead of the old 5.36** (T153); **a first window of pure intro hallucination re-listens 10\~40 s, adds back the 10 s offset, fills only before the first main line, keeps the opening line at the boundary, and doesn't re-run on a long intro** (T125) |
| `test_downloader.py` | 19 | recognition component download (T115 / T118 / T145, **not one byte online**): `status()` requires **runtime (5 files) + model** both present, a model below `MODEL_MIN_BYTES` counts as partial, the runtime zip extracts only `RUNTIME_FILES`, a bad zip returns only an error string, download goes through "`.dl-*.part` + `os.replace`", **cancel deletes the `.part`**, network errors become text, **already-installed parts aren't re-downloaded** (`progress` only reports what's really downloading), install paths sit beside the program folder; **domestic mirror fallback (T145)**: the official source kept and all https, the runtime zip adds `ghproxy.net` / `gh-proxy.com`, the model tries `hf-mirror.com` then the official HuggingFace, a WinError 10061 on the first source auto-tries the next, cancel stops trying, total failure names the file and every host in the error string |
| `test_unified_playlists.py` | 24 | unified export / playlist maintenance merging favorites / main-list sorting / batch move / batch favorite: the export box lists "My favorites + each playlist", `.m3u` with BOM / `.m3u8` without, an empty playlist writes no file, the maintenance window's export uses the right side's WYSIWYG order without touching saved data; the maintenance window fixes "My favorites" (un-renamable, un-deletable), batch remove / right-click add / un-favorite, only the main window's `apply_favorite_tracks()` writes `favorites.json` and never touches image favorites; **the maintenance window is bigger, each block has a bordered panel, the export button sits in the left column before delete**; sorting is a pure function, default folder + filename, the main list sort writes config, the playlist view disables sorting and keeps manual order, **"By folder" removed / "By genre" added, v26 → v27 migration**; **the context menu's top submenu item is "Favorites", multi-select has "Add selected N to favorites", existing favorites keep their order and new ones append**; the "Play playlist ▾" top item is "My favorites" and switches to it; batch move only appears with the switch on and a valid target, confirmation defaults No, same-name conflicts keep the original and pin the receipt, moved favorites' paths follow |
| `test_extended_audio.py` | 20 | optional extended audio formats (FFmpeg): default off and v25 → v26 migration, `.m4a/.aac` skipped by default while `extra_exts` scans them, the zip extracts only `ffmpeg.exe` and atomically replaces, cancel / a failed download leaves no half file, a successful install leaves only the exe, the engine uses FFmpeg for m4a/aac when the switch is on and not when off, the FFmpeg failure reason surfaces, the Settings switch saves / restores defaults, the main window auto-starts the install and scan hint; **extended-format counting and statistics copy, a one-time friendly reminder when unsupported formats are found, the post-rescan statistics status + dialog, real m4a / aac / wma generated on the spot when a local ffmpeg exists and read back via both decode paths**; **SHA-256 + version double check (a bad hash refuses install and keeps the existing component, retries the next mirror, a version mismatch refuses, metadata failure falls back to baseline values, `force=True` re-downloads and replaces), the Settings "Re-download / update FFmpeg…" button toggles with the switch / becomes "Cancel download" / pushes status, the main window's forced update passes `force` and pushes the failure reason to an open Settings window** |
| `test_docs_bilingual.py` | 1 | the static guard for paired docs: the root's paired documents exist, each links to the other at the top, and both README indexes register every paired document and the License Chinese reference translation |
| `test_favorite_scope.py` | 15 | what happens to favorites when a folder leaves the list (T109): default "Remove folder, keep favorites", only a personal "remove and un-favorite these N" click touches `favorites.json`, cancel saves nothing, the receipt distinguishes removed N / merely hidden / couldn't write (pinned), and after removal both the music and image views refresh on the spot |
| `test_typography.py` | 4 | UI font sizes go through `typography`: `FONT_SCALE = 1.2` is the only multiplier, QSS sizes come from tokens, custom-painted widgets use pixel tokens (no more pt), no `setPointSize` left in source, transport icons stay fixed 17 / 22 px |
| `test_user_playlists.py` | 8 | user-playlist data layer: name validation (1\~20 chars, illegal characters, built-in view names, case-insensitive duplicates), create / rename / delete with unique ids, ordered de-duplication, remove / move / replace-all, delete / move file linkage, disk round-trip, a corrupt file is an empty table and not deleted, write failure returns False and leaves no temp |
| `test_user_playlist_ui.py` | 22 | user-playlist UI chain: All / Favorites / a playlist are mutually exclusive, switching views never rescans the disk, an orphaned playing track continues with the next or stops cleanly per rule, right-click add de-duplicates with a receipt, write failure shows, the maintenance window save / cancel, self delete / move linkage, only shows tracks in the current music folders (T156) |

The **lyrics pipeline** is pinned end to end (422 tests across fifteen files, T113 / T114 / T115 / T116 / T117 / T118 / T119 / T120 / T121 / T122 / T124 / T125 / T126 / T128 / T129 / T130 / T131 / T135 / T145 / T146 / T147 / T152 / T153 / T154 / T162 / T163 / T164 / T165 / T166 / T167 / T169 / T170 / T171 / T172 / T173 / T174 / T175 / T176 + LRCLIB lookup): LRC / SRT / plain-text
parsing (multi-tag lines, `[offset:±ms]`, colon-as-decimal, four CJK encodings), the mirror-path
rules (drive letters, UNC shares, illegal characters, reserved device names, the
`_long\<hash>.lrc` fallback for paths over 240 characters), the ledger (`index.json` written
atomically, a corrupt file treated as empty, `edited` lyrics never overwritten, moves / deletes,
instrumental and failure markers, the attempt limit that stops a hopeless track from being retried
forever), the recognition layer (16 kHz mono downmix, the **spectral-flatness gate that must score a
pure sine 0.0**, the two-evidence instrumental rule, LRC parsing, the filters that drop credit /
`role:name` / opening-title lines but keep a real lyric with a colon, the loop guard, the whole
whisper.cpp pipeline driven through a fake `Popen` including streaming and cancellation, and since
T153 the `-ojf` token-timestamp path: `parse_full_json()` skips special tokens and reads each
segment's first real token start, with `_pump()` preferring those rows over `.lrc` — the 《歌曲B》
case now yields `0.71` / `6.85` instead of the old `5.36` first line), the
downloaders (runtime zip flattened to five files, streamed into a `.dl-*.part` and finished with
`os.replace`, cancellation leaves nothing behind, a broken archive returns text instead of raising,
already-installed parts are skipped, official sources fall back to the domestic mirrors
`hf-mirror.com` / `ghproxy.net` / `gh-proxy.com` and the error names every host tried, T145) and the window wiring (the card is off by default, stays
visible once enabled — with an actionable hint instead of a blank box — follows the playback
position on every poll, shows a progress bar and only pushes the finished lyric at 100%, and
**never writes into a music folder**), plus the T119 / T120 set: the simplified ⇄ traditional
tables (polyphones such as 头发 / 干净 / 公里 beat the character table, a matched phrase is never
translated twice), the display-only timing offset (a line stays dark until the shifted position
reaches it, garbage values fall back to 0, changing the offset alone repaints), the progress bar,
the two card buttons, the edit dialog (read-only time column), the `TEXT`-frame embedded lyrics,
and the extra credit filters (guitar / production company), plus the T121 set: the card buttons are
disabled without lyrics or while recognition runs, switching tracks leaves the previous song
running in the background (parallel slots, a queue above `lyrics_parallel` = 2, background results
written quietly without replacing the current screen), English titles use `-l auto` and an English
prompt while Chinese titles keep `zh`, and English lines wrap only at word boundaries (60 chars,
no `f` / `ront` or `yes you` / `will`). The T124 set adds queue position messages
(“N songs ahead”: running jobs + earlier queued jobs, decrementing as each one finishes), a strict
FIFO queue that neither jumps ahead nor interrupts running jobs, the every-2-seconds aggregated
status line (running songs + percentages + queue count, temporarily yielding to other messages and
resuming afterwards), and the traditional-Chinese credit filter (`詞曲`) that drops phantom lines
such as 「人物O 詞曲 人物A」. The T125 set pins the opening-gap repair: when the first 30-second
window keeps no lyric but the model emitted raw lines there, the transcriber re-runs a 10–40 s
prefix (skipping the long intro that triggers credit hallucinations), shifts timestamps back by
10 s, prepends only lines before the main result, and drops a duplicated boundary line; a quiet
long intro without hallucinations is not re-run. The same T125 batch adds the non-clickable
lyrics-status icon left of the row heart (`ui/lyrics_status.py`): document = external lyrics,
bars = locally generated, document + pencil = hand-edited copy, note + slash = instrumental,
circle exclamation = failed, open spinning ring = locally analyzing, hourglass = queued; live
states override stored ones (analyzing > queued > stored) and the spinner timer runs only while
an analyzing row exists. Empty states keep the fixed slot so title / duration edges stay
aligned. Normal status icons follow the configured accent colour (only `failed` keeps its
warning red); the lyrics card shows a compact seven-icon legend that collapses in compare mode.
A track with no lyrics is no longer analyzed the moment it is selected: the card shows a
persistent countdown hint and recognition starts only after `lyrics_start_delay` (10–30 s,
default 15) of **actual playback** — paused time freezes, switching or stopping resets it,
tracks with existing lyrics / instrumental / exhausted attempts skip the wait, manual
「Regenerate」 starts immediately, and changing the setting takes effect on a pending track.
`set_lyrics()`
deliberately keeps the play position, because during recognition the whole lyric is re-pushed
after every new line and clearing it made the highlight flash back to the first line. Changing
`lyrics_script` only affects future local recognition output (T135); existing files are never
rewritten, and the card's manual **Convert Chinese** button turns a single song into a
hand-edited `.edited.lrc` copy without touching timestamps, metadata or the original. Extra slots
wait in a queue driven by `finished`, and the queue is cleared when the window closes. The T128 additions let the user settle the question by hand: the lyrics card has
a “This is instrumental” button (also in the File menu), available even while a track has no lyrics
or is queued / being recognized; it interrupts that track's local job, drops its queue entry, cancels
the online lookup and the auto-recognition countdown, writes `state=instrumental` (`engine=user`) into
`data\lyrics\index.json`, deletes the mirror lyric, refreshes the row icon and status line, and survives a
restart without re-analysis. Automatic detection still leaves hand-edited lyrics alone, but a **manual
click on “This is instrumental” always takes effect immediately** — it deletes the edited copy and the
original too and writes the mark (T136 follow-up). Only `<program folder>\data\lyrics` is touched. Embedded / sidecar lyrics that only
contain a title line plus a notice such as “此歌曲为纯音乐请欣赏” are recognized as instrumental
placeholders (not lyrics) and get the instrumental icon (T129). An instrumental track keeps
「Regenerate」 clickable — regenerating first clears the mark and then follows the normal online /
local / built-in path — while 「Edit lyrics」 stays greyed out (T168): a track concluded to have no
lyrics cannot be hand-edited, and `edit_lyrics()` refuses with one status-line sentence without
opening the editor. **While a track is being recognized, 「Regenerate」 and 「This is instrumental」
stay enabled (T138)**: clicking Regenerate interrupts that track's current job and queues a forced
restart (or interrupts it before switching to a built-in / online source), clicking This is
instrumental stops the work and writes the mark; Edit lyrics / Convert Chinese still wait for
recognition to finish. Regenerating an instrumental track also clears the instrumental sentence from
the card immediately instead of leaving it on screen until the progress reaches 100%. The progress row and status summary now
also show `elapsed m:ss · about N minutes left`, estimated from the recent 25-second progress rate;
a progress regression (GPU → CPU fallback or the opening re-listen) resets only the rate window while
elapsed time keeps counting, sparse samples say “estimating”, and narrow widths degrade to “about N
minutes left” and finally the bare percentage, refreshed once a second.

T130 cleaned up the lyrics UI and removed the editable source list: the lyric card has no
“Online sources…” button, the separate “look up lyrics online” checkbox is gone, and the “Turn on
lyrics” switch carries the explanation next to it. Turning the main switch off greys out **every
option below it** while keeping stored values untouched. **T154 extends T152**: online lyrics still
query **only LRCLIB's public HTTPS API** with metadata only, but when a song has no local lyrics they are
now tried **once automatically after the automatic-wait setting**, before on-PC recognition; a manual choice
from Regenerate is still available in the top-level **Online (LRCLIB)** group. The automatic-wait setting
(10–30 s, default 15) now covers both online lookup and recognition, and the settings page spells out the
global 0.75 s request spacing and 429 / 503 `Retry-After` handling.

T131 fixes online lookup for multi-artist tags such as `人物P,人物Q,人物R;` on 《歌曲M》:
the whole string used to be sent as one artist name and scored as one string, so a perfectly valid
candidate that only lists one member (or lists them in another order) could be missed. The lookup now
tries the original string, a space-joined version, and then each individual artist — stopping as soon
as a source returns a plausible candidate — and the artist score compares names one by one, accepting
any matching member (with pinyin tolerance for homophones / character variants too). Scoring itself
still uses the original local metadata, not the narrowed query.

T147 makes **「Regenerate lyrics」 clear before it rebuilds**: once the user confirms a source, the old
ledger entry (including `edited=True` / `base_rel`) and mirror files (original plus `.edited.lrc`
hand-edited copy) are removed immediately, old local / online jobs and queues are interrupted, and an
in-memory `_lyrics_regenerating` marker keeps `_load_lyrics()` from re-adopting an old sidecar /
embedded / reference lyric while the new result is pending (the auto-recognition countdown is skipped
too, and the card shows a dedicated “regenerating / looking up online” hint). Validation happens
**before** clearing: cancel, a vanished source file, missing recognition components or an unlaunchable
online lookup leave the existing lyrics untouched; once components finish downloading the pending
analysis resumes automatically. A late `done` from an old online job is ignored by sender identity,
and an explicit online regeneration passes `force=True` down to `OnlineLyricsJob` /
`lyrics_online.search_candidates()` to bypass the in-process search cache. When re-analysis fails the
marker is released and normal empty-lyrics behaviour returns; since T152 there is no automatic online
fallback at all. See `tests/test_lyrics_regenerate.py` (12 tests).

T135 narrows the simplified/traditional setting to what it actually controls: **future lyrics
generated by local recognition** (config v19 → v20, default `simplified`; old `""` / invalid values
become `simplified`, `traditional` is kept, and the migration never rewrites lyric files). Every
other source — sidecar `.lrc`, embedded tags, reference-folder files and online lyrics — is kept
verbatim. Single songs can be toggled with the card's new **Convert Chinese** button: it chooses the
direction from simplified-only vs traditional-only character counts (skipping kana / Hangul and
pure non-Chinese text, refusing ties), rewrites only lyric bodies via `lyrics.convert_lyric_text()`
so timestamps / `[ti:]` / `[offset:]` survive, and saves a hand-edited `.edited.lrc` copy under the
program's `data\lyrics\` folder while keeping the original restorable. In compare mode all four card
action buttons stay collapsed (the card is 88 px high).

T136 fixes online lookup for tags like `126.人物F - 歌曲D` (the artist and a track number are inside
the title): `lyrics_online.clean_track_title()` strips a leading track number with explicit punctuation
and a known artist prefix/suffix before querying, while leaving real numeric titles such as
`2002年的示例歌曲` / `7 Demo Song` alone. Verified live: the cleaned query returns LRCLIB `歌曲D / 人物F /
275 s` with timestamps and score 1.0, adopted immediately instead of falling back to a 5–6 minute local
recognition. T162 extends the same cleaning to titles that glue an album name and track number in
front of the song name (`AlbumA02-SongG` → `SongG`): LRCLIB's search is a literal match, so the
dirty prefix returned 0 results and the automatic flow fell back to whole-track local recognition;
with the bare title the same query returns synced candidates and is adopted immediately. Ordinary
numeric titles (`2002年的示例歌曲`, `7 Demo Song`) and `123-456` stay untouched.

T163 fixes online lookup when the **online record misspells the artist name** (measured on *歌曲甲*:
local `歌甲`, online `歌乙`): querying by title + artist returned only a plain-text record while the
timed record was only found by title alone, so the automatic flow fell back to 2–3 minutes of
on-device recognition. Rules and thresholds live in `lyrics_online.py`: metadata is repaired from the
filename when tags miss the title or artist (`metadata_hypotheses()`, suffixes like `(Live)` /
`（伴奏）` / `[HQ]` stripped, conflicting tokens ignored); **round 1** adopts immediately on timed +
title match + duration within 2.5 s + artist ≥ 0.72 and collects any `meta_score ≥ 0.55` candidate as
reference text; **round 2** (only if round 1 did not adopt) queries title-only — with reference text a
text similarity ≥ 0.90 adopts its timestamps, otherwise artist ≥ 0.50 plus album corroboration
(`album_corroborates()`). Alias-adopted candidates are exempt from the `meta ≥ 0.78` gate; the ASR
gate requires similarity ≥ 0.35 when the artist is not strictly matched. Scripts are normalised
(traditional → simplified) for comparison only and files keep their original text. The lyrics source
line and status receipt explain the adoption (`artist name spelled differently (歌乙) · lyric text
matches a version by this artist available on this PC (99%)`), and a manual “Generate on this PC” choice keeps the automatic flow from
quietly querying online again. See `tests/test_lyrics_online.py` (87 tests, 15 + 5 + 11 + 6 + 3 + 5 + 2 + 2 + 5 + 2 new), `tests/test_lyrics_parse.py` (39 tests, 1 new) and
`tests/test_lyrics_regenerate.py` (12 tests, 1 new).

T164 extends the filename repair to **pure-English `Artist-Title` names** (sax / violin / guitar
libraries whose tags miss the artist): T163 only split on separators with spaces around them, so
`Artist A-Title A` was queried as one long title and LRCLIB returned nothing. `filename_token_lists()`
splits pure-English names too — `_` left of the boundary joins multiple artists with `、`
(`Artist D、Artist G`), pure English still never splits on spaces, and a single hyphen with no
whitespace (`Self-Control` / `Alpha-Beta`) keeps the whole title first and the swapped reading
after it; T167 then narrowed the boundary rules to exactly one per name (see below). Leading track
numbers now also strip `401 - ` and zero-padded `01示例曲目`, an unclosed
trailing bracket and a `-1` copy suffix are removed before splitting (while `123-456`, `Band-182`,
`7 Demo Song` stay untouched); generic artists (`Various Artists` / `Classical Artists` / `群星`) count
as “no artist”; `_stem_halves()` fixes the `" - "` split the main window performs (`示例歌名 - 示例艺术家`
used to be queried backwards), the “tag title is just the filename” check compares the raw stem too
(untagged `…(Live)` files T163 left unsplit), unreadable tags (`ӭ`, `-`) fall back to the filename and
kana / Hangul titles are no longer normalised away. An offline pass over the whole 5249-file library
under `D:\Symmix\Music` raised untagged files that yield a `(title, artist)` pair from 1573 to
1946 of 2065 (94.2%), with every tagged file recovering its own tags.

T165 fixes two more online-lookup dead ends (measured on `示例歌名丑.mp3` and `示例歌名丑.mp3`):
a file whose tag has only the title (no artist) now adopts timed LRCLIB records in round 1 — the artist gate
is relaxed **only** when every metadata hypothesis lacks an artist (timed + title match + duration within
2.5 s), and the adopted candidate carries `title_only=True` / `note.kind="title_only"`, recognised by
`adopt_timed_candidate()`, `merge_with_asr()`, `best_candidate()` and the final sort just like
`alias_adopted` (so a longer non-adopted duplicate can no longer push the adopted one out and trigger
minutes of on-device recognition); traditional-Chinese titles are queried **simplified → traditional →
original** (`is_chinese_meta()` / `title_script_variants()` / `script_query_variants()`, literal
deduplication, stopping once a variant yields a qualifying candidate, and on-disk text stays untouched);
and whenever several candidates qualify in a round, `_pick_closest_duration()` chooses the one with the
closest duration instead of the first returned. The source line / status receipt say “no artist tag on this
PC; adopted by matching title and duration” instead of “artist name spelled differently”.

T166 fixes three follow-ups from the same round of real-library testing: (a) three-part Chinese
filenames such as `人物G-专辑A09-示例歌名壬.mp3` (tag title is the filename itself, no artist) used to yield
only `专辑A09 示例歌名壬` as the title and found nothing on LRCLIB — `_chinese_token_lists()` now offers
`[first, last]` first (artist 人物G, title 示例歌名壬) and keeps the old merged fallback; (b) LRCLIB records for
instrumental tracks contain only the declaration `This track is instrumental` — that is a **conclusion**,
not lyrics: when neither round adopted real lyrics and the title matches plus the duration is within
`INSTRUMENTAL_DURATION_TOLERANCE` (5 s), the candidate is marked `instrumental=True` /
`note.kind="instrumental"` and `_is_preferred()` puts it first in `best_candidate()` and the closing
sort; `MainWindow._mark_online_instrumental()` writes `state=instrumental` (`engine="online"`) without
ever starting on-device recognition (Whisper invented a screen of Welsh-like lyrics on a Composer A
sample piece), real timed lyrics always win over a placeholder and hand-edited lyrics are never overwritten;
(c) the source line no longer appends a stray “if not satisfied, click Regenerate → Generate on this PC”
hint. `lyrics.is_instrumental_placeholder()` now also accepts `This track is instrumental` / `This is
instrumental` / `Instrumental track|version` (and a trailing period).

T167 narrows the pure-English split to **exactly one boundary** per name (T164 offered up to two and
ranked the first hyphen ahead of the last): a spaced separator (` - `, ` | `, `·`, ` ~ `) is the only
boundary when present — `Band-T - Title Q` is no longer split at the hyphen inside `Band-T` and
`Artist W - Title T` no longer appends a useless whole-string title-only query — else the **last**
hyphen (`Artist X-Y-Title U`, `Artist O-P-Title K`, `Artist O-P-Title K`; earlier hyphens belong to
the artist name), consecutive `--` (`Title--O`) count as title text, and only when no hyphen
exists does the first `_` apply. A single hyphen with no whitespace still keeps both readings (whole
title first, then swapped), `123-456` / `Band-182` stay unsplit, and the whole-string fallback is added
only when exactly one hyphen boundary was recognised. `tests/test_lyrics_online.py` (71 tests, +3 new);
full suite **1187 cases**.

T168 greys out **Edit lyrics** on a track already judged instrumental (on-device analysis, the manual
“This is instrumental” button, or an LRCLIB `This track is instrumental` record with `engine=online`):
`LyricsPanel._update_actions()` enables it only for `has_lyrics() and not recognizing`, and
`MainWindow.edit_lyrics()` refuses with one status-line sentence (“this song has been marked as
instrumental: lyrics cannot be edited…”) without opening the dialog or touching any record / file —
「Regenerate」 remains the way to search again. Full suite **1187 cases**.

T169 strips **all** stacked copy markers before querying (` - 副本` / ` - 拷贝` / ` - 拷貝` / ` - Copy`,
optional `(2)` index, optional half extension such as ` - Copy.mp3`): a file such as
`SampleArtist_Sample Piece in A-flat major, No. 1 - 副本 - 副本 - 副本 - 副本.mp3` (tag title = the whole filename,
no artist) used to be split by `_online_meta()` at the first ` - `, turning the copy markers into the
“title” so every LRCLIB query was dirty and the flow fell back to on-device recognition. `strip_filename_suffixes()`
loops over the new `_FN_COPY_MARK`, `_LEADING_TRACK_NO` also strips a glued `123456_` prefix,
`_english_token_lists()` ignores word-internal hyphens (`A-flat` / `F-sharp`), and `metadata_hypotheses()`
drops the fake tag pair (`_is_copy_marker_text()` + `_tag_is_filename_split()`) so filename-derived
hypotheses run. Both copied sample piece files now adopt the LRCLIB `instrumental: true` record directly.
`tests/test_lyrics_online.py` (76 tests, +5 new); full suite **1192 cases**.

T170 also tries the **bracket-stripped clean title** when a tag title still ends with a parenthetical
suffix: `示例歌名癸 (Live) - 示例艺术家.flac` (tag title `示例歌名癸 (Live)`, artist `示例艺术家`) only ever
sent `(示例歌名癸 (Live), 示例艺术家)` to LRCLIB — `clean_track_title()` strips track numbers / artist
affixes / album prefixes but no brackets, and `(Live)` sits mid-filename so `_stem_halves()` saw no
fake tag either. LRCLIB has only plain text for that title (7 records, 0 timed) while the clean
`示例歌名癸` has 11 timed records (closest 258.56 s vs local 257.94 s), so adoption failed and the flow
fell back to on-device recognition. `metadata_hypotheses()` → `add()` now lists both the original and
the stripped clean title (original first: a real live-version lyric still wins), covering `(Live)` /
`（伴奏）` / `[HQ]` / half brackets / copy markers the same way; it is only an extra query hypothesis —
local metadata and on-disk lyrics are never rewritten. `tests/test_lyrics_online.py` (80 tests, +2 new);
full suite **1199 cases**.

T171 treats a **garbled tag title that still contains Latin letters** as “no tag” and falls back to
the filename. The converted WMA folder `356首付费绝版歌曲【转存即听】` stores titles that are only
remnants of bytes decoded with the wrong codec (``֥Щ`ɣinstrumental``, `ӭ`, `Ч`, `ө֮`, `11 ףգ`,
`ѻ- Ԥı(2012 DJQQ Club M`); `repair_mojibake()` only knows “declared latin-1, really GBK / UTF-8”, so
those cannot be repaired. `tags.looks_garbled()` recognises them (two unrelated script blocks in one
string, or a rare block such as Hebrew / Armenian / Arabic / IPA extensions mixed with Latin letters
/ digits / CJK, or one odd script shorter than 3 characters), `read_tags()` / `build_tracks()` blank
them so the title shows the filename stem, and `metadata_hypotheses()` drops them so the filename
supplies the query — `てすと歌手-てすと歌名乙.wma` now splits on the hyphen into
`(てすと歌名乙, てすと歌手)` and adopts LRCLIB's timed record (218 s vs local 217.66 s) instead of
running on-device recognition. `tests/test_tags.py` (11 tests, +3 new) + `tests/test_lyrics_online.py`
(80 tests, +2 new); full suite **1199 cases**.

T172 refreshes the two dynamic lines the lyrics card stores as finished strings — the bottom-left
**Source:** line and the empty-lyrics hint — when the UI language is switched. They are built by
`_lyrics_source_text()` / `_lyrics_empty_hint()` and pushed into the panel through `set_source()` /
`set_hint()`, while `i18n.localize()` only scans widget text / tooltips and `LyricsPanel.retranslate()`
only resets the four action buttons, so both stayed in whichever language was active when
`_sync_lyrics()` last ran. `MainWindow.retranslate()` now calls `_refresh_lyrics_panel_texts()`, which
re-renders both from memory (ledger / task state) only — it never calls `_sync_lyrics()`, so switching
language does not arm the wait countdown, start a recognition job or write a status receipt.
`tests/test_lyrics_pipeline.py` (64 tests, +3 new); full suite **1209 cases**.

T173 makes a **visible status-bar receipt follow the UI language** instead of staying frozen in the
language it was composed in. `tr()` / `trf()` now return an `i18n.Translated` (a `str` subclass that
remembers its Chinese template and kwargs, so `render()` rebuilds it in the current language; nested
arguments and `i18n.join_text()` / `+` joined messages re-render too). `MainWindow.set_status()` keeps
that object (`_status_source`) and `retranslate()` calls `_retranslate_status()`: a temporary receipt
is re-rendered in place **without restarting `_status_timer`**; a pinned `seconds=0` error is
re-rendered and **never disappears**; a temporary plain string with no template is collapsed like the
top notice bar; an untraceable pinned message keeps its original text. `StatusLine` is marked
`_i18n_dynamic`, so `i18n.localize()` no longer caches one receipt as `_zh_text` and resurrects it over
a newer one. `tests/test_status_i18n.py` (7 tests); full suite **1209 cases**.

T174 fixes an online-instrumental **misjudgment** measured on 《示例歌名辛》 (示例艺术家, FLAC, 239 s): LRCLIB
returned a same-name record by a different artist (`示例歌名辛 / 人物丁 / 282 s / instrumental: true`), and
the player marked the song instrumental and never recognized its lyrics again. The root cause was
that `_fetch_lrclib()` set `instrumental=True` immediately, the T166 gate only marked the qualifying
candidate again and **never cleared the flag on candidates that failed it**, and
`_is_preferred()` ranked the unverified candidate first. `OnlineCandidate` now separates
`instrumental_declared` (the source claim) from `instrumental` (the verified verdict);
`_fetch_lrclib()` only sets the declaration, `fetch()` treats anything coming out of `_FETCHERS` as
a claim, and only the T166 gate (neither round adopted real lyrics + title match ≥
`TITLE_MATCH_MIN` + duration within `INSTRUMENTAL_DURATION_TOLERANCE` = 5 s) sets the verdict.
`_is_preferred()` honours only the verified flag, `adopt_timed_candidate()` / `merge_with_asr()`
never adopt a declaration as lyrics (verified or not), `to_dict()` / `candidate_from_dict()` round-trip
both fields, and the main window only trusts a verified `instrumental`.

T175 adds a **local 50 % sampled re-check** before accepting any online instrumental verdict (measured:
the FLAC decodes in 0.13 s and `asr.voice_ratio()` is 0.2018 whole / 0.10\~0.26 across sections).
`symmix/asr.py` holds the internal policy constants — no Settings UI, no config key
(`ONLINE_INSTRUMENTAL_LOCAL_CHECK = True`, `ONLINE_INSTRUMENTAL_SAMPLE_RATIO = 0.5`,
`ONLINE_INSTRUMENTAL_SAMPLE_REGION = "spread"` with `start` / `middle` / `end`,
`ONLINE_INSTRUMENTAL_SAMPLE_BLOCK_SECONDS = 10.0`, `ONLINE_INSTRUMENTAL_SAMPLE_MAX_FRAMES = 80`,
`ONLINE_INSTRUMENTAL_SAMPLE_VOICE_MIN_RATIO = 0.02`) — with pure functions `sample_windows()`
(10-second blocks spread evenly: first block starts at 0 s, last block ends at the track end; short
tracks get one block), `sampled_voice_ratios()` and `sampled_has_voice()` (**any** block with a
voice-band ratio ≥ the threshold counts as “has voice”). `ui/lyrics_job.py` gains
`InstrumentalSampleJob` (`ui_threads.track()`, cancellable, decode + ratios only, no recognition and
no file writes). `MainWindow._online_job_done()` now starts this check instead of marking
instrumental directly: no voice → `_mark_online_instrumental()`; voice heard (or the check itself
failed, which cannot prove “no one is singing”) → discard the online verdict, write “联网说这首歌是纯音乐，
但本机抽样听到了人声：继续本机识别歌词…”, and continue `_continue_after_online()`; background tracks stay
silent; delete / manual instrumental mark / regenerate cancel the thread through
`_drop_instrumental_sample()` and late results are ignored. `tests/test_asr.py` (60 tests, +6 new),
`tests/test_lyrics_online.py` (85 tests, +5 new) and `tests/test_lyrics_pipeline.py` (71 tests, +7
new); full suite **1227 cases**.

T176 fixes “de-duplication kept the wrong duration version of the same lyrics” (measured on
《示例歌名庚》, `人物T - 示例歌名庚.mp3`, tag title = filename, no artist tag, 211.55 s): LRCLIB returns
20 records for the title + artist query and 10 of them share a byte-identical synced lyric text
with durations from 202 s to 215 s; the de-duplication at the end of `search_candidates()` used to
keep whichever came first (202 s, 9.55 s off, failing the 2.5 s duration gate) and dropped the
211 s record round 1 had already picked with `_pick_closest_duration()`, so the main window only
got plain text and fell back to a minutes-long on-device recognition. Now the better duplicate
wins (`_dedup_rank()`: preferred → score → timed → closer to the local duration → more lines)
and the adopted candidate is never dropped. `tests/test_lyrics_online.py` (87 tests, +2 new);
full suite **1229 cases**.

Tags now also keep
`album` / `genre` / `year` (cache schema 2 re-reads older entries once),
and the playlist search plus its placeholder match **album / genre / year** as well as title, artist
and path — e.g. `歌曲J` or `Blues` finds 歌曲D. The global `lyrics_delay` setting is removed
(config v20 → v21); every lyric source keeps its own timeline, with only the per-song offset in
**Edit lyrics** remaining. T136 follow-up: the settings → Lyrics switch explanation is one merged
sentence, and the duplicate old “script setting” paragraph is gone; the search placeholder now lists
**year** as well. T137 puts the collected/instrumental stats back next to the **Lyrics** title in
parentheses (`(N lyrics collected · M marked instrumental)`), with the Chinese-script explanation
standing alone under its dropdown. T138 makes **Follow system default** keep up with Windows even
when PortAudio's cached default index never changes: the engine compares the current Windows
Core Audio render endpoint (`audio_devices.system_default_output_id()`) on every poll and, when it
changes, re-enumerates PortAudio and reopens the stream on the new default (plugging in headphones
while playing on speakers now switches within a few seconds; an explicitly selected device is never
stolen). Instrumental tracks now show the fixed, centered, bold accent-coloured sentence
“此歌曲为没有填词的纯音乐，请您欣赏。” in the lyrics card (no timeline), instead of the old grey
“Instrumental (no lyrics)” hint. During recognition, the card's Regenerate and This-is-instrumental
buttons stay clickable (Regenerate restarts that track / changes source; This-is-instrumental stops
the job and writes the mark), while Edit lyrics and Convert Chinese still wait for 100%.

The suite pins the play-order semantics (`peek_next` must never advance anything), deletion / move
failure paths, the Recycle-Bin wrapper, the i18n round trip, the photo-wall navigation history, the
compare row count, the waveform palette (every preset stays inside a comfortable brightness /
saturation range) and the accent stylesheet derived from it, **both colour tables** (the dark one
still matches the original hexes one by one; in light mode every preset keeps ≥3:1 contrast against
white with its hue intact), the per-row action buttons (order,
spacing and real mouse hit-testing), “open folder” (the Shell's `SHOpenFolderAndSelectItems` opens the
folder **and selects that file**, falling back to the exact `explorer /select,"…"` command line when the
Shell API is unavailable — and that command line is still pinned as one single string), the tick drawn inside checkboxes, the photo-wall footer buttons never being squeezed
(one row when the column is wide enough, two rows when it is not), fully English scan-result
messages and unit suffixes (no "可播放photo 5 个" leaking into the EN UI), the greyed-out state of
`QPushButton`s that cannot be clicked, the photo-wall rotation (90° per click, clockwise /
counter-clockwise, reset as soon as the photo changes, the file on disk untouched, and the rotated
photo still fitting inside the wall), the photo-wall **wheel zoom / drag / auto-pause** (T139:
1× → 8× anchored at the cursor, cursor changes, clamped panning, real zoom or rotation pauses the
slideshow while Prev / Next do not, the caption line "Viewing N% · Paused · …" in both languages,
Continue keeps the zoom and a photo change resets it, the detail bitmap stays out of the slideshow
cache and blocks prefetch, and zoom / drag also work in full screen), the photo-wall **text notes**
(T140: `data/notes.json` round trip and case-insensitive keys, corrupt-file and save-failure handling,
the 500-character cap, the three-line viewport height derived from the body font's line spacing,
preserved user newlines, the 4 s / 1.5 s auto-scroll cycle and jump back to the top, the current
line following the lyric colour chain, notes continuing to scroll while the slideshow is paused,
clicking Note pauses and stays paused after Save / Cancel, the Note button sits in the footer right
before Pause / Continue, Notes only / Favorites only / Show all are three mutually exclusive fixed
buttons that never rescan, deleting a photo keeps its note, the note bar follows the full-screen
chrome and does not widen the 980 px window), the
photo-wall **full-screen** mode (the player side, menu
bar and receipt row hide, polling keeps running so the music never stops, footer buttons and the
path line fade out when the mouse rests and come back on the next move, Esc restores the window
size and the playlist visibility), the layout arithmetic that keeps N waveforms from
overlapping the playlist, and the photo wall noticing a folder that was renamed or deleted while
the app is running (the stale path is cleared, one notice per folder, photos come back after a
rescan). It also pins the photo wall's **next-photo prefetch**: the upcoming photo is decoded
while the wall is idle, so pressing Next costs a cache lookup instead of a synchronous 41 ms
decode (measured), the prefetch never reorders the pool / history, never runs during a transition,
and never reports a vanished file before the photo is actually due. Two more behaviours are pinned:
the folder picker behind「添加目录…」is **read-only and cannot reorder your disk** — its views accept
no drag & drop (dragging a folder onto another one used to *really move it* on disk) and the
"new folder" button is gone, while multi-select still works (T75); every playlist row's second
line is **always the folder path**, instead of flipping between the artist tag and the path depending
on what the file happens to carry (T76); **「刷新设备」 really re-enumerates PortAudio** — the device
table is a snapshot taken at `Pa_Initialize()`, so a Bluetooth speaker connected while the app is
running only shows up after a real `terminate` + `initialize` (done in the audio thread, stream
closed first and reopened afterwards, T77); and moving the *currently playing* track into another
watched folder **updates the path in the header immediately**, instead of waiting for the next
track change (T78); and **losing an output device no longer leaves the player silent** — when a
Bluetooth speaker is switched off the PortAudio stream can die, and once the device table is
re-enumerated another device can land on the *same index*, so the old code concluded "nothing
changed" while the sound was gone (the user had to switch to another output and back). Device
identity is now compared by **name** as well as index, a stopped stream (`active` false) or a
vanished one is reopened on the current system default, and only when a track is loaded and was
playing (T79).

The same idea now applies to music (**T112**): while a track plays, the **next** one (the same answer `peek_next()` gives the compare panel) is decoded into memory on a background thread, so Next / auto-advance is a cache lookup instead of a 0.1–0.3 s decode. The cache holds **exactly one track** (\~50 MB; anything that would decode to more than 256 MB is skipped), a failed prefetch stays silent (the real error arrives when the track is actually played), and `close()` releases it.

New in this round: **F1 shows a shortcuts window whose table is checked against the implementation
in both directions** (every listed key is really wired up, and every key the app handles is listed —
add a shortcut and forget the table, and the test fails); the **empty-playlist guidance** (four
different sentences for the four reasons a list can be empty, painted on the list rather than added
as another widget); **move with companions** (lyrics / cover art follow the track, nothing is
overwritten, skipped companions are named in the receipt, and a failed move leaves every companion
where it was); **restore defaults** (every option goes back, the folder lists do not — and nothing is
written to `config.json` before Save); **folder health that reports instead of deleting** (an
unreachable folder stays in the list, unchecked folders are not reported at all); and the
**tail guard** when restoring the last track.

Two more rounds of fixes, both pinned by tests: **the folder list only stores folders that really
contain something** (dropping *or* hand-picking an empty folder leaves `config.json` untouched and
says so), and **“Remove selected” works on the selected rows** — the list is `ExtendedSelection`
(single click, Ctrl / Shift + click, or drag across rows), checks (✓) only mean “scan this folder”,
and removing uses the highlighted rows instead (select two folders, one click removes both; select
none and it just tells you to select something instead of deleting whatever row happened to be
focused; T137). And when the whole library disappears at runtime (external drive yanked mid-playback),
the music side behaves like the photo side: a red notice in the top-left instead of a modal box per
failed track, and the stale title / path / whole-song waveform are cleared instead of pretending
the last song is still loaded.

The latest round keeps **both halves honest about what is actually on disk**: the app re-checks the
ticked folders every two seconds, so yanking an external drive clears the playlist (and plugging it
back in refills it) without waiting for **F5** — the folder list itself is still never dropped, and
the photo you were looking at survives the automatic rescan. With nothing loaded the live view now
shows an empty “waiting to play” panel instead of freezing the previous track's spectrum bars (the
engine's sample ring is cleared too). Playback errors disappear on their own after the configured
“status message duration” — and immediately once a rescan finds tracks again — while delete / move
failures stay pinned, because those are about files that may still be on the disk. Finally,
**“Add folder…” accepts several folders at once** (non-native dialog with multi-selection; the same
scan-then-persist gate as drag-and-drop, so an empty folder still never reaches `config.json`, and
picking only folders that are already listed says “nothing to add”).

The newest round fixes five rough edges found while using the app for real: the length limit hint now
spells out **both thresholds separately** (“at or past half of the limit → a RAM hint next to the
title, playback continues” vs “past the limit → not played, skipped”), because the old “past half”
wording could be read as “another half on top of the limit”; the **accent colour no longer bleeds
into the header toggles** (the light/dark toggle shows its checked state with a neutral pill
instead of turning plum, while the play button, primary buttons, ticked checkboxes, selected rows and
sliders keep the accent); **a whole drive (`E:\`) is refused as a folder** — dragging it in or
picking it only says “pick a folder inside it”, nothing is scanned and `config.json` is not touched;
the **non-native folder picker now frames the selected folders** (outline in the theme's foreground
colour, white on dark / near-black on light) so multi-selection is obvious on a black background;
and **plugging the drive back in resumes the track where it stopped** instead of leaving the music
silent — clicking a track yourself invalidates that record so the app never steals playback back.
All five are pinned by `tests/test_dir_health.py` / `tests/test_dirs.py`.

This round is about **not making the user press play** and **not handing them a knob that can be
turned to a useless value**: reopening the app now continues the last track by itself — from the
saved position, or from the **start of that track** when the position could not be remembered
(`0`, a value written by a crash, a track that had reached its end) — instead of loading it silently
in the paused state while the photo wall was already running (same rule as the replug resume, and
clicking another track still cancels it). The remaining number boxes in Settings were given
**sensible limits that are printed right in the label** — slideshow interval 1–60 s, cached photos
4–24, status-message duration 6–60 s, max track length 60–600 min, RAM budget 256–4096 MB — so the
range is readable without clicking the arrows to the end; and the status-bar duration can no longer
be set to `0` (“keep forever”), because a receipt that never goes away is not a feature. Values
hand-edited into `config.json` outside those ranges are clamped when the app starts
(`tests/test_settings_ranges.py`, `tests/test_status_seconds.py`).

The round before release is about the failures that are easy to miss and hard to explain: **only one
Symmix per program folder** — a second copy says “already running” and exits with code 0, the guard is
scoped by a hash of the program folder (so a copied portable build starts independently), and if the
guard itself fails the app opens anyway, because a convenience must never keep the player shut;
**a `config.json` that cannot be written now says so** in the top-left notice and the status bar
instead of quietly losing your settings every three seconds (the warning clears itself as soon as a
save succeeds, and it is shown once, not on every retry); and **typing in the search box can no longer
start or stop playback** — letters are not hotkeys, while Space still toggles play when nothing is
being typed. Along with it came numbers instead of guesses: on a real **15,673-track** library a cold
start reaches “ready to play” in 6.8–7.1 s (0.1–1.0 s scanning depending on the OS file cache, 10.6 s
reading tags), searching a two-character Chinese title takes \~10 ms in the library and 30–60 ms once
the 15,673 list rows are rebuilt, `index_of` on the last track 14 ms, building all 15,673 list
rows 224 ms, and switching tracks 30 times averages 55–57 ms while the process working set goes
82 → 131 → 136 MB — flat, i.e. no leak. `tests/test_soak.py` keeps it that way: the photo caches, the
back / forward stacks, the compare panel's peak cache and the list rows all have ceilings and are all
counted after hundreds of operations.

The newest feature round adds **favourites**: `tests/test_favorites.py` (28 tests) pins the whole
story — the store round-trips through `data/favorites.json` with a case-insensitive path key, a corrupt
file only costs you the favourites (settings are untouched), a save that cannot be written returns
`False` and leaves no temp file behind, renaming a moved track keeps the order, removing is
idempotent, and `write_m3u()` writes a playlist with `#EXTINF` **and keeps Chinese titles intact**.
The encoding follows the suffix, not the other way round: `.m3u` is the default and is written as
UTF-8 **with a BOM** (that is the only thing Windows “Media Player” accepts as a hint — without it it
guesses the ANSI code page and every Chinese title turns to mush), while `.m3u8` stays BOM-less for
VLC / foobar2000 / iTunes. Both are offered in the “Save as” filter and
`with_playlist_suffix()` never rewrites a suffix the user typed. On the UI side it pins the heart’s geometry in
`action_button_rects()` (left of “Open folder”, never wider than 24 px), that switching to the
favourites view **never calls `reload_library()`** (a 15,000-track rescan on a heart click would
take seconds), that unticking a heart inside that view removes the row on the spot, that the choice
survives a restart, that an empty favourites list writes no file and a headless export opens no
“Save as” dialog, that the export contains **songs only** and says so without a word about photos
(the receipt is one line in the status bar, not the red notice — an export that worked is a
message, not a fault, T92),
that unfavouriting the last photo in “favourites only” empties the wall and switching back to
`Show all` immediately shows a photo again (that bug was real — the list was recomputed, the screen
stayed black), that deleting a photo we deleted ourselves also drops its favourite while a
merely unreachable file keeps it, that the music side now has two fixed buttons (只听收藏 / 播放全部)
and the photo side three fixed mutually exclusive filters (只看备注 / 只看收藏 / 显示全部), each with
its own tooltip and an active highlight, with identical wording in both languages (T140 revision —
the old single text-swapping toggle from T90 is gone); switching back to `Show all` must also
**refill the photo pool** so `Next ▶` can reach a
photo you have not hearted, instead of playing out the remaining favourites first (T88 — the pool was
only ever filtered down, never replenished when the visible set grew).
`tests/test_ui_labels.py` adds the layout half of that round: a very long track title must
**elide instead of widening the left column** (that one was reported from real use — after leaving the
player running for half an hour some track with a 100-character filename pushed the photo wall into a
narrow strip, and the next track put it back; see T87).

The last round of fixes came from using the app with two screenshots side by side: the photo
wall's **显示全部 / Show all** button now stays pinned to the **right end of the caption row** in
every state — with no favourites at all the caption hides, the row was left with a single
fixed-width button, and `QHBoxLayout` spread the leftover width out as spacing, which parked it
in the middle of the row (a stretchable spacer now holds that end, T91); the export receipt moved
from the red notice to the status line and **no longer mentions favourites photos** (that count
was both irrelevant to a song export and wrong, because the favourites list is never pruned by
`isfile()`, T92); the About box now lists **both hearts** and the playlist export; and the two
**中 / EN** buttons became **one** — same idea as the light/dark toggle, the label shows the
language you are in and a click takes you to the other one, so the button that is “already
active” no longer sits there doing nothing (T93).

**Materializing favourites** is pinned by `tests/test_materialize.py` (27 tests), the duplicate-name
check *inside* your favourites by `tests/test_dup_dialog.py` (23 tests) and the same-name
comparison dialog by `tests/test_conflict_dialog.py` (16 tests). The domain half
checks that pressing the action twice is **idempotent** (same name + same size + same mtime means
"copied before", and `copy2` keeps the mtime, so the second pass copies nothing), that a same-named
file with *different* content is written as `a (2).wav` instead of overwriting what the user may have
edited in there, that a folder with `a.wav`…`a (99).wav` all taken reports a failure instead of
looping, that only **same-stem** lyrics / covers follow a song (`cover.jpg` / `folder.jpg` never do),
that a vanished source only lands in `missing` without aborting the batch, that a cancel leaves
whatever was already copied in place, that the four unusable-target cases come back as **status
codes** (the sentences are composed in the UI, invariant 13②), and that a folder that does not exist
yet is created. The UI half pins that configuring a favourite folder **does not touch the music /
image folder lists**, that a removed favourite folder **stays removed** across repeated
`_apply_settings()` calls (T151), and that a full materialize copies both halves while **the
originals stay untouched** and both folder lists remain unchanged — plus the two "you have not
configured a folder / you have
not hearted anything yet" receipts, a receipt that reports counts and no file names, and a failure
that goes to the red notice **and** to a status row that does not expire (`_status_timer` is not
armed — file-safety receipts must not vanish on their own). The comparison dialog is pinned
separately: only the fields that really differ are listed, `media_facts()` reads length / resolution /
frame count (and returns `{}` instead of raising on a broken file), decisions apply **per file name**
(one file overwritten, the next one kept as `a (2).wav`), an unrecognised decision falls back to
“keep both”, the real buttons record the choice and the dialog closes once everything is decided,
**headless runs never build the dialog**, choosing Overwrite really replaces the target file and says
so in the receipt, cancelling copies nothing and triggers no rescan, and **no dialog is built at all**
when there is no conflict. The duplicate-name round is pinned on its own as well: names group
case-insensitively, a missing file or the same path twice is not a duplicate, `plan_sources()` keeps
everything when there is no decision (a favourite is never dropped on the program's own), *Keep only
this one* records the rest for un-favouriting while *Keep all* puts the chosen copy first (whoever
comes first keeps the name), a stale `which` falls back to the first copy, a same name may be
overwritten **only once per batch** (otherwise the second copy would replace the first one it just
wrote), `find_conflicts()` reports a shared name once, the dialog pages group by group, four cards wrap
onto a second row, *Keep all the rest* finishes the queue, cancelling records nothing, and the English
dialog is wide enough for its button row.

**Taking a folder out of the library is now a question, not a silent decision** (`favorites` data,
`tests/test_favorite_scope.py`, 15 tests): the settings dialog counts the hearts that fall inside the
folders being removed or unticked and, if there are any, asks once — *Remove the folder, keep the
favorites* (**the default**, so Enter / Esc / a headless run all take the harmless branch), *Remove
the folders and drop these N favorites*, or *Cancel this save*. Keeping them leaves
`data/favorites.json` untouched and simply hides them until the folder returns (materialize skips them
too, T108); dropping them deletes nothing on disk and is reported as “Removed 2 tracks, 3 photos from
your favorites (the files on disk are untouched)”. The four rules that keep it from eating data are
pinned as well: the match uses the folder boundary, not a string prefix (removing `D:\Music` must not
count `D:\Music2`); the removal runs **only after every validation passed**, so a mistyped path or
“Cancel this save” never loses a heart; a `data/favorites.json` that cannot be written raises the red
notice and a status row that does not expire; and the receipt is handed to `_status_after_scan`
because a changed folder list always triggers a rescan that would otherwise overwrite it (T103). The
two views follow the decision **on the spot** — `_apply_favorites_views()` re-pushes the list to both
the playlist hearts and the photo wall (plus one `_rebuild_music_view()` for songs), so nothing waits
for that rescan, and an orphaned playing track still steps to the next song (T94).

**User playlists** live in `data/playlists.json` and form a third music view next to All and Favorites. Select
tracks with Ctrl / Shift, right-click to add them to an existing playlist or create a new one; the playlist
manager can rename / delete / reorder / remove tracks, and **Save** is the only thing that writes to disk.
Switching views is mutually exclusive and never rescans a folder; an orphaned playing track follows the same
rule as favorites (next track under the current mode, or stop cleanly when the view is empty). Playlist names
are 1–40 characters, case-insensitively unique and may not reuse the built-in view names. Deleting or moving a
file updates its playlist entries; an unplugged drive changes nothing. A playlist view only shows tracks that
are still in the **current** music folders (the intersection with the scanned library, T156): removing / unticking
or clearing every music folder hides those entries and updates the dropdown count (or greys it out as "no
playable songs right now"), so files outside the library never keep playing just because they still exist on
disk. The stored playlist records are kept, and adding the original folder back restores the tracks in their
original order; if the active playlist has no playable tracks left, the empty view explains that they are not
in the current music folders.

10. **User playlists (listen to just one list)** — create playlists from selected tracks, maintain them in
    their own dialog (rename / delete / drag or button reorder / remove), and switch the music side between
    All / Favorites / a playlist. The active view survives a restart, switching never rescans the disk, and
    an orphaned playing track is handled exactly like the favorites view. Playlists only show tracks present
    in the current music folders (records are kept and reappear when the folder is added back, T156).

## Notes

* The window is the main interface (resizable); minimising keeps the music playing. There is no
  mini mode and no system-tray icon — the lyrics card is a fixed block in the left column, and it
  can simply be switched off in Settings.
* **The local recogniser runs whisper.cpp `large-v3` (q5_0)** (downloaded on first use, \~1040 MB):
  **testing and acceptance have focused on Chinese and English; Japanese, Korean and other
  languages have not been individually verified.** The model itself is multilingual: titles with
  Chinese characters use `-l zh`, while pure-Latin and other titles use `-l auto`. A Japanese title
  that contains kanji is therefore currently sent as `zh`; line wrapping and subtitle-credit filters
  are also tuned for Chinese and English, so review those results yourself. Quality still depends
  on how loud the vocals are — heavy instrumentation, a cappella and live recordings can be
  transcribed poorly, and whisper may invent subtitle credits in long instrumental passages (those
  lines are filtered). On the default CPU path it takes roughly a third to a half of the song's
  length to run once (a 4-minute song ≈ 2 minutes, measured 120 s for 255 s of audio) and peaks
  around 2.3 GB of RAM while it does; an NVIDIA GPU can be chosen in Settings → Lyrics for a large
  speed-up and falls back to CPU automatically if the system blocks it. If you do not like the result, just delete the generated `.lrc`; the program
  never overwrites a version you edited. Settings → Lyrics shows the same language note.
* The “fix garbled tags” dialog is Chinese-only (advanced repair tool, and translating its
  terminology is risky). It opens with an English note saying it only targets Chinese (CJK)
  metadata, so non-Chinese users immediately know whether it concerns them.
* **Next-track switching is prefetched, but not sample-level gapless** (T112): while a track plays, the
  next one (the same answer `peek_next()` gives the compare panel) is decoded into memory on a background
  thread, so changing tracks no longer waits for whole-track decoding. The output stream still has to be
  switched / rebuilt when needed, so a very short gap between tracks remains possible.
* **Deletion and moving support right-click multi-select batches** (T157 / new): confirmations default to
  No, delete sends each file to the Recycle Bin, and files that fail stay in place and are named in a pinned
  message. Batch move pre-checks name conflicts and never overwrites.
* **m4a / aac / wma / ape are optional, not built in**: m4a / aac / wma are common, ape less so (lossless).
  The built-in decoding stack is miniaudio + libsndfile. Settings → Playback & Display has an optional
  **Enable extended audio formats** switch (default off); turning it on downloads FFmpeg (\~110 MB) to
  `<program folder>\\extras\\ffmpeg`, verifies the archive's SHA-256 and the executable's release version
  (both fetched from upstream metadata, pinned fallbacks when offline; a bad hash or version is rejected
  without touching the existing component and the next mirror is tried), then atomically replaces the
  component, and only then scans / decodes those formats. The same page has **Re-download / update
  FFmpeg…** for a forced, verified reinstall with cancel support, live progress and clear failure
  reasons. This keeps the main exe
  small and avoids adding a runtime dependency or baking a \~100 MB binary into every copy.
  When unsupported extended-format files are found while the switch is off, a one-time prompt explains
  where to enable it; after FFmpeg is ready and the library is rescanned, the app reports how many
  previously unsupported files are now recognized (m4a / aac / wma… counts). The installed
  `ffmpeg.exe` is also used by the test suite to generate real m4a / aac / wma fixtures when present
  (the app itself never generates media files).
* **The local recogniser runs whisper.cpp `large-v3` (q5_0; \~1040 MB on first use)**. CPU is the default;
  NVIDIA cards add a **GPU** choice (\~423 MB CUDA runtime) and automatically fall back to CPU if the system
  blocks GPU use. The language / quality notes above still apply.
* Undo is only available through the Windows Recycle Bin; setting `SYMMIX_TRASH=0` disables it.
* Waveform colours come as **eighteen colours** — eighteen easy-on-the-eye presets
  (`viz_color_wave` / `viz_color_bar`); there is deliberately no free colour picker — the live
  waveform is something you stare at for hours. Any two presets are at least 10° apart on the hue
  wheel (the list walks the wheel once: Calm green → Mint → Cyan blue → Lake blue → Misty blue →
  Indigo → Soft violet → Lilac → Magenta → Dusty pink → Rose → Terracotta → Apricot orange →
  Amber → Pale yellow → Olive → Sage → Soft white), so picking one actually looks different, and
  **the three pickers show the same order**. In the light theme they are darkened automatically
  (contrast ≥3:1) instead of being offered as a separate picker. **All three colour pickers (live
  waveform, whole-track waveform, accent) start on `random`** — the first entry in every list,
  labelled “Random (default)”. **“Random (default)” is not a nineteenth colour**: it re-picks one
  of those eighteen presets on schedule (`viz_random_seconds`, 1–60 s, default 8 s), while any
  fixed colour can still be pinned instead. A random pick is never the same one twice in a row and
  never a colour another picker is using. The pick itself is not saved, so “random” stays random;
  the accent colour does re-apply the window stylesheet on every change (\~4 ms), which is why the
  default interval is 8 s and not 1 s.

## Disclaimer

* **The software is provided “as is”** (the standard MIT clause, see [LICENSE](LICENSE)): the author does not
  promise it fits any particular purpose and is not liable for the consequences of using it.
* **Tested environments:** Windows 11 (x64) + Python 3.12 — full feature set; Windows Server 2019 (VM, x64) +
  Python 3.12 — full feature set. Other systems (Windows 10 builds, ARM64, other server versions, non-Chinese
  locales) were not individually verified and are not guaranteed.
* **Online lyrics come from LRCLIB's public API only; one lookup runs automatically when a song has no local lyrics, and you can also pick it manually** (T154): only title / artist / duration are sent — **audio is never uploaded**. The client identifies itself with a `User-Agent` (app / version / project page), spaces requests globally by 0.75 s (\~80 req/min, inside LRCLIB's identified-client guidance), and honours 429 / 503 `Retry-After` with bounded retries. No registration or App-ID is required. Fetched lyrics are for **personal study
  and local listening only and must not be used commercially**. Lyric copyright belongs to its respective
  rights holders; obtain permission yourself before public redistribution or commercial use. Online lyrics
  are offered only as a text / timing reference, with no guarantee of accuracy or legality. If the source
  asks you to stop using it, turn lyrics off or use your own sidecar / reference-folder / on-PC-recognised
  lyrics. The About box, the lyrics card source line and Settings → Lyrics all show the same notice.
* **Delete / move are consequential actions**: deletion goes to the **Windows Recycle Bin** (restorable) and
  only falls back to permanent deletion when the Recycle Bin is unavailable; moving never overwrites an
  existing file and keeps the original on failure. Back up important music / photo folders before bulk cleanup.
* **The packaged `Symmix.exe` is unsigned**: Windows 11 Smart App Control may block it outright; run from source
  if you need certainty. Third-party licenses and obligations are listed in
  [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) (Qt is LGPL-3.0, mutagen is GPL-2.0; both are satisfied by
  shipping the source with the binary).

## Documentation

English README links point to the English default documents; the Chinese README links point to the `zh-CN`
editions. **README**, **THIRD-PARTY-NOTICES**, **PHILOSOPHY**, **AGENTS**, **CHANGELOG** and **TROUBLESHOOTING**
all have complete bilingual pairs (`NAME.md` in English + `NAME.zh-CN.md` in Chinese).
New documents should be added in pairs (`NAME.md` in English + `NAME.zh-CN.md` in Chinese) and listed in both indexes.
Line 3 (the “中文 ｜ English” toggle) is the **cross-language entry** for each document; apart from the paired
document index below, in-body links stay inside one language set (the Chinese edition links to Chinese
editions, the English edition to English ones).

**Bilingual maintenance contract (for humans and AI tools):** every change to a paired document updates **both
editions in the same change**. The English `NAME.md` is the canonical/default edition — edit it first, then mirror
the same facts into `NAME.zh-CN.md`. If a Chinese draft arrives first, treat it as the draft but finish the English
counterpart before committing; never leave one side stale. Before editing any root document, check for its paired
file (same basename + `.zh-CN.md`, or the cross-link at the top) and read both. Only pure language fixes may touch
one side, and only after checking the other side does not have the same mistake. Every pair links to the other at
the top and is checked by `tests/test_docs_bilingual.py`. `LICENSE` stays the standard English MIT text;
[LICENSE.zh-CN.md](LICENSE.zh-CN.md) is an unofficial reference translation and never overrides the English file.

* [README.md](README.md) / [README.zh-CN.md](README.zh-CN.md) — this English README and its Chinese edition.
* [LICENSE](LICENSE) / [LICENSE.zh-CN.md](LICENSE.zh-CN.md) — MIT licence (English original) / unofficial Chinese
  reference translation.
* [AGENTS.md](AGENTS.md) / [AGENTS.zh-CN.md](AGENTS.zh-CN.md) — commands, layering, invariants, acceptance
  checklist (for AI assistants; English default / Chinese mirror).
* [TROUBLESHOOTING.md](TROUBLESHOOTING.md) / [TROUBLESHOOTING.zh-CN.md](TROUBLESHOOTING.zh-CN.md) — every bug
  that bit us: symptom → cause → fix (English default / Chinese mirror). It is a long backup page
  (about 650 KB); if your browser struggles with it, use its “Download raw file” button or open it in Edge.
* [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) — dependency list with licenses (Qt is LGPL-3.0, mutagen is
  GPL-2.0) and how redistribution obligations are met. Chinese edition:
  [THIRD-PARTY-NOTICES.zh-CN.md](THIRD-PARTY-NOTICES.zh-CN.md).
* [CHANGELOG.md](CHANGELOG.md) / [CHANGELOG.zh-CN.md](CHANGELOG.zh-CN.md) — what changed in each version
  (English default / Chinese mirror).
* [PHILOSOPHY.md](PHILOSOPHY.md) — a short essay on the one question the full-screen mode raises: if hidden
  widgets keep computing but stop painting, is “not observed, not rendered” a real thing? (Read for fun; it
  changes nothing.) Chinese edition: [PHILOSOPHY.zh-CN.md](PHILOSOPHY.zh-CN.md).

## License

MIT License, Copyright (c) 2026 Scott Yang. You may download, use, modify and redistribute this
software, including commercially, as long as the copyright notice and license text are kept.
MIT does not require a prominent credit in the UI or in every new source file, and you may not add
extra attribution conditions to the standard MIT text; if you need stronger attribution terms, use a
different licence or a separate agreement. The software is provided “as is”, without warranty of any
kind. See [LICENSE](LICENSE) (Chinese reference: [LICENSE.zh-CN.md](LICENSE.zh-CN.md), English governs).

**Tested environments:** Windows 11 (x64) with Python 3.12 — full feature set; Windows Server 2019
(VM, x64) with Python 3.12 — full feature set. Other Windows versions were not individually
verified. The packaged `Symmix.exe` is unsigned, so Windows 11 Smart App Control may block it
outright.

The distributed binary bundles third-party components under their own licenses — see
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). Qt (PySide6) is LGPL-3.0 and mutagen is
GPL-2.0; shipping the binary together with the full source of this repository satisfies both.

