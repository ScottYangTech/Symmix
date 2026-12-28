# Symmix Troubleshooting · 排查记录

[中文](TROUBLESHOOTING.zh-CN.md) ｜ **English**

This is not a FAQ that just copies error messages, but the **complete troubleshooting archive of the pits this project actually hit**:
each entry states clearly "what you see → how to confirm → what the root cause is → how it was fixed → what now prevents recurrence".

For features and development conventions, see [README.md](README.md).

> **About this page's size**: this is the project's complete troubleshooting archive
> (179 entries, about 650 KB), kept mainly as a backup for future maintenance — normal use does
> not require reading it all. GitHub renders it as one very long page; on some browsers (Chrome
> with tab efficiency / memory-saver enabled is a common case) the first click after switching
> back to this tab can pause for a few seconds while the browser works through the large page —
> that is the browser handling a large page, **not a Symmix bug**. If it feels stuck, wait a
> moment, or use the page's **Download raw file** button to read it locally, or open this page in
> Edge. For everyday issues the [README](README.md) is enough.

## How to use this document

1. First find the matching entry by **symptom** in the [index table](#index) below and jump to "Fix";
2. If the symptom does not match, run the [30-second self-check](#30-second-self-check);
3. If you hit a new pit while changing code, **append an entry in the same format** (symptom / diagnosis / root cause / fix / now pinned down),
   numbering continues, and add a row pointing to it in README's "Quick reference".

## 30-second self-check

```powershell
cd '<Symmix folder>'

# 1. Which Python? Must be the 3.12 venv
.\.venv\Scripts\python.exe -V

# 2. Are all dependencies present (any failure prints the reason)
.\.venv\Scripts\python.exe -c "import PySide6, numpy, sounddevice, miniaudio, soundfile, mutagen, PIL; print('deps ok')"

# 3. Any leftover headless env var (if set, "startup does nothing")
echo $env:QT_QPA_PLATFORM

# 4. Are all logic tests green (1161 cases, silent, no dialogs)
.\.venv\Scripts\python.exe -m pytest tests -q

# 5. Crash log (present means the last run hit an uncaught exception)
if (Test-Path .\symmix_error.log) { Get-Content .\symmix_error.log }
```

## Index

| # | Symptom | Area |
|---|---|---|
| [T1](#t1) | Fails on startup with `DLL load failed … _multiarray_umath` | Environment |
| [T2](#t2) | Process starts but no window appears | Environment / Qt |
| [T3](#t3) | No sound, or a “Playback failed” dialog | Audio |
| [T4](#t4) | One track fails to load with “cannot decode” | Audio / formats |
| [T5](#t5) | `Ctrl+C` does not quit, error message spam | Process |
| [T6](#t6) | UI freezes, looks like a hang | UI / tests |
| [T7](#t7) | Process vanishes on track change or exit, no error | Audio / native crash |
| [T8](#t8) | Double-clicking `Symmix.bat` does nothing at all | Startup |
| [T9](#t9) | PowerShell does not recognise `Symmix.bat` | Startup |
| [T10](#t10) | Crackling and pops during playback, UI stutter | Performance |
| [T11](#t11) | Images cropped, or they look blurry | Image wall |
| [T12](#t12) | “Delete failed”, the file is still on disk | File operations |
| [T13](#t13) | Move fails, or the row is gone after moving | File operations |
| [T14](#t14) | Playback is scrambled after deleting the track that was playing | Playback logic |
| [T15](#t15) | Save in Settings has no effect | Config |
| [T16](#t16) | Adding a folder is rejected, or a folder disappears on its own | Folders |
| [T17](#t17) | Settings reset themselves, or `config.json` is corrupt | Config |
| [T18](#t18) | `pytest` errors out or hangs | Tests |
| [T19](#t19) | Memory usage climbs the longer you listen | Engine |
| [T20](#t20) | Bluetooth speaker is connected but sound stays on the laptop | Audio / device |
| [T21](#t21) | Track titles show as `Ê¾Àý±êÌâA` mojibake | Tags / encoding |
| [T22](#t22) | Three waveforms do not line up, louder cannot be told | UI / drawing |
| [T23](#t23) | With Compare on, the last preview is squashed and overlaps the playlist | UI / layout |
| [T24](#t24) | Compare: 10 rows of unequal size, live waveform too small, playlist eats half the screen | UI / layout |
| [T25](#t25) | Compare with nothing playing shows only 3 rows, live waveform jumps between 52 and 180 | Playback logic / layout |
| [T26](#t26) | Clicking an image pages to the next one; no delete entry, and who owns `Delete` | Image wall / interaction |
| [T27](#t27) | Song and image receipts pile up in the middle, cannot tell which side moved | UI / notices |
| [T28](#t28) | Deleted items are unrecoverable: deletion called `os.remove()` | File operations |
| [T29](#t29) | Bilingual UI: hundreds of Chinese literals, no wish to touch each `self.tr(...)` | UI / i18n |
| [T30](#t30) | “◀ Prev” bounces between two images, the button never greys out | Image wall / history |
| [T31](#t31) | One press of `Delete` deletes “not the track I meant” | Playlist / interaction |
| [T32](#t32) | After changing the accent colour the 10 rows overlap the playlist again (control bar stretched) | UI / layout |
| [T33](#t33) | “Open folder” jumps somewhere else instead of the target folder | UI / system integration |
| [T34](#t34) | A checked checkbox is only a coloured block, the tick is invisible | UI / style |
| [T35](#t35) | Photo-wall buttons clipped to “Open fo…”, English mixes photo / photos | UI / layout / i18n |
| [T36](#t36) | The row-end button only says “folder”, and its wording was not updated with it | UI / copy / layout |
| [T37](#t37) | Light theme: hover stripes are still white, a black frame around the photo wall | UI / theme / cache |
| [T38](#t38) | Rotation: rotated portrait cropped to a strip, same image tilted again, button row widens the window | Image wall / layout |
| [T39](#t39) | The filename black band covers the photo, rotate buttons are not after Next, no dark/light switch | Image wall / UI / theme |
| [T40](#t40) | Tests get slower and slower, one `setStyleSheet()` takes 77 seconds | Tests / Qt lifecycle |
| [T41](#t41) | Packaged exe does nothing on double-click (blocked) / settings never save | Packaging / release |
| [T42](#t42) | Photo-wall bottom buttons split into two rows even in a wide window | UI / layout |
| [T43](#t43) | English UI shows “可播放photo 5 个”, Settings still says “1 秒”, disabled buttons look clickable | UI / i18n |
| [T44](#t44) | Closing the window during the startup scan exits with `0xC0000409` | Exit / threads |
| [T45](#t45) | Left-clicking the image no longer pages (clicking should do nothing) | Image wall / interaction |
| [T46](#t46) | The hint row and the status line repeat text already written elsewhere | UI / copy |
| [T47](#t47) | UI is back in Chinese but the three top menus still read File / Playback / Help | UI / language switch |
| [T48](#t48) | Empty list but “Revert” is clickable, some buttons have tooltips and some do not, receipts pop up bottom-left | UI / copy / mojibake repair |
| [T49](#t49) | Changing only the move folder reports “Music 3624 tracks · Images 64345”, and the receipt lingers | Settings / status line |
| [T50](#t50) | After an image folder is renamed the app neither pages nor errors, the caption still shows a path that is gone | Image wall / file watching |
| [T51](#t51) | One settings save adds an empty line bottom-left, and “Move files” repeats the target path | UI / layout / settings |
| [T52](#t52) | exe “File description” hard-coded to Chinese; with two tables a Chinese system then always shows English | Packaging / metadata / i18n |
| [T53](#t53) | After going back, “Next” does not retrace the path (C→B then forward jumps elsewhere) | Image wall / back & forward |
| [T54](#t54) | The “A Waveform” button text does not say what a click turns it into | Transport bar / tooltips |
| [T55](#t55) | Wanting “photos only” fullscreen is impossible: the wall is always the right half | Image wall / fullscreen |
| [T56](#t56) | After adding “Fullscreen”, English “Delete photo” is squeezed by 2px | Image wall / layout |
| [T57](#t57) | Pressing “Next” takes ages before the picture moves (41 ms synchronous decode on the main thread) | Image wall / performance |
| [T58](#t58) | A 4-hour audio file blocks playback behind a modal and the UI never explains the memory use | Playback / long audio |
| [T59](#t59) | Image cache “8 images” really means “clear everything past 8”, and only the next one is prefetched | Image wall / cache |
| [T60](#t60) | Opening the app once with the external drive unplugged removes the folder from the list (even unchecked ones) | Folders / config |
| [T61](#t61) | Last session stopped in the final second; next launch jumps to the next track as soon as you press play | Playback / resume |
| [T62](#t62) | Dropping a folder only prints one red line on top; whether it scanned is a guess, empty folders get added too | Folders / drag & drop |
| [T63](#t63) | The two little arrows in spin boxes (interval / compare rows) are hard to see | Settings window / drawing |
| [T68](#t68) | Music does not resume after reopening; Settings numbers allow useless values, status dwell can be 0 (permanent) | Playback / settings window |
| [T69](#t69) | Only 4 tracks in the folder but Compare draws 10 waveforms (6 padded); 120 s dwell upper bound too long | Compare panel / settings window |
| [T70](#t70) | Clicking “Light” stutters playback; the button always says “Light”; default colours look dull on dark | Image wall / theme / settings window |
| [T71](#t71) | Colour names do not match the colours; default visualization is A scope instead of B spectrum | Settings window / visualization |
| [T72](#t72) | Clicking “Dark / Light” makes the music crackle twice about 7 times out of 10 | Theme / audio / drawing |
| [T73](#t73) | Settings changed but not applied, old values after restart, not a word of warning | Config / UI |
| [T74](#t74) | Double-clicking twice opens two windows, volume / play mode “change by themselves” | Startup / single instance |
| [T75](#t75) | The folder picker can drag a folder into another folder and create empty folders | Settings window / file operations |
| [T76](#t76) | Some playlist rows show the full path and some do not | Playlist / copy |
| [T77](#t77) | Bandluetooth speaker already plays sound, yet “Refresh devices” still cannot find it | Audio output / device enumeration |
| [T78](#t78) | The top-left still shows the old path after moving the playing track | Move files / titles |
| [T79](#t79) | After the Bluetooth speaker is switched off there is no sound; “Refresh devices” and follow-default do nothing, you must switch output twice | Audio output / device loss |
| [T80](#t80) | Deleted by mistake and there is no Recycle Bin entry (should we build one ourselves?) | UI / file operations |
| [T81](#t81) | Pressing `Delete` while viewing a photo deletes the photo on screen | Image wall / keyboard |
| [T82](#t82) | The “Playback” menu is still Chinese on the English UI | UI / language switch |
| [T83](#t83) | How the “Random” waveform colour avoids freezing into a fixed colour | Visualization / colours |
| [T84](#t84) | English Settings window is 1903px wide, the Save button is pushed off screen | Settings window |
| [T85](#t85) | All three colours now default to “random”, so defaults and ranges must be re-set together; clicking Dark / Light occasionally looks like nothing happened | Settings window / colours / theme |
| [T86](#t86) | Favorites (♥) need filters on both music and images; the list needs its own file, unplugging a drive must not clean it, switching views must not rescan; Chinese titles mojibake when exported | Favorites / playlist / image wall |
| [T87](#t87) | Slideshow columns suddenly unequal (a long title widens the left column); the two “only …” filters worded differently side by side; the image-side favorite is two words instead of a heart | UI layout / titles / favorites |
| [T88](#t88) | After “Show all”, “Next” keeps playing favorites: the pool does not widen with the view | Image wall / favorites view |
| [T89](#t89) | The exported list only saves as `.m3u8`, double-click does not open it in Windows Media Player, and Chinese titles mojibake there | Export / encoding |
| [T90](#t90) | After switching to the favorites view the button still says “Favorites only” and the tooltip says the opposite | Favorites / playlist / copy |
| [T91](#t91) | With no favorite images at all, “Show all” jumps into the middle of the path row | Image wall / layout |
| [T92](#t92) | The export receipt is red and ends with a wrong “plus N favorite images” | Export / notice bars / About |
| [T93](#t93) | “中” and “EN” merged into one button: the active one does nothing when clicked | UI / language switch |
| [T94](#t94) | Un-favoriting the playing track in the favorites view: list empties, song still sounds; default labels missing “(default)”; two names inconsistent with the rest | Favorites / playlist / settings window |
| [T95](#t95) | A new transition / new colour was added but the screen shows no change | Image wall / settings window |
| [T96](#t96) | In the dropdown popup the current row is black text in dark theme and white on a pale bar in light theme | Settings window / colour combo |
| [T97](#t97) | About claims the exported list “plays on your phone” | Copy / favorites export |
| [T98](#t98) | The app icon is only five vertical bars and says nothing about the photo wall; pick one of four candidates that still reads at 16px | Icon / packaging |
| [T99](#t99) | After “Materialize favorites” the list gains nothing, and clicking again piles up copies | Favorites / folder list / file copy |
| [T100](#t100) | With no favorites folder configured, Materialize only flashes: no hint and no result | Favorites / settings wizard |
| [T101](#t101) | The “frame + waveform” icon reads as “a little person standing in a box” | Icon / packaging |
| [T102](#t102) | Two folder pickers in one program, one of them looks hand drawn | Settings window / folder picker |
| [T103](#t103) | After the first Materialize the bottom-left says nothing at all | Favorites / status line |
| [T104](#t104) | Same name but different content could only be saved as a copy: the user sees no difference and cannot choose overwrite | Favorites / materialize |
| [T105](#t105) | “Open folder” opens the folder but the file is not highlighted (and where the 1–2 s crackle came from) | UI / Explorer / audio |
| [T106](#t106) | Settings says 6 compare rows, only 5 appear, and nobody on screen explains it | Compare panel / status line |
| [T107](#t107) | Favorites contain two same-name files; Materialize asks nobody and silently turns one into `name (2)` | Favorites / materialize |
| [T108](#t108) | After a folder is removed from the list, Materialize still copies favorites that are no longer visible | Favorites / materialize / copy |
| [T109](#t109) | Removing a folder from the list silently loses the favorites inside it | Favorites / settings |
| [T110](#t110) | The Materialize receipt is too long and the bottom-left line is cut mid-sentence (plus: the default 8 s is not enough for two lines) | Status line / copy |
| [T111](#t111) | Same-name files inside favorites are compared all over again on every materialize | Favorites / materialize |
| [T112](#t112) | There is a gap before sound when switching tracks (images pre-decode the next one, music does not) | Audio engine / performance |
| [T113](#t113) | Lyrics cannot be written into the library, one song’s lyrics are scattered, old GBK `.lrc` files read as mojibake | Lyrics / folders |
| [T114](#t114) | “Show lyrics panel” is checked but nothing appears; an instrumental is called “no lyrics” instead of “instrumental” | Lyrics / UI |
| [T115](#t115) | On-device recognition does nothing, and a half-finished component download leaves partial files | Lyrics / download |
| [T116](#t116) | The component looks installed yet every song says `No module named 'srt'`; too many switches in the menu and Settings | Lyrics / component |
| [T117](#t117) | The panel still says “no lyrics yet” although the `.lrc` is written (an orphaned file); the content is mostly “的” and “的都的” | Lyrics / recognition |
| [T118](#t118) | Recognized lyrics are “way off”: Vosk could not hear the singing, whisper.cpp invents credits | Lyrics / recognition |
| [T119](#t119) | Lyrics are half a beat early / wrong script / recognition stays on the previous song / no progress visible | Lyrics / recognition |
| [T120](#t120) | Extra intro credits / half a sentence shown at 10% / lyrics cannot be edited or redone | Lyrics / recognition |
| [T121](#t121) | Buttons stay clickable during recognition / progress lost on track change / no lyrics for the first 2 minutes of English songs / English words split apart | Lyrics / recognition |
| [T122](#t122) | Long intro pins the first line at 0 s / reference lyrics folder / how Regenerate chooses / edited copy and restore | Lyrics / recognition |
| [T122 (cont.)](#t122b) | Embedded USLT has no timeline / time offset delays embedded lyrics / status 72% disagrees with panel 0% / Restore defaults clears folder paths | Lyrics / settings |
| [T123](#t123) | Scrolling lyrics cover the source line / other languages have not been verified one by one | Lyrics / settings |
| [T124](#t124) | The queue only says “queued” / “01 Song F” intro invents `詞曲 人物A` / no summary progress bottom-left | Lyrics / recognition / status bar |
| [T125](#t125) | Whole-track recognition skips the lyrics between 17 and 30 seconds entirely | Lyrics / recognition |
| [T126](#t126) | An NVIDIA GPU is present but only CPU recognition runs / Settings shows no CPU or GPU info and no device choice | Lyrics / recognition / settings |
| [T129](#t129) | An instrumental declaration shows up as two lyric lines; after marking instrumental, Regenerate and Edit lyrics are greyed out | Lyrics / embedded tags / panel buttons |
| [T131](#t131) | Songs with multi-artist tags find no lyrics online | Lyrics / online lookup |
| [T132](#t132) | The reference lyrics folder overwrites same names / one song receives someone else’s lyrics | Lyrics / reference folder |
| [T133](#t133) | The hallucination filter deletes real lyrics as well | Lyrics / recognition |
| [T134](#t134) | GPU falling back to CPU gives no in-app notice / Settings “lyrics collected” is always 0 | Lyrics / settings |
| [T135](#t135) | The script setting reaches too far / no per-song simplified–traditional conversion | Lyrics / script |
| [T136](#t136) | Online lookup takes 5–6 minutes before a hit / album and genre are not searchable / the time offset option is redundant | Lyrics / online lookup / search / settings |
| [T137](#t137) | Statistics belong after the Lyrics heading / “Remove selected” must act on highlighted rows and support multi-select | Lyrics / settings / folder list |
| [T138](#t138) | Plugging in earphones while on speakers takes minutes to switch / an instrumental is shown as small grey text | Audio output device / lyrics panel |
| [T139](#t139) | Wanting to zoom into image details / auto-advance will not wait | Image wall / interaction |
| [T146](#t146) | A single recognition route only gets 1 thread (CPU mostly idle) / the estimate jumps between ten-plus minutes and tens of seconds | Lyrics / recognition / performance |
| [T148](#t148) | Text clipped on the right of the About window / a permanent hint row bottom-left of the playlist | UI / layout |
| [T149](#t149) | Enlarged fonts leave the playlist with 2–3 rows / the live waveform takes a third of the left column | UI / layout |
| [T150](#t150) | The capped live waveform is too small / collapsing the playlist leaves a big blank | UI / layout |
| [T151](#t151) | A deleted favorites folder comes back by itself when settings are saved | Favorites / folder list / settings |
| [T152](#t152) | Online lyrics used non-public web endpoints, queried the network automatically, with too high concurrency and an unclear client identity | Lyrics / online compliance / privacy |
| [T153](#t153) | Slow songs: the first line is 4–5 s late; the token timestamp is the real start of the voice | Lyrics / recognition / timeline |
| [T154](#t154) | Lyrics source priority is unclear / several local copies are silently mis-picked / the automatic flow never queries online first | Lyrics / source choice / online flow |
| [T155](#t155) | 6 compare rows by default is crowded, 10 rows are unreadable, and right-click can only compare what plays next | UI / compare panel / context menu |
| [T156](#t156) | After a music folder is removed or cleared, playlist entries outside the library still show and still play | Playlists / library scope |
| [T157](#t157) | With a multi-selection you can only delete one by one and cannot batch-mark instrumentals | Playlist / context menu / lyrics |
| [T158](#t158) | A pure piano track gets `Terima kasih telah menonton` and other invented “lyrics” from Whisper | Lyrics / on-device recognition / hallucination filter |
| [T159](#t159) | English playlist maintenance window clips its buttons / long playlist names push out of the left column / the single-select context menu also offers delete | UI / playlists / layout |
| [T160](#t160) | The Export button in playlist maintenance does nothing / context-menu delete edges / five track buttons split into two rows | UI / playlists / export / context menu |
| [T161](#t161) | The main list can only sort ascending, never descending | Playlist / sorting / UI |
| [T162](#t162) | Track titles with an album-name + track-number prefix find nothing online and fall back to on-device recognition | Lyrics / online lookup / title normalisation |
| [T163](#t163) | Online lookup misses a song whose online artist name is misspelled, and falls back to minutes of on-device recognition | Lyrics / online lookup / metadata repair |
| [T164](#t164) | Pure-English `Artist-Title` filenames are not split, so libraries with incomplete tags cannot find lyrics online | Lyrics / online lookup / filename parsing |
| [T165](#t165) | A title-only file finds timed LRCLIB lyrics yet still falls back to on-device recognition, and a traditional-Chinese filename finds nothing | Lyrics / online lookup / adoption & script variants |
| [T166](#t166) | A three-part Chinese filename yields no usable title, an LRCLIB `This track is instrumental` record still falls back to ASR (and hallucinated lyrics), and a stray "Generate on this PC" hint sits in the source line | Lyrics / online lookup / filenames & instrumental |
| [T167](#t167) | Pure-English `Artist-Title` names try several boundaries and rank the wrong one first | Lyrics / online lookup / filename parsing |
| [T168](#t168) | After a song is judged instrumental, “Edit lyrics” is still clickable and lets you write lyrics by hand | Lyrics / instrumental / panel buttons |
| [T169](#t169) | Filenames stacked with copy markers (` - 副本` × N / ` - Copy`) find no online lyrics and fall back to on-device recognition | Lyrics / online lookup / filename parsing & fake tags |
| [T170](#t170) | A tag title ending with `(Live)` only gets plain text from LRCLIB and falls back to on-device recognition | Lyrics / online lookup / bracket suffix in tag titles |
| [T171](#t171) | A garbled tag title that still contains a Latin fragment (``֥Щ`ɣinstrumental``) is shown as-is and finds no online lyrics | Lyrics / online lookup / garbled tags & filename fallback |
| [T172](#t172) | The lyrics panel's “Source:” line and empty-lyrics hint stay in the old language after switching UI language | UI / i18n / lyrics panel |
| [T173](#t173) | A status-bar receipt stays in the old language after switching UI language (pinned errors never change) | UI / i18n / status line |
| [T174](#t174) | An LRCLIB `instrumental: true` record of a same-name different version marks 《示例歌名辛》 instrumental and stops recognition | Lyrics / online instrumental / declaration vs verdict |
| [T175](#t175) | An online instrumental verdict was never checked against the local audio, so a misjudged song is never analyzed again | Lyrics / online instrumental / local sampled re-check |
| [T176](#t176) | Several LRCLIB records share one lyric text with different durations; dedup kept the first (wrong length), so 《示例歌名庚》 never adopts online lyrics | Lyrics / online lookup / duplicate candidate dedup |

<a id="t1"></a>
## T1. Fails on startup with `DLL load failed while importing _multiarray_umath`

**Symptom**

```
ImportError: DLL load failed while importing _multiarray_umath:
应用程序控制策略已阻止此文件。
```

(The same message can also come from packages that ship a `.pyd`, such as `sounddevice` / `miniaudio`.)

**How to confirm**

* Start from a terminal and you see that full error: `.\.venv\Scripts\python.exe main.py`;
* When `python -V` reports 3.13 / 3.14 it happens almost every time — but **3.12 can hit it too**: a freshly released numpy minor version (measured: `numpy` **2.6.0** blocked, **2.5.5** fine on the same machine) has not built up cloud reputation yet;
* Check the signature of that `.pyd` with `Get-AuthenticodeSignature`: the status is `NotSigned`.

**Root cause**

Not a Symmix bug. Windows 11 **Smart App Control (a WDAC-based code integrity policy)**
blocks "unsigned / not reputable enough" compiled modules. The wheels of **any** Python version —
3.13 / 3.14 usually, but a brand-new 3.12 wheel such as numpy 2.6.0 just as well — have not built up
enough reputation on your machine, so `_multiarray_umath.pyd` is rejected by the policy at
`import numpy` time and the error disguises itself as `DLL load failed`.

**Fix** (try in order)

1. **If the module is numpy, pin an older numpy with accumulated reputation** (the repository's
   `requirements.txt` already caps it at `<2.6`):
   ```powershell
   .\.venv\Scripts\python.exe -m pip install "numpy<2.6"
   ```
   Only if the venv was not built on Python 3.12, also rebuild it on 3.12 (3.13 / 3.14 are blocked much more often):
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. **Turn Smart App Control off**: Windows Security → App & browser control → Smart App Control → Off.
   Note Microsoft's design: once off, it cannot be turned back on (short of reinstalling Windows);
   on a personal development machine that is usually acceptable.
3. **Clear the "mark of the web"** (when the venv was copied / unzipped from another machine):
   `Get-ChildItem .venv -Recurse | Unblock-File`.

**Now pinned down**

`preflight()` in `main.py` imports `PySide6 → numpy → sounddevice → miniaudio` one by one,
and on any failure pops a native dialog (`MessageBoxW`, visible even when started from a hidden console)
that spells out these three fixes, rather than leaving only an `ImportError` traceback.

<a id="t2"></a>
## T2. No window at all after startup

**Symptom**

The process is visible in Task Manager (even using CPU), but there is no window on screen;
or the terminal keeps printing:

```
QFontDatabase: Cannot find font directory ...\PySide6\lib\fonts.
```

**How to confirm**

```powershell
echo $env:QT_QPA_PLATFORM      # printing offscreen / minimal means this is it
```

**Root cause**

`QT_QPA_PLATFORM=offscreen` was set earlier while running headless tests, and that environment
variable stayed in the same terminal. The offscreen plugin creates no real window, and it has no
font directory either, which is where that `QFontDatabase` line comes from.
This is "leftover environment variable", not a program crash.

**Fix**

```powershell
Remove-Item Env:QT_QPA_PLATFORM
.\.venv\Scripts\python.exe main.py
```

Or open a fresh terminal / double-click `Symmix.bat` from a newly opened Explorer window
(which does not inherit that variable).

**Now pinned down**

* `_warn_offscreen()` in `main.py` detects `offscreen` / `minimal` at startup and prints a warning
  saying plainly that "the window will not show up, clear the variable first";
* Every test script sets `os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")` itself, so it only
  affects the test process and never pollutes your terminal.

<a id="t3"></a>
## T3. No sound, or a "Playback failed" dialog

**Symptom**

* The track can be selected and the progress bar moves, but there is no sound at all;
* or the status line flashes and then a dialog titled "播放出错了" (playback failed) opens.

**How to confirm**

The program pushes engine errors through `MainWindow._on_poll()` to the status line and to a dialog
(the same sentence is not repeated). The text in the dialog is the evidence; there are three common ones:

| Dialog text | Meaning |
|---|---|
| `无法打开音频输出设备：…` (cannot open the audio output device) | PortAudio cannot open the default output device (exclusive mode / device unplugged / sample rate unsupported) |
| `无法解码：…` (cannot decode) | The file is damaged or the local decoder does not support it (see [T4](#t4)) |
| `未安装 sounddevice，无法播放。` (sounddevice is not installed) | A dependency is missing — go back to step 2 of the [30-second self-check](#30-second-self-check) |

**Root cause**

The output device is **held exclusively** by another program (some DAWs and meeting apps do that),
or the system default device has been switched to an HDMI / Bluetooth endpoint that is currently
unavailable; it can also be a USB sound card that was just unplugged, leaving PortAudio's old device
index dangling.

**Fix**

1. Close the program that may hold the sound card exclusively, or set the Windows default output to the device that makes sound;
2. Pick a track again (that re-runs `open_stream`);
3. If it still fails, restart the program — on a failed open the engine writes the error into
   `engine.error` and resets its state, so it never keeps a half-open stream.

**Now pinned down**

`AudioEngine._open_stream_now()` wraps the whole `sd.RawOutputStream(...)` call in try/except; on
failure it clears `_stream` / `_stream_sr` and sets an `error`, and the main window displays it —
nothing is swallowed silently.

<a id="t4"></a>
## T4. One track reports "cannot decode" as soon as it is loaded

**Symptom**

Most tracks are fine; an individual track, once double-clicked, leaves the title unchanged and pops
up "播放出错了" with the text `无法解码：…` (cannot decode: …); or it says
`音频时长超过 3 小时，暂不支持` (audio longer than 3 hours is not supported yet).

**How to confirm**

```powershell
.\.venv\Scripts\python.exe -c "import miniaudio,sys; i=miniaudio.get_file_info(sys.argv[1]); print(i); b=open(sys.argv[1],'rb').read(); d=miniaudio.decode(b, nchannels=2, sample_rate=i.sample_rate); print('decode OK', round(d.num_frames/d.sample_rate,1), 's')" "D:\Music\track.mp3"
```

* `get_file_info` throws or prints `sample_rate=0 / num_frames=0` → the file itself is broken, or the
  **extension does not match the real encoding**;
* `get_file_info` is fine but `decode` errors → the audio stream really is damaged;
* both lines are fine (it prints `decode OK 632.7 s`) → the file is fine and the program picked the
  wrong decoder (case 4 below);
* it prints sensible information but the duration is enormous → the 3-hour guard was hit.

**Root cause**

Four cases are the most common:

1. **Fake extension**: a `.mp3` that is really m4a / wma (renamed by a download tool); neither miniaudio nor libsndfile can decode it;
2. **Truncated file**: the download never finished or the copy was interrupted — the header metadata is there but the audio frames are incomplete;
3. **Very long file**: beyond `MAX_SECONDS = 3 * 3600`, which the program refuses on purpose
   (whole-track decoding is about 10 MB per minute, so 3 hours is already 1.8 GB);
4. **A picky decoder plus a Chinese path** (the pit fixed back in v0.1.x — this is exactly what the
   sample tracks `示例标题D` / `示例标题C` hit):
   * on Windows, `miniaudio.decode_file(path)` hands the path to an **ANSI** file API as **UTF-8**;
     as soon as the path contains Chinese it returns `-1`. That means a Chinese library **never took
     miniaudio's fast path** and fell back to libsndfile for every single file;
   * libsndfile (1.2.2) throws `Unspecified internal error.` on an mp3 whose "last frame is truncated
     + several ID3v1 tags at the tail + `0xAA` padding", and **only when reading the whole file** —
     reading the first 1000 frames is fine, so `get_file_info`, a phone and every other player all
     report it as healthy;
   * the actual files: `示例艺术家-示例专辑-示例标题D-128.mp3` is
     `[ID3v2 53205B][audio frames][TAG+125B][the tail of the last frame still sits inside ID3v1]`;
     `示例标题E-示例标题C-128.mp3` is `[ID3v2][audio frames][TAG 128B][52B of extra garbage after]`.
     mpg123 decodes them to 632.7 s / 1312.7 s, which matches the 10:33 / 21:52 the playlist shows.

**Fix**

* Fake or truncated: convert it to wav / flac / a standard mp3 with any tool, or download it again;
* Too long: that is a design limit, see "Known limitations" in the README;
* Case 4: **the file needs no change** — just upgrade the program (`decode_audio` now decodes in memory).

**Now pinned down**

* `engine.decode_audio()` reads the bytes itself with `open(path,'rb').read()` and then calls
  `miniaudio.decode(blob)`: that sidesteps the Chinese-path trap of `decode_file`, and mpg123 is far
  more tolerant of trailing garbage than libsndfile. Only when in-memory decoding fails (huge file /
  unsupported format) does it fall back to `decode_file`, and only after that to `soundfile`;
* when everything fails, the error message **contains the original exception of both routes**
  (`miniaudio …；libsndfile：…`) instead of leaving a useless `Unspecified internal error.`;
* the "longer than 3 hours" check now raises `AudioTooLong`. That `ValueError` used to be swallowed
  by `except Exception: pass` and the whole-track read continued — a 3-hour file could eat all memory;
* `tagfix.probe_playback()` also goes through miniaudio (reads only the first 2 MB of the file plus
  `stream_memory` for the first 3 seconds); otherwise a freshly fixed mp3 like this would be
  misjudged as a write failure by the "decode self-check";
* `test_decode.py` pins every item above (Chinese paths, dirty tails, error text, long-file refusal,
  mono filled up to stereo);
* `scanner.py` counts "unsupported files by type" using the local decoding capability **while adding a
  folder** and says so in a dialog, so users do not think they added 1000 tracks when only 800 play.

<a id="t5"></a>
## T5. `Ctrl+C` in the console does not quit, and errors keep scrolling

**Symptom**

Pressing `Ctrl+C` in the console does not close the window; instead this keeps printing:

```
Error calling Python override of QMainWindow::event(): KeyboardInterrupt
```

You have to end the process from Task Manager.

**How to confirm**

The output is the confirmation: once `Error calling Python override …` appears, the
`KeyboardInterrupt` landed inside a Qt C++ callback and was swallowed by the framework.

**Root cause**

PySide6's event loop runs in C++; the Python interpreter only checks signals while it is executing
bytecode. The default handler turns `SIGINT` into `KeyboardInterrupt`, which happens to be raised
inside a Qt callback; PySide6 catches it, prints one line and keeps the loop running — so the program
can neither exit nor stop printing.

**Fix**

`_install_quit_handlers()` in `main.py`:

1. Replaces `SIGINT` / `SIGTERM` / `SIGBREAK` with custom handlers that **raise nothing** but call
   `MainWindow.request_quit()` (save state → close audio → exit);
2. Pressing it again calls `os._exit(130)` to kill the process immediately, without Qt tear-down;
3. Starts an idle 200 ms `QTimer` (heartbeat) so the interpreter regularly gets control back and the
   signal handler is called promptly.

`Ctrl+Q` (menu "File → Exit") is an equivalent clean exit.

**Now pinned down**

`tests/test_quit.py` (4 cases): SIGINT must go through `request_quit()`, `closeEvent` is safe to call
repeatedly, no dialog is shown in offscreen mode, and the audio stream is closed after exit.

> A side note: `Ctrl+Z` in a Windows console is **not** a suspend key (that is Unix job control);
> it only produces EOF and does nothing to a running program.

<a id="t6"></a>
## T6. The UI freezes and looks like a hang

**Symptom**

* After clicking "Save" or pressing `F5` the window greys out and the title says "not responding";
* or, while running the tests, **the whole pytest hangs** without an error and without finishing.

**How to confirm**

* If a manual action hangs: whichever action it is (saving settings / rescanning / deleting a track)
  is the one holding the main thread;
* If the tests hang: a **modal dialog** is almost certainly waiting for "OK" and nobody clicks it.

**Root cause**

1. Folder scanning / tag reading / decoding used to run synchronously on the UI thread; a few
   thousand files are enough to block the event loop completely;
2. Tests run with `QT_QPA_PLATFORM=offscreen`, where `QMessageBox.exec()` still enters the event loop
   and waits for a click — with no user present it waits forever.

**Fix**

1. Scanning moved into `LibraryScan(QThread)`, decoding into the `symmix-loader` thread, and the main
   thread only receives results through signals / timer polling (`_on_poll`);
2. Every place that would show a dialog checks `util.headless()` first; in offscreen mode it only
   updates the status line and shows no modal box.

**Now pinned down**

* `settings_dialog.py` / `main_window.py` contain 4 `headless()` checks in total;
* `tests/test_session.py`, `tests/test_delete.py`, `tests/test_move.py` all run unattended in offscreen
  mode, which is itself the regression proof that "no modal blocks the run".

<a id="t7"></a>
## T7. The process vanishes on track change or exit, with no error at all

**Symptom**

The eeriest category: at the moment a track changes, or when closing the window, **the window is
just gone** and Task Manager no longer lists the process either; there is no traceback and
`symmix_error.log` is empty (because this is not a Python exception at all).

**How to confirm**

Windows Event Viewer → `Windows Logs → Application` contains an entry whose source is `Application Error`:

```
异常代码: 0xc0000005      # access violation
错误模块: PortAudio / python3xx.dll
```

`0xc0000005` plus PortAudio is basically conclusive.

**Root cause**

Windows WASAPI is built on COM. A PortAudio stream object belongs to **the thread apartment that
created it**; opening it in one thread and calling `stop/close` from another is illegal — PortAudio
dereferences a COM pointer that has already been released, the OS terminates the process on the spot,
and Python never even gets a chance to run `try/except`.

That is exactly what it used to do: track changes were triggered on the UI thread, decoding ran on the
loader thread, and closing happened in the exit path — three places all touching the stream object.

**Fix**

* A new `_AudioThread` (thread name `symmix-audio`) as a **process-wide singleton** `audio_thread()`;
* Every `open / start / stop / close` is posted to that thread through `audio_thread().call(fn, ...)`;
  the caller waits on an `Event` and any exception is re-raised unchanged;
* Decoding stays on its own loader threads (it never touches the device, so it is safe);
* "Do not reopen the stream on every track change" was settled at the same time: with an unchanged
  sample rate the same stream is reused (the short-circuit in `_open_stream_now`), which removes a
  large number of open/close pairs and with them the chance to step on the trap.

**Now pinned down**

The top of `symmix/engine.py` and the docstring of `_AudioThread` state this iron rule;
`tests/smoke_engine.py` changes tracks repeatedly and then closes (a manual safety net);
the "thread model" table in the README lists it as a constraint that must not be violated.

<a id="t8"></a>
## T8. Double-clicking Symmix.bat does nothing at all, with no error

**Symptom**

With the environment already installed, double-clicking `Symmix.bat` shows no window, no black box
and no message; Task Manager does not list a process either.
(On the very first run, when the environment is missing, `Symmix.bat` shows a bootstrap window first;
if that fails it `pause`s and explains why instead of flashing by.)

**How to confirm**

```powershell
# 1) run it from the command line, the error will be printed
.\.venv\Scripts\python.exe main.py

# 2) is there a crash log? (the only place to see a stack when launched from a hidden console)
if (Test-Path .\symmix_error.log) { Get-Content .\symmix_error.log }

# 3) which interpreter does Symmix.bat actually call?
Test-Path .\.venv\Scripts\python.exe
Test-Path .\.venv312\Scripts\python.exe
```

**Root cause**

With the environment installed, `Symmix.bat` starts `python.exe` through
`Start-Process -WindowStyle Hidden`, so there is **no visible console**. Three common causes:

1. Neither interpreter exists and the first-run bootstrap failed too (no Python / venv creation
   failed / pip failed) — the bootstrap window then stops and says why; if you bypass `Symmix.bat`
   and run `pythonw` yourself there can still be no message at all;
2. A dependency import failed (see [T1](#t1)) → the native dialog appeared but was ignored, or an
   older version had no dialog logic, so "nothing happened";
3. The program started and immediately raised an uncaught exception → the stack only went into
   `symmix_error.log`.

**Fix**

1. Double-click `Symmix.bat` once so it bootstraps (or build `.venv` by hand as the README says);
2. Start it once from the command line and read the error;
3. If there is a `symmix_error.log`, paste it into the issue — it holds the full traceback.

**Now pinned down**

* `preflight()` in `main.py` checks dependencies before any Qt object is created; on failure it uses
  `ctypes.windll.user32.MessageBoxW` to show a **native** dialog (no Qt involved, so it is always
  visible even from a hidden console);
* `__main__` catches every `BaseException`: first `_log_crash()` writes `symmix_error.log`, then a
  dialog shows the top 6 frames;
* `Symmix.bat` has a three-level fallback: `.venv` → `.venv312` → first-run bootstrap (create `.venv`
  + install dependencies, `pause` with a message on failure); when installed it launches `python.exe`
  with a hidden console, avoiding Smart App Control blocking an unsigned `pythonw.exe`.
  History: the old `run.bat` was merged into `Symmix.bat` and is no longer shipped separately.

<a id="t9"></a>
## T9. PowerShell says Symmix.bat is not recognised

**Symptom**

```powershell
PS C:\Symmix> Symmix.bat
Symmix.bat : 无法将“Symmix.bat”项识别为 cmdlet、函数、脚本文件或可运行程序的名称。
```

**How to confirm**

`echo $PSVersionTable` — this happens on both 5.1 and 7.x; it is PowerShell's design, not a broken file.

**Root cause**

PowerShell does **not** put the current directory (`.`) on the command search path (for security
reasons), so a relative path must be written out explicitly; `cmd.exe` looks in the current directory
first, which is why typing it in cmd works.

**Fix**

```powershell
.\Symmix.bat          # recommended, works in both shells
# or
cmd /c Symmix.bat
```

**Now pinned down**

"Option 1" in the README carries a ⚠️ note about this.

<a id="t10"></a>
## T10. Crackling and pops during playback, UI stutter

**Symptom**

* While playing, the waveform stutters in jumps and the audio crackles periodically;
* `tests/smoke_audio_ui.py` prints an `xruns` (PortAudio underrun count) greater than 0;
* `tests/test_render.py` prints a much larger `scope xx ms/frame` than usual (normally single digits).

**How to confirm**

```powershell
.\.venv\Scripts\python.exe tests\perf_viz.py        # per-frame drawing time
.\.venv\Scripts\python.exe tests\smoke_audio_ui.py  # repaint while playing, watch xruns
```

**Root cause**

This is an audio underrun caused by **drawing holding the GIL**, not a sound card problem:

* the original oscilloscope drew a jagged polyline of a thousand points with antialiasing through
  `QPainter.drawPolyline`; on that kind of path Qt's raster engine takes the stroker slow path —
  measured at **469 ms per frame**;
* the drawing runs on the main thread in a pure Python loop and holds the GIL for a long time;
* PortAudio's callback thread cannot get the GIL, the buffer is not refilled → underrun → crackle.

**Fix**

1. Adaptive column count with an upper bound `SCOPE_MAX_COLS = 170` (denser is invisible, and the cost grows linearly);
2. Decimation by column min/max in numpy, computed in one pass; the Python side only draws;
3. Thick strokes (filled body, outer glow) **turn antialiasing off**; smoothness comes from the
   per-segment antialiased bright `drawLine`;
4. On the audio side the device buffer uses `latency="high"` so the larger buffer absorbs occasional UI stutter;
5. `RawOutputStream` replaces `OutputStream`, so the callback no longer pays numpy's reshape cost.

**Now pinned down**

* `tests/test_render.py` asserts **< 40 ms per frame** (leaving margin against the 33 ms refresh
  interval) and its docstring records that "the early implementation was 469 ms per frame";
* `tests/smoke_audio_ui.py` drives repaints at 30 fps for 5 seconds and asserts `xruns == 0` with the
  playhead advancing normally;
* every place in `viz.py` that turns antialiasing off carries a comment explaining why, so nobody
  "tidies it up" later.

<a id="t11"></a>
## T11. Images are cropped, or look blurry

**Symptom**

* In "fit to window" mode the image is cut off top and bottom or left and right, or the empty area
  shows a magnified, darkened copy of the same image;
* a small image is blown up so far that it is a blur;
* "Random" was chosen as the transition, yet every change looks the same.

**How to confirm**

```powershell
.\.venv\Scripts\python.exe tests\ui_smoke.py .shots
```

Look at the `05_*` / `06_*` (fill / fit) screenshots in `.shots/`:
in fit mode all four corners should be a **clean dark background**, with the left and right edges of
the image fully visible.

**Root cause**

Three separate historical issues:

1. For looks, fit mode used to overlay a magnified, darkened copy of the image as background, which
   read as "cropped";
2. Scaling had no upper bound, so a 200×200 image was stretched to 1600 wide and was bound to look blurry;
3. `image_transition="random"` is only resolved to a concrete transition when changing image; if the
   value was used as-is during initialisation, that gives "always the same" or no animation at all.

**Fix**

1. Fit mode became **one clear image plus dark margins**, no background overlay;
2. Small images are enlarged at most 2× (`scale = min(w/size.width(), h/size.height(), 2.0)` in
   `slideshow.py`) — better to leave margins than to blur;
3. Only fill mode allows cover cropping, and the Ken Burns push only applies in fill mode;
4. "Random" picks one concrete transition from the real pool on every change and resolves it to a
   name immediately.

**Now pinned down**

`tests/test_render.py` (5 cases) pins each item: the top-left badge must be visible (not cropped),
the margins must have brightness < 60 and blue component < 40 (it is not an overlay image), fill mode
must cover the top edge, switching back to fit must regenerate the image, and random only lands in
the real transition pool and does pick different transitions.

<a id="t12"></a>
## T12. Pressing Delete says "delete failed" and the file is still on disk

**Symptom**

The red notice bar at the top shows:

```
删除失败：xxx.mp3（另一个程序正在使用此文件，进程无法访问。）· 文件还在硬盘上
```

The row is still in the list and the count has not changed.

**How to confirm**

```powershell
$f = 'D:\Music\track.mp3'
Get-Item $f | Select-Object IsReadOnly, Attributes, Length
Get-Process | Where-Object { $_.Modules.FileName -contains $f }   # needs privileges, may be empty
```

An even simpler test: try renaming it in Notepad / Explorer — if that fails, it is in use or read-only.

**Root cause**

* The file is held by another process (sync client, downloader, antivirus scan, another player, or
  it is being dragged into an editor);
* the file has the **read-only** attribute;
* the target sits in a protected folder (`C:\Windows` and friends) where the current user has no
  delete permission.

Note: it is **not** Symmix holding the file — the engine decodes the whole track into memory and
closes the file handle immediately, which is why deleting the track that is playing does not fail
(see [T14](#t14)).

**Fix**

1. Close the program that may hold it and press Delete again;
2. If read-only: `Set-ItemProperty $f -Name IsReadOnly -Value $false` (or `attrib -r`);
3. For a permission problem, use another folder or run as administrator.

**Now pinned down**

In `MainWindow.delete_track()` the `except OSError` branch turns `exc.strerror` into plain words
("delete failed: … (reason) · the file is still on disk") and writes it to **both** the top red bar
and the status line;
`tests/test_delete.py::test_delete_failure_keeps_file_and_warns` makes the file read-only with
`chmod 0o444` and asserts after Delete: the file is still there, the list length is unchanged, and
the red bar mentions "delete failed".
`test_loaded_file_is_not_locked` proves the opposite direction ("renaming / deleting while playing
works") because the file handle is already closed.

<a id="t13"></a>
## T13. Moving a file fails, or the row disappears after the move

**Symptom**

There are three shapes; work out which one you have first:

| What you see | Message | Conclusion |
|---|---|---|
| Not moved | `移动失败：xxx（目标目录里已经有同名文件：xxx）· 文件还在原处` | Same-name conflict; by design it **never overwrites** |
| Not moved | `正在载入 xxx，等它开始播放后再移动` | The decoding thread still holds the file — wait a moment and click again |
| Moved, but gone from the list | Status line says the target folder is not inside the music folders, so the row was removed | **Expected behaviour**, not a bug |
| Moved and still listed | Status line says the target folder is still inside the music folders, so the row is kept | Expected behaviour |

**How to confirm**

Just read the red bar / status line; you can also check the target folder to confirm the file is
really there (**the original file is never damaged either way**).

**Root cause**

These are the three design rules of "Move files", not a failure:

1. **Never overwrite**: `mover.plan_target()` computes the target path first and returns an error when
   it already exists — it does not touch anything;
2. **Moving outside the watched scope equals removing**: the playlist should only contain files inside
   the watched music folders; when the target folder is not one of them the row is dropped just like
   after a delete (and if it was the current track, the next one is taken per play mode);
3. **No renaming while loading**: Windows does not allow moving a file that has an open handle, so
   while decoding is not finished the move is refused with a message.

**Fix**

* Same-name conflict: rename one of them, or pick another target folder;
* If the moved track should **stay in the list**: add the target folder to "Music folders" (saving
  triggers a rescan and the track will be there);
* While loading: wait until it starts sounding (usually < 1 second) and click again.

**Now pinned down**

* `symmix/mover.py`: `plan_target()` validates first, then `shutil.move`; on failure the original file
  is guaranteed untouched;
* `MainWindow.move_track()`: `_in_library()` decides between "update the path" and "drop the row", and
  `next_path` is computed beforehand; the "still loading" interception is
  `engine.is_loading and not engine.is_loaded` (the early return at the top of the method);
* `tests/test_move.py` (13 cases) covers: the switch is off by default, target folder validation,
  button visibility, a move inside the library keeps the row and keeps playing, a move outside removes
  it and continues with the next track, same names are not overwritten, a failed move leaves the file
  in place, and settings reject an invalid folder.

<a id="t14"></a>
## T14. Playback is scrambled after deleting the track that was playing

**Symptom** (a historical bug)

* Deleting the track that is playing keeps the sound going (correct), but the title flips to "Not
  playing", or it jumps to **the wrong track**;
* In sequential mode, deleting the last track wrapped around to the beginning (it should stop);
* The list and the playhead disagree, and pressing Next afterwards skips around.

**How to confirm**

Build a list of 3+ tracks, switch to sequential mode, delete the middle one and check whether the
next track played is "the one that used to be after it".

**Root cause**

Two traps stacked:

1. **Index shift**: deleting moves the whole list forward; computing "the next track" from the new
   list yields the second track after the deleted one;
2. **Drop the row first, delete the file later**: if any step in between fails (file in use), the list
   and the disk end up disagreeing.

**Fix**

The fixed order in `MainWindow.delete_track()`:

1. Compute `next_path` from the index **before** the deletion (`_next_path_after(index)`);
2. Then remove the file; on failure return unchanged (the list is not touched and the message says the
   file is still on disk);
3. On success `_drop_track(index, was_current, next_path)`: remove the row, refresh the count, and if
   this was the current track continue with the next per play mode;
4. The engine does not need to stop: the whole-track PCM is already in memory, so deleting the file
   does not affect the sound being output — the transition is seamless.

When sequential playback reaches the end, or the list has only this one track left, it stops as the
mode requires and the title returns to "Not playing".

**Now pinned down**

`tests/test_delete.py` (12 cases) asserts each item: the file is really gone, the row count really
dropped, the red bar carries that file name and full path, deleting the current track continues with
"the one that used to follow it", sequential mode stops at the end, and the message is replaced by
later playback state and expires on its own.

<a id="t15"></a>
## T15. Clicking Save in Settings has no effect

**Symptom**

* The dialog does not close after "Save", or it closes but nothing changed;
* After turning on "Move files", the `→` button does **not** appear at the right of every playlist row.

**How to confirm**

* If the switch is on, read the red line under the "Target folder" box (a live validation result);
* Check the values of `move_enabled` / `move_dir` in `config.json`, and whether the file is read-only.

**Root cause**

1. **A deliberate guard**: with `move_enabled=True` but an invalid target folder (empty / relative /
   missing / not a folder / not writable) `SettingsDialog._save()` returns immediately, shows a message
   and **keeps the dialog open** — so a "turned on but unusable" configuration is never saved;
2. **The button hides itself**: `_sync_move_button()` re-validates the folder every time; once the
   folder is deleted or the external drive unplugged the button disappears;
3. In a few cases `config.json` was made read-only, so saving raised `OSError`.

**Fix**

1. Pick a **really existing, writable** absolute path in "Target folder" (for example
   `D:\Music\Favorites`) and save again;
2. If you do not need it for now, turn the switch off;
3. If it is read-only, clear the read-only attribute and save.

**Now pinned down**

* `dirs.check_move_target()` returns the reason in words (empty / not absolute / missing / not a folder
  / not writable); the settings window shows the same sentence live and validates once more on save;
* `tests/test_move.py` has the case "switch on but folder invalid → `_save()` writes nothing and does
  not close".

<a id="t16"></a>
## T16. Adding a folder is rejected, or a folder disappears by itself

**Symptom**

* Adding a subfolder says "it is already covered by the folder above, no need to add it separately";
* Adding a parent folder says "it contains N folders that are already added… merge them?";
* On startup or after `F5` a dialog says some folders "are no longer there and were removed from the list".

**How to confirm**

* Check whether the two paths you added have a parent-child relation (`D:\Music` and `D:\Music\Favorites`);
* For a folder that was removed automatically: `Test-Path` it — an unplugged external drive or a
  disconnected network share looks exactly like this.

**Root cause**

1. **De-duplication by design**: when a subfolder is covered by a parent folder, adding it twice would
   put the same track in the list twice (and deleting it could remove the wrong row), so it is refused;
   a parent folder "swallowing" subfolders is a valid operation, but the user must confirm it,
   otherwise several explicit entries would silently vanish;
2. **Folder health**: the playlist should only contain folders that really exist right now, so on
   startup / `F5` folders that are gone are removed from the configuration.

**Fix**

* To add a subfolder: remove the parent first, or accept that the parent already covers it;
* External drive / network share: **plug it in before starting the app or pressing F5**; anything that
  was already removed only needs to be added once more (the configuration does not remember it).

**Now pinned down**

* `plan_add()` / `plan_remove()` / `missing()` in `symmix/dirs.py` are pure functions returning an
  `AddPlan` with a `message`; the UI only displays and confirms;
* `tests/test_dirs.py` (14 cases) covers case-insensitivity, trailing slashes, `..`, parent-child
  detection, duplicate adds and merging;
* `tests/test_session.py` (7 cases) covers "health check on startup → remove → rescan" and "files added
  or removed are synced after F5".

<a id="t17"></a>
## T17. Settings are reset, or `config.json` is corrupt

**Symptom**

* The play mode, volume and folders are all back at defaults when the app opens;
* or the image transition mysteriously changed from a fixed transition to "random".

**How to confirm**

```powershell
Get-Content .\config.json -Raw | ConvertFrom-Json | Select-Object version, move_enabled, image_transition
```

* `version` is 1 in the file and you had seen the "random" transition → that is a **migration**, not a reset;
* the file is empty or JSON parsing fails → a previous write or a manual edit damaged it
  (`Config.load()` silently falls back to defaults).

**Root cause**

1. **v1 → v2 migration**: the old configuration had no "random" option, so after an upgrade
   `image_transition` is deliberately set to `"random"` and `version` is written as 2 — it looks like
   "my settings were reset", but it is an intentional one-off migration;
2. **Non-atomic writes in the old implementation**: `open(path,"w")` directly; a power cut or a forced
   kill left half a file;
3. **A mistake while editing by hand** (a missing comma, curly quotes);
4. `config.json` read-only / no permission → saving raises `OSError` (the very first write in
   `Config.__init__` ignores it silently).

**Fix**

* Caused by the migration: just choose the transition you want in Settings once more;
* Corrupt file: delete `config.json` and configure again (`cache.json` may be deleted with it — it is
  only the tag cache);
* Read-only: clear the read-only attribute.

**Now pinned down**

* `Config.save()` now writes **a temporary file + `os.replace()`**, so at any moment the disk holds
  either the old or the new configuration;
* `Config.load()` type-checks every key, ignores unknown keys and falls back to the default for a wrong
  type — one bad field never breaks the app;
* `_migrate()` handles version upgrades, and `tests/test_core.py` asserts both the v1 → v2 result and
  that "a v2 file is not rewritten again".

<a id="t18"></a>
## T18. Tests do not run, or hang

**Symptom**

* `pytest` reports `no tests ran` / `ModuleNotFoundError: symmix`;
* the run stops inside some UI test and never moves on;
* or it errors with `qt.qpa.plugin: Could not load the Qt platform plugin "windows"`.

**How to confirm / fix**

```powershell
# 1) always use python -m pytest from the venv (not a global pytest)
.\.venv\Scripts\python.exe -m pytest tests -q

# 2) when Qt cannot start, force offscreen
$env:QT_QPA_PLATFORM = 'offscreen'
.\.venv\Scripts\python.exe -m pytest tests -q

# 3) run a single file / case, with -x to stop at the first failure
.\.venv\Scripts\python.exe -m pytest tests\test_move.py -x -q
```

**Root cause**

* Using the system `pytest` (not the venv's) → the interpreter has none of the dependencies;
* Without `QT_QPA_PLATFORM=offscreen` the tests really create windows, which fails in some remote
  desktop / headless environments;
* If a newer test pops a `QMessageBox` on the main thread, nobody clicks it in offscreen mode and the
  run **hangs forever** (see [T6](#t6)).

**Now pinned down**

* Every test file that touches Qt starts with `os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")`;
* `tests/` builds temporary music and images with `tmp_path` / `tmp_path_factory` and **never touches
  your real folders**;
* `util.headless()` is the single check, always asked before showing a dialog.

<a id="t19"></a>
## T19. Memory usage climbs the longer you listen

**Symptom**

In Task Manager, Symmix's memory climbs from 100 MB to over 1 GB.

**How to confirm**

* Is it "the more tracks I switch, the higher it goes", or "it grows even while one track idles"?
* The former is usually whole-track PCM (10 MB per minute) stacked on objects that were not released;
  the latter is more likely the image cache.

**Root cause**

* By design: **the whole track is decoded into memory** — a 5-minute song is about 50 MB (int16
  stereo at 44.1 kHz); that is the price for exact seeking / no pops / a whole-track waveform;
* On a track change the previous PCM must be dropped promptly: `_reset()` clears `_pcm` / `_peaks` /
  the visualization buffers and keeps only the audio stream; if that path is ever changed (for
  example, forgetting to release in order to "cache the next track"), memory grows linearly with the
  number of track changes.

**Fix**

* Know what to expect: an hour of high-bitrate music with frequent track changes easily holds a few
  hundred MB, and that is normal;
* A single track over 3 hours is refused outright (`MAX_SECONDS`), so it cannot eat several GB at once;
* If it feels wrong, restart — the restart opens instantly from `cache.json`, so nothing is lost.

**Now pinned down**

* `AudioEngine._reset()` clears `_pcm` / `_peaks` / the visualization buffers on a track change and
  keeps only the audio stream;
* `MAX_SECONDS = 3 * 3600` is a hard limit, and `decode_audio()` checks the file duration up front.

<a id="t20"></a>
## T20. Bandluetooth speaker is connected, but the sound stays on the laptop

**Symptom**

Windows "Settings → Bluetooth & other devices" shows the Bose Mini SoundLink as "Connected", and the
system volume slider lists it too, yet Symmix's music still comes out of the laptop speakers;
switching tracks, pausing and resuming, or restarting the app do not always help (a restart sometimes
fixes it, which is the confusing part).

**How to confirm**

```powershell
# 1) can the program see this speaker at all?
.\.venv\Scripts\python.exe -c "from symmix import audio_devices as a; [print(i['index'], '|', i['spec']) for i in a.outputs()]"

# 2) which output does PortAudio consider the default?
.\.venv\Scripts\python.exe -c "import sounddevice as sd; print(sd.default.device); print(sd.query_devices(sd.default.device[1])['name'])"
```

Measured output (on this machine, speaker connected):

```
11 | Windows WASAPI|扬声器 (Bose Mini SoundLink)     ← the speaker is there, and it opens
10 | Windows WASAPI|扬声器 (Realtek(R) Audio)
8  | Windows DirectSound|扬声器 (Bose Mini SoundLink)
9  | Windows DirectSound|扬声器 (Realtek(R) Audio)
3  | MME|扬声器 (Bose Mini SoundLink)
4  | MME|扬声器 (Realtek(R) Audio)
DEFAULT: [1, 3] -> 扬声器 (Bose Mini SoundLink)
```

Two key conclusions:

* **The speaker is not "playback-only, impossible to switch to"**: it is a normal output device under
  WASAPI / DirectSound / MME, and `sd.RawOutputStream(..., device=11)` makes sound on it directly
  (measured with a 0.5 s silent stream; opens and closes cleanly);
* Device indices **shift as a whole** (plugging in Bluetooth moves the MME block), so the
  configuration must never store an index — only a name.

**Root cause**

When `device=` is not passed, `sounddevice` uses PortAudio's default output device, and that default is
decided **at the moment the stream is created**. An already-open stream **does not** follow Windows
when the system default output changes.

To avoid stutter on track changes, `engine.py` also has the "reuse the same stream while the sample
rate is unchanged" optimization:

```python
if self._stream is not None and self._stream_sr == samplerate:
    return True   # same sample rate: reuse the stream that is already running
```

So the sequence is: at startup Windows' default is still Realtek → the stream is created on Realtek →
the user connects Bluetooth and switches the default to the speaker → the stream is still the old one
→ the sound stays on the laptop. A restart "sometimes helps" only because the default happened to be
the speaker already at that moment.

**Fix**

1. Settings → Playback & display → **Audio output**: defaults to "Follow system default (recommended)",
   or you can pin one device (the dropdown lists `host API · device name`, WASAPI first);
2. When the speaker is missing from the list: connect it in Windows first, then click **"Refresh devices"**;
3. The choice takes effect immediately: the program **closes the old stream, opens one on the new
   device and continues from the same position** — no restart needed.

Measured (this machine, a 44.1 kHz track, `position` advancing continuously, `error` always empty):

```text
Pin WASAPI Realtek    → recorded 10, actually opened 9 (DirectSound Realtek: WASAPI refuses 44.1 kHz,
                        falls back to another interface of the same card, no warning)
Follow system default → recorded 3 (= MME speaker, PortAudio's default output)
Pin WASAPI speaker    → recorded 11, actually opened 11
3 seconds later (one poll round) → recorded 11, actually 11, not rebuilt, no error
```

**Now pinned down**

* New `symmix/audio_devices.py`: enumerates playable devices (filtering out microphones with no output
  channels and MME's two pseudo devices "Sound Mapper / Primary Sound Driver", hiding WDM-KS duplicates
  of the same card), resolves the configured `"host API|device name"` to the **current** index, and
  falls back to the default with a message when the device is gone;
* `AudioEngine._open_stream_now()` passes `device=<resolved index>` explicitly and puts "device" into
  the reuse condition too (`_stream_dev` beside `_stream_sr`): **when the device changes, the stream
  must be rebuilt**;
* `AudioEngine.set_output_device()` (called when a device is chosen in Settings) and
  `sync_output_device()` (checks every 3 seconds in the poll whether the default device changed) both
  go through the audio thread's `_reopen_now()`: close the stream → open it → restore playback state;
* When the chosen device cannot be opened (Bluetooth gone / held exclusively) it falls back to the
  system default automatically and says which device in the status line and a dialog;
* When the chosen interface does not support the current **sample rate** (typically: WASAPI shared
  mode only accepts the device's own mix rate, so a 44.1 kHz track reports `Invalid sample rate`),
  `audio_devices.siblings()` switches to the DirectSound / MME interface of **the same speaker** and
  keeps playing — another interface, the same device, so the user still hears the speaker they chose;
  only when every interface of that device fails does it fall back to the system default;
* After falling back to the default it does not retry every 3 seconds (that would interrupt the sound
  repeatedly) until the user picks a device again;
* Regression tests: `tests/test_audio_devices.py` (11 cases), `tests/test_engine_device.py` (7 cases).

<a id="t21"></a>
## T21. Track titles show as `Ê¾Àý±êÌâA` mojibake

**Symptom**

Chinese track titles in the playlist and the window title turn into a string of Western European
letters such as `Ê¾Àý±êÌâA - Ê¾Àý¸±±êÌâ`, while the very same file has a **Chinese** name in Explorer
(`示例艺术家-示例标题A.mp3`), and duration, playback and seeking all work fine.
Almost every track in that folder (a backup exported from an old phone) looks like this.

**How to confirm**

Read the ID3 of that track directly (25:06, `D:\Music\<album folder>\…`):

```powershell
.\.venv\Scripts\python.exe -c "import mutagen,sys;f=mutagen.File(sys.argv[1]);print(f.tags)" "D:\Music\<album folder>\<file name>.mp3"
```

Measured output:

```
FILE : ...\示例艺术家-示例标题A.mp3
NAME : 示例艺术家-示例标题A.mp3     ← the file name is fine (NTFS is Unicode)
ID3 version: (2, 3, 0)
  TIT2  encoding=<Encoding.LATIN1: 0>  text=['Ê¾Àý±êÌâA - Ê¾Àý¸±±êÌâ']
        还原字节 = b'\xca\xbe\xc0\xfd\xb1\xea\xcc\xe2A - \xca\xbe\xc0\xfd\xb8\xb1\xb1\xea\xcc\xe2 ...'
        -> gbk     '示例标题A - 示例副标题'
  TPE1  encoding=<Encoding.LATIN1: 0>  text=['Ê¾ÀýÒÕÊõ¼Ò']   -> gbk  '示例艺术家'
```

**Root cause**

It is not the UI, and certainly not UTF-8 display (Qt is Unicode internally and normal Chinese tags
have always displayed correctly). The problem is **the tags inside the file**: the first byte of an
ID3v2.3 text frame declares the encoding, where `0` means ISO-8859-1; these files declare latin-1
while the bytes actually written are **GBK** (old phones, old conversion tools and tracks batch
downloaded from the web all do this). mutagen decodes latin-1 strictly as declared, so one Chinese
character (2 bytes) is displayed as two Western European characters — `佛` = `\xb7\xf0` = `·ð`.

Fortunately latin-1 is a one-to-one mapping: `text.encode("latin-1")` gets the original bytes back
**losslessly**, and decoding them once more as GBK restores the text.

**Fix**

The program repairs it automatically; you do not edit tags or rename files by hand:

* `symmix/tags.py` gains `repair_mojibake()`: when "the whole string is within U+00FF and there are
  two or more consecutive high bytes", it tries re-decoding in the order
  `utf-8 → gb18030 → big5 → cp939`; the result is accepted only if **no latin-1 high characters are
  left** and it contains at least one Chinese character;
* Why judge by "consecutive high bytes" rather than by the share of Chinese characters:
  a title like `005.Artist E - 示例标题` is only 27% Chinese and would be missed by a ratio test;
  while genuinely Latin-1 Western text such as `Björk` / `Mötley Crüe` / `Ångström` always has
  isolated single high bytes — that is the most reliable boundary;
* Old caches are rescued too: `build_tracks()` runs `repair_mojibake()` once more over the
  title/artist found in `cache.json`; if anything changed it is marked dirty and written back, so
  **no rescan is needed** and the next launch shows Chinese;
* Regression tests: `tests/test_tags.py` (7 cases) — the real mojibake string, a tag that is really
  UTF-8 declared as latin-1, Western text must not be damaged, a mixed number + English + Chinese
  title, end-to-end `read_tags()`, and old-cache self-healing.

**Real cure: write the Chinese back into the file**

Displaying it correctly inside the program only treats the symptom — copy the file to a phone or a
car head unit, or open it in another player, and the mojibake is back. So there is a separate
**menu "File → Repair mojibake tags…"** window (`symmix/tagfix.py` + `symmix/ui/tagfix_dialog.py`):

* Scans the library and picks only frames where `encoding == 0` (declared ISO-8859-1) and
  `repair_mojibake()` can recover Chinese; UTF-16 frames and genuine Western text (`Björk`) are never
  touched;
* The window lists **"what is stored now (mojibake)" on the left and "what will be written after
  repair" on the right**, all selected by default and each one can be unticked;
* Before writing, the original ID3 block is backed up into `tagfix_backup/` inside the program folder
  (nothing is dropped into the music folders);
* Writing uses **UTF-16** (the only encoding that can hold Chinese in ID3v2.3) and only touches
  `TIT2/TPE1/TALB`; the cover `APIC`, lyrics `USLT` and the other frames, plus the ID3 version, stay
  untouched;
* A triple check after writing: read the tags back; the **audio data length** computed by `_layout()`
  must be exactly equal to before the repair (the ID3v2 block and the ID3v1 tail are both subtracted
  separately, so a longer or shorter tag does not affect this test — it proves not one audio byte
  moved); and decode the first 3 seconds with libsndfile for real (a mini test playback). Any step
  failing rolls back automatically;
* Three safety buttons: "Revert problem entries only", "Revert all" (restore from the backup as it
  was), "Export report";
* Regression tests: `tests/test_tagfix.py` (13 cases) — only broken frames are picked, covers are not
  lost, the version is not downgraded, the audio byte count is unchanged, the ID3v1 tail survives, a
  bad write rolls back automatically, reverting restores the original bytes, read-only files are
  skipped, "revert problem entries only" damages nothing, the decode self-check, and the CSV report.

**Second trap: a batch repair reports 513 tracks "failed (rolled back) · audio data length changed"**

* **Symptom**: out of 537 candidates only 16 were repaired; every other one said "audio data length
  changed" and added "rolled back automatically, the file is back as it was". Strangely, running the
  same batch again elsewhere worked.
* **How to confirm**: the meaning of the `v1` parameter of `ID3.save(..., v1=0)` is *"if 0, ID3v1 tags
  will be removed"* — it does not mean "do not write v1", it **deletes the 128-byte ID3v1 tag at the
  end of the file**. So `file size - ID3v2 block length` is exactly 128 bytes short and the length
  check must complain. How to verify: copy an mp3 that has a v1 tag, run `save(v1=0)` and
  `save(v1=1)` and compare the delta of the audio length (-128 vs 0).
* **Root cause**: in Chinese libraries **55% of the mp3 files carry both tags ("ID3v2 + ID3v1")**
  (old download sites, old phone backups, car USB sticks). The rollback only restores the ID3v2
  block, the v1 tail cannot be put back, so those 513 files lost their ID3v1 tag during that
  rollback (ID3v2, cover and lyrics were intact).
* **The fix**:
  1. Before writing, `_v1_tail()` records the last 128 bytes and `_put_v1()` puts them back verbatim
     after `save(v1=0)`, so file size and structure stay unchanged;
  2. `_layout()` now returns `(ID3v2 length, audio length, ID3v1 length)`, subtracting the 128 bytes
     separately, so files with or without v1 are both measured correctly;
  3. The backup file is now "ID3v2 block + ID3v1 tail", `index.json` records `size` / `v1` / `audio`,
     and `_restore()` truncates at `audio` exactly and re-attaches the tail — after a revert the file
     is **byte-for-byte identical** to before the repair;
  4. Old backups (ID3v2 block only, no `audio` in the index) take a compatible branch automatically.
* **Regression tests**: `test_apply_keeps_id3v1_tail_intact`,
  `test_revert_restores_v1_and_is_byte_identical`.

**Third trap: read-only files report "write failed + the automatic rollback failed too"**

* **Symptom**: `D:\Music\<album folder>\*.mp3` reports `[Errno 13] Permission denied` together with
  "the automatic rollback failed too, the backup is in …", which looks as if the file had been
  damaged.
* **Root cause**: those files carry the **read-only** attribute (`ReadOnly, Archive` — very common
  when copied from a CD or someone else's PC) and simply cannot be written. The rollback cannot write
  either, so two alarming messages stack up (in fact not one byte of the file changed).
* **The fix**: `_writable()` decides read-only **during the scan** (`st_mode & 0o200` +
  `os.access(W_OK)`) and marks the file "skipped (read-only / in use)" right away — it never enters
  the repair queue and no backup is made; `apply_item()` checks once more as a safety net. The summary
  lists `⏭️ skipped (read-only / in use) N` separately.
* **Regression test**: `test_readonly_file_is_skipped_not_touched`.

**Why does Explorer show normal Chinese when the program decides it is mojibake?**

It is not a false positive. Take `示例艺术家 - 示例标题B.mp3`: the encoding byte of the `TIT2` frame
is `0` (= ISO-8859-1) while the actual bytes are `ca be c0 fd d2 d5 ca f5 bc d2` (GBK for
"示例艺术家"). The Windows property dialog ignores that declaration and reads the bytes as the
**system ANSI code page (GBK on Simplified Chinese)**, so it happens to look right; this program
does the same repair (`repair_mojibake`), so it looks right here too. But on a non-Chinese system, a
phone or some car / network players you get `Ê¾ÀýÒÕÊõ¼Ò` back verbatim. After writing UTF-16 every
player is right — that is what this step is worth.

**Now pinned down**

* Full-library measurement (4149 audio files, 2093 with tags): **578 tracks** had mojibake
  titles/artists repaired, with 0 suspicious leftovers and 0 false positives (any string that already
  contains Chinese characters is left alone);
* The extreme case that cannot be fixed: a tag written in CP1252 instead of pure latin-1 (it contains
  characters above U+2000 such as `’ “ –`, where `encode("latin-1")` fails outright). Only a tool
  like Mp3tag can rewrite such a tag once; the program prefers to leave the mojibake alone rather
  than rewrite tags in the name of "repairing" them.

<a id="t22"></a>
## T22. The three waveforms do not line up, so "which one is louder" cannot be seen

* **Symptom**: the full-track waveform and the two "next up" previews below it put the same moment's
  peak at **different horizontal positions**; the previews are short and flat, almost filling the
  capsule border, while the full-track waveform grows with the container height.
  The three graphs look like three unrelated curves — you can only compare "the shapes differ", never
  "the next track is quieter or louder".
* **How to decide**: measuring three things settles it — ① the x start / end of each waveform;
  ② the waveform band height (2 × amp); ③ the horizontal mapping (left = 0, right = duration).
  As soon as ① or ② disagree, a vertical comparison means nothing.
* **Root cause**: the two previews were added later and set up their own parameters:
  10px margin on both sides (the full-track waveform has to leave \~88px for the time label), and
  `amp = waveform area height / 2 - 1` (row height 40\~50 → amp 10\~15); while the full-track waveform
  uses `amp = (h - 22) / 2` (h = 58\~92 → amp 18\~35). Both sets look reasonable on their own; they only
  expose themselves when placed side by side.
* **The fix** (`viz.py`):
  1. `wave_span(width, font)` computes the left and right boundaries of all three waveforms in one
     place — the "played time" of the big waveform on the left, the row number of a preview row, the
     total duration on the right — so the "track" in the middle is identical for all three;
  2. `WAVE_AMP_MAX` is one shared amplitude cap (16 now, 9 earlier) that both sides `min()` against;
     a taller container never makes it larger again (every time the "rows on screen" setting changes,
     this has to change with it, otherwise rows on one screen have different amplitudes);
  3. The height of a small waveform row **must match the other rows on screen**: it used to be hard
     coded `HEIGHT = 38`, now `MainWindow._fit_compare_frame()` computes one value and sends it to
     every row; when the row is squeezed, the amplitude is squeezed by `min()` and disagrees with the
     big waveform again;
  4. The big waveform's minimum height goes 96 → 88, giving those ten-odd pixels back so the playlist
     is not squeezed in a 1200×680 window.
* **Regression tests**: `test_ten_waveforms_share_the_same_track` asserts that all 10 rows produce the
  same `wave_span()` result, that the narrow side columns really are reserved and that the row
  heights match; `test_waveform_bar_is_taller_when_not_comparing` makes sure the full-track waveform
  is tall enough to reach `WAVE_AMP_MAX`, otherwise the amplitude is squeezed by `(h-22)/2`.

<a id="t23"></a>
## T23. With Compare on, the last preview is squashed and overlaps the playlist

* **Symptom**: ticking "Compare" makes the last preview row's title sit on top of the "Playlist"
  heading, with half of its waveform cut off; the shorter the window, the more obvious it is — but
  there is no error and nothing in the log.
* **How to decide**: add up `geometry().height()` of every item in the left column and compare it
  with the container height — measured: 647px of widgets inside a 619px container, so the layout
  itself overflows by 28px. Whenever widgets overlap instead of erroring, do that sum first.
* **Root cause**: `MiniWaveform` is a fixed-height widget (min = max = row height), and when the total
  sizeHint exceeds the available height, `QVBoxLayout` only squeezes the squeezable items and lets the
  rest overlap — it neither errors nor guarantees staying inside. At the same time the playlist had a
  281px height request of its own, taking the space the previews needed.
* **The fix**:
  1. `NextUpPanel._relayout()` pins its own height (`setMinimumHeight` + `setMaximumHeight`
     = visible rows × row height + spacing), telling the layout explicitly "these rows are exactly
     this tall";
  2. In compare mode `MainWindow._fit_compare_frame()` computes the heights itself, **allocating by
     hard priority**: the 10 waveforms get what they need first (`MIN_ROW_H` = 25px) → the playlist
     keeps 2 rows (`compact_height(2)`) → everything left goes to the live waveform (52\~180px,
     `VIZ_COMPARE_*`). Each of the three is pinned min=max, recomputed in `resizeEvent` and
     `_refresh_preview()` (when the row count changes), completely bypassing `QVBoxLayout`'s even
     distribution;
  3. Compare mode **collapses the full-track waveform** (row 1 of the small waveforms takes over),
     enlarges the live waveform to 104px, tightens the left column spacing 10 → 6, and shows only 2
     playlist rows; turning it off restores everything (the default UI stays as airy as before);
  4. The space budget has to be done in one go (1200×680, container 619px):
     `header 44 + transport bar 25 + spacing 4×6 = 93`; `10 rows 10×25 + 9×2 = 268` (the row spacing
     was later tightened from 4 to 2, see T32); playlist 178; live waveform 60. At the minimum window
     size 980×600 the row height is still 25, the live waveform 60 and the playlist falls back to
     \~94px — but never overlaps.
     Note: the 44 / 25 here are the old numbers **without QSS**; with the stylesheet applied the
     header is 48 and the transport bar 62, so the budget changed with it and the trap was stepped on
     again (see [T32](#t32)).
* **Now pinned down**: `test_compare_mode_is_off_by_default` (0 rows by default, height restored),
  `test_compare_mode_toggle_shrinks_and_restores` (toggle back and forth, config written back),
  `test_compare_mode_does_not_overlap_playlist` (rectangles do not intersect at 980×600);
  `tests/ui_smoke.py` gained the two comparison screenshots `12_compare_on.png` / `13_compare_off.png`.

<a id="t24"></a>
## T24. Compare mode: 10 waveforms of unequal height, live waveform too small, playlist eats half the screen

* **Symptom** (from the user's own screenshots): with "Compare" ticked —
  ① the top "now playing" waveform is clearly **shorter and flatter** than the rows below it, and it
  is not aligned left or right either;
  ② the live waveform above (oscilloscope / spectrum) is squeezed into a slit and unreadable;
  ③ the playlist takes almost half the screen although it is just a droppable list.
* **How to decide**: print `geometry()` for every item in the left column — in compare mode row 1 was
  a `WaveformBar` (46px, drawing at the vertical centre) while the rows below were `MiniWaveform`
  (38px, after giving 12px to the title row). For the same moment's peak the first uses y = h/2 and
  the second y = (HEAD + h) / 2 — a dozen pixels apart by construction. Different heights → different
  amplitudes from `min(WAVE_AMP_MAX, ...)` → nothing can be compared vertically.
* **Root cause**: the idea of "row 1 reuses the full-track waveform above" only just worked with 6
  rows and a 46px height; asking for 10 rows on one screen **and** complete consistency means the two
  widget types cannot each draw their own way.
* **The fix**:
  1. In compare mode **`WaveformBar` is collapsed** and the "now playing" track is taken over by row
     1 of `NextUpPanel` — the same `MiniWaveform` widget, the same row height, the same `wave_span()`,
     so 10 rows are consistent by construction;
  2. `MiniWaveform` gains a "now playing" shape (`set_current_track`): the left column shows the
     played time, the title gets a `▶`, the played part of the waveform is bright and the rest grey,
     with a playhead in the middle; clicking it emits `seekRequested(ratio × duration)` (jump the
     position), while clicking the other rows emits `jumpRequested(index)` (play that track);
  3. The row height is no longer hard coded to 38px; `MainWindow._fit_compare_frame()` computes one
     value for all rows (`NextUpPanel.set_row_height()`, 25\~52px); the text row adapts to the row
     height as well (≥30px → 12px, ≥20px → 10px, shorter yields to the waveform), so "text may be
     squeezed but the amplitude may not";
  4. Height distribution **goes by hard priority**: the waveform rows get theirs first (equal height
     matters most) → the playlist keeps 2 rows → everything left goes to the live waveform
     (52\~180px). All three are pinned min=max, so nobody can steal anyone's height;
  5. In compare mode the playlist enters "compact mode" (`PlaylistPanel.set_compare_compact`: the
     hint row does not wrap, the height comes from `compact_height(2)`), showing 2 rows and scrolling
     for the rest;
  6. When Compare is off the opposite applies: the full-track waveform 58 → 76px (amplitude cap
     9 → 16) and the live waveform naturally loses those 18px (about -10%).
* **Measured space budget** (1200×680, left column actually 578px): header 44 + transport bar 25 +
  spacing 4×6 = 93; 10 rows 10×25 + 9×4 = 286; playlist 147; live waveform 52 — total 578, exact.
  At that point the playlist shows 1 full row (the second is slightly cut and can be scrolled); at
  1280×1000 the row height is 48.8, the live waveform 104 and the playlist exactly 2 rows.
* **Regression tests**: `test_ten_waveforms_share_the_same_track` (10 rows the same width and height,
  identical `wave_span`, the big waveform hidden), `test_compare_rows_are_all_the_same_height` (row
  height and panel height pinned by the row count),
  `test_current_row_seek_converts_ratio_to_seconds` (row 1 seeks instead of jumping),
  `test_compare_mode_playlist_keeps_only_two_rows`, `test_waveform_bar_is_taller_when_not_comparing`.

<a id="t25"></a>
## T25. Compare mode before playback shows only 3 rows, and the live waveform jumps between 52 and 180

* **Symptom**: with "Compare" on but **playback not started**, the 10 rows below show 3, or 6, or a
  full 9 rows; the row height and live waveform height computed by `_fit_compare_frame()` differ on
  every launch (52 / 95 / 104 / 180 have all been seen). `pytest tests -q` went red now and then
  (`test_compare_mode_toggle_shrinks_and_restores` reporting `assert 180 <= 104`) and was green when
  run alone — a classic "different result every run".
* **How to decide**: print the real numbers from the window and the argument is over:
  `visible_rows` varies randomly between 1 / 3 / 6 / 9, `targets` looks like
  `[None, 6,7,8,9,10,11,None,None,None]` — "starting halfway through, then running out" — while
  `playlist.mode` is plainly `sequential` and `current_index` is `None`.
* **Root cause**: `Playlist.__init__` / `set_tracks()` call `_reshuffle()` **in every mode**, so in
  sequential mode `_order` is a random permutation as well. And when "playback has not started",
  `peek_next()` takes `_order[0]` as the head of the queue (`next_index()` has the same line), so:
  1. the head is **some random track** (say track 6) rather than the track 0 that will really play;
  2. counting forward linearly in sequential mode then breaks off at the end of the list → out of 12
     tracks there are only 6 rows left starting from track 6;
  3. the row count changes, so the height budget in `_fit_compare_frame()` changes with it (fewer
     rows → row height capped at 52 → all the spare height goes to the live waveform → 180).
* **The fix**:
  1. The "not started" branch of `next_index()` and `peek_next()` is unified: **only in shuffle mode**
     is `_order[0]` the head, every other mode uses track 0 (the same track
     `play_current_or_first()` would really play);
  2. A user-visible problem is fixed at the same time: in sequential mode before playback, pressing
     "Next" jumped to a random track → now it is reliably track 0;
  3. The compare-mode assertion changed from a range test ("52 ≤ height ≤ 104") to pinning
     `visible_rows == 9` and `targets[1:] == list(range(9))` first, so a wrong row count fails
     immediately instead of waiting for the height to run away.
* **Regression tests**: `test_peek_next_before_playback_in_linear_modes_starts_at_first_track`
  (20 iterations against an accidental shuffle) and the `visible_rows == 9` assertion in
  `test_next_preview.py::test_compare_mode_toggle_shrinks_and_restores`.

<a id="t26"></a>
## T26. Clicking an image paged to the next one: the delete entry and who owns the Delete key

**Symptom and requirement (in chronological order — do not read only half of it)**

1. At first the photo wall could only change images on a timer; a photo you did not want (duplicate,
   blurry, badly shot) had **no delete entry at all** — you had to browse to it in Explorer, delete it
   and press F5 to rescan;
2. An intermediate version turned a left click on the image into **pause / resume** so that "this
   one" would stay put — but users who wanted to flip quickly clicked the image and got frozen
   instead, needing another click to continue, which felt worse;
3. The settled middle version: **left click on the image = change to the next image immediately**,
   deleting got a permanent button in the bottom right corner, "🗑 Delete photo"; the `Delete` key was
   kept as a shortcut but **only when the focus is on the photo wall**.
   (The user later overturned this one as well: once "◀ Prev / Next ▶" were added to the bottom row,
   clicking the image to page only ever caused mis-clicks — see [T45](#t45).)

**How to confirm (the correct behaviour now)**

* Clicking an image changes `window.slideshow.current_path` to another image and `is_paused` stays `False`;
* Clicking "🗑 Delete photo" removes the current image from disk and the wall immediately switches to
  the next one, with the slideshow still running;
* After clicking an image, `window.slideshow.hasFocus()` is `True` and `Delete` deletes the image; when
  the focus is on a checkbox / button / the window itself, `Delete` deletes nothing (against mis-clicks).

**Root cause**

"Click the image" is a single gesture that was asked to carry three things at once (pause, page,
delete). A click is a one-shot action, so the closest meaning is **page**; pause / resume is a stateful
operation and belongs on a button with words; deletion is irreversible and must have an explicit entry
(a button) rather than a hidden key combination.

**The fix**

1. `SlideshowWidget.mousePressEvent` used to call `next_image()` on a left click (not stacking while
   `_transition` is unfinished, so ten fast clicks do not pile up ten transitions); **that jump has
   since been removed** (clicking the image does nothing, see T45) and paging only goes through
   "◀ Prev / Next ▶";
2. **Clicking the image still takes keyboard focus** (`setFocusPolicy(Qt.ClickFocus)` +
   `setFocus(Qt.MouseFocusReason)`): if focus stayed in the search box, the next `Delete` would delete
   characters in the search box — this trap must be decided by focus, never guessed from "is it paused";
3. `set_paused()` only emits `pauseChanged(bool)` when the state really changed; the main window
   updates the button text and tooltip in one place,
   `_on_slideshow_pause() -> _sync_image_controls()`, so pause / resume has exactly one entry and the
   button can never say the old thing while the state has changed;
4. **Deleting has two routes**:
   * the permanent bottom-right button "🗑 Delete photo", which works **at any time** (while the
     slideshow runs or while paused);
   * `Delete` when the focus is on the photo wall, which goes through the same `delete_current_image()`;
     when the focus is on the playlist, `Delete` still belongs to the list (delete track) —
     `PlaylistPanel.focus_is_list()` decides and `MainWindow._handle_key()` steps aside first;
5. After deleting, the wall **must not be empty**: `drop_current()` removes the path from `_images` /
   `_pool` / the caches together and immediately shows the next image (when paused it stays on the new
   one without secretly restarting the slideshow), so the user can delete several in a row; at the
   same time `config.json`'s `last_image` moves from the deleted image to the new one, so the next
   launch never tries to restore a file that no longer exists;
6. With no images on the wall the button is greyed (`QToolButton:disabled` uses `MUTED`): a button that
   does nothing on click is the quickest way to make people think the program has hung.

**Regression tests**

`tests/test_image_actions.py` (12 cases): clicking an image does nothing at all (no change, no pause —
see T45), the pause / resume button and its text stay in sync, `Delete` with focus on the wall deletes
the current image and continues with the next, `Delete` elsewhere deletes nothing, `Delete` with
focus on the list still deletes a track, "Delete photo" also works while the slideshow runs, the
button is greyed with no images, after deleting the last image the wall is empty and `last_image`
holds no deleted path, the delete receipt only appears at the top of the right half, "◀ Prev / Next ▶"
walk the history stack, and manual paging resets the slideshow timer.

<a id="t27"></a>
## T27. Song and image receipts pile up in the middle, so you cannot tell which side you just changed

**Symptom**

The top of the window had **one** red notice bar spanning the whole width. After deleting a song and
then an image, that single red line only said "deleted xxx.mp3", leaving the user to remember whether
they clicked in the list or on the photo wall; two errors at once were worse — the later one simply
overwrote the earlier one.

**Root cause**

The notice bar was one per window as a historical leftover (the early UI had only a playlist and the
photo wall came later). Deleting has two completely different targets (tracks on the left half,
images on the right half), but the message had only one exit.

**Fix**

Split it into two `NoticeBar`s, one on each side (`symmix/ui/notice.py`):

* The one at the top of the left half belongs to the music side (delete track, move file, scan,
  playback error);
* The one at the top of the right half belongs to the image side (delete image succeeded / failed);
* `MainWindow.show_notice(text, side="music"|"image")` dispatches it; older call sites default to the
  music side, so not one line of historical code had to change; `notice_bar` / `notice_text` still
  point at the left one (for compatibility).

The height budget was filled in at the same time: in `_fit_compare_frame()`, when the left notice bar
is visible its height is subtracted from the available space, otherwise the first waveform would
overlap the header in compare mode.

**Now pinned down**

`tests/test_image_actions.py::test_delete_key_deletes_the_image_on_screen` now asserts that the
delete-image receipt appears in `image_notice_bar` and does **not** occupy `notice_bar`.

<a id="t28"></a>
## T28. Deleted items are unrecoverable: deletion called `os.remove()`

**Symptom**

After pressing `Delete` in the list (or clicking "🗑 Delete photo"), the file was gone immediately and
could not be found in the Recycle Bin either — one slip of the hand and the only thing left to do was
go looking for that song again.

**Root cause**

Deletion went through `os.remove()`: that is a **physical delete** and does not pass through the
Windows Recycle Bin. Pressing Delete in Explorer is
`SHFileOperationW(FO_DELETE | FOF_ALLOWUNDO)`; the two have different semantics — while the user
assumes by default that "deleted still means I can fish it back out of the Recycle Bin".

**Fix**

Added `symmix/recycle.py`:

1. `remove_file()` first asks the Shell to **move the file into the Recycle Bin** (`FOF_ALLOWUNDO`);
   on success it returns `TRASH`; only when the Shell reports an error / the file still exists /
   the platform is not Windows does it fall back to `os.remove()` and return `DELETE`;
2. `pFrom` must be **double-NUL terminated** (`path + "\0\0"`) — with one NUL missing,
   `SHFileOperationW` reads out-of-bounds memory, which shows up as a random "invalid parameter"
   error (this trap was hit elsewhere before);
3. The wording is split by return value: "Moved to the system Recycle Bin: xxx (restorable from the
   Recycle Bin if needed)" / "Physically deleted from disk: xxx", and the same in the status line
   (`_delete_status(..., mode)`) — whether it can be restored **must** be stated plainly, never
   vaguely;
4. A failed delete still guarantees "the original file stays in place", and tells the user the
   reason honestly;
5. `SYMMIX_TRASH=0` turns the Recycle Bin off (used by automated tests: neither stuffs temp files
   into the user's real Recycle Bin nor lets the result depend on Shell behaviour).

**Now pinned down**

`tests/test_recycle.py` (6 cases): the switch follows the environment variable, moving to the
Recycle Bin returns `TRASH`, a refusing Shell falls back to a physical delete, a missing file
raises `OSError`, `_shell_trash` never throws; `tests/test_delete.py` gained one case
"the receipt says it is restorable when the Recycle Bin is available" (with a fake `_shell_trash`,
so nothing is put into the real Recycle Bin).

<a id="t29"></a>
## T29. Bilingual UI: hundreds of Chinese literals, no wish to touch each `self.tr(...)`

**Symptom**

When the Chinese / English switch was about to be added it turned out that every piece of copy in
the project is a Chinese literal written straight into the code; using Qt's `lupdate` would first
mean changing hundreds of places to `self.tr("...")` and then maintaining a pile of `.qm` binary
files, which are easy to lose in packaging too — a bigger change surface than the feature itself.

**Root cause**

Qt's standard i18n assumes "strings are markable constants in the code". But this is a legacy
project that had Chinese first and a second language later; the payoff of converting place by place
is extremely low (one mistake and a button is never translated).

**Fix**

Switched to a lookup table that **uses the Chinese original as the key**
(`symmix/ui/i18n.py` + `i18n_catalog.py`):

* `tr("播放列表")` → English `"Playlist"`; a miss returns the original unchanged (it does not crash,
  it is simply untranslated);
* `i18n.localize(widget)` walks the widget tree and swaps
  `QLabel / QAbstractButton / QMenu / QLineEdit placeholder text / QComboBox items / QTabWidget
  tabs / QWidget.windowTitle / toolTip / statusTip / QAction`, and stores **the first Chinese it
  sees** in the widget's `_zh_*` attributes — switching back relies on that, not on a reverse lookup
  of "English to Chinese" (otherwise the second switch to English would find nothing);
* sentences assembled at runtime (status line, red text notices) go through `tr()` / `trf()`
  **when they are assembled**; do not expect `localize()` to patch them afterwards (it only knows
  whole original strings);
* the language button sits at the right of the header: **one** button whose text says which
  language is now (Chinese writes "中", English writes `EN`), clicking toggles between the two
  (the old pair of side-by-side "中 / EN" buttons with the active one highlighted had the already
  lit one do nothing on click — the user pointed this out on the spot, see [T93](#t93)),
  the choice is written to `language` in
  `config.json` and applied at the end of `_apply_settings()` on startup.

Two traps to remember:

1. Inside `retranslate()`, call `localize()` **first** and then let each refresh function recompute
   its dynamic text — otherwise the track name and status line get written as "Not playing" by the
   static scan;
2. The sentences inside the notice bars are "the sentence of that moment", so they are simply
   collapsed on a language switch (`hide_now()`), so that mixed Chinese and English on one line
   does not make the user think the program broke.

**Now pinned down**

`tests/test_i18n.py` (8 cases): no empty translations in the table, `tr` returns the original on a
miss, `trf` fills placeholders, the language value is normalised, the widget tree round-trips
Chinese ↔ English (combo boxes / tabs / placeholder text all restore), switching the language in
the main window takes effect immediately (menus / checkboxes / list title / window title / status
line) and writes back to config, a new window comes back in English per config, **the delete
receipt in the English UI must not mix Chinese and English**, and **"About" must state both
"music + images enjoyed together" and "both can be deleted on demand (into the Recycle Bin)"**.

<a id="t30"></a>
## T30. “◀ Prev” bounces between two images, the button never greys out

**Symptom**

After the photo wall gained “◀ Prev / Next ▶”: one click on “Prev” really did go back, but a second
click returned to the image just left, the two images bouncing back and forth; `can_go_back` was
always true and the button was always lit.

**Root cause**

`_begin_show()` pushed "the current image" onto the history stack on every switch (which is what
going forward needs). "Paging back" went through the same function → going back also pushed the
image just left back onto the top of the stack, so the stack was never empty.

**Fix**

`_begin_show(path, pm, *, remember=True)` gained a switch: `prev_image()` passes
`remember=False`, so going back no longer pushes. The history is therefore one-way (it only records
"how we got here"), `can_go_back` turns false at the bottom and the button greys out; clicking
"Next" at that point records normally again.

Also: **manual paging resets the auto-slideshow timer** (`_elapsed = 0`) — right after paging, the
user should get a full interval and not have the next tick snatched away a second later; paused
time does not accumulate, so "paused + paging" leaves the wall sitting on the new image.

**Now pinned down**

`tests/test_image_actions.py`: `test_next_and_prev_buttons_walk_the_history` (paging both ways +
greying out), `test_manual_navigation_restarts_the_interval` (timer reset),
`test_navigation_while_paused_keeps_the_photo_frozen` (paging while paused does not advance by
itself).

<a id="t31"></a>
## T31. One press of `Delete` deletes “not the track I meant”

* **Symptom**: pressing `Delete` in the playlist, the file physically deleted was often not the row
  the user was aiming at — especially after having clicked another row or walked with the arrow
  keys; the file was already in the Recycle Bin and the user could only go fishing for it
  afterwards.
* **Evidence**: `Delete` means "delete **the currently selected item**". And the selection of
  `QListWidget` changes silently with a click, the up/down keys, or a list refresh (selection
  carries on after one row is deleted), while the screen has no strong "who is selected now"
  indicator (only a faint background stripe) — one slip and the wrong thing is deleted.
* **Root cause**: treating "selected" as "target". Selection is a browsing state, deletion is a
  destructive action; the two should not share one pointer.
* **Fix**:
  1. Each track row became **three text buttons**: `folder` / `move` / `delete`; which song is
     deleted is decided by which row you click, the target comes from the mouse position and not
     from "the current selection" (`playlist_panel.action_button_rects()` makes painting and
     hit-testing share one geometry, guaranteeing "painted there means clickable there");
  2. `delete` is tinted red and is **pulled 16px away** from `folder` / `move`: an irreversible
     action must not sit snugly beside ordinary ones;
  3. **The `Delete` key only belongs to the photo wall from then on** (it deletes an image only
     when focus is on the wall; with focus on the list / buttons nothing is deleted); the note row
     at the bottom-left was updated in step to "click the row-end 「Delete」…", and no dead shortcut
     hint remains in the interface.
* **Now pinned down**: `tests/test_delete.py` (14 cases, clicks go through real mouse
  coordinates), `test_delete_key_no_longer_deletes_tracks` (accidental-delete regression),
  `tests/test_image_actions.py::test_delete_key_in_playlist_deletes_nothing`,
  `tests/test_open_dir.py::test_three_row_buttons_are_ordered_and_delete_stands_apart`
  (spacing and order).

<a id="t32"></a>
## T32. After changing the accent colour the 10 rows overlap the playlist again (control bar stretched)

* **Symptom**: after changing the accent colour became "re-apply QSS to the whole window", the last
  waveform overlapped the playlist again at `980×600`; in a tall window such as `1280×1000` the
  "control bar" was stretched to 382px high with its buttons floating in the middle of a big blank
  area, and at the same time the playlist only showed a row and a half.
* **Evidence**: printing the `geometry()` of each item in the left column: in a 1000px-high window
  `transportBar` was 382 high (its sizeHint is only 62). Two independent problems stacked: ① the
  control bar had no size policy, so `QVBoxLayout` dumped all the extra height on it; ② the
  stylesheet was applied **after** the widgets were created, so the `sizeHint` Qt had cached was
  still the "unstyled" old value and `_fit_compare_frame()` did its arithmetic on the old value,
  coming out a dozen pixels short of the real total height.
* **Root cause**: QSS affects button padding / minimum height (the `QToolButton` row grows 13px
  in total), and `sizeHint` is lazily computed and cached; once the layout arithmetic is based on
  old sizes, the difference turns into overlap.
* **Fix**:
  1. `_build_transport_bar()` gives the control bar `QSizePolicy.Fixed` — it is one row high and
     never stretches;
  2. `MainWindow.__init__` **first** calls `_apply_theme()` (applies QSS) **then** `_build_ui()`,
     so widgets are measured against the real style from the start;
  3. `_fit_compare_frame()` takes `max(sizeHint, height)` for the header / control bar, and adds two
     fallback levels: when it does not fit, first squeeze the playlist down to `PLAYLIST_HARD_MIN`
     (64px), then the live waveform down to `VIZ_COMPARE_FLOOR` (40px) — both may be smaller, but a
     waveform is never allowed to overlap the list;
  4. `resizeEvent` computes once on the spot and then again via `QTimer.singleShot(0, ...)`:
     during `resizeEvent` the children's `height()` is still the old value, and computing only once
     leaves the height arithmetic stuck at the previous step.
* **Now pinned down**: `tests/test_next_preview.py::test_compare_mode_does_not_overlap_playlist`
  (no intersection at 980×600), `test_compare_mode_playlist_keeps_only_two_rows` (the playlist
  really shows 2 rows at 1280×1000),
  `tests/test_wave_colors.py::test_window_applies_accent_to_qss_and_list` (QSS and list stay in
  sync after a colour change).

<a id="t33"></a>
## T33. “Open folder” jumps somewhere else instead of the target folder

* **Symptom**: clicking "open folder" at the photo wall / end of a track row did pop up Explorer, but
  it stopped at "Documents" or the last folder visited, not the folder the file actually lives in
  (the user's words: "the path after the jump is wrong"). It happened every time with paths
  containing spaces (`D:\Symmix\Media\...\示例相册\...`), while short paths occasionally worked.
* **Evidence**: printing what was really handed to `subprocess.Popen` —
  `Popen(["explorer", f"/select,{path}"])` is assembled by `list2cmdline` on Windows into
  `explorer "/select,D:\a b\x.mp3"`: **the whole argument** is wrapped in quotes. Explorer's switch
  parser looks for "starts with `/select,`"; once quoted it is treated as an ordinary path, so it
  opens a default directory.
* **Root cause**: list-form `Popen` quotes each argument separately, while explorer demands
  `explorer /select,"path"` — quotes **around the path only**, the switch left outside. It does not
  follow the usual command line argument convention.
* **Fix**:
  1. `util.explorer_select_command(path)` builds **one command string** `explorer /select,"<path>"`
     and `Popen` is given a string (on Windows that goes straight to `CreateProcess` with no second
     round of quoting);
  2. The failure path was tidied up in passing: when the file is no longer on disk it returns
     `False` and **opens no window at all** (previously it fell back to
     `os.startfile(default folder)`, which looked exactly like "jumped to the wrong place").
* **Now pinned down**:
  `tests/test_open_dir.py::test_explorer_command_keeps_select_switch_outside_the_quotes`
  (`/select,` must be outside the quotes),
  `test_reveal_in_explorer_passes_one_command_string` (what goes to `Popen` must be a string),
  `test_reveal_in_explorer_refuses_a_missing_file` (a missing file opens no window).

<a id="t34"></a>
## T34. A checked checkbox is only a coloured block, the tick is invisible

* **Symptom**: after ticking "Enable the Move files button" in Settings, the box merely went from an
  outline to a solid accent-coloured square, with no tick — the user's words: "it is not a ☑️ tick
  inside the box, it is a colour fill, which is not intuitive". In the dark theme the difference
  between "dark square → bright square" is weak anyway, so a glance easily reads it as unticked.
* **Evidence**: in `theme.py`, `QCheckBox::indicator:checked` only sets `background` /
  `border-color`; once `::indicator` has been coloured by QSS, Qt stops painting the native tick.
* **Root cause**: QSS can only "fill + border + image", it **cannot draw a polyline**; and this
  project does not allow new dependencies nor ship binary icon assets, so a pure QSS solution
  cannot produce a tick.
* **Fix**: added `CheckBox(QCheckBox)` in `symmix/ui/check_box.py`: let `super().paintEvent()`
  paint the box and the text per QSS first, then use `QPainter` to add one tick inside the little
  `SE_CheckBoxIndicator` box (partially checked draws a horizontal bar, unchecked draws nothing).
  Three rules:
  1. The indicator rect is always asked from the style with
     `style().subElementRect(QStyle.SE_CheckBoxIndicator, ...)`, never computed by hand (so a QSS
     size change cannot misalign it);
  2. The tick colour `TICK_COLOR` is fixed dark — the ten accent presets are all "one grade
     lighter", so a dark tick is clear on every one of them;
  3. **Any new checkbox uses `CheckBox`**; do not use a bare `QCheckBox` again (it degrades to a
     plain colour block).
* **Now pinned down**: `tests/test_check_tick.py` (when checked, the box has both the accent fill
  and a dark tick; when unchecked there is no accent; neither the main window nor the Settings
  dialog uses a bare `QCheckBox`).

<a id="t35"></a>
## T35. Photo-wall buttons clipped to “Open fo…”, English mixes photo / photos

* **Symptom**: at `980×600` or in the English UI, the bottom-right row's `打开目录` / `Open folder`
  showed only as `打开目…` / `Open folde…`; and in English one button said `Pause photos` while
  another said `Delete photo`, inconsistent singular/plural (the user's words: "one says Photos, the
  other says Photo").
* **Evidence**: printing each button's `width()` and `sizeHint()` — in a `1100`-wide window all
  five buttons were squeezed to 87px while each needed 111\~237px. When the available width is not
  enough, `QHBoxLayout` **does not report an error**: it silently squeezes children below their
  sizeHint, and `QToolButton` then elides the text to "…".
* **Root cause**: ① the text of the five buttons (with emoji) plus `QToolButton`'s 14px font size /
  5px padding exceeded the right column (about 470\~590px); ② the English translations used phrases a
  good deal longer than the Chinese, and "photo / photos" needed unifying as well.
* **Fix**:
  1. The bottom row got its own style (QSS `QToolButton#slideFooter`: 12px, padding 3px 8px), the
     `📁 ⏸ 🗑` emoji were dropped (each ate another 20px, and they did not match the flat dark theme
     either), with details left to tooltips;
  2. `MainWindow._fit_slide_footer()` raises the right column's **minimum width** to "sum of the
     five buttons' sizeHints + gaps" (capped at 760px against extreme fonts), so the layout has no
     room to squeeze any more; `retranslate()` recalculates once after a language change;
  3. English unified as `◀ Prev` / `Next ▶` / `Open folder` / `Pause`·`Resume` / `Delete photo`
     (`Pause photos` became `Pause`, so photo / photo**s** never sit side by side; the counter
     row's `66526 photos` is a quantity and stays plural);
  4. Chinese keeps the verb-object `打开目录` — `目录` on its own is a noun, and next to 「移动」
     「删除」 it does not say "what a click does".
* **Now pinned down**: `tests/test_open_dir.py::test_slide_footer_buttons_keep_their_full_text`
  (in both languages the minimum width follows the buttons' total width, and each button's actual
  width ≥ its sizeHint).

<a id="t36"></a>
## T36. The row-end button only says “folder”, and its wording was not updated with it

* **Symptom**: the photo wall's bottom button was already called 「打开目录」, but the **first
  button at the right end of each playlist row** was still a bare 「目录」, and the hint row at the
  bottom-left still read 「点行尾「目录」打开所在目录」 (the user's words: "Figure 1: the '目录'
  problem is still not solved; neither the button label nor the wording was fixed").
  After narrowing the column you would also see the text cut in half (the button width was
  hard-coded at 38px = two Chinese characters at the time).
* **Evidence**: `ACTION_TEXTS = {"dir": "目录", ...}` + `ACTION_BUTTON_W = 38`; in
  `action_button_rects()` the three buttons share one constant width, so the longer the text the
  more of it is clipped. `tests/test_ui_labels.py` only asserted `"目录" in hint` back then, so it
  stayed green.
* **Root cause**: ① copy level: the noun 「目录」 does not say "what a click does", and next to
  「移动」 「删除」 it is also a different part of speech — the photo wall's one had long been
  changed to the verb-object 「打开目录」, only this row-end one was missed; ② geometry level: the
  three buttons shared a hard-coded 38px width, which cannot hold four Chinese characters nor the
  English "Open folder", so changing the copy had to change the width at the same time.
* **Fix**:
  1. `ACTION_TEXTS["dir"] = "打开目录"`, English goes through the table
     `"打开目录": "Open folder"` (the same translation as the photo wall's button; both places
     must use one wording);
  2. Widths are now **measured from the font**: `action_font()` (8pt, shared by painting and
     measuring) + `action_button_widths()`
     (`QFontMetrics.horizontalAdvance(tr(text)) + ACTION_TEXT_PAD`, never below `ACTION_BUTTON_W`);
     `action_button_rects()` / `action_buttons_width()` / the delegate painting / hit-testing all
     consume the same `widths` — otherwise it is "visible but not clickable";
  3. The bottom-left hint row was updated to 「点行尾「打开目录」在资源管理器里找到这一首」, so
     the hint never points at a button that does not exist;
  4. `action_button_widths()` falls back to the minimum width in pure-logic tests without a
     `QApplication` (`QFontMetrics` takes the process down when no app exists, `rc=0xC0000409`).
* **Now pinned down**:
  `tests/test_open_dir.py::test_row_dir_button_says_open_folder_in_both_languages`
  (in both languages the button text is verb-object, the width fits its own text, and the hint row
  names the button the same way).

<a id="t37"></a>
## T37. Light theme: hover stripes are still white, a black frame around the photo wall

* **Symptom** (the user's words: "the interface needs a dark and a light set; dark must not move
  one pixel"): after switching to the light theme the general look was right, but scattered places
  still carried dark-era colours — the "white light" of a list row's hover over a white background
  looked like a smudge; the photo fitted to the window kept a ring of **dark** around it (the dark
  theme's letterbox colour baked into the QPixmap); the live waveform's background gradient did not
  change with the theme (a smudgy block); waveforms in the light theme were so pale they were
  almost invisible; the volume slider's white dot sitting on a light grey groove simply vanished.
* **Evidence**:
  1. Searching `symmix/` for `rgba(255, 255, 255` / `QColor(255, 255, 255` / hard-coded
     `#xxxxxx`: every hand-written overlay colour in custom painting was a dark-era assumption
     ("the background is dark, so overlay white");
  2. Photo wall: after a theme switch `_cur` / `_next` did not change → the `_cache` key is only
     path and size, while `_compose()` **painted** the letterbox colour into the QPixmap, so just
     calling `update()` never recomposites;
  3. Live waveform: `VizWidget`'s background gradient is cached and the key had no theme → the old
     gradient stayed in use.
* **Root cause**: the theme was designed as one set originally, with colours scattered in three
  places: `theme.py` (QSS / module-level constants), hand-written overlay colours in custom-painted
  widgets, and **base colours painted into pixel caches**. The first two follow the switch; the
  third is "the cache remembered the conclusion" and must be invalidated explicitly.
* **Fix**:
  1. `theme.PALETTES` split into dark / light, and module-level
     `BG / TEXT / MUTED / LINE / VIZ_TOP / VIZ_BOTTOM / IMAGE_BG ...` are rewritten in place by
     `theme.set_mode()` — custom-painted widgets read the new theme's colours on their next
     `paint` and need not track "what theme it is now" themselves;
  2. Overlay colours in custom painting unified as `_c(theme.LINE, alpha)` (LINE is white in dark
     and near-black in light); no more hard-coded white; the playlist's hover stripe likewise
     (`_tint(theme.LINE, ...)`);
  3. `VizWidget`'s background cache key includes `theme.mode()`;
     `SlideshowWidget.refresh_theme()` **clears `_cache` and recomposites** `_cur` / `_next` (the
     photo did not change, the letterbox colour did);
  4. In the light theme waveform colours are darkened by `theme.wave_preset(name, MODE_LIGHT)` to
     ≥ 3:1 contrast against white (the WCAG graphics threshold; `ensure_contrast()` keeps the hue
     and tries one grade at a time), so every preset the user picks stays legible — this is a
     **contract**, not "looks about right";
  5. The light QSS slider dot cannot be white (a white dot on a light groove / white panel equals
     invisible), so it became dark slate grey.
* **Now pinned down**: `tests/test_theme_mode.py` (12 cases) — both palettes have exactly the same
  keys, the dark colour values are byte-for-byte identical to before the change ("do not move one
  pixel of dark"), light really is light background with dark text, `normalize_mode()` fallback, all
  twelve presets are ≥3:1 in both themes with the hue unchanged, a wrong preset name falls back to
  eye-care green, the two QSS sets leave no colour numbers behind in each other, `set_mode` really
  rewrites the module-level colours, the config default is dark, theme names are bilingual, the
  Settings dialog reads / writes the value, and the main window switches to light and back to dark.

<a id="t38"></a>
## T38. Rotation: rotated portrait cropped to a strip, same image tilted again, button row widens the window

* **Symptom** (the user's requirement: "add rotation, 90 degrees each time, both directions, and it
  only applies to the current image. After changing the image it goes back to normal display"):
  when it actually came to implementing it, it broke like this —
  1. after rotating a landscape image by 90°, only a strip in the middle was left on screen (both
     sides of the photo were cut off);
  2. rotate 90° → next image → "◀ Prev" back to the image just left, and it was still tilted (the
     angle "came back to life");
  3. squeezing "↺ counter-clockwise / ↻ clockwise" straight into the bottom row made that row need
     634px in English while the right column of a 1200px window is only 579px → buttons were
     squeezed narrow again (T35 relapsed), and the right column's minimum width was raised to
     634px, breaking `setMinimumSize(980, 600)`.
* **Evidence**:
  1. A quick calculation shows it: `_load_scaled()` first scaled to "just fits" in the **original
     orientation**, and rotating 90° afterwards overflowed the window, so
     `_compose()`'s `fw = min(pm.width(), w)` cropped it back to window size — exactly the left and
     right ends;
  2. If the angle is recorded by "path" only (`_rotation_path == _cur_path` applies it), going back
     to the same image makes the two paths equal and the old angle returns at once;
  3. Measuring `sizeHint` with a real font (the offscreen environment has no font, so the
     measurement is inflated; `QFontDatabase.addApplicationFont()` must first load msyh.ttc /
     segoeui.ttf): `◀ Prev|Next ▶|↺ Rotate left|↻ Rotate right|Open folder|Pause|Delete photo`
     = 634px.
* **Root cause**: the three are the same oversight in essence — treating "rotation" as a draw
  transform that can be layered on afterwards, forgetting that it changes the **occupied size** and
  that it is only "a temporary view of this one image", not an image attribute.
* **Fix**:
  1. Rotation happens **before** scaling: `_load_scaled(path, rotation)` first uses
     `_rotated_size()` to swap the source width and height (for 90 / 270 degrees), computes the
     scale against "the size after rotation", converts the requested size back to the original
     orientation for `QImageReader.setScaledSize()`, and finally
     `QImage.transformed(rotate(90))`; `_rotated_size()` is self-inverse (swap over, swap back), so
     both directions share one piece of code;
  2. The angle lives in `SlideshowWidget`'s memory (`_rotation` + `_rotation_path`), **never
     written to a file or to config**; every place that really changes `_cur_path` (`_show_first` /
     `drop_current` / `_begin_show` / `_on_tick` transition complete / `set_images`) calls
     `_reset_rotation()` uniformly — even "going back to the same image" counts as a new image; the
     requirement's words are literally "after changing the image it goes back to normal display";
  3. `_pixmap()`'s cache key includes the angle, and `resizeEvent` / `set_fit` / `refresh_theme` go
     through `_apply_current_rotation()` (missing the angle means that as soon as the user resizes
     the window, the rotated image snaps back);
  4. The two buttons got their own row (`rotate_row`), and `_fit_slide_footer()` computes the
     minimum width as "compute each of the two rows, take the larger" — computing all seven
     together would add a needless 150\~200px and push the 980px minimum window wider.
* **Now pinned down**: `tests/test_image_rotate.py` (10 cases) — both directions rotate 90°, a full
  turn returns to the original, a landscape image becomes portrait after rotating without being
  cropped, file size / modification time / content are entirely unchanged, the next image and
  "◀ Prev" going back to the same image are both upright, the image shown after a delete is upright
  too, the buttons grey out with a fallback hint when there are no images, rotation is refused
  during a transition (the hint says "switching" rather than "no images"), the two buttons are
  bilingual; `tests/ui_smoke.py` saves one more `06b_rotate.png` (a portrait image rotated 90° plus
  the two-row buttons).

<a id="t39"></a>
## T39. The filename black band covers the photo, rotate buttons are not after Next, no dark/light switch

* **Symptom** (three pieces of feedback from the user, with a screenshot):
  1. the black band at the bottom of the photo wall showing the full path and "random 66523" sat
     **on top of the photo** — the bottom edge of a portrait image / a bright photo was covered by a
     strip — what the user wants is "image display and text display kept separate";
  2. "↺ counter-clockwise / ↻ clockwise" occupied a row of its own **above** the paging buttons,
     and the user asked for them to be "moved down, placed after the next button";
  3. "the interface should support switching between dark and light; the feature is not done yet".
* **Evidence**:
  1. `SlideshowWidget._paint_caption()` in `paintEvent` first laid a 78px-high
     `QLinearGradient(0,0,0,165)` black fade down and then drew white text on it — the bottom of the
     photo being darkened by that translucent black is inevitable (in a solid-colour screenshot the
     bottom pixels are visibly darker);
  2. `rotate_row` was the row **added first** in `right_layout`, so it naturally sat above
     `slide_row`;
  3. the theme feature had actually long been in Settings under "Playback & display → UI theme"
     (`ui_theme` / `theme.PALETTES`), it worked and persisted, but **the header had no entry at
     all** — hidden inside a secondary tab; what the user cannot find might as well not exist.
* **Root cause**: ① treating the caption as "subtitles overlaid on the picture" (a video player
  habit), while this is a **photo wall** and what the user wants to see is the whole photo;
  ② the buttons were arranged by "which row is more roomy", not by the user's order of operations;
  ③ a feature was built but given an invisible path — discoverability matters as much as the
  feature.
* **Fix**:
  1. Added `slideshow.SlideCaption`: a separate 20px self-painted widget row, full path on the left
     (`ElideMiddle`, full text in the tooltip) and "random N" on the right; placed **below**
     `SlideshowWidget`. Its colour comes from `theme.MUTED` (painted on the theme background), so
     in the light theme it is automatically dark grey and the old compromise of "white text always
     on a black band" is gone; `_paint_caption()` was deleted entirely;
  2. The content is pushed in by `MainWindow._sync_slide_caption()` in `_on_poll()` after comparing
     the `(path, count, paused)` signature (no repaint when unchanged), and `retranslate()` pushes
     once more with `force=True`; the count also went into `image_sig`, so deleting an image /
     rescanning does not leave the old number on screen;
  3. The buttons were rearranged into two rows: row 1
     `◀ Prev / Next ▶ / ↺ CCW / ↻ CW` (`_nav_buttons`), row 2
     `Open folder / Pause·Resume …… Delete photo` (`_action_buttons`). Why not seven in one row:
     Chinese 602px, English 630px, while the right column of a 1200 window is only 579px and of the
     980 minimum window only 469px — `QHBoxLayout` would squeeze them silently (T35 relapse).
     `_fit_slide_footer()` was changed to compute the two rows of `_slide_footer_rows` separately
     and take the larger;
  4. The header gained a checkable "Light" button (English `Light`, **checked = it is light now**),
     `toggle_theme()` → `_apply_theme()`: re-apply QSS to the whole window + invalidate the caches
     baked into pixels + write `ui_theme` in `config.json` + one line in the status bar. It **shares
     the same path** as the combo box in Settings and does not duplicate a shortcut that only
     changes QSS.
* **Now pinned down**: `tests/test_image_caption.py` (5 cases) — the caption row is a separate
  widget geometrically below the image, the bottom pixels of a solid-colour photo are not darkened
  after being fitted with `cover` (the black band is really gone), it shows the full path +
  "random N", it follows image changes / pause, and the two rotate buttons sit right after "Next"
  and above the second button row; `tests/test_theme_toggle.py` (3 cases) — the button state
  follows the theme, clicking really swaps the module colour values and the whole-window QSS, it is
  written into `config.json`, and it is bilingual; the "buttons are not squeezed" case in
  `tests/test_open_dir.py` now computes by two rows.

<a id="t40"></a>
## T40. Tests get slower and slower, one `setStyleSheet()` takes 77 seconds

* **Symptom**: the test suite itself reported no errors, but **the total time kept climbing** (3
  minutes → over ten minutes), and `--durations` showed `test_window_applies_light_theme` alone at
  77s and `test_window_applies_accent_to_qss_and_list` at 45s — while running that one file on its
  own took 0.03s.
* **Evidence**: the slow ones are all cases that **swap the whole QSS** (`app.setStyleSheet(...)`
  makes **every** widget in the process re-polish). In other words, the number of live widgets in
  the process only grows: every case that opens a main window adds to it, and what it adds carries
  33ms / 100ms timers.
* **Root cause**: `MainWindow.__init__` has `app.installEventFilter(self)` (so that Space / arrow
  keys are received even without focus), and `QApplication` holds a **strong reference** to an
  installed filter; `close()` on a window only hides it, with no `removeEventFilter`, so this
  MainWindow with its whole widget tree and every timer **is never collected**.
* **Fix**: `app.removeEventFilter(self)` in `closeEvent` — on close the hook is taken off, and once
  the Python-side reference is gone, the whole tree is destroyed. Measured:
  `test_window_applies_light_theme` 77s → 0.03s, and the whole suite of 244+8 cases went from
  "ten minutes and still not finished" to **86 seconds, all green**.
* **Now pinned down**: `tests/test_theme_mode.py::test_window_applies_light_theme` and all the
  `setStyleSheet` cases in this file were the ones affected; the fact that they now run fast is
  proof that no live windows are left behind.

<a id="t41"></a>
## T41. Packaged exe does nothing on double-click (blocked) / settings never save

* **Symptom A (double-click does nothing)**: double-clicking `dist\Symmix.exe` did **nothing at all**
  (no window, no black console, and no process in Task Manager). Starting it from PowerShell
  reported 「**应用程序控制策略已阻止此文件。**」 straight away. Even PyInstaller's own
  `pyi-archive_viewer.exe` would not run — while `python.exe` and `Symmix.bat` were perfectly fine.
* **Evidence**:
  ```powershell
  # 1 = Smart App Control is in "enforced" mode (on by default on a fresh Win11)
  Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CI\Policy' -Name VerifiedAndReputablePolicyState
  ```
  Then try any small **unsigned** exe on its own (such as `pyi-archive_viewer.exe`): blocked the same
  way → the policy blocked it, not our program breaking.
* **Root cause**: Windows 11 "Smart App Control" looks only at **signatures and cloud reputation**;
  a PyInstaller exe has no digital signature and not enough usage volume, so it is judged "unfamiliar
  and unsigned" and refused outright. It is the same policy described by `_FIX_HINT` in `main.py`
  (which catches numpy's `.pyd`). It makes no distinction between a package you built yourself and
  one someone handed you.
* **Fix** (user side, any one):
  1. Turn Smart App Control off: Windows Security → App & browser control → Smart App Control →
     Off (Microsoft's design: once off it **cannot be turned back on** without reinstalling the
     system; acceptable on a personal machine);
  2. Keep running from source: `Symmix.bat` / `python main.py` (the official Python interpreter is
     signed and unaffected);
  3. Distinguish "Windows protected your PC" (SmartScreen, just a yellow prompt) from this one: the
     former is solved by "More info → Run anyway", the latter is a **hard block** with no "Run
     anyway" button.
* **Symptom B (settings never save)**: the exe worked fine, but every restart put the folder list /
  volume / theme back to defaults; `config.json` was **nowhere** in the program folder, and could be
  found in `%TEMP%\_MEIxxxx\` instead.
* **Root cause**: `config.APP_DIR` was derived from `__file__` two levels up. A one-file exe unpacks
  itself into `%TEMP%\_MEIxxxx` before running, so `__file__` pointed at that temp folder — a fresh
  folder on every launch, deleted on exit.
* **Fix**: changed to `config.app_dir()`: when `sys.frozen` is true it returns **the folder
  containing `sys.executable`** (= next to the exe, portable), otherwise the project root as before.
  Also, do not put the exe in a non-writable folder such as `C:\Program Files\`, otherwise
  `config.save()` fails (the failure path does not damage the old config, but of course settings do
  not get saved either).
* **Symptom C (slow start / two processes)**: after double-clicking it takes 1\~3 seconds before a
  window appears, and Task Manager shows a parent and a child `Symmix.exe` at once, both gone after
  exit.
* **Root cause / fix**: normal one-file behaviour (the parent unpacks and starts the child). For an
  "instant open", change `EXE(...)` in `symmix.spec` to onedir (drop the one-file merging besides
  `a.binaries, a.datas`, use `COLLECT`) — at the cost of the release artefact going from one file to
  one folder.
* **Now pinned down**: `tests/test_core.py::test_app_dir_points_at_the_exe_when_frozen` /
  `..._source_mode` pin the two branches; `main.py --selftest` gives a one-click self-check after
  packaging; README "Build a Python-free exe" and AGENTS invariants 24 / 25 state how releases are
  handed out.

<a id="t42"></a>
## T42. Photo-wall bottom buttons split into two rows even in a wide window

* **Symptom**: widening the window (the right column clearly has room), "◀ Prev / Next ▶ / ↺ CCW /
  ↻ CW" still occupied one row and "Open folder / Pause photos / Delete photo" a second — with a
  large blank space, looking like a layout bug.
* **Evidence**: shrinking to 980 wide and enlarging back, the row count **did not follow the width
  at all**; the two `QHBoxLayout`s `_nav_row` / `_action_row` were hard-coded as two rows.
* **Root cause**: to fix T35 (seven buttons squeezed into one row get silently narrowed by
  `QHBoxLayout` and text clipped to "Open fold…"), they were **unconditionally** split into 4 + 3
  rows at the time. A narrow window really needs two rows, a wide window does not — the layout
  should be decided by the available width, not hard-coded.
* **Fix**: added the `SlideFooterBar` widget in `MainWindow`, choosing between two based on its own
  width: `single_width()` (seven sizeHints + gaps + the 10px separator before delete) ≤ current
  width → one row, otherwise → two rows; `resizeEvent` re-evaluates, and buttons are moved only
  when **the arrangement really changed**. Two traps:
  1. Its `minimumSizeHint()` must report 0 horizontally, otherwise once widened the minimum width is
     pushed up to the one-row width and the window can never shrink back (the layout does not allow
     less than the minimum, so re-arranging never gets a turn). The real lower bound is still
     computed for the photo wall by `_fit_slide_footer()` from **two rows** (do not push the 980
     window wider);
  2. After a language change the button text lengths change and so does the threshold —
     `_fit_slide_footer()` must call `refresh()` at the end rather than wait for `resizeEvent`.
* **Now pinned down**:
  `tests/test_image_caption.py::test_rotate_buttons_follow_the_next_button` (two rows at 980 / one
  row at 1900, and in both arrangements "CCW, CW" must immediately follow "Next"),
  `tests/test_open_dir.py::test_slide_footer_buttons_keep_their_full_text` (the minimum width is
  still computed from two rows).

<a id="t43"></a>
## T43. English UI shows “可播放photo 5 个”, Settings still says “1 秒”, disabled buttons look clickable

* **Symptom A (half Chinese, half English)**: after adding an image / music folder in the EN UI, the
  dialog read 「可播放photo 5 个。」「可播放music 2 个。」
* **Root cause**: `QMessageBox` used `scanner.ScanResult.message(kind)` — a Chinese sentence
  assembled in the **domain layer**; the caller had only swapped `kind` for `tr("图片")`
  (= `photo`), while the sentence shell stayed Chinese.
* **Fix**: the domain layer stays pure Chinese (`tests/test_core.py` still uses it), and the UI
  layer gained `settings_dialog.scan_message()`: the sentence template goes through the table's
  `trf()`, and the extension summary is reassembled too (English must not contain the Chinese
  enumeration comma 「、」 or 「等 N 种」).
* **Symptom B (unit not translated)**: in the EN UI, Settings → Images → switch interval still
  showed 「8 秒」.
* **Root cause**: the **suffix of `QDoubleSpinBox.setSuffix(" 秒")` is not in `text()`**, and
  `i18n.localize()` only translated QLabels / buttons / combo items / placeholders — it never
  touched it.
* **Fix**: `localize()` gained a `QAbstractSpinBox` branch that stores the suffix in `_zh_suffix`
  and runs it through `tr()` (the table already had `" 秒": " s"`).
* **Symptom C (disabled buttons look clickable)**: when "Fix mojibake tags" found nothing to fix,
  `isEnabled()` of "Select all / Select none / Start fixing / Revert / Export" was already `False`,
  but they **looked almost identical to enabled buttons** — the user thought clicking did nothing
  because the program had hung.
* **Root cause**: `theme._QSS` only had `QToolButton:disabled`, not `QPushButton:disabled` — in the
  dark theme Qt's default painting shows almost no difference.
* **Fix**: both themes gained `QPushButton:disabled` / `:disabled:hover` / `#accent:disabled`
  (sunken background + `MUTED` grey text, hover must not tint it back).
* **Now pinned down**: five cases in `tests/test_ui_polish.py` (the English scan result contains no
  CJK, the Chinese matches the domain layer word for word, 「 秒」 follows the language, both themes
  have a disabled style, and when there is nothing to fix only "Close" is clickable).

<a id="t44"></a>
## T44. Closing the window during the startup scan exits with `0xC0000409`

* **Symptom**: with tens of thousands of files in the library, double-clicking the icon and hitting
  close a second or two later — the program did not exit normally: the console (or Event Viewer)
  printed `QThread: Destroyed while thread '' is still running` and the process vanished with
  `0xC0000409`. What the user saw was "crashed right after opening", and the last track / window
  size in config were not saved either (sometimes even `cache.json` was still old).
* **Evidence**: `0xC0000409` is `STATUS_STACK_BUFFER_OVERRUN` (on Windows, the exit code of
  `abort()`), not a Python exception, so `try/except` cannot catch it; that log line
  `QThread: Destroyed while thread ... is still running` is printed by Qt itself before destruction.
* **Root cause**: `closeEvent` only did `self._scan_thread.wait(2000)`. Scanning 30,000 tracks takes
  tens of seconds, 2 seconds is not enough, and the function returns normally; then when the
  interpreter exits it destroys that `QThread` object which is **still inside `run()`**, and Qt's
  handling is `qFatal` → `abort()`. Likewise, `settings_dialog.DirScanThread` and `tagfix_dialog`'s
  scan / write / revert threads may all still be running at close (a modal window blocks the mouse,
  not Ctrl+C / closing from the taskbar).
* **Fix** (three layers; missing one lets it relapse on another machine):
  1. **Interruptible**: `scanner._walk_files` checks the `cancel()` callback on entering each
     directory, `scanner.scan_many` on each root folder, `library.build_tracks` every 20 tracks,
     `tagfix.scan_paths` / `apply_items` / `revert_items` on each file; the thread side passes
     `self.isInterruptionRequested`. `ScanResult.cancelled` marks a partial result — a caller that
     sees it must **discard** it (`LibraryScan.run` simply `return`s without `emit done`).
  2. **One registry + bounded waiting**: added `symmix/ui/threads.py`; every background `QThread`
     calls `track(self)` in `__init__`; `closeEvent` calls `wait_all(1500)` (first
     `requestInterruption()`, then wait against a **total budget**, not 1.5 seconds per thread).
  3. **Hard exit as a backstop**: when `wait_all` times out (a network drive stuck in one
     `os.scandir`, a third-party library ignoring interruption), `main()` calls `os._exit(code)`
     directly after `app.exec()` returns, bypassing Qt's destructors. This is safe because config /
     `cache.json` have long been written atomically in `closeEvent`, and scanning is **read-only**.
* **Another trap (almost missed)**: the "clean up cache entries for vanished files" block at the end
  of `build_tracks` uses a `seen` set; when interrupted `seen` holds only the first 20 tracks —
  running it as usual would treat thousands of tracks not reached yet as "gone from disk" and wipe
  them out of `cache.json`, forcing a full tag re-read on the next start. So when cancelled it must
  **skip the cleanup and skip `save()`**.
* **Now pinned down**: nine cases in `tests/test_shutdown_threads.py` (interruptible between
  directories / between roots / in the tag loop, cache neither cleaned nor written when cancelled,
  normal path still cleans, `wait_all` honestly returns False on timeout, `exit_hard` really calls
  `os._exit`, and after `window.close()` during a scan `ui_threads.running() == []` with close time
  < 1.4s).

<a id="t45"></a>
## T45. Left-clicking the image no longer pages (clicking should do nothing)

* **Requirement**: the user's words — 「点到图片上，现在是点击下一个作品下一个图片，因为下面已经加了
  next 按钮了，我觉得这个功能就可以取消了。就图片点就点，没有任何反应就行了」. In other words,
  click-to-page is a **negative** on feel: when trying to look closely, a shaky hand (or a stray
  click) flips the picture away and you have to press 「◀ 上一张」 to come back.
* **Evidence**: the bottom already has a whole row of explicit buttons
  (`◀ Prev` / `Next ▶` / `↺` / `↻` / `Open folder` / `Pause photos` / `Delete photo`). Paging is an
  "operation with a button"; binding it again to a "click anywhere triggers" gesture turns the
  whole picture into one giant page-flip key — while the picture itself says nothing about being a
  button.
* **Root cause**: in `SlideshowWidget.mousePressEvent` left click = `next_image()` (the T26
  resolution). The reason then was only "clicking the image is a one-shot action, paging is closest
  to its meaning" — but that was a trade-off from **before the paging buttons existed**; once the
  buttons were filled in, the reason no longer held.
* **Fix**:
  1. `mousePressEvent` keeps only `setFocus(Qt.MouseFocusReason)` + `event.accept()`, and
     `next_image()` is deleted;
  2. `setCursor(Qt.PointingHandCursor)` is removed: the cursor must honestly say "clicking here
     does nothing"; leaving a hand lies to the user that "this is clickable". At the same time
     `__init__` **explicitly** calls `self.setCursor(Qt.ArrowCursor)` — not relying on "the default
     is an arrow", so that a parent changing the cursor or a hand accidentally added back is caught
     by `test_photo_does_not_show_a_hand_cursor`;
  3. **Buttons whose name already says what they do get no tooltip at all** (second piece of user
     feedback: "those tooltips for buttons where the name says what it does can go; they pop up now
     and then and get in the way"): `◀ Prev` / `Next ▶` / `Open folder` / `Pause photos` / the
     transport row's `⏮ ⏭ ⏹` drop their tooltips, and the photo wall's own multi-line operation
     guide is deleted too (it was the last "mouse stops and it covers the photo" tooltip). Only
     three "the shape does not tell the consequence" tooltips remain: rotate (applies to the
     current image only, restored on image change), delete (moved to the Recycle Bin, restorable),
     and the play button's "Space" shortcut;
  4. The deleted tooltip copy is cleared out of the English catalogue `i18n_catalog` at the same
     time, leaving no dead entries;
  5. **This focus side effect must stay**: with focus on the wall, `Delete` deletes the image in
     front of you; with focus left in the search box, that `Delete` would delete text in the search
     box (invariant 15).
  6. **The caption row's tooltip goes as well**: `SlideCaption.set_caption()` used to set
     `setToolTip(path)`, with the reason long in a comment — "after the middle is elided, the full
     text can still be read in the tooltip". But the path is already drawn on the whole row (see
     screenshots: the caption row's text and the popped box are identical), so hovering only covers
     the photo once more and needs an Esc to close. Now it **paints only, never pops**; the test
     asserts `toolTip() == ""` so nobody adds it back from the old code.
* **Now pinned down**: `tests/test_image_actions.py::test_click_on_the_photo_does_nothing` (one
  click, then four more: the image never changes, does not pause, the image list is unchanged, and
  auto-slideshow carries on), `test_click_while_paused_keeps_the_same_photo` (clicking while paused
  changes nothing, pause state and button text unchanged), `test_photo_does_not_show_a_hand_cursor`
  (both the photo wall and the caption row use the plain arrow cursor),
  `test_delete_key_after_clicking_image_removes_it` (clicking still grabs keyboard focus and
  `Delete` still deletes the image in front of you). In `test_image_rotate.py` paging now goes
  through the "Next ▶" button; `test_image_caption.py` asserts the caption row no longer pops a
  tooltip; `test_ui_labels.py::test_self_explanatory_buttons_have_no_tooltip` pins those seven
  buttons and the whole photo wall to `toolTip() == ""` (while checking in reverse that the two
  tooltips for rotate / delete are still there).

<a id="t46"></a>
## T46. The hint row and the status line repeat text already written elsewhere

* **Requirement** (two pieces of feedback from the user, with screenshots):
  ① the tooltip 「点行尾『打开目录』…」 can be deleted because the text is already written there;
  ② the bottom-left 「正在播放 月亮妈妈」 can go, because the top-left already shows the name of
  that audio file.
* **Evidence**:
  * the hint row under the playlist already shows the same content permanently; a box popping up
    with **word-for-word identical** text on hover just covers the list above once more and needs an
    Esc — the same flaw as the photo wall's caption row in T45;
  * the window header at the top-left always shows "track name + full path"; the bottom-left status
    line then wrote 「正在播放 月亮妈妈」 again: the same sentence twice on one screen, and that row
    also competes with delete / scan / move receipts for the same slot — the user wanting to confirm
    "was the file really deleted" first has to hunt for that sentence in this row.
* **Root cause**:
  * `self._hint.setToolTip(text)` in `PlaylistPanel._update_hint()`. The original reason was "the
    hint row is only one line, a narrow window elides the middle, the full text can still be read
    in a tooltip" (a by-product of T36); but the hint row's text is **already drawn on the row**,
    the tooltip was just a second copy of the same sentence.
  * `MainWindow._refresh_status()` translated the playback state into a sentence and wrote it into
    `status_label` (loading / paused / playing / stopped), writing it again on every state change.
* **Fix**:
  1. `_hint.setToolTip("")`: the hint row **paints only, never pops**; when the width is not enough
     it still elides the middle (wrapping would throw off compare mode's height budget) and the
     full text stays in `_hint_full` for relayout and tests;
  2. `_refresh_status()` became `_set_auto_status("")`: the status line **only carries temporary
     receipts** (scan progress, delete / move / open folder, errors, play mode, theme switch…), said
     and then cleared. Play / stop is clear from the play button's ▶ ⏸ and the track name lives in
     the top-left header; the semantics of `_status_auto` are unchanged — clearing itself counts as
     an "automatic state", so receipts still get written and are not stolen by playback state
     (invariant 6);
  3. `准备就绪` / `正在载入 {title}…` / `已暂停 {title}` / `正在播放 {title}` / `已停止 {title}` in
     the catalogue became dead entries nobody used and were deleted together
     (`ui/i18n_catalog.py`);
  4. The stored "sentence of that moment" is not translated: on a language switch the status line is
     either empty or an unexpired receipt.
* **Now pinned down**: `tests/test_ui_labels.py::test_playlist_has_no_duplicate_tooltip` (both the
  list and the hint row have an empty `toolTip()`, while checking in reverse that 「打开目录 /
  删除 / 目标目录」 are still in `_hint_full`), `test_status_bar_does_not_repeat_the_track_name`
  (the status line is empty while playing, the track name is still in the top-left header, and a
  temporary receipt can be written and clears when due); three assertions in `tests/test_move.py`,
  `tests/test_delete.py` and `tests/test_i18n.py` ("the status line becomes Now playing X / the
  tooltip contains the target folder / the status line in the English UI is Ready") were changed in
  step to the new wording.

<a id="t47"></a>
## T47. UI is back in Chinese but the three top menus still read File / Playback / Help

* **Symptom**: after clicking 「中」 at the top-right, the buttons, playlist and status line went back
  to Chinese, but the three menu bar entries stayed `File` / `Playback` / `Help` and would not come
  back however often you switched (user's own screenshot).
* **Evidence**: `i18n.language() == "zh"` and every other widget was Chinese, while
  `win.menuBar().actions()[i].text()` was still English — so it was not "the UI did not refresh",
  it was that **the original text** of these three titles had been recorded as English.
* **Root cause**: a menu title has two copies (`QMenu.title()` and the text of the action on the
  menu bar), while `i18n.localize()` remembers the Chinese original in the widget property
  `_zh_title`. If even once (for example, on the first `localize()` the menu's title was already
  English) English gets stored in `_zh_title` as the "original", then switching to Chinese becomes
  `tr("File")` — not found in the table, returned in English, so it is **forever** stuck in English;
  the rest of the widget tree is fine because it recorded Chinese originals.
* **Fix**: the Chinese originals are no longer "read back" from the widget, they are **stored
  separately when the menu is built** (`MainWindow._menu_sources`: `[(QMenu, "文件"), ...]`). In
  `retranslate()`, right after `localize()`, `_retranslate_menu()` looks up `tr(Chinese original)`
  in the table and rewrites both copies `QMenu.setTitle()` and `menuAction().setText()` — so it is
  repaired even if `_zh_title` was written dirty; a new top-level menu must go through `_add_menu()`
  to be registered.
* **Regression test**: `tests/test_i18n.py::test_menu_bar_titles_always_come_from_the_chinese_originals`
  (Chinese → English → Chinese, with `_zh_title` deliberately written as `"File"` before switching
  back, requiring the three titles to still become 「文件 / 播放 / 帮助」).

<a id="t48"></a>
## T48. Empty list but “Revert” is clickable, some buttons have tooltips and some do not, receipts pop up bottom-left

One round of interface noise cleanup; the four items share one root: **actions and what is visible on
screen do not match**.

### ① "Revert all" was clickable even with an empty list (mojibake repair window)

* **Symptom**: there was nothing to fix in the main UI and the window's list had not one row, yet
  "Revert all" was lit; clicking it rummaged through **historical backups** in `tagfix_backup/` and
  silently restored files fixed last time (or weeks ago) — files the user cannot see in this window
  at all and does not know whether they were renamed / moved / deleted (the user's words:
  "invisible and unpredictable to the customer").
* **Evidence**: `btn_revert_all`'s enable condition in `_refresh_buttons()` was
  `backups > 0 or has fixed/warned` — as long as the backup folder still held files the button was
  lit, regardless of "does the list in front of me have anything reversible".
* **Fix**:
  1. Narrowed the enable condition to **only entries fixed in this window whose state is still
     fixed / warned**;
  2. Deleted `tagfix.revert_all_backups()` (that function was "silently batch-restore by
     index.json", and it also swallowed every exception from `_restore`). Reverting goes only
     through `revert_items(this window's list)`;
  3. Entries whose file is no longer on disk get a new state `missing` ("file no longer there") and
     are skipped — **never rebuild a file at its original path from a backup**, and the message
     states which path the backup is still at;
  4. The confirmation dialog lists the filenames to revert (first 5 + "… and N in total") and notes
     "N of them are no longer on disk and will be skipped";
  5. Clicking it with an empty list → one explanation ("nothing was fixed in this window… old
     backups are no longer restored automatically") plus the backup folder path when historical
     backups exist; the heading and the "keep backups" copy on close were changed in step to "can be
     reverted until the window is closed" / "kept backups can be recovered by hand".
* **Now pinned down**: `tests/test_ui_polish.py::test_revert_all_is_grey_when_only_old_backups_exist`
  (5 historical backups in the backup folder with an empty list → the button must be grey),
  `tests/test_tagfix.py::test_revert_skips_files_deleted_after_the_fix` (fix, delete the file, then
  revert: returns 0, state `missing`, **no file rebuilt**, and the summary says "file no longer
  there").

### ② In the same row of buttons, some pop a tooltip and some do not

* **Symptom**: on the transport bar ⏮ ▶ ⏭ ⏹ had no tooltip while the neighbouring 🔀 / A/B / ☰ did;
  the photo wall's 「↺ 逆时针 / ↻ 顺时针」 had one too (the user's words: "these 4 buttons are too
  obvious, no need to add?", "clockwise and counter-clockwise, these 2 buttons, very intuitive, no
  need to add").
* **Evidence**: T45's principle is "keep a tooltip only where the text does not tell the
  consequence". Half in a row having one and half not looks like "can't be consistent", and those
  buttons (especially A/B) never clearly said what they do.
* **Fix**:
  1. The transport bar **as a whole row** has no tooltips (including the play button — the Space
     shortcut is written in the Playback menu);
  2. "A/B" went from "two unreadable letters + one tooltip" to **the button stating the current
     state**: `_update_viz_button()` writes 「A 波形」/「B 频谱」 (English A Wave / B Spectrum),
     clicking switches to the other, and it is rewritten on a language change;
  3. The tooltips for ☰ (show/hide playlist) and ↺ ↻ (rotate) are gone as well;
  4. Only three tooltips remain: play mode (the icon does not say "what clicking turns it into"),
     delete photo ("moved to the Recycle Bin, restorable"), mute (the icon does not say on or off).
* **Now pinned down**: `tests/test_ui_labels.py::test_self_explanatory_buttons_have_no_tooltip`
  (12 buttons with `toolTip() == ""`, while checking in reverse that the play mode / delete photo
  tooltips are still there), `test_viz_button_states_what_it_shows` (both language texts, and it
  renames at once on click), `tests/test_image_rotate.py::test_rotate_buttons_are_bilingual`
  (the two rotate buttons no longer carry a tooltip).

### ③ View switches still wrote receipts to the bottom-left status bar

* **Symptom**: clicking A/B and the buttons next to it popped a line bottom-left 「可视化：A 实时波形」
  / 「播放模式：随机」; switching the theme popped one too (the user's words: "the bottom-left
  status bar hint has little meaning, nobody really cares about it").
* **Fix**: `toggle_viz()` / `cycle_mode()` / `toggle_theme()` write not one word — the waveform
  changes on the spot, the icon changes on the spot, the whole window changes colour on the spot;
  the result is already on screen. The status bar is reserved for receipts whose result is **not
  visible on screen**: scan progress / errors, deletion (Recycle Bin vs physical delete), moving,
  open folder, image action failure, playlist empty / finished.

### ④ An empty status bar still took a row and pushed the left column's hint row up

* **Symptom**: on the left the playlist and the 「点行尾『打开目录』…」 row underneath were crowded
  together, while on the right 「◀ 上一张 / 下一张 ▶」 sat lower — the two columns' bottoms did not
  line up.
* **Fix**: when `status_label` has no message **the whole row is collapsed** (`_show_status_row()`,
  giving that 13px back to the interface); it only appears for a receipt and collapses again when
  done; showing / hiding calls `_schedule_fit()` to recompute compare mode's height budget (without
  that the 10 waveforms overlap the list, see T23). `PlaylistPanel` got two more touches: `HINT_GAP
  = 6` between the hint row and the last track row (added to `compact_height()` too), and the
  panel's bottom margin 10 → 6 — so the hint row sits at the bottom of the window, on the same
  horizontal line as the right-side button row.
* **Now pinned down**: `tests/test_ui_labels.py::test_view_toggles_do_not_write_the_status_bar`
  (after a toggle the status bar is still empty and `isHidden()`; a real receipt appears and
  collapses when due).

<a id="t49"></a>
## T49. Changing only the move folder reports “Music 3624 tracks · Images 64345”, and the receipt lingers

Two things; both roots lie in **"what the status line says" and "how long it says it" not being
separated**.

### ① Saving settings = rescanning the whole library (even when only the move folder changed)

* **Symptom**: in Settings only the "Move files" target folder was changed from A to B, Save was
  clicked, and the bottom-left immediately reported
  「音乐 3624 首 · 图片 64345 张 · 已跳过 440 个不支持的音频（.wma×349、.ape×86 …）」. The user's
  words: "the result of this move-folder setting has nothing to do with scanning audio, right?" —
  indeed it does not: thirty thousand files scanned for nothing, tens of seconds of CPU burnt.
* **Evidence**: `open_settings()` used to be `if accepted: self.reload_library()` — Save always
  rescanned, without looking at what had actually changed. And `_library_ready()` writes the scan
  result into the status line (`set_status(" · ".join(parts))`), so "an operation unrelated to
  scanning" could still trigger a scan report.
* **Fix**: before entering Settings a folder fingerprint `_dir_signature()` is recorded (a tuple of
  `(which kind, normcase+abspath path, checked)`); after saving the library is rescanned **only if
  the fingerprint changed**. Colour / theme / switch interval / compare rows / move folder all just
  go through `_apply_settings()` and no longer touch scanning. When the folders have not changed no
  rescan is needed either — file-level additions and removals are picked up at any time with F5
  "Rescan folders".
* **Now pinned down**: `tests/test_session.py::test_saving_settings_rescans_only_when_directories_change`
  (a stand-in settings window "only changes the move folder" → `reload_library` is called not once;
  "add a music folder", "uncheck a folder" → once each).

### ② Scan results / delete receipts had no uniform dwell time

* **Symptom**: after scanning, that line just sat there (or you could not tell how long before it
  goes); the user wants neither a forever-occupied row nor a line that flashes away — the words:
  "the status bar is useful… but could its display time be configurable?".
* **Fix**:
  1. `config.DEFAULTS` gained `status_seconds` (default 15 seconds, range 0\~300, 0 = stay until the
     next operation); the Settings "Playback & display" page gained a row "Status receipt dwell
     time" (with a 「 秒」 suffix, translated via `i18n`'s `QAbstractSpinBox` branch);
  2. `MainWindow.set_status(text, seconds=None)`: **without seconds = use the config value**; when
     due, `_refresh_status()` collapses the whole row (`_show_status_row(False)`, giving the 13px
     back, see T48④); an empty string collapses at once and queues no timer;
  3. **Failure / error messages always use `seconds=0` (pinned, never auto-dismissed)**: scan error,
     delete failure, move failure, cannot open folder, playback error — "the file is still on disk"
     disappearing by itself is the worst thing that can happen;
  4. `_status_seconds()` clamps the value into 0\~300 (a hand-edited `config.json` with 99999 cannot
     make a receipt stay forever), and the delete / move receipts' `_delete_status_seconds` /
     `_move_status_seconds` follow the same value.
* **Now pinned down**: `tests/test_status_seconds.py` (default 15 seconds and persisted on first
  run, out-of-range values clamped back, 0.3 seconds collapses the whole row, 0 seconds stays
  permanent, an error message is still there after 0.8 seconds, the Settings dialog reads / writes
  it and the 0 lower bound).

### ② Scan results / delete receipts had no uniform dwell time

* **Symptom**: after scanning, that line sat there indefinitely (or you could not tell how long until
  it left); the user wants neither a row occupied forever nor something that flashes away — the
  words: "the status bar is useful… but could its display time be configurable?".
* **Fix**:
  1. `config.DEFAULTS` gained `status_seconds` (default 15 seconds, range 0\~300, 0 = stay until the
     next operation); the Settings "Playback & display" page gained a row "Status receipt dwell
     time" (with a 「 秒」 suffix, translated via `i18n`'s `QAbstractSpinBox` branch);
  2. `MainWindow.set_status(text, seconds=None)`: **omitting seconds = use the config value**; when
     due, `_refresh_status()` collapses the whole row (`_show_status_row(False)`, giving the 13px
     back, see T48④); an empty string collapses at once and queues no timer;
  3. **Failures / errors always use `seconds=0` (pinned, never auto-dismissed)**: scan error, delete
     failure, move failure, cannot open folder, playback error — something like "the file is still
     on disk" disappearing on its own is the worst of all;
  4. `_status_seconds()` clamps the value into 0\~300 (a hand-edited `config.json` with 99999 cannot
     make a receipt stay forever), and the delete / move receipts'
     `_delete_status_seconds` / `_move_status_seconds` follow the same value.
* **Now pinned down**: `tests/test_status_seconds.py` (default 15 seconds and persisted on first
  run, out-of-range values clamped back, 0.3 seconds collapses the whole row, 0 seconds stays
  permanent, an error message is still there after 0.8 seconds, the Settings dialog read / write and
  the 0 lower bound).

<a id="t50"></a>
## T50. After an image folder is renamed the app neither pages nor errors, the caption still shows a path that is gone

* **Symptom** (measured in VMware): renaming `D:\Symmix\Photos\图片2` to `图片2g`, the photo wall
  **kept showing** the last photo, neither erroring nor paging, and the caption row below the image
  still read `D:\Symmix\Photos\图片2\IMG_0001.JPG` — a path that no longer exists. Only pressing F5
  to rescan popped up 「目录已被删除」 and removed the dead folder from Settings. The user's words:
  "aren't images read live? why does it still load after a rename?"
* **Evidence**: images really are read from disk, but **only once at the moment "a new image is
  wanted"**:
  * the lists `_images` / `_pool` hold **path strings**, a snapshot from when the folder was
    scanned; at runtime nothing re-checks `os.path.isfile` (`_on_poll()` does not either);
  * the actual pixels are a decoded + scaled + letterbox-composited `QPixmap`, held in `_cur` /
    `_next` / `_cache` (limit 8 entries, cleared entirely when exceeded). So "looks like it is still
    playing normally" is only old pixels in memory, with no relation to the disk any more;
  * only four things make it go back to disk: resizing the window (`resizeEvent` →
    `_cache.clear()`), changing the theme (`refresh_theme()`), changing fit/fill (`set_fit()`), and
    changing the whole image set (`set_images()`);
  * failing that read from disk says nothing either: `_load_scaled()`'s `except` always does
    `return None`, `_pixmap()` puts it in `_bad` and skips it, and `_begin_transition()` recurses to
    the next image — **when the whole pool is invalid it recurses to the bottom, returns directly,
    and the picture stays frozen on the last one forever**.
* **Root cause**: two things stacked — (1) the list was not re-checked; (2) "hit a stale file" was
  neither shown nor reported. So the user got the illusion of "everything normal": the picture
  frozen, the path unchanged, not one sentence telling them to press F5. One more trap: `_bad` only
  grows; after a folder is renamed back and a removable drive plugged back in, those images are
  plainly there again yet blocked forever — **only restarting the program** recovers them.
* **Fix** (both "tell it honestly + disturb only once"):
  1. Added `SlideshowWidget._drop_gone(path)`: when a file really is not on disk, remove it from
     `_images` / `_pool` / `_history` / `_cache` together; if it is the image in front of you, clear
     `_cur` / `_cur_path` too — the screen stops showing old pixels and the caption row collapses
     with it;
  2. `_take_path()` runs `_drop_gone()` once before returning the next image; when `_pixmap()` fails
     it first does `_bad.add()` (bad content / locked) then `_drop_gone()` (file gone), so the
     `resizeEvent` "back to disk" path goes through the same logic;
  3. New signal `imageMissing(str)`: **deduplicated by folder** (`_noticed_dirs`, normcase + abspath);
     the main window's `_on_image_missing()` says one line in the **right-half** notice bar
     (`side="image"`) 「图片已经不在硬盘上了：<目录>\n目录可能被改名、移动或删除，按 F5 重新扫描。」,
     and pins it with `seconds=0` (this is "the image may really be gone"; disappearing on its own
     would lose the message); a successful rescan (`_library_ready()`) removes that entry by
     comparing the original text, without clearing a delete-image notice by mistake;
  4. Three empty-wall texts: `_gone_hint` true → 「图片已不在硬盘上…按 F5 重新扫描」; empty list →
     「还没有图片…在设置里添加文件夹」; otherwise → 「图片加载失败」;
  5. `set_images()` puts paths that "really do exist now" back out of `_bad` (genuinely corrupt ones
     stay skipped), so renaming back + F5 recovers;
  6. `_begin_transition()` / `prev_image()` changed from recursion to **loops**: when a whole folder
     is renamed every image has to be tried, and the recursive version would drill down once per
     image (tens of thousands of images → `RecursionError` immediately).
* **What was not done**: no file watcher was added (`QFileSystemWatcher` is slow and unreliable with
  tens of thousands of files / network drives), and `_on_poll()` does not run `isfile` over the
  whole list on a timer — it is checked only at the moment a file is really about to be read, at the
  cost of one `os.path.isfile`.
* **Now pinned down**: `tests/test_image_missing.py` (after a rename it no longer shows a fake path
  and the caption row collapses; the same folder is reported only once, takes only the right-half
  notice bar, and `_timer` is not started (pinned); after renaming back + rescanning the images
  recover and that notice is removed; resizing the window also detects "the file is gone").

<a id="t51"></a>
## T51. One settings save adds an empty line bottom-left, and “Move files” repeats the target path

* **Symptom** (measured by the user in VMware; both reported together):
  1. in the Settings "Move files" block there was an extra line under the target folder box,
     `✔ 移动目标：D:\Symmix\Media\BGM` — identical to the path in the input box above. The user's
     words: **"the last hint line can go, it looks repetitive anyway, remove it."**
  2. after changing the "move folder" and clicking **Save**, a blank line appeared out of nowhere at
     the bottom-left receipt position, pushing the 「点行尾『打开目录』…」 row up by one line. The
     user's words: **"it still writes an empty string… in theory no message should be written to
     the bottom-left status bar at all; even an empty string has little meaning."**
* **Evidence**: not rescanning after the change (T49) was right, but the window geometry still
  changed. Printing the geometry before and after saving in an offscreen environment makes it
  obvious (1200×680, `compare_mode=true`, `compare_rows=2`):

  | | live waveform | playlist y | hint row y |
  |---|---|---|---|
  | before saving | 180px | 400 | 653 |
  | after saving | **104px** | **384** | **637** |

  Setting `_fit_last` to None by hand and running `_fit_compare_frame()` once more makes all three
  numbers go straight back to their before-saving values — so the layout was not miscalculated; it
  is that **"the height arithmetic already done is treated as still valid"**.
* **Root cause**:
  1. after saving, `open_settings()` goes through `_apply_settings()` → `set_compare_mode(True)`.
     That first **re-pins** the live waveform's min/max to `VIZ_COMPARE_H` (=104px) and then calls
     `_fit_compare_frame()`; the latter's first job is comparing
     `sig = (rows, body, viz_h, pl_h, row_h)` against `_fit_last`, and **if the result equals last
     time it returns directly** (that cache was set by T23 to prevent the infinite loop of
     `setFixedHeight` → layout → compute again). As a result that temporary 104px pin stayed on
     screen, the whole column shrank a bit and a blank line appeared at the bottom.
  2. the language step at the end of `_apply_settings()` goes through `retranslate()`, in which
     `if self._status_auto: self._refresh_status()` **unconditionally** writes an empty string —
     the status bar had long been collapsed, yet it was "touched" anyway (the show/hide check and
     compare-mode recomputation ran along with it).
* **Fix**:
  1. `set_compare_mode()` sets `self._fit_last = None` after re-pinning min/max and before calling
     `_fit_compare_frame()`: **once the widgets have been re-pinned, the previous height arithmetic
     is void** — do not let the cache treat the new pin (104px) as "already computed";
  2. `retranslate()` became `if self._status_auto and self.status_label.text().strip()`: with no
     message **write nothing at all** (not even an empty string). Only an existing old message needs
     to be collapsed according to the new language;
  3. The Settings dialog's `MoveOptionsPanel._sync()` no longer echoes 「✔ 移动目标：…」, and no
     longer writes 「开关打开后才能选目录」 when the switch is off (both input boxes are greyed on the
     spot); this row **only reports problems that block saving** (no folder chosen yet / folder does
     not exist / not writable), and in all other cases the whole row is `hide()`d — an empty row
     only pushes the "Cancel / Save" below it further down. The two catalogue entries that no longer
     appear, English included, were deleted as well.
* **Now pinned down**: `tests/test_compare_rows.py::test_saving_settings_keeps_the_compare_layout`
  (after saving, the live waveform height and playlist y must not move one pixel),
  `tests/test_session.py::test_saving_settings_writes_nothing_to_the_status_bar`
  (after one settings save `set_status` must not be called even once, and the status bar stays
  collapsed), `tests/test_move.py::test_move_settings_hint_only_reports_real_problems`
  (with a usable folder the whole row collapses; with no folder / a missing folder it must speak).

<a id="t52"></a>
## T52. exe “File description” hard-coded to Chinese; with two tables a Chinese system then always shows English

* **Symptom**: handing `dist\Symmix.exe` to someone on an English Windows, they right-click → Properties
  → Details and 「File description」 reads `Symmix - 本地音乐播放器 + 图片墙` with 「Language」 saying
  `简体中文(中国大陆)` — the program itself is bilingual, but **the properties sheet layer** was
  Chinese only; the first thing anyone sees passing it around is a line of unreadable characters
  (boxes, even). (Later the reverse of the same thing turned up on a pure Chinese system: the
  properties page always showed the English `Symmix - local music player + photo wall`, and the
  Chinese line written in never appeared however you tried — see "second revision".)
* **Evidence**: `assets/version_info.txt` had **one** `StringTable(u'080404b0', ...)` and
  `VarFileInfo` registered only `[2052, 1200]` (zh-CN / Unicode). The last 4 digits of the table id
  are the language (`0804` = zh-CN, `0409` = en-US).
* **Root cause**: a single-language string table was treated as "the program is mine after all".
  The properties metadata is **for the system**; it does not follow the program's `ui_language` and
  is not translated at all.
* **First revision (the assumption was wrong)**: changed to two language tables — `040904b0`
  (en-US) first, `080404b0` (zh-CN) second, `Translation` registering `[1033,1200,2052,1200]` —
  assuming "Chinese Windows still sees Chinese, English Windows sees English, other languages fall
  back to English".
* **Second revision (measurement refuted the assumption above → keep one English table only)**: on
  Chinese Windows 11 (`zh-CN`, `CurrentUICulture = zh-CN`, no `UILanguageOverride`), reading 4
  resource variants of the same exe with **the properties page's own property system**
  (`Shell.Application`'s `System.FileDescription`):

  | order of the two tables in `StringFileInfo` | `Translation` | properties page shows |
  |---|---|---|
  | English, Chinese | `[1033, 2052]` | English |
  | **Chinese, English** | `[1033, 2052]` | **still English** (table order is irrelevant) |
  | English, Chinese | `[2052, 1033]` | Chinese |
  | Chinese, English | `[2052, 1033]` | Chinese |

  `.NET`'s `FileVersionInfo` reads exactly the same as the shell. Conclusion: **Windows takes only
  the first entry of `VarFileInfo\Translation` and does not negotiate by UI language at all**. So
  "English first as fallback" = the whole world (Chinese systems included) sees English, and the
  Chinese table is copy nobody will ever see; conversely putting `2052` first makes English /
  Japanese / German systems all Chinese, which is boxes on machines without CJK fonts.
* **Fix (final)**: keep **one pure-ASCII English table** only — delete `080404b0`, register
  `[1033, 1200]` in `Translation` alone, and the "Language" row says only "English (United States)",
  no longer pretending to support Chinese. One line
  `Symmix - local music player + photo wall` is readable on any language of Windows and never shows
  boxes. Chinese metadata would require a separate exe (a different version file in `symmix.spec`),
  which conflicts with "copy one folder and it runs" single-file distribution, so it is not done.
  Resources are stuffed into the PE at package time, **so after editing you must rerun
  `build_exe.bat`** (changing the source does not change the exe).
* **How it was verified** (doable even with Smart App Control on so the exe cannot start; running
  both is the most reliable):
  1. Resource side: `ctypes`' `GetFileVersionInfoW` + `VerQueryValueW` to query
     `\VarFileInfo\Translation` (must be exactly `[(1033, 1200)]`) and
     `\StringFileInfo\040904b0\FileDescription` (must be `isascii()`);
  2. Properties page side: `Shell.Application` reads `System.FileDescription` (English) and
     `System.Language` (only "English (United States)") — that is the layer the user really sees.
* **Now pinned down**: `tests/test_core.py::test_exe_version_resource_is_english_only`
  (only one `040904b0`, `FileDescription` has a single entry that is pure ASCII and starts with
  `Symmix`, every `StringStruct` value is pure ASCII, `Translation` is exactly `[1033,1200]`).

<a id="t53"></a>
## T53. After going back, “Next” does not retrace the path (C→B then forward jumps elsewhere)

* **Symptom**: with the photo wall in random mode, going forward A→B→C was fine and going back
  C→B was fine too; but **after going back to B, clicking "Next ▶"** often put D / E on the wall —
  to look at C again there was no way back. In the same window, music going back and then forward
  returns to **the very same** track; the two rules did not agree (the user's words: "this is not
  consistent with music").
* **Evidence**: `SlideshowWidget` had only one stack, `_history` ("images already seen"), and going
  forward always went through `_take_path()` — **picking a random one** from `_pool`, with no
  relation to `_history` at all. So going forward was "rolling the die every time"; going back only
  parked the die on B for a while, and going forward naturally landed on another face.
* **Root cause**: treating "back" as a one-way stack that records only "where we came from" and not
  "where we can go back to". The user's meaning of "Next" is **walking back along the path just
  taken** (the same as music and the browser's forward button), not "draw another new one".
* **Fix**: added a **return stack** `_forward` (same `HISTORY_MAX` limit as `_history`):
  1. `prev_image()` does `_push_forward(self._cur_path)` before leaving — recording "which image we
     came back from";
  2. `_begin_transition()` first calls `_take_forward_path()`, and only when **that path is empty**
     does it call `_take_path()` to draw a new image; at the moment a new image is drawn `_forward`
     is empty anyway, so "a new route voids the old return path" (browser semantics) holds
     automatically;
  3. Stale entries on the return path are skipped the same way (`_bad` / `_drop_gone`), so a whole
     missing folder does not get stuck on a dead entry;
  4. `set_images()` / `drop_current()` / `_drop_gone()` clean `_forward` together too — miss one and
     "forward" lands on an image already deleted or from an old list.
  Auto-slideshow (`_on_tick`) goes through the same `_begin_transition()`, so "go back and then
  leave it alone" also walks forward along the original path instead of rolling the die again.
* **Now pinned down**: `tests/test_image_actions.py::test_going_back_then_forward_walks_the_same_path`
  (A→B→C back two steps to A, then forward two steps must return to B, C; `_forward` is empty once
  the original path is used up).

<a id="t54"></a>
## T54. The “A Waveform” button text does not say what a click turns it into

* **Symptom** (user's screenshot): hovering over the button reading 「A 波形」 on the transport bar
  popped nothing. The user could see that the waveform is showing now, but could not tell "clicking
  turns it into the spectrum" — the words: "add a tooltip to the A/B switch button, for example
  when showing A the tooltip is 'click to switch to spectrum' and so on; the same for B switching
  to A".
* **Evidence**: T45 / T48 had classified A/B as "one glance at the name tells you what it does",
  on the grounds that the button text had changed from the two letters "A/B" to 「A 波形 / B 频谱」.
  But that sentence describes the **current state**, not the **result of the action** — it is
  actually the same kind of button as "play mode" (the icon only draws the current mode and does
  not say what clicking turns it into).
* **Root cause**: mistaking "the text says what it is" for "the text says what happens on click".
  For **toggle-type** buttons these are two separate things: ⏹ is "stop" (one click performs one
  clear action, the text is the result), while A/B is "A now, B after clicking" (the text is only
  the state, the result is on the other side).
* **Fix**:
  1. `_update_viz_button()` writes text **and** tooltip as a pair: `A 波形` + 「点击切换到频谱」,
     `B 频谱` + 「点击切换到波形」; both sentences go through `tr()`, with English added to
     `i18n_catalog`;
  2. Invariant 21's whitelist grew from three entries to four, explicitly stating that A/B is "text
     states the current one, tooltip states what comes after clicking", so it is not deleted next
     time as a "redundant tooltip";
  3. In `test_ui_labels.py`, A/B was taken out of the "must not have a tooltip" list and became an
     assertion that **the tooltip names the other mode** (not a copy of the current mode).
* **Now pinned down**: `tests/test_ui_labels.py::test_viz_button_states_what_it_shows`
  (A → tooltip contains "spectrum" and not "waveform"; switching to B reverses it; checked in both
  Chinese and English), `test_self_explanatory_buttons_have_no_tooltip` (all other buttons must
  still be `""`).

<a id="t55"></a>
## T55. Wanting “photos only” fullscreen is impossible: the wall is always the right half

* **Symptom** (user's screenshot + requirement): the photo wall can only sit in the right half of the
  window, with the player always on the left. The user's words: "also need a fullscreen (or
  maximized) image display feature… clicking 'Fullscreen' makes the whole interface fullscreen so I
  can enjoy the images fullscreen while music keeps playing (the music interface is not shown in
  fullscreen mode). Press Esc or another key to return to normal mode."
* **Evidence**: the photo wall is the right half of `root` (`QHBoxLayout`) in `MainWindow`, with a
  5-part stretch on each side; the window itself never had a `showFullScreen()` path. Maximizing
  the window does not solve it either — the left half is still the player, and maximizing would
  write the user's window size into `config.json`.
* **Root cause**: what was missing was a "temporary view mode", not a bigger window.
* **Fix** (`enter_photo_fullscreen` / `exit_photo_fullscreen`):
  1. Enter: `_left_widget.hide()` + `menuBar().hide()` + `_show_status_row(False)` +
     `_outer_layout` margins zeroed + `showFullScreen()`; **the engine / playlist / `_poll` are
     untouched** — "music keeps playing" is half the requirement, only its interface is hidden;
  2. The bottom buttons and the path row (`SlideFooterBar` + `SlideCaption`) show for 2.6 seconds
     first (`PHOTO_FULL_IDLE_MS`), then `_fs_timer` hides them; when `eventFilter` receives
     MouseMove / MouseButtonPress it calls `_wake_photo_chrome()` to bring them back. Without this
     the user in fullscreen could neither page nor find "Exit fullscreen";
  3. Exit: Esc takes the first branch of `_handle_key` (**must not** be treated as just "clear
     focus": pressing Esc at a screen full of photos doing nothing makes people think it hung), or
     click that button again (its text in fullscreen is "Exit fullscreen"); `_fs_restore` restores
     the window size / maximized state / playlist and menu bar visibility;
  4. During fullscreen `_fit_compare_frame()` returns directly (the left column is gone, there is no
     height arithmetic to do); after exiting call `_schedule_fit()` once to recompute (T23);
  5. The button is placed between "Pause photos" and "Delete photo" as the user asked — it is an
     ordinary action, while delete is irreversible and always alone on the right (`DELETE_GAP`); its
     text and tooltip likewise obey invariant 21: "Fullscreen" obviously says what it does, so no
     tooltip;
  6. The state is **not written to config**: reopening the program comes back to a normal window
     (fullscreen is a "temporary view", not a persistent setting).
* **Now pinned down**: four cases in `tests/test_image_fullscreen.py` — button position, visibility
  after entering fullscreen plus "polling is still running", Esc restoring (including a playlist
  the user had collapsed staying collapsed), and buttons returning on mouse movement after the idle
  hide; `tests/ui_smoke.py` saves `18_fullscreen.png`.

<a id="t56"></a>
## T56. After adding “Fullscreen”, English “Delete photo” is squeezed by 2px

* **Symptom**: `test_slide_footer_buttons_keep_their_full_text` reported in English
  「按钮「Delete photo」被压窄了：185 < 187」; in Chinese another line reported
  「图片墙最小宽度没跟着按钮总宽走：426 < 432」. Everything was fine before adding the
  "Fullscreen" button.
* **Evidence**: `_fit_slide_footer()` pins the right column's minimum width to the total button
  width of "the widest row", but the gaps used an **approximation** `4 * (n + 1)`; in the real layout
  `spacing = 4` only sits between adjacent buttons (`4 * (n - 1)`), and the end of row 2 has one
  extra `DELETE_GAP = 10` separator.
* **Root cause**: the approximation was 2px short on "the row with the separator" (`4n+4` against
  `4n+6`). Before, the widest row was row 1 (paging + rotate, no separator, where the approximation
  actually **over**-counted by 8px), so it never showed; after adding "Fullscreen" the English row
  (`Open folder / Pause / Full screen / Delete photo`) became the widest, and the 2px gap landed
  right on the last character of `Delete photo`.
* **Fix**: `_fit_slide_footer()` now computes row by row with **real gaps** (`SPACING * (n-1)`, plus
  `DELETE_GAP` on the row carrying "Delete photo"), with a +2px margin at the end;
  `test_open_dir.py`'s expected value changed from that approximation to the same real formula —
  the old expectation was **an approximation of the old implementation**, not the requirement itself
  (the requirement is "every button shows at its own sizeHint", which has not changed and is in fact
  stricter).
* **Now pinned down**: `tests/test_open_dir.py::test_slide_footer_buttons_keep_their_full_text` runs
  in both Chinese and English: the minimum width ≥ the real requirement, and each button's actual
  width ≥ its own sizeHint.

<a id="t57"></a>
## T57. Clicking “Next” takes half a beat before the picture moves

* **Symptom**: on the photo wall (real photos of 640k pixels or more), clicking "Next ▶" at the
  bottom-right first "eats" the click, and only then does the 0.8 second transition start; every 8
  seconds auto-slideshow also stutters in place. Small images / screenshots do not show it; with
  phone photos straight out of the camera it is obvious.
* **Evidence**: timing `SlideshowWidget._pixmap()` directly (4 JPEGs of 4032×3024 / 4.5 MB, window
  900×620): **contain 41.5 ms, cover 40.4 ms, rotating 90° still 41 ms** — every time
  "click → decode → scale → composite" ran **synchronously on the main thread** before the
  animation started. A cache hit costs only 0.01 ms, so this bill can be paid in advance.
* **Root cause**: the image-changing path is `next_image()` → `_begin_transition()` → `_pixmap()` →
  `_load_scaled()`; `QImageReader` reading bytes + smooth scaling + `_compose()` letterboxing all
  run on the main thread, only at the moment "it really has to be shown" — so the instant the user
  presses the button runs straight into those 40 ms.
* **Fix**: **once each image is shown and quiet for 120 ms (`PREFETCH_DELAY_MS`), decode the "next"
  image into `_cache` first** (`_prefetch_next()`). Three self-constraints are written into the
  code:
  ① no prefetch while a transition animation is running (those 40 ms would turn the animation into
  a slideshow; `_on_tick` reschedules when the animation ends);
  ② `os.path.isfile()` before decoding — files already deleted / folders renamed **are not touched
  here**, otherwise the prefetch would beat T50 to reporting "file gone" for the next image;
  ③ the candidate order matches `_begin_transition()` exactly: the `_forward` return stack first
  (T53), otherwise the pool's **last** item (`_take_path()` pops from the end). Prefetch only
  writes the cache: it does not pop and does not touch history.
  Measured: synchronous time on clicking "Next" **41\~45 ms → 0.00\~0.09 ms**.
* **Now pinned down**: `tests/test_image_prefetch.py` (6 cases) pins "after prefetching, clicking no
  longer decodes", "prefetch is read-only", "no prefetch during an animation", "a missing file is
  not reported first", "the return stack comes first", and "after a window resize / theme change it
  prefetches again at the new size".

<a id="t58"></a>
## T58. A 4-hour audio file freezes playback behind a dialog (and the UI does not say why memory is used)

* **Symptom**: when a 2\~4 hour file (a DJ mix, an audiobook, a live recording) got into the library,
  clicking it popped a modal 「播放出错了 / 无法解码：音频时长超过 3 小时，暂不支持」 and **the program
  stopped right there until OK was clicked**, without moving to the next track either; closing the
  dialog did not resume playback. Also the user had no idea "why the program gets slower the more
  you use it" — nothing hinted that whole tracks are decoded into memory.
* **Evidence**: `engine._check_too_long()` throws `AudioTooLong`, `_load_job` puts the message into
  `engine.error`, and the main window's `_on_poll()` treated **every** error the same way with
  `QMessageBox.warning(...)` — a modal dialog, so the playback flow broke right there. The duration
  limit was also hard-coded to `MAX_SECONDS = 3 * 3600`, with no relation to the machine's memory.
* **Root cause**: ① the wrong measure was chosen for the limit (it should be computed from memory,
  not an arbitrary whole number of hours); ② "this file cannot be played" was treated as "an error
  the user must handle", with a modal dialog; ③ the UI had no way of saying "this track takes a lot
  of memory".
* **Fix**: all three changed together.
  ① limit = `min(max_track_minutes, value converted from max_track_memory_mb)`, with the conversion
  fixed at `sample rate × 4 bytes/frame` (int16 stereo ≈ 10.6 MB/minute); default 180 minutes /
  2048 MB → the same as the old hard-coded 3 hours;
  ② over the limit **no longer shows a modal**: red text in the status line (`seconds=0` pinned) +
  the top notice bar + **automatically skip to the next track** (stop after 20 skips in a row, so a
  folder full of bad files does not spam);
  ③ tracks over **half** the limit get a note beside the title 「长音频 · 62 分钟 · 约占 660 MB」,
  gone on track change — it plays normally, it just makes "who is holding the memory" clear.
  The copy also changed from a fixed "3 hours" to a version with numbers (the limit is configurable
  now; hard-coding hours only misleads).
* **Now pinned down**: `tests/test_long_audio.py` (6 cases) pins the clamp range, the memory
  conversion, the smaller of the two limits, the warning marker appearing / disappearing, and
  **over-limit auto-skip to the next track (this test finishing at all proves there is no modal)**.

<a id="t59"></a>
## T59. Image cache "8 images" is really "clear everything once over 8", and only the next one is prefetched

* **Symptom**: paging back and forth between two images on the photo wall (A→B→A→B) still stuttered
  every time; pressing "◀ Prev" to go back re-decoded too (when it had just been on screen). The
  cache size was hard-coded to 8, neither visible nor adjustable to the user.
* **Evidence**: `_pixmap()` had `if len(self._cache) > 8: self._cache.clear()` — over the limit the
  whole table is thrown away, so "cache 8 images" only ever uses 1\~2; `_prefetch_next()` only
  handled "the next one", nobody ever looked after the back direction.
* **Root cause**: treating the cache as a "temporary patch" rather than a "budget": there was no
  eviction policy (only clearing), and "the user pages backwards" was not treated as a normal path.
* **Fix**: ① the cache limit became the config `image_cache` (4\~24, default 8); over the limit **only
  the oldest one is evicted**, and lowering it slims down at once; ② pre-decoding became the config
  `image_prefetch` (0 off / 1 next only / 2 next + previous, default 2); at level 2 it also
  prefetches `_history[-1]` (the back direction); ③ both are visible and editable in Settings.
* **Now pinned down**: `tests/test_image_cache.py` (4 cases) pins the clamp, immediate slimming,
  entries never exceeding the limit, pre-decoding really not decoding when switched off, and the
  previous image also being prefetched at level 2.

<a id="t60"></a>
## T60. Starting once with the drive unplugged makes the music folder vanish from the list

* **Symptom**: starting (or pressing F5) while the external drive / NAS is not attached, the music
  folder in Settings was **removed outright** and the status line even said 「已移除 1 个失效目录」;
  once the drive came back, every folder had to be added again one by one, and the checked state,
  the order and the image folders were lost the same way. Unchecked folders were cleared too,
  although the user had turned them off themselves.
* **Evidence**: the health check only looked at `os.path.isdir()` and on false called
  `cfg.set_paths()` to write back and produce a receipt; the `removed_dirs` inside
  `settings_dialog` even pruned them once more when Settings was opened.
* **Root cause**: treating "cannot be reached at this moment" as "this folder does not exist". An
  external drive, a NAS, a folder just renamed, permissions temporarily blocked — all make
  `isdir()` false for a few seconds — while the folder list is **data the user added one entry at a
  time**, not cache that may be collected automatically. Deleting has no undo, and there is no way
  to get back a folder that was unticked.
* **Fix**: ① `_missing_dirs()` only **reports**, removing nothing from the config; the status line
  writes 「目录连不上：老王音乐（清单已保留，连上后按 F5 重扫）」 and **pins** it (`seconds=0`),
  naming at most two folders and writing 「等 N 个」 beyond that; ② unchecked folders do not
  participate in the health check (the user turned them off; they should not report an error);
  ③ `settings_dialog`'s `removed_dirs` / `prune_missing()` are deleted as well, and on opening
  Settings missing folders only get a ⚠ with the note 「清单先保留」; ④ the files themselves
  still vanish from the list as usual (cannot be scanned means not there) and come back in one F5
  after plugging the drive back in.
* **Now pinned down**: `tests/test_session.py`
  (`test_rescan_picks_up_new_files_and_reports_missing_dirs`,
  `test_missing_dir_notice_ignores_unchecked_dirs`,
  `test_unplugged_music_dir_keeps_its_tracks_until_rescan`,
  `test_settings_dialog_keeps_missing_dirs`).

<a id="t61"></a>
## T61. Closing the window on the last second of playback makes the next start jump forward as soon as play is pressed

* **Symptom**: exiting one or two seconds before the end, then opening the program and clicking play
  **switched tracks immediately**; the user thought shuffle had gone wrong, when it was "restoring
  to the end" being treated as "already finished" at that instant.
* **Evidence**: `last_position` was restored verbatim into `engine.position`; after decoding the
  playhead was already against the end, so the first poll frame decided it was over →
  `next_track()`. How close to the end counts as "restoring makes no sense" had no criterion before.
* **Root cause**: when restoring the position only "continue where you left off" was considered,
  never that **that track was in fact already finished**.
* **Fix**: when the duration is known and `position > max(0, duration - RESTORE_TAIL_GUARD)`
  (3 seconds), restore from 0 and add one line in the status line 「已载入上次播放的曲目（上次已经放到
  结尾，这次从头开始）」 — the user needs to know "why it is not continuing". When the duration is
  unknown (0) this check is skipped, so long audio is not misread as the end.
* **Now pinned down**: `tests/test_session.py` (`test_restore_from_near_the_end_starts_over`,
  `test_restore_keeps_position_when_far_from_the_end`).

<a id="t62"></a>
## T62. Dragging a folder in only prints a red line at the top; whether it was added and what was scanned is a guess

* **Symptom**: dropping a music folder on the left half of the window popped a line of **red text**
  at the top-left 「已加入 1 个音乐目录」 which vanished a few seconds later; the user had no idea how
  many playable tracks were inside or whether any were skipped. Worse, dragging in an **empty
  folder** (or one holding only `.txt` files) still added it to `config.json`, and only on the next
  start did a rescan find not a single file; after a few of those the list carried a string of
  "dead folders" the user could do nothing about. Dragging a folder with no images on the image side
  gave the right half no feedback at all either.
* **Evidence**: `add_dirs_from_drop()` only did `dirs.plan_add()` → `cfg.set_paths()` →
  `reload_library()`, **with no scan result at all**; the receipt went through
  `show_notice(..., side=...)`, while the red notice bar means "something was deleted / moved away"
  (invariant 12) — "a folder was added" is a **normal receipt**, shown in red it both misleads and
  is gone before anyone can read it. Settings' "Add folder…" had long had a scan result dialog
  (`LibraryScan` + `scan_message()`); the drag path just took a shortcut.
* **Root cause**: drag-and-drop was implemented as a "handy little feature", skipping the "scan
  first, then decide, then report" flow that Settings has.
* **Fix**:
  1. Extracted `DroppedDirScan(QThread)` (`ui/settings_dialog.py`, registered with
     `ui_threads.track()`, takes a `cancel` callback, result carries `cancelled`) — each dropped
     folder is **scanned on its own** before deciding whether to add it, running in the background
     and signalling back to the main thread;
  2. A folder with no playable file at all is **skipped outright**, not written into `config.json`
     (the user named this in the request: "folders with not one file are not added"), and the dialog
     explains "these folders contain nothing playable…";
  3. The result is explained with a `QMessageBox` "Scan result" (one folder per line: N tracks
     found / N skipped / nothing playable), the copy going through the UI layer's
     `drop_scan_summary()` + `trf()` (invariant 13 item ②: domain-layer Chinese strings must not be
     pasted straight into a dialog);
  4. The one-line receipt moved to the **bottom-left status bar** (`status_label`, `seconds` from
     config), no longer occupying the top red bar; red is left to "something was deleted / moved".
* **Now pinned down**: `tests/test_drag_dirs.py` — scan before adding, empty folders (one case for
  music, one for images) skipped and not written into config, the receipt landing in the status bar
  rather than the top notice bar, and the Chinese / English copy of `drop_scan_summary()`.

<a id="t63"></a>
## T63. The two little arrows on the right of spin boxes (switch interval / compare rows) are unreadable

* **Symptom**: in Settings → "Playback & display", the spin boxes for switch interval, compare rows
  and image cache showed only **two blocks** on the right, the up / down arrows smeared into
  something almost invisible; combo boxes had no arrow at all, looking like ordinary text fields, so
  the user did not know they could be opened. The user's words: "these little arrows are hard to
  see, can you make them clear?"
* **Evidence**: once `theme._QSS` set `background` / `border` / `border-radius` on `QSpinBox` /
  `QDoubleSpinBox`, Qt **stops drawing the default arrows**; `::up-arrow` / `::down-arrow` only
  accept `image: url(...)`, and QSS's `border` tricks cannot build a triangle (the
  `border-left/right + width: 0` hack was tried and does nothing in Qt's style engine at all).
* **Root cause**: the same trap as the T34 tick — **QSS can only fill, it cannot draw polylines /
  triangles**.
* **Fix**: in `symmix/ui/arrow_widgets.py`, a subclass each for `QSpinBox` / `QDoubleSpinBox` /
  `QComboBox` draws the triangle in `paintEvent()` after `super()`, with the colour from
  `theme.TEXT` (light in dark, dark in light, following the theme automatically), while the button
  area's background / divider still come from QSS; both sides align with one shared constant
  (`ARROW_BUTTON_W = 18` ↔ `::up-button { width: 18px }`). QSS at the same time borderless-izes
  `QComboBox::drop-down` and empties `::down-arrow`, so Qt does not stack another default little
  square. Every spin box / combo box in the Settings dialog was switched to these three classes.
* **Now pinned down**: `tests/test_spin_arrows.py` — the button area of a spin box / double spin
  box must contain opaque pixels whose colour follows `theme.TEXT`, must be dark in the light theme,
  a combo box must have a triangle at its right end, and the Settings dialog source must not contain
  a bare `QSpinBox()` / `QDoubleSpinBox()` / `QComboBox()`; `08_settings.png` /
  `08c_settings_colors.png` from `tests/ui_smoke.py` allow a visual check.

<a id="t64"></a>
## T64. The folder list in Settings: empty folders get added too, checking several only deletes one

* **Symptom** (five problems reported in a row by the user, really two faults in the same piece of
  code):
  1. dragging an **empty folder** into the Settings dialog → it popped 「该目录下没有找到任何图片文件」,
     yet it was **already** sitting in the list and had to be removed with "Remove selected" by
     hand;
  2. choosing an empty folder by hand through "Add folder…" → exactly the same fault;
  3. checking several folders and clicking "Remove selected" → **only the first one** was deleted;
  4. with nothing checked, clicking "Remove selected" deleted "the last row touched" (nothing on
     screen showed it as selected);
  5. conversely, checking the row to delete occasionally did **nothing** on click, and worked on
     the second click.
* **Evidence**:
  * `DirListEditor._add()` / `_drop_dirs()` both did "call `add_paths()` to write `config.json`
    first, then `_scan()` to pop the result" — the order was reversed: the information for deciding
    whether to add came back after the thing had already been persisted;
  * `_remove()` used `item = self._list.currentItem()`, looking at **one row** only, and at the
    "focus row" (which changes on click) rather than the checked state — which is how "deletes even
    when unchecked" and "cannot delete even when checked" existed at the same time.
* **Root cause**: in `QListWidget`, "checked (checkState)" and "selected / focused (selection /
  currentItem)" are two **unrelated** states. The code acted on the latter while the user
  understood the former; the gap between them is the five symptoms above.
* **Fix**:
  1. "Add folder…" and drag-and-drop go **the same way**: `DroppedDirScan` scans in the background →
     `drop_scan_summary()` filters out empty folders → only those with "really playable files" call
     `add_paths()` to persist → "Scan result" explains where each folder went (and says explicitly
     "the list is unchanged" when none were added);
  2. `drop_scan_summary()` moved from `main_window` to `ui/settings_dialog.py` (the main window
     imports it back, old call sites and tests still work), so both entries share one judgement;
  3. "Remove selected" = removing **all checked** folders: `_checked_paths()` reads only
     `checkState()`, and with nothing checked it says plainly "check one first" (no guessing); the
     confirmation dialog has single / multiple wordings by count;
  4. The note under the list gained "checked folders take part in scanning; 'Remove selected'
     removes the checked folders", putting the relationship of the two states in front of the user
     (from T137 it changed to removing by list selection, see the follow-up at the end of this
     section).
* **Now pinned down**: `tests/test_settings_dir_gate.py` — empty folders are not persisted, ones
  with content still can be added, the receipt names each one and says "the list is unchanged",
  checking two deletes two, nothing checked means nothing may be deleted, deleting works without
  relying on the highlight, and `_checked_paths()` recognises only the check state.
* **Follow-up fix (T137)**: item 3 above, "Remove selected = remove all checked", has been changed —
  the user explicitly said "Remove selected" should target **the objects selected in the list**, not
  the checked ones. Now checking only means "takes part in scanning", `_remove()` goes through
  `_selected_paths()` (`selectedItems()`), and the folder list enables `ExtendedSelection` (single
  click selects one, Ctrl / Shift + click selects several, click-drag selects a range); with nothing
  selected it prompts "select first". The old fault of deleting one row by `currentItem()` must
  still not come back.

<a id="t65"></a>
## T65. After unplugging a USB drive the music side pops a modal and the screen keeps the last track's look

* **Symptom**: all music and images lived on a USB drive; unplugging it during playback — the image
  side showed a red warning at the top-right and cleared (that part is right), while the music side
  popped a modal 「播放出错了 / 无法解码：…WinError 3…」, and although the playlist was already at
  **0 tracks**, the top-left still carried the song name and full path of the track just playing and
  the whole-track waveform below still drew that peak set (the user's words: "since there is no
  music, shouldn't the waveform and the track name shown now be cleared to make sense?").
* **Evidence**:
  * the error branch in `_on_poll()` had both `set_status(...)` and `QMessageBox.warning(...)` —
    with a whole batch of songs on the unplugged drive, auto-next fails a dozen times in a row and
    modal dialogs one after another freeze the flow;
  * `_library_ready()` only refreshed the playlist to empty; `title_label` / `sub_label` /
    `waveform`'s peaks were all left over from "the last playback" and nobody touched them
    (`_stop_current()` was only used on the delete-a-song path).
* **Root cause**: the two failure receipt paths (image-side red bar / music-side modal) were written
  separately; and "there are no tracks any more" was only known to the playlist — the "now playing"
  on screen had no matching cleanup entry.
* **Fix**:
  1. Playback errors go through the **music-side top red bar**
     (`show_notice(..., side="music", seconds=0)`) + status line
     `set_status(..., seconds=0)`, **no modal any more** — the same thing on the image side looks
     the same (T46);
  2. Extracted `_clear_now_playing(hint)`: stops the engine, clears the peaks, writes the title back
     to "Not playing", states in the subtitle "why it cannot play / how to recover"
     (`_nothing_to_play_hint()`), clears the "long audio" marker, recomputes the compare panel;
     `_stop_current()` became a thin wrapper over it (the delete-a-song path);
  3. When `_library_ready()` finds "no track is playing" after a scan and the screen still holds old
     state, it calls it to clear once — the folder list still only reports and never deletes (T60).
* **Now pinned down**: `tests/test_music_missing.py` — a playback error **shows no modal**, both the
  red bar and the status line state the reason; after unplugging and rescanning the song name /
  path / whole-track waveform are all cleared while the folders stay in the list.

<a id="t66"></a>
## T66. After unplugging, the two sides disagree: the music list does not clear, spectrum bars stay up, red text lingers, add folder takes one only

* **Symptom** (four reported in one go by the user after unplugging a USB drive on a real machine):
  1. the image side cleared but **the music side kept those two tracks that do nothing** — "since the
     USB drive is unplugged there are no configured folders any more, the music on the left should
     clear too";
  2. the list was already at 0 tracks and the title said "Not playing", yet the **spectrum bars** of
     the previous track still stood in the middle of the screen;
  3. after plugging the drive back in and pressing F5 all the songs came back, but the red line
     「无法解码：读不到文件…」 at the top-left **was still hanging there**;
  4. in Settings' "Add folder…" only **one** folder could be picked at a time, while dragging can
     drop a batch — the two paths felt different.
* **Evidence**:
  * the image side cleared itself because it **runs `os.path.isfile()` on every image change** and
    hits the stale file (T50); the music side only looks at folders **at a rescan** and does not
    touch the disk in between — with the drive unplugged nobody tells it;
  * the spectrum / oscilloscope data comes from the engine's "last few milliseconds of samples" ring
    `_viz_buf`; `stop()` only does `seek(0)` and `_reset()` does not clear the ring either — so the
    last frame is **frozen** on screen;
  * the red line goes through `show_notice(..., seconds=0)` (pinned) and nobody withdraws it on a
    successful rescan;
  * `QFileDialog.getExistingDirectory()` is the native Windows "select folder" dialog, which
    **only ever takes one**.
* **Fix**:
  1. **Folder health**: `_on_poll()` calls `_check_dir_health()` every `HEALTH_CHECK_TICKS`
     (20 ticks = 2 seconds) — it only computes a fingerprint of "which folders cannot be reached"
     with `_missing_dirs()` (`os.path.isdir`), and sets `_health_pending` only when it **really
     changed**; `_maybe_health_rescan()` calls `reload_library()` only when no scan is running and
     it has been more than `HEALTH_RESCAN_GAP` (5 seconds) since the last automatic rescan.
     Unplug → the list empties by itself; plug back → the list refills by itself; **not one entry
     is deleted from the list** (T60 as before). Automatic rescans started by the health check are
     marked `_auto_rescan`, and `_library_ready()` uses it to preserve the image the user is
     viewing.
  2. **No track = empty state**: `_clear_now_playing()` calls `viz.reset_data()` (bars / peaks / gain
     zeroed) and `engine._reset()` clears `_viz_buf` as well; `VizWidget.paintEvent` first checks
     `is_idle()` (`engine.path` empty) → paints only the background + 「等待播放」, **not one data
     pixel**. A fake engine in tests has no `path` attribute and is treated as "has data" (do not
     judge the rendering benchmarks and test cases idle together).
  3. **Red text does go away**: the playback-error red bar and status line now time by
     `_status_seconds()` (config `status_seconds`, default 15 seconds, 0 = permanent); the same
     error happening again **after the red bar has already gone** must light up again (check
     `_error_shown != message or notice.isHidden()`); when `_library_ready()` scans tracks again it
     calls `_clear_music_error()` to withdraw at once. For **data safety** messages such as delete /
     move failure, `seconds=0` is unchanged.
  4. **Multi-select folders**: `DirListEditor._pick_dirs()` builds its own `QFileDialog`
     (`Directory` + `DontUseNativeDialog` + `ShowDirsOnly`) and changes its internal `QListView` /
     `QTreeView` to `ExtendedSelection` — `selectedFiles()` then returns the several selected
     folders together (measured: the native dialog takes one only, non-native + multi-select gets
     two at once). `_add()` keeps only the **folders** among them and still goes through
     `_candidates()` → `_begin_scan_add()`'s "scan first then add" gate; when all are already in the
     list it replies plainly "nothing to add".
* **Now pinned down**: `tests/test_dir_health.py` (8 cases) — unplug clears automatically / plugging
  back refills automatically, the list is never deleted from, rescan throttling, unchecked folders
  do not take part in the health check, no bars drawn with no tracks (including `_viz_buf` zeroed
  and one frame rendered), red text collapses when due / lights again on a repeat / is withdrawn
  immediately when tracks come back, the folder picker dialog is "non-native + multi-select",
  after multi-select only folders with tracks are added, and when all are duplicates it replies
  "nothing to add".

<a id="t67"></a>
## T67. Plugging the drive back does not resume music, accent colour tints the language switch, whole drives selectable, selected folders invisible

* **Symptom** (five reported at once by the user):
  1. the sentence next to "single-track duration limit" in Settings — "**over half** warns about the
     memory in the title" — does not read clearly: "limit 10 minutes, over half of the limit" is 15
     minutes or 5 minutes?
  2. after changing the UI accent colour to **lotus purple**, the 「⚙ / 中」 at the top-right turned
     purple too — "some should not change, some changing is understandable. Logically these checked
     ones should not change, right?"
  3. "Add folder…" can select a whole drive (`E:\`) and add it to the list — "if C: and D: are
     mounted, the amount to search could be large", and dragging in can only drop a subfolder
     anyway.
  4. in the dark theme multi-selected folders "can be selected, but do not feel highlighted" (grey
     background stripe on white, invisible on black), "wouldn't a white frame around the selected
     folder be more reasonable".
  5. unplug a USB drive → plug it back: images come back and resume cycling, **music just sits
     there**; the program plainly knows which track was playing and where, yet does not resume by
     itself.
* **Evidence**:
  * "over half" can mean "half of the limit" or "another half on top of the limit" — both readings
    are valid in Chinese; what the program actually does is ① ≥ 50% of the limit → a note beside
    the title only; ② > limit → does not play, skips to the next track;
  * the QSS had a **global** `QToolButton:checked { color: accent }`: the only `setCheckable(True)`
    QToolButtons in the whole program are the header switches (then three: "Light / 中 / EN"; from
    T93 "中 / EN" became one button and is no longer checkable either), so only they changed colour
    on an accent change — it looked like "a broken button" when the checked state was borrowing the
    accent colour;
  * `dirs.plan_add()` only checked duplicates / parent-child nesting, not "is this a whole drive";
    `E:\` used to be merged in as "a parent folder containing existing subfolders";
  * the `QTreeView` / `QListView` inside a non-native `QFileDialog` is outside the main window QSS
    scope, and the selection colour is the system default light grey, virtually invisible on a dark
    background;
  * on unplugging, `_clear_now_playing()` wiped the path out of the engine, so the rescan after
    plugging back only knew "the list is back" with no record of "which track was playing" to use.
* **Fix**:
  1. **Wording**: the Settings note became "reaching **half** or more of the limit notes the
     memory beside the title (only a note, it plays normally); **over the limit** it does not play
     and automatically skips to the next track" — the two boundaries written separately, matching
     the real behaviour of `engine.WARN_RATIO` / `MAX_SECONDS` one to one.
  2. **Accent only governs the "current value"**: the global `QToolButton:checked` is deleted; the
     three switches use `objectName("headerToggle")` and the checked state uses only a neutral
     background (`soft2`) + bold. The accent is still the colour of the play button /
     `QPushButton#accent` (Save) / the checkbox tick / the selected list row / the played part of
     sliders.
  3. **Whole drives are rejected**: `dirs.is_drive_root()` (pure function) + `ACTION_DRIVE_ROOT`;
     `plan_add()` refuses on entry, so both drag-and-drop and "Add folder…" go through the same
     gate (`_candidates()` filters it too, **not one byte is scanned**); the message is assembled in
     the UI layer (invariant 13②) and says "please pick a folder inside it". UNC share roots are not
     blocked (they are concrete folders themselves).
  4. **Selected folders must be visible**: `_picker_qss()` gives that dialog its own stylesheet —
     selection = theme foreground outline (white frame in dark, near-black in light) + 18%
     background, so in multi-select each folder gets its own frame. All colours come from
     `theme.TEXT / rgba()`, never hard-coded white / black.
  5. **Resume after replugging**: `_stash_playback()` records `{path, position, playing}` **before**
     the health check's automatic rescan (recorded once in `_clear_now_playing()` too, so that
     "report the error first, clean up after" does not wipe the path early); at the end of
     `_library_ready()`, `_resume_after_replug()`: only when that track is back in the library and
     nothing is loaded at the moment does it call `play_index(position=...)` to continue, and the
     status line says 「已接着上次的位置继续播放：曲名（3:42）」. A user picking a song themselves
     (`play_index(manual=True)`) clears that record — a track the user just switched away from is
     never pushed back; if all folders are reachable but the track is not in the library any more,
     the record is dropped too.
* **Now pinned down**: `tests/test_dir_health.py` (15 cases, 7 new) — resuming after replugging
  (including position and status-line receipt), not stealing when the user picks a song themselves,
  a whole drive refused in Settings (not scanned, not added), a whole drive dropped in gets one
  reply only, the three switches must not use the accent colour, the selection in the folder picker
  has an outline in both themes, and the limit note separates "notes" from "does not play";
  `test_drive_root_is_rejected` / `test_only_drive_roots_are_rejected` in `tests/test_dirs.py`.

<a id="t68"></a>
## T68. Reopening the program does not resume music, and the numbers in Settings accept useless values

**Symptom** (two reported at once by the user):

1. "After unplugging and plugging back the USB drive the song resumes — that is good. But when I
   exit the program normally and enter it again, the song does not play automatically from where it
   stopped, while the pictures keep cycling by themselves" — the photo wall cycles on its own, while
   the music sits at "loaded, but silent" and still needs a click on ▶.
2. several spin boxes in Settings had meaningless upper bounds: "switch interval", "image cache
   size" (screenshot 1), "compare waveform rows", "status receipt dwell time", "single-track
   duration limit", "memory limit" (screenshot 2) could all be clicked up for a long time; and
   "status receipt dwell time" **accepted 0**, after which that receipt line never went away —
   "this is unreasonable. So we do not need to give the user so much flexibility; setting a
   reasonable upper and lower bound is enough."

**How it was confirmed**

* `_restore_last_track()` wrote `play_index(index, autoplay=False, position=position)`: on startup it
  only "loaded + positioned" and **stayed silent by default** (the original reason was not to
  startle people the moment the program opens);
* while the image side's `SlideshowWidget` calls `start()` on launch, so the two halves behave
  differently (one running, one waiting);
* the spin boxes' `setRange` used hand-written wide ranges (`0~600` seconds, `0~300` seconds,
  `5~720` minutes, `16~8192` MB) while the labels only said nouns, so the user could only feel out
  the upper bound one arrow at a time;
* `_status_seconds()` used `max(0.0, min(300, v))` with **0 a legal value**, and `set_status()` does
  not start a timer when it sees 0 — hence "a receipt that hangs forever", when the design intent of
  this row was "say it and go".

**Root cause**

Startup restore had split "load" and "play" into two steps and implemented only the first, leaving
the second to a click by the user; the ranges / bounds were written as "first let it accept input"
(to prevent overflow), not decided by "which values the user will actually use"; `0 = permanent`
was borrowed semantics from "progress bar 0 = infinite" elsewhere, which becomes a dead corner when
put on a "receipt".

**Fix**

1. **Resume on startup**: `_restore_last_track()` changed to
   `play_index(..., autoplay=True, position=...)`. Three rules written into the docstring and
   comments: ① a saved position is resumed; ② **if the position cannot be recalled (0 / corrupted),
   play from the head of this track**; ③ if it stopped within `RESTORE_TAIL_GUARD` (3 seconds) of
   the end → also start from the beginning (otherwise it jumps to the next track as soon as the app
   opens, looking like "the program changed a song by itself"). The receipt has three sentences
   stating whether it is "continuing from the last position" or "from the beginning of this track",
   so the user does not think the progress was lost. A user picking a song in the list still clears
   that record (T67) and is not stolen back.
2. **Ranges written into the labels, bounds set by "reasonable interval"**:
   * switch interval **1\~60 s**, image cache **4\~24 images** (the latter already was 4\~24, the label
     was completed), status dwell time **5\~60 s** (first set to 5\~120; the user fed back that the
     upper bound was too long: being able to stay two minutes equals permanent — narrowed together
     in T69), single-track duration limit **5\~600 minutes**, memory limit **256\~4096 MB**;
   * the constants are defined in one place at the top of `config.py` (`IMAGE_INTERVAL_MIN/MAX` etc.),
     and both `setRange` and the label text are written against them — writing them twice produces
     "the label says 1\~60 while it really accepts 600";
   * labels look like 「切换间隔（1\~60 秒）」, the same style as the existing
     「对比波形条数（1–10）」.
3. **`0 = permanent` removed**: `STATUS_SECONDS_MIN = 5`, `_status_seconds()` clamps 5\~60 (the
   upper bound was later narrowed from 120 to 60 per user feedback, T69), and the Settings spin box's
   lower bound follows; the note also changed from "0 = shown forever" to "collapses automatically
   when due; error messages are not affected by this value". Hand-editing `config.json` to 0 /
   negative / 99999 is clamped back into range.

**Now pinned down**

* `tests/test_session.py` (13 cases, 1 new and 1 rewritten):
  `test_restores_last_track_position_and_image` now asserts `engine.is_playing` is true, the position
  ≈ 5 seconds and the status line saying "continuing from the last position"; the new
  `test_restore_without_a_saved_position_plays_from_the_head` (`last_position = 0` must still make
  sound, from 0:00).
* `tests/test_settings_ranges.py` (4 new cases): each spin box's `setRange` equals the `config.py`
  constants, the label really states the range, hand-edited 999 s / 5000 min / 99999 MB is clamped
  back, and the long-audio limit takes the smaller of the two.
* `tests/test_status_seconds.py`: `0` is no longer legal (write 0 → 5 seconds), lower bound 5 /
  upper bound 60, the Settings lower bound is 5; the "red text collapses when due" case in
  `tests/test_dir_health.py` changed to swap `_status_seconds` for 0.4 seconds (with the lower bound
  raised to 5 there is no need to really wait 5 seconds).
* `README.md` / `README.zh-CN.md`: the config table gained the reasonable range of each key, the
  "Session restore" section became "resumes automatically", and the long-audio default in known
  limitations was synced to 2048 MB.

<a id="t69"></a>
## T69. Only 4 tracks in the folder, yet opening “Compare” draws 10 waveforms (6 of them padding)

**Symptom**

User's screenshot: the playlist plainly holds 4 tracks (「4 首 · 15 分」), yet opening "Compare" drew
10 tidy waveform rows in the left column — rows 5\~10 identical to rows 1\~4, with the order wrapped
around. The user's words: "6 of them are padding, just to make up 10; that does not match reality".
In the same Settings screenshot, the upper bound of the status receipt dwell time read `5~120 秒`
and the user remarked "120 seconds upper bound is too much, at most 60 seconds".

**How it was confirmed**

* `Playlist.peek_next(count)`'s docstring itself says: in random mode "counting continues in the next
  round's order once a round is used up", and repeat-one / repeat-all "wrap around to the start of
  the list"; `tests/test_next_preview.py::test_peek_next_wraps_when_repeating` pins exactly that
  (3 tracks in a loop, `peek_next(2) == [0, 1]`).
* so the result of `peek_next(count - 1)` inside `NextUpPanel.refresh()` is always `count - 1` long
  (as long as the list is non-empty), and `visible_rows` is always full — the panel "looks full",
  but it is drawing the second round of the same tracks.

**Root cause**

Using the semantics of "what will really be played next" (**it wraps around**, which is correct and
must be kept) directly as "how many new tracks are there after this". Two questions were mixed into
one sentence: ① the play order is circular; ② the preview panel is "what can be compared on this
screen", and the same track appearing twice on one screen is meaningless (the user would be
comparing "this track against itself").

**Fix**

1. **De-duplication on the panel side, `peek_next()` untouched**: `NextUpPanel.refresh()`
   de-duplicates by index; a repeat means "there are no new tracks to see after this" and the
   remaining rows `setVisible(False)`; `visible_rows` therefore becomes the real track count, and
   `_relayout()` / `MainWindow._fit_compare_frame()` compute height for 4 rows automatically, so
   the panel gets shorter (the freed height goes back to the live waveform / playlist).
2. **Say a line when tracks are not enough**: `MainWindow._compare_short_receipt()` writes
   「目录里只有 4 首歌：同屏 4 条波形（设置里是 10 条）」 when the user opens "Compare" themselves
   (`save=True`) and `visible_rows < compare_rows`, auto-collapsing per `status_seconds`.
   **No modal dialog**: a dialog would freeze the playback flow and headless tests would not get
   past it; startup restore (`save=False`) writes nothing. When there are enough to fill it, not one
   word is written (T48). The checkbox's tooltip gained
   「曲目不够时按实际首数显示，不会把同一首重复排进来」.
3. **Dwell time upper bound 120 → 60**: `config.STATUS_SECONDS_MAX = 60.0`, the label became
   「状态栏提示停留时间（5\~60 秒）」, the English catalogue synced to `(5–60 s)`;
   `_status_seconds()` still goes through `clamp_number()`, and hand-editing `config.json` to 999
   clamps back to 60.

**Now pinned down**

* `tests/test_compare_rows.py` (10 → 13 cases):
  `test_short_library_is_not_padded_with_repeats` (4 tracks + 10 rows →
  `targets == [0,1,2,3,None×6]`, no index repeats on one screen,
  `minimumHeight() == maximumHeight()`), `test_short_library_toggle_writes_a_receipt` (after opening
  "Compare" the status line states the track count / row count),
  `test_compare_toggle_stays_quiet_when_rows_fit` (12 tracks fill it; not one word written).
* `tests/test_settings_ranges.py` / `tests/test_status_seconds.py`: labels and bounds changed to
  5\~60 (the clamp assertion reads `STATUS_SECONDS_MAX`, so changing the constant takes effect).
* `README.md` / `README.zh-CN.md` / `AGENTS.md`: 5\~120 → 5\~60, and "show the real track count when
  tracks are not enough" written into the feature description and invariant 29.

<a id="t70"></a>
## T70. Clicking “Light” stutters the music, the button always says “Light”, the default colours are ugly on a dark background

**Symptom**

Three pieces of feedback from the user in a row:

1. "Every time I click the 'Light' button the audio stutters noticeably; that is unreasonable. The
   light/dark switch only governs the interface display and does not affect the playback quality of
   the track playing." (Tried dark → light and light → dark several times; every time there was a
   slight stumble, occasionally with a "tick");
2. "the 'Light' button is always the single word 'Light'; shouldn't it switch dynamically between
   'Light' and 'Dark', the way the 'A Waveform' and 'B Spectrum' buttons show the switch?";
3. Settings screenshot: the default colours should be "the eye-friendly set on a dark background" —
   eye-care green for the live waveform, lotus purple for the full-track waveform, apricot orange
   for the UI accent, rather than all three green.

**How it was confirmed**

* A probe was written (offscreen `QApplication` + three 4032×3024 JPEGs) timing `toggle_theme()`
  piece by piece: `setStyleSheet` 16 ms, **`slideshow.refresh_theme()` 11 ms (with two images
  already in the composite cache)**, repaint 3 ms. 11 ms does not look scary, but that is **two
  already-decoded images being decoded all over again**; a real phone photo (12 megapixels,
  progressive JPEG) costs around 40 ms per image, so two is \~100 ms.
* Thread arithmetic: the audio callback is `engine._callback`, a **pure Python function**
  (`np.frombuffer` + slicing + `_push_viz`) that has to take the GIL every time. If the main thread
  holds the GIL for a hundred milliseconds straight, PortAudio's callback cannot get a time slice,
  the buffer underruns, and the user hears a stumble. That also explains "why changing an interface
  colour affects the sound".
* The code shows it directly: `refresh_theme()` first does `self._cache.clear()`, then
  `_apply_current_rotation()` (= `_pixmap(current)`) and `_pixmap(self._next_path)` — the cache has
  just been emptied, so those two are necessarily two complete decodes.

**Root cause**

`SlideshowWidget` kept **two caches of different nature in one book**: `_cache` holds the final
"decode + scale + lay the letterbox colour" QPixmap, and the letterbox colour `theme.IMAGE_BG` is
**baked into the pixels**. The letterbox has to follow the theme (T37), so a theme change can only
clear the whole book — discarding along with it the decoded results that have nothing to do with the
theme, so the JPEGs get decoded again.

**Fix**

1. **Two books**: added `slideshow._src` (key = path / width / height / fit / rotation angle) holding
   `_load_scaled()`'s output — only the image itself, **without** the letterbox colour, independent
   of the theme. `_pixmap()` became two steps: `_scaled()` (look in `_src`, really decode only on a
   miss) → `_compose()` (`cover` returns directly, only `contain` paints a canvas). Now
   `refresh_theme()` only does `self._cache.clear()`, **not touching one byte of `_src`**; measured
   11 ms → **0.5 ms** (fill + blit of two canvases).
2. **Every invalidation point of `_src` must be filled in** (miss one and the old size / old scaling
   shows forever): `resizeEvent` / `set_fit` / `set_images` / `drop_current` / `_drop_gone` all
   `_src.clear()` or filter by path; `set_cache_limit()` ties its upper bound to `image_cache` (lower
   bound 4 images: the current one, the next, the previous, the one just seen).
3. **The button text follows the theme**: `_update_theme_button()` writes **the current state** with
   `tr("亮") / tr("暗")` (English Light / Dark), and only the tooltip says "what clicking turns it
   into" — the same rule as "A Waveform / B Spectrum": the two sentences divide the work, not repeat
   each other. The i18n catalogue gained `"暗": "Dark"` and the two rewritten tooltip sentences.
4. **Default colours switched to "the dark-background set"**: `theme.DEFAULT_BAR_COLOR = "plum"`
   (new), `DEFAULT_UI_ACCENT = "orange"`, `DEFAULT_WAVE_COLOR` still green; `config.DEFAULTS`
   synced, and **v2 → v3** added to `_migrate()`: only `viz_color_bar` / `ui_accent` **still at the
   old default `green`** are raised to the new defaults, anything already changed to another preset
   is left alone (an upgrade should not overwrite a colour the user picked). Fallbacks in each place
   must use the corresponding constant — stop using `DEFAULT_WAVE_COLOR` as a universal default.

**Now pinned down**

* `tests/test_theme_switch_cost.py` (6 cases, new): on a theme change the number of `_load_scaled()`
  calls must be 0; afterwards the letterbox colour equals the new theme's `image_bg` (T37 must not
  relapse); a backstop threshold of the whole switch < 0.2 s; **end to end**, clicking the header
  button twice must not re-decode photos either; on resize / changing the whole image set `_src` is
  invalidated where it should be.
* `tests/test_theme_toggle.py`: in dark it writes 「暗」, in light 「亮」, English Dark / Light, and
  the tooltip states the next step.
* `tests/test_wave_colors.py` (13 → 14 cases): each of the three defaults is valid on its own, a v2
  config upgrades to the new defaults while "one that already picked another preset" is untouched;
  the version assertion in `tests/test_core.py` 2 → 3; the three colours in
  `tests/test_theme_mode.py` asserted separately (no longer one green verifying all three places).
* `README.md` / `README.zh-CN.md` / `AGENTS.md`: invariant 22, the colour defaults in §8, the test
  count (404 → 411) and the screenshot notes synced.

> Follow-up: this solved only half — "re-decoding photos". The other half of the stutter remains:
> re-applying QSS to the whole application holds the GIL for a dozen milliseconds; see [T72](#t72).

<a id="t71"></a>
## T71. Colour names do not match the colours; the default visualisation is A Waveform instead of B Spectrum

**Symptom** (user's screenshots)

* the three colour combo boxes in Settings → Playback & display (live waveform colour / full-track
  waveform colour / UI accent colour) showed only text: 「护眼绿」「藕紫」「杏橙」… the user's words:
  **"the text describes one colour, what it looks like may be another"** — the name reads as one
  colour, the mind pictures another, and you could only try them one by one to find the waveform on
  screen was not the one you wanted; the collapsed cell showed no colour at all.
* the default "visualisation" was **A · live waveform (oscilloscope)**. The user's words:
  **"the spectrum should be the tribute to Winamp, so the default visualisation should be B
  Spectrum"** — this player was built in Winamp's image, yet the part most like Winamp was hidden
  behind B by default.

**How it was confirmed**

* `fill_wave_colors()` in `symmix/ui/settings_dialog.py` only had `box.addItem(label, key)` with not
  one colour chip → no visual correspondence between name and colour.
* `DEFAULTS["viz_mode"] == "scope"` in `symmix/config.py`, and the fallback values of
  `cfg.get("viz_mode", ...)` in `settings_dialog` and `main_window` were all `"scope"` → it opens on
  A.

**Root cause**

1. A `QComboBox` item only paints "icon + text", and the icon is **always to the left of the text**;
   what the user wants is "name on the left, colour chip on the right", which icons cannot solve,
   and the collapsed state (where the style paints the current item's text itself) has no chip at
   all. So it had to be painted by hand — the same class of problem as `check_box` supplying a tick
   and `arrow_widgets` supplying a triangle (QSS cannot draw these shapes, T34 / T63).
2. The default is purely a product choice: `scope` was an early leftover default that did not follow
   the "tribute to Winamp" positioning. An old config storing `scope` might be "never changed" or
   "deliberately chose A", and the program cannot tell them apart — the same dilemma as the colour
   defaults in T70.

**Fix**

1. New `symmix/ui/color_combo.py`: `ColorCombo(arrow_widgets.ComboBox)` + `_ChipDelegate`. Each item
   stores its colour value in `COLOR_ROLE` (`UserRole + 0x11`, avoiding i18n's `0x01000100` and the
   business data `UserRole`); in the list the delegate first lets the style paint the background /
   selection stripe (`text=""` fools it into doing so), then lays out "name (elided) + chip at the
   right end" itself; the collapsed state is painted in `paintEvent` after `super()`
   (`CHIP_RIGHT = 29` at the right edge, clear of the 24px drop-down area).
2. The chip colour always goes through `theme.wave_preset(key, mode)` — **not**
   `WAVE_PRESETS[key]`: presets are darkened a grade in the light theme, and the chip must draw "the
   colour that will really appear on screen", otherwise it is another "text / chip / waveform three
   different things". In Settings `_sync_preset_mode()` recomputes it from **the theme selected in
   this window**, and the hex numbers in `color_hint` also come from `chip_color()` — one value in
   all three places.
3. QSS gained `QComboBox#colorChip { padding-right: 46px }` (default 26px + 20px) to make room for
   the chip; the delegate's `sizeHint` adds the chip width too, so the popup list gets wider.
4. `config.DEFAULTS["viz_mode"] = "spectrum"`, version raised to 4, and **v3 → v4** added to
   `_migrate()`: only configs **still at the old default `scope`** are changed to `spectrum`; those
   already at v4 are untouched. `viz.VizWidget._mode`, the fallback in `set_mode()`, and the default
   arguments of `cfg.get("viz_mode", ...)` in `main_window` / `settings_dialog` were **all** changed
   to `"spectrum"` — leaving one behind produces "Settings defaults to spectrum while startup is an
   oscilloscope".

**Now pinned down**

* `tests/test_color_combo.py` (8 cases, new): every item carries its own colour value and the twelve
  differ pairwise; the chip on the right of the collapsed state paints the current colour (compared
  pixel by pixel after `grab()`); the item text is on the left and the chip hugs the right edge;
  `sizeHint` leaves enough room for the chip; the selected row's text has ≥ 3:1 contrast on the
  accent stripe; the light theme draws the darkened grade; all three combos in Settings are
  chip-bearing combos, and changing "UI theme" recomputes on the spot (including the hex in
  `color_hint`).
* `tests/test_core.py` (19 → 20 cases): the default `viz_mode == "spectrum"`, `scope` in a v3 config
  is raised to spectrum, and a v4 `scope` is not changed; the version assertion 3 → 4.
* `tests/test_ui_labels.py`: the A/B button case no longer assumes "opens on A" but sets the mode
  explicitly and then checks the text and tooltip on both sides.
* `tests/test_settings_reset.py`: `CUSTOM["viz_mode"]` changed to `scope` (otherwise it equals the
  default and "restore defaults" not working would be invisible).
* `README.md` / `README.zh-CN.md` / `AGENTS.md`: the `viz_mode` default, the colour combos' chips,
  invariant 17 and §8, and the test count (411 → 420) synced.

<a id="t72"></a>
## T72. One click on “Dark / Light” gives a 70% chance of the music “creaking” twice

**Symptom**

The user's words: **"when I click the light / dark switch in the interface, there is a 70\~80% chance
that the music playing 'creaks, creaks' and stutters twice."** T70 fixed one round of it (removing
the photo re-decoding on a theme change) and the feel merely became "less bad" — the stutter stayed.

**How it was confirmed** (measure first, then change)

1. A thread simulating the audio callback was started: sleep 4 ms, wake up, grab the GIL and do a
   little work, recording how long it was starved; the main thread clicked "Dark / Light" once and
   the longest wait was measured → **15.9 ms**, almost the same as the cost of
   `QApplication.setStyleSheet()` (16.2 ms). Control: a pure Python busy loop for 20 ms starves that
   thread for only 9.8 ms (the interpreter switches threads every 5 ms). Conclusion:
   **during the whole C call of `setStyleSheet()` the main thread does not release the GIL at all**.
2. Per-item timing (1600×930 main window, about 66 widgets, Win11 / PySide6):
   `QApplication.setStyleSheet()` **16\~18 ms**, `SlideshowWidget.refresh_theme()` 1 ms,
   `theme.stylesheet()` 0.1 ms, everything else below 0.1 ms — all the money is in step one.
3. Two innocent suspects were cleared in passing: the dark / light QSS sets differ only in colour
   (no padding / font size differences), so a theme change **does not** cause layout shifts; and the
   `_src` decode cache was untouched (`_load_scaled()` was not called once after the T70 fix).

**Root cause**

The audio callback `engine._callback` is a **Python function**; PortAudio's callback thread must
take the GIL to fill the next block of PCM into the device buffer. If the GUI main thread ever has
an "uninterruptible C call" longer than the margin the device buffer leaves, the callback misses its
deadline → buffer underrun → what the user hears is the "creak". `QApplication.setStyleSheet()` is
exactly that kind of call: it re-polishes the style of **every window and every hidden widget in the
whole process**, without returning to the interpreter (without handing over the GIL) in between.
T70 only removed the photo re-decoding from it; this part itself remained (which is why the fix
"did not feel quite enough").

**Fix**

1. `MainWindow._apply_theme()` now styles **this window only**: `self.setStyleSheet(...)`, no longer
   touching `QApplication.setStyleSheet()`. The same QSS measured: whole application 17 ms → this
   window 4 ms.
2. Why window scope is still correct: QSS is inherited down the widget tree, and every dialog in
   this program (Settings / tag repair / shortcuts / `QMessageBox` / `QFileDialog`) is created with
   the main window as parent, so it inherits along. Pixel-level comparison (dark / light × main
   window + Settings dialog, sampled point by point): **0** differing pixels.
3. "What was applied last time" is now recorded **on the window instance** (`self._applied_theme`, a
   `(theme, colour value)` pair), and the module-level `_APPLIED_ACCENT` is deleted: a process-level
   cache means "the second window may not differ from the first", while the reason it existed (whole
   application re-styling is too slow) no longer exists.
4. At startup `main.py` still lays down `theme.QSS` for the whole application once (one-off, no
   perceptible consequence).

**Now pinned down**

* `tests/test_theme_switch_cost.py` (6 → 8 cases): after a theme change
  `QApplication.instance().styleSheet()` must be **unchanged** and `win.styleSheet()` must be the
  new theme; plus one quantified case: window-scope re-styling must cost < **0.7×** the whole
  application scope (the ratio is stable across machines — whole-application re-styling includes
  every window and hidden widget).
* `tests/test_theme_mode.py` / `tests/test_theme_toggle.py` / `tests/test_wave_colors.py`: the place
  that checks QSS changed from "whole application" to "this window", with a comment explaining why
  the scope changed.
* `AGENTS.md` invariant 19 / the T70 paragraph: applying QSS always uses `self.setStyleSheet()`,
  and must **never** be changed back to `app.setStyleSheet()` for "convenience".

> **If `.\.venv\Scripts\python.exe` itself is blocked by the system** (reporting "应用程序控制策略已
> 阻止此文件", which is Windows Smart App Control blocking the unsigned venv forwarder), it can be
> bypassed with **the same 3.12 interpreter + the venv's site-packages**, fully equivalent:
> ```powershell
> $py = "$env:APPDATA\uv\python\cpython-3.12.15-windows-x86_64-none\python.exe"
> $env:PYTHONPATH = "$PWD\.venv\Lib\site-packages"
> & $py -m pytest tests -q
> ```
> For the root fix see [T8](#t8) (turn Smart App Control off, or rebuild the venv on 3.12).

```powershell
# Environment
.\.venv\Scripts\python.exe -V
.\.venv\Scripts\python.exe -m pip list
echo $env:QT_QPA_PLATFORM

# Dependency self-check
.\.venv\Scripts\python.exe -c "import PySide6, numpy, sounddevice, miniaudio, soundfile, mutagen, PIL; print('ok')"

# Audio devices (check whether the default output is usable, sample rate range)
.\.venv\Scripts\python.exe -c "import sounddevice as sd; print(sd.query_devices())"

# Playable devices the program itself sees (config stores the spec printed here)
.\.venv\Scripts\python.exe -c "from symmix import audio_devices as a; [print(i['index'], '|', i['spec']) for i in a.outputs()]"

# Whether a single file can be decoded
.\.venv\Scripts\python.exe -c "import miniaudio,sys; print(miniaudio.get_file_info(sys.argv[1]))" "D:\Music\test.mp3"

# Crash log / config
Get-Content .\symmix_error.log
Get-Content .\config.json -Raw

# Native crash (0xc0000005): look in Event Viewer
Get-WinEvent -LogName Application -MaxEvents 20 |
  Where-Object { $_.ProviderName -eq 'Application Error' } |
  Format-List TimeCreated, Message

# Whole logic test suite + UI screenshots
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe tests\ui_smoke.py .shots
```

<a id="t73"></a>
## T73. Settings changed do not take effect, and after a restart they are back to the old ones, with no message at all

**Symptom**

A silent failure found in the pre-release self-review: with `config.json` made read-only (or the
program in a read-only folder / the disk full / the file locked by antivirus), changing the move
folder, recolouring, switching the theme — **everything looked normal** on screen, and after
closing and reopening all the changes were gone. All the user could say was "this lousy program
does not remember settings", and in the log there was almost nothing to see.

**How it was confirmed**

1. A read-only `config.json` was made and `Config(...).set(...); save()` called directly:
   `PermissionError` is thrown out of `os.replace()`.
2. Where it is called from: the 3-second timer of `_save_config_soon()`, the Settings dialog's
   "Save", `closeEvent` — **all inside slots / timers**. All PySide6 does with an exception thrown
   from a slot is print it to stderr and carry on; `Symmix.bat` hides the console and the packaged
   exe has no console at all. So "settings do not stick" had **no exit at all** (T30's
   `symmix_error.log` also needs someone to go and look).

**Root cause**

`Config.save()` treated "write to disk" as an internal implementation and threw on failure; while
**writing config is the closing step of every UI action**, and a closing step with no failure
channel the user can see is the same as no failure.

**Fix**

1. `Config.save()` now **returns `bool` and never throws** (`last_error` added in `__init__`, and on
   failure the temp file is deleted in passing, otherwise the program folder fills up with
   `.config-xxxx.tmp`).
2. `MainWindow._flush_config()` is the single funnel: failure → **music-side red bar + status bar
   `seconds=0` pinned** ("config cannot be written" is file-safety information and must not
   disappear by itself); success → `_clear_save_error()` withdraws the red bar.
3. The 3-second auto-save uses `_save_warned` to **warn only once**: otherwise the same error
   refreshes the screen every 3 seconds and the user thinks the program went mad. The flag is
   cleared on the next successful save, so a later failure can report again.
4. The copy went into `i18n_catalog` (one sentence each in Chinese and English, stating "settings
   were not saved this time" and the possible reasons).

**Now pinned down**

* `tests/test_config_save.py` (7 cases): `save()` returns bool and does not throw on success /
  failure, failure leaves no tmp file, the window really lights the red bar + writes the status line,
  it warns only once, the red bar is withdrawn after a success, and the real timer path
  `_save_config_soon` also takes the warning branch.

<a id="t74"></a>
## T74. Double-clicking twice opens two windows, and volume / play mode “change by themselves”

**Symptom**

Clicking `Symmix.bat` or `Symmix.exe` twice (or closing a window thinking it had not closed) puts two
identical windows on screen. The volume, play mode and photo wall on each go their own way, yet
**after closing one of them the other's settings become the closed one's on the next launch**; the
photo wall may even show two different photos at once. The user has no way to see what happened.

**How it was confirmed**

1. Two instances opened, each changing to a different volume, then both exited → `config.json` holds
   **the value of the one that exited last** (atomic write; the last write wins).
2. Both instances are on the 3-second auto-save / photo-wall cycling / Recycle Bin deletion, with no
   idea that the other exists.

**Root cause**

The program never had **instance mutual exclusion**: portable software has no installer, so a few
double-clicks mean a few processes, while `config.json` / `cache.json` are single files where "the
last writer wins".

**Fix**

1. `symmix/instance.py`: `CreateMutexW` creates `Local\Symmix-<first 16 hex chars of the program
   folder SHA1>`, and `ERROR_ALREADY_EXISTS` (183) detects a duplicate. The name carries the folder
   hash so that **portable copies are independent** (the copy on a USB stick and the one on the hard
   disk do not affect each other); `normcase` before hashing (Windows paths are case-insensitive).
2. Duplicate detection only "informs", it never "punishes": the second instance pops an
   informational "Symmix is already running" (`icon=0x40`) and **exits with code 0** — double-clicking
   twice is not an error, and exit code 0 does not scare whoever calls it from a script.
3. **Any exception, an unavailable API, a non-Windows platform all let it through**: mutual exclusion
   is a convenience feature and must never become "the program will not open". `--selftest` and
   `SYMMIX_ALLOW_MULTI=1` **do not take the lock** either (packaged self-tests and automated tests
   must be able to run concurrently).
4. `instance.release()` in `main()`'s `finally`: even an abnormal exit must let go, otherwise the
   user hits "crashed once and it never opens again".

**Now pinned down**

* `tests/test_single_instance.py` (11 cases): really starting a second **process** to compete (not
  a same-process simulation), it can open again after `release()`, repeated acquire in the same
  process is harmless, the environment variable lets it through, repeated release does not blow up,
  the name differs by folder and is case-insensitive, non-Windows lets it through, `--selftest` does
  not hold the lock, and the second instance's message text and exit code.

<a id="t75"></a>
## T75. The folder picker lets you drag a folder into another one and create empty folders

**Symptom**

In Settings → "Music folders → Add folder…", inside that "choose folders (Ctrl / Shift for
multi-select)" dialog:

1. a slip of the hand dropping the row "AA" onto the folder "BB" — **AA on disk really is moved into
   BB** (findable in Explorer, but the user never meant to move anything and afterwards cannot find
   where it went);
2. clicking the "New folder" button at the top-right creates an empty folder **on the real disk**.

The user's words: "in this browser you can drag one folder into another, and it can create empty
folders too. These two features are not needed; we are here mainly to select library folders."

**How it was confirmed**

```powershell
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe -c "from PySide6.QtWidgets import *; app=QApplication([]); d=QFileDialog(None,'t'); d.setOption(QFileDialog.DontUseNativeDialog, True); [print(type(v).__name__, v.dragDropMode(), v.dragEnabled(), v.acceptDrops()) for v in d.findChildren(QAbstractItemView)]"
```

The output is `QTreeView DragDropMode.InternalMove True True` and
`QListView DragDropMode.DragDrop True True` — "can drag and drop" by default. Then
`findChildren(QToolButton)` contains a `newFolderButton` (toolTip `Create New Folder`).

**Root cause**

* As soon as `QFileDialog` uses `DontUseNativeDialog`, what is inside is Qt's own file manager: the
  views default to `InternalMove`, and `QFileSystemModel` also implements `dropMimeData()` — the
  semantics of drag-and-drop is **moving files**, not "selecting this row". That has nothing to do
  with "choosing folders", and one wrong move is an irreversible relocation.
* "New folder" is a button the non-native dialog ships with, and there is no reason to keep it here
  either: this dialog only picks back **existing** library folders (an empty folder is blocked from
  the list by the "scan first then add" gate anyway, T64 / T66).

**Fix**

`symmix/ui/settings_dialog.py` gained `_lock_picker_views(dialog)`, called by `_pick_dirs()` before
`exec()`:

1. All `QListView` / `QTreeView`: keep `ExtendedSelection` (multi-select must stay, T66), and turn
   off `setDragEnabled(False)` / `setAcceptDrops(False)` / `setDropIndicatorShown(False)` /
   `setDragDropMode(NoDragDrop)` together;
2. Also turn on the `QFileDialog.ReadOnly` option — refusing rename / move / create once more at the
   model level;
3. `newFolderButton` (measured on Qt 6: its `objectName` really is `newFolderButton`) gets
   `setEnabled(False)` + `hide()`, and identification looks at objectName / text / toolTip together,
   so a Qt rename still has a backstop.

Measured: these widgets are already created **before** `exec()` (`findChildren` gets 4 views + 6
buttons on the spot), so there is no need to wait for `showEvent`.

**Now pinned down**

* `tests/test_dir_health.py::test_picker_is_not_a_file_manager`: takes a **real** `QFileDialog`
  (only replacing `exec()` so it does not enter the modal loop) and asserts item by item that
  `ReadOnly` takes effect, every view is `NoDragDrop` / cannot drag / accepts no drops, multi-select
  is still there, and the "New folder" button is hidden and disabled.
* The old stand-in tests gained the `ReadOnly` constant (the stand-in was missing one item; the
  expected values were not wrong).

<a id="t76"></a>
## T76. Some rows in the playlist show a full path and some do not

**Symptom**

In one and the same playlist, some tracks' second line showed the full folder
(`D:\...\示例专辑`), while others showed only a name. The user's words: "sometimes the full path is
there, sometimes part of them are not shown — is this a bug?"

**How it was confirmed**

Looking at the original implementation of `Track.subtitle`:
`return self.artist or os.path.dirname(self.path)` — **rows whose artist tag was read show the
artist, rows without show the folder**. So two looks coexist on one screen, and "whether there is
an artist" depends on the file's tags, which the user cannot predict at all.

**Root cause**

Treating the "subtitle" as a general-purpose container with "prefer the tag when there is one". But
this position has only one meaning in the playlist: **where this track is** (same-name tracks are
told apart by it, and the row-end "open folder" goes there too). Artist tags are inherently
incomplete and often mixed with `feat.` / several artists; putting them on this line is even less
predictable.

**Fix**

`Track.subtitle` always returns `os.path.dirname(self.path)` (a comment in the code states why it no
longer looks at `artist`). Search still recognises artist (`Playlist.search()`'s `hay` still has
`t.artist`) — it is just no longer displayed in the list row.

**Now pinned down**

* `tests/test_playlist.py::test_subtitle_is_always_the_folder_path`: two tracks, one with an artist
  and one without, both subtitles equal their own folder and contain no artist name.

<a id="t77"></a>
## T77. Bandluetooth speaker already makes sound, but “Refresh devices” still cannot find it

**Symptom**

With the program running and music playing, connecting a Bluetooth speaker in Windows halfway
through:

1. sound can switch to Bluetooth (it can even play songs normally), but Settings → "Playback &
   display → Audio output" **never lists this Bluetooth speaker**, and clicking "Refresh devices"
   does not produce it either;
2. "Follow system default" will not switch either; you have to switch to some other output device
   and then back to system default to get sound;
3. **Quit the program and open it again** and it is right there in the list (the row circled in red
   in the user's screenshot 2).

The user's words: "since it can already connect to Bluetooth and play songs, it should be able to
find the device."

**How it was confirmed**

```powershell
# Initialize once in the process, plug in a device, then query the device table again: length and content unchanged
.\.venv\Scripts\python.exe -c "import sounddevice as sd; a=len(sd.query_devices()); print('先记下', a); input('现在插上/连上设备，回车继续'); print('再查还是', len(sd.query_devices()))"
# Only visible after initialize again
.\.venv\Scripts\python.exe -c "import sounddevice as sd; n=len(sd.query_devices()); sd._terminate(); sd._initialize(); print(n, len(sd.query_devices()))"
```

**Root cause**

PortAudio's device table is a **snapshot** from the moment `Pa_Initialize()` ran: a device added or
disconnected in the system afterwards never updates it; and sounddevice initializes only once, on
first use, `query_devices()` merely **reads that old table again**. So the old "Refresh devices"
button (calling `outputs()` once more) was doomed never to find a new device — "quit and reopen the
program and it shows up" precisely because reopening equals `Pa_Initialize()` again.

The same root cause explains item 2: `Pa_GetDefaultOutputDevice()` returns **an index in the old
table**; after the system default has switched to Bluetooth that index still points at the old
device, so `sync_output_device()` thinks "unchanged", does not rebuild the stream, and of course
sound does not get there.

**Fix**

1. `audio_devices.rescan(sd)`: `sd._terminate()` -> `sd._initialize()` (private interfaces of
   sounddevice 0.5.x, stably present); an implementation lacking these two methods honestly returns
   `False`, a missing dependency also returns `False`, never throwing.
2. `AudioEngine.refresh_devices()`: **on the audio thread** first `_close_stream_now()`, then
   `rescan()`, then clear `_device_fallback` and `_open_stream_now()` at the original sample rate /
   original device setting, keeping the playback state unchanged. The order cannot be reversed —
   `Pa_Terminate()` invalidates the stream in use as a side effect, and a stream may only be closed /
   opened on the thread that created it (invariant 1).
3. `SettingsDialog(..., on_rescan=...)` → `AudioOptions.refresh()`: asks the engine to re-enumerate
   first, then rebuilds the combo list. The main window passes `self.engine.refresh_devices`; with
   no engine (tests / opening the window alone) it is `None` and the behaviour falls back to
   "re-list once".

**Now pinned down**

* Five cases in `tests/test_device_refresh.py`: the fake sounddevice's device table **only refreshes
  on `_initialize()`** (simulating PortAudio precisely), the call order of `rescan()` must be
  `terminate -> initialize`, a missing private interface / dependency returns `False`, the engine
  "closes the stream first, re-enumerates, reopens on the new default device and keeps playing", it
  only re-enumerates without opening a stream when no track is loaded, and that button in the
  Settings dialog really takes the engine path.
* The stand-in settings windows in `tests/test_compare_rows.py` / `tests/test_session.py` gained the
  `on_rescan` parameter (the stand-in was missing one item; the expected values were not wrong).

<a id="t78"></a>
## T78. After moving the playing track, the top-left still shows the old path

**Symptom**

Clicking "Move" on the track playing in the list and moving it to **another folder that is also
within the monitored music folders** (so the entry stays and playback continues). Afterwards:

* the second line of that row in the playlist **already shows the new folder**;
* the full path under the song name at the top-left **still shows the old folder**, disagreeing with
  the list;
* pressing "Next" once and coming back makes the top-left show the new path — so it is "not
  refreshed", not "miscalculated".

The user's words: "since the file is clearly moved out, our program should make a judgement… this
file was still playing and valid when it was removed, so it keeps playing. In that case the top-left
should update to the new folder after the move to make sense."

**How it was confirmed**

In the "target folder is still within the monitored scope" branch of `MainWindow.move_track()`: only
`track.path` / `engine.path` / `config.last_track` were changed, then `playlist_panel.refresh()` —
the list was redrawn, but the two top-left lines (`title_label` / `sub_label`) are only reset by
`play_index()` and `retranslate()`, so they stayed on the old path until the next track change.

**Fix**

In that branch, as long as what was moved is **the current track** (`was_current`), besides swapping
the path it also immediately:

1. `self._set_sub(new_path)` (and `title_label.setText(track.title)` along with it);
2. `self._apply_window_title()` (the track name in the taskbar / title bar carries this track too);
3. `self._refresh_preview()` — row 1 of "Compare" carries this track's folder too, and follows.

The branch that moves outside the monitored scope already switches to the next track / clears the
current one, so no extra handling is needed.

**Now pinned down**

* `tests/test_move.py::test_moving_playing_track_inside_library_updates_the_header_path`: right
  after the move it asserts `_sub_full` is the new path, the drawn line changed too, both the list
  and `playlist.current` hold the new path, and playback was not interrupted. (Temporarily changing
  `_set_sub(new_path)` back to `_set_sub(path)` turns this test red — confirming it catches it.)

<a id="t79"></a>
## T79. After the Bluetooth speaker is turned off there is no sound, and the output has to be switched twice by hand

**Symptom**

Listening through a Bluetooth speaker is all fine; after **turning the speaker off**:

1. the sound is gone (that part is normal), but the program **never makes sound again**, while the
   song is still "playing";
2. opening Settings, clicking "Refresh devices" and switching back to "Follow system default"
   **still does nothing**;
3. switching to "Speakers (Realtek)" first and then back to "Follow system default" brings the sound
   back.

The user's words: "this behaviour is reasonable, right?" — it is not: after the speaker is turned
off, sound should go back to the built-in speakers by itself.

**How it was confirmed**

`MainWindow._on_poll()` calls `engine.sync_output_device()` every 3 seconds, which is exactly where
"go back to the speakers by itself" should happen. Looking at `engine.py` there are two checks:

* `sync_output_device()` starts with `if self._stream is None: return False` — when Bluetooth
  disconnects PortAudio stops the stream, and `_open_stream_now()` may also fail to open and clear
  `_stream` to None; once it is None, **nobody ever reopens it**, only
  `set_output_device()` (the user manually switching devices) forces a rebuild — that is the
  "switch to another output and back and it works";
* `_sync_device_now()` only looks at the index: `if wanted == self._stream_dev: return False`. After
  the speaker is turned off, PortAudio's device table loses an entry / has been re-enumerated
  ("Refresh devices" re-enumerates), the devices after it all shift forward, and **the speakers may
  land exactly on the old Bluetooth index** — same index, device changed long ago, and the program
  thinks "unchanged".

**Root cause**

Device identity was recorded only by "index", and nobody looked after "the stream is already dead":
in PortAudio the stream object is still there (or has been cleared to None), while the index
`Pa_GetDefaultOutputDevice()` gives may still point at the old position. The system has already
switched to the speakers; on the program's side one "unchanged" and it does nothing more, so silence
lasts until the user switches by hand.

**Fix**

1. `audio_devices.name_at(index, sd)`: gets the device name **currently** at an index (out of range
   / unavailable returns an empty string);
2. `AudioEngine` gained `_stream_name`, recorded when the stream opens successfully with **the
   device the config asked for**, cleared in `_close_stream_now()` / on a failed open;
3. `sync_output_device()` no longer short-circuits when `_stream is None` — it is left to
   `_sync_device_now()`;
4. `_sync_device_now()` has three new checks (order = priority): stream gone → `_recover_stream_now()`
   (reopen only when there is a track and it was playing: stopped / finished / exiting must never
   open a stream out of thin air); stream exists but `active is False` (PortAudio stopped it after
   the device disconnected) → `_reopen_now()`; same index **and** `name_at(index)` equals
   `_stream_name` counts as "unchanged", otherwise rebuild.
5. When the user explicitly specified a device and it cannot be opened, the existing
   `_device_fallback` semantics stay: after falling back to system default it does not retry every
   3 seconds (that would cut the sound off).
6. When `_reopen_now()` fails to open the stream it **no longer wipes `_playing` to False**
   (originally `was_playing and ok`): that only means "this device cannot be opened right now", the
   intent to play is still there — once wiped, `_recover_stream_now()` does not even meet its
   condition, and "refresh devices failed" really has nobody left to reopen it.

**Now pinned down**

* Six cases in `tests/test_device_loss.py` (the fake sounddevice's device table can be changed on
  the spot, the fake stream carries `active`): after the stream is taken away by the device
  polling reopens by itself on the new default; **an index clash with different device names must
  rebuild**; nothing changed means no blind rebuild; `active` False means reopen; nothing to play
  means not one stream may be created; and **after "Refresh devices" fails to open, the next poll
  must bring the sound back** (the full chain the user reported). The first two were verified by
  reverting `_sync_device_now()`'s decision to the old form, the last by reverting `_reopen_now()`
  to `was_playing and ok` (both go red).

<a id="t80"></a>
## T80. The Recycle Bin entry: open the system Recycle Bin, do not build our own

**Symptom**

Deleting songs / images always "sends them to the system Recycle Bin, restorable", yet the UI had
**no entry at all** to get back there: the user only notices after deleting by mistake and has to
open Explorer themselves and dig "Recycle Bin" out on the left.

**Two paths discussed**

1. **Building our own Recycle Bin UI**: that means keeping an extra ledger (who, when, from which
   folder it was deleted, where the backup went) and implementing "restore / empty completely"
   ourselves. That ledger easily disagrees with the real disk state (the user deleted other things in
   Explorer later, deleted the backup folder, changed machines), and what the user actually wants is
   just "I deleted by mistake, help me get it back".
2. **Only the entry**: `explorer.exe shell:RecycleBinFolder` opens Windows' own Recycle Bin. It knows
   **every** file deleted by any program (including the ones the user deleted in Explorer);
   restoring / emptying is the system's job, and we do not have to write a single line of ledger
   code.

**Fix**

* `recycle.RECYCLE_BIN_TARGET = "shell:RecycleBinFolder"` + `recycle.bin_command()` (extracted so it
  can be unit-tested) + `recycle.open_bin()`: headless / non-Windows always returns `False` and
  **never** pops Explorer at the developer;
* the command is passed to `subprocess.Popen` as **one whole string** (`shell:` has a colon; quoting
  token by token makes explorer fail to recognise it, see [T33](#t33));
* UI: a small icon-only button `ui/bin_button.RecycleBinButton` to the right of ⚙ in the header —
  the trash-can icon is drawn in `paintEvent` (lid + body + three vertical grooves) with colours
  from `theme.TEXT` / `theme.MUTED`, following theme changes automatically; **do not copy Windows'
  Recycle Bin artwork** (that is Microsoft's graphical asset);
* clicking it goes through `MainWindow.open_recycle_bin()`; if it cannot open, the status bar says
  one line 「打不开系统回收站：可以用资源管理器左侧的「回收站」」 — clicking and nothing happening
  looks most like the program being broken.

**Now pinned down**

* Seven cases in `tests/test_recycle_bin.py`: the command is `shell:RecycleBinFolder`, headless
  starts not one process, a normal environment starts one explorer, the button is in the header and
  its tooltip states "anything deleted can be restored there", clicking it goes through
  `recycle.open_bin()`, a failure to open says one line in the status bar, and the icon paints in
  both the dark / light themes.

<a id="t81"></a>
## T81. Pressing `Delete` while viewing an image deletes the photo on screen

**Symptom**

With the slideshow running, the user clicks the photo to look more closely (or just clicks by
accident), then presses `Delete` — the photo in front of them goes to the Recycle Bin and the wall
switches straight to the next one.

The user's request was blunt: "**the Delete key will not delete any image, music or file. Because
there are dedicated delete buttons.**"

**Root cause**

In `_handle_key`, `Delete` had a dedicated branch: focus on the photo wall (which it is after
clicking an image) → `delete_current_image()`. That was designed for "the feel of the Delete key on
the picture", but it tied "click the image to look closely" together with "I want to delete this
one": the focus precondition is invisible to the user, while one press of Delete costs a photo.

**Fix**

* `_handle_key` returns `False` for `Delete` directly (**deletes nothing**);
* the F1 shortcut table (`shortcuts_dialog.SHORTCUT_ROWS`) drops that row, and `CODE_KEYS` in
  `tests/test_shortcuts.py` drops it too;
* deleting a song / image is left to buttons only: the row-end "Delete" in the playlist and
  "Delete photo" under the image — the words are plainly written on the button, which is what a
  "visible consequence" operation is;
* comments updated in step: `playlist_panel.TrackList`, `slideshow.mousePressEvent` (clicking an
  image still takes focus, but only so that keys do not land in the search box, **not because it is
  preparing to delete**).

**Now pinned down**

* `tests/test_image_actions.py::test_delete_key_after_clicking_image_deletes_nothing`: clicking the
  image and pressing `Delete` with focus on the wall, the file must still be there, the wall still
  shows that image, and the notice bar must not pop a single character (changing that branch of
  `_handle_key` back to `delete_current_image()` turns it red at once).
* `tests/test_shortcuts.py::test_delete_key_is_a_no_op`: not in the table and `_handle_key` does not
  accept it.

<a id="t82"></a>
## T82. In the English UI the “Playback” menu is still Chinese

**Symptom**

After switching the UI to English, the first line of the `Playback` menu was still
「播放 / 暂停（空格）」.

**Root cause**

Menu items are not widgets; they go through the separate `root.findChildren(QAction)` lookup pass
inside `localize()`: the catalogue only had 「播放 / 暂停」 as used by the shortcut table, not
「播放 / 暂停（空格）」 as used by the menu — a miss returns the Chinese unchanged, **without
crashing or reporting**, and only the eye can catch it. And `test_i18n_source.py` only scans literals
inside `tr("…")` / `trf("…")`; it cannot see the Chinese written straight into `QAction(...)` in
the menus.

**Fix**

* `i18n_catalog.CATALOG` gained `"播放 / 暂停（空格）": "Play / pause (Space)"`;
* a real guard was added,
  `tests/test_i18n.py::test_every_menu_action_is_translated`: after switching to English it scans
  every `QAction` in the whole window tree, **any Chinese at all counts as red**, and asserts that
  English sentence really is there (preventing anyone from changing that literal back).

<a id="t83"></a>
## T83. How to keep the waveform colour's “Random” option from turning into a fixed colour

**Symptom (a request from the user)**

"These two waveform colours are fixed right now. If we add an option called 'Random' and set a time
for it, say changing automatically at random every 10\~60 seconds, would that be cool? Default the
random interval to 30 seconds."

The request itself is not complicated, but it has three wrong turns that are easy to take, each
making the user feel "Random is not working at all":

1. **Writing the drawn colour into `config.json`**: reopening the program reads that one colour and
   it never changes again;
2. **Looking the palette up again from the config on a theme change**: `viz_color_wave` stores
   `random`, `theme.wave_preset("random")` does not recognise it → falls back to eye-care green, and
   the user clicking "Dark / Light" once "breaks" the randomness;
3. **Putting `random` into `theme.WAVE_PRESETS`**: every entry of that table is checked by
   `tests/test_wave_colors.py` as a real colour value for brightness / saturation / hue spacing, and
   one more entry would need an exception made for it.

**Fix**

* `theme.RANDOM_PRESET = "random"` is only a **sentinel value** and never enters the palette table;
  that item in the combo box is added by `ColorCombo.add_random()`, with its chip painted as a
  four-colour gradient (`paint_random_chip()`) — a single colour would make people think "the random
  result is that colour";
* the config stores the sentinel value; **which colour was drawn lives only in
  `MainWindow._random_colors`**, with `_color_name()` the only exit and `_paint_wave_colors()` the
  only place that paints — `_apply_wave_colors()` (settings changed) and `_apply_theme()` (theme
  changed) both go through it, so a theme change is only "re-render the same draw in the theme's
  colour values" and does not redraw;
* a `QTimer` runs `_rotate_random_colors()` every `viz_random_seconds`, each time **drawing a
  different colour from the last one**, and never one of the colours currently used by the other two
  (in the same colour, "which one is live" and "which one is a button" can only be told by shape,
  see T70);
* the range is defined once in `config.py` (`WAVE_RANDOM_SECONDS/MIN/MAX`), the Settings label reads
  「随机换色间隔（1\~60 秒）」, and reading the config clamps with `clamp_number()` (a hand-edited
  `config.json` with 0 / 9999 is covered too);
* **the UI accent colour is not given Random at first** (`fill_wave_colors(..., allow_random=False)`):
  every change of it re-applies QSS to the whole window (\~4 ms, T72). This item was **overturned by
  T85** — the user explicitly asked for "all three colours random"; now all three can be chosen,
  with the interval defaulting to 8 seconds and the lower bound opened down to 1 second for the user
  to decide.

**How it was confirmed**

* `tests/test_random_colors.py`: the config stores the sentinel value, the timer interval follows
  the config, 30 consecutive draws produce at least 6 colours with every draw differing from the
  previous one, when all are random they never clash, after a theme change `_random_colors` and the
  colours on screen are unchanged, the timer does not start for fixed colours, and a hand-edited
  interval is clamped back to the lower bound / upper bound / default.
* This item was later extended by **[T85](#t85)** to three places (accent included), default
  8 seconds / range 1\~60; the specific numbers follow T85.

<a id="t84"></a>
## T84. In the English UI the Settings dialog is 1903px wide and the buttons on the right fall off screen

**Symptom**

After switching to English and opening Settings: the window needs **1903px** at its narrowest, which
a 1366 laptop screen cannot hold at all — the window is cut off by the screen, the "Save" on the
right is invisible, and the user can only drag the window left and right.

**How it was confirmed**

Measuring `SettingsDialog.minimumSizeHint().width()` twice (once in Chinese, once in English):
Chinese 896px, English 1903px; then printing each row's children's `minimumSizeHint()` page by page,
it is obvious at once: the "waveform colours" row on the `播放与显示` page needed 1308px and the whole
page 1340px, while **the same row** needs only 636px in Chinese.

**Root cause**

Without wrapping, a `QLabel`'s `minimumSizeHint()` is **the width of the whole sentence**, and this
row has, besides that hint, two labels (240 / 252px) and two `ColorCombo`s (198px each). The Chinese
「动态 #2e8b57 · 整曲 #c08081」 just fits, while the English `Live #2e8b57 · track #c08081` needs
336px — 1308px in total. A `QHBoxLayout`'s minimum width is **the sum** of those, the tab follows and
gets wider, and the whole dialog can only get wider with it. (Same family: one unwrapped English hint
can push the Settings dialog wider; §5-A item 4 records this rule too.)

**Fix**

1. `color_hint.setWordWrap(True)` — the minimum width of this row immediately drops to only the two
   combo boxes;
2. but after wrapping it became the only "elastic item" in the row, squeezed to 60\~80px — one
   character per line — at the narrowest window. So `setMinimumWidth(150)` was added: exactly two
   lines in English, readable;
3. the rest of the hint text (`objectName=timeLabel`) uniformly decides after `i18n.localize()` and
   by real width whether to wrap (only above 560px): the Chinese sentences are all short and stay on
   one line, moving the dialog width not one pixel.

Result: English 1903 → **1186px**, Chinese still **896px**. (Later T85 added
「随机（默认）」 to all three colour combos, each combo grew 24px, and the colour hex hint was moved
to a line of its own, making English **1059px**.)

**Now pinned down**

`tests/test_i18n.py::test_settings_dialog_fits_a_1366_screen_in_english` pins
"English at its narrowest ≤ 1200px, Chinese ≤ 1000px" (building the dialog once per language and
measuring `minimumSizeHint()`); AGENTS §5-A item 4 gained "hint text is always allowed to wrap, but
must keep a readable lower bound".

<a id="t85"></a>
## T85. After making all three colour defaults “Random”, the defaults / ranges had to be redone together

**Symptom (the user's second round of feedback)**

Three Settings screenshots + six requests:

1. the three adjustable colours (live waveform / full-track waveform / UI accent) **default to
   「随机」**, and that item must sit **at the top** of each combo box, named 「随机（默认）」 — "if
   the default is all three colours changing randomly, that will look better";
2. the 「随机换色间隔」 row and 「界面强调色」 **swap places**;
3. compare waveform rows **2\~10, default 6**; random colour interval **1\~60, default 8**; status
   dwell time **6\~60, default 8**; single-track duration limit **60\~600, default 180**;
4. **the lower bound of "compare waveform rows" raised from 1 to 2**: at 1 it is not comparing any
   more, yet the left side still uses compare mode's smaller row heights — looking like "compare is
   on but not working", so the 1 setting is meaningless.

**Root cause**

1. the defaults of `viz_color_wave / viz_color_bar / ui_accent` were three fixed presets (green /
   plum / orange), with 「随机」 merely an optional 13th item at the end;
2. `ui_accent` was not **given Random** (T83's decision: every accent change re-applies QSS to the
   whole window), and the user explicitly asked for all three alike;
3. those numbers' old defaults / ranges were set in the previous round (10 / 30 / 15 / 5\~600); in
   this round the user gave a new value for each;
4. `COMPARE_ROWS_MIN = 1` allowed "only the one playing", which is exactly the state the user called
   "meaningless".

**Fix**

1. `theme.DEFAULT_WAVE_COLOR / DEFAULT_BAR_COLOR / DEFAULT_UI_ACCENT` all point at
   `theme.RANDOM_PRESET`; **a separate `theme.FALLBACK_PRESET = "green"`** was established for the
   fallback colour when `wave_preset()` does not recognise a name — defaults and fallback are two
   different things from then on; mixing them raises `KeyError: 'random'`;
2. `RANDOM_LABEL = "随机（默认）"`, `ColorCombo.add_random()` became `insertItem(0, ...)`, and
   `fill_wave_colors()` adds random first and then the 18 presets; all three combos go the same way
   (the `allow_random` parameter is deleted);
3. the main window's `_COLOR_KEYS` gained `accent`: `_color_name("accent")` resolves the random
   result, and `_rotate_random_colors()` goes through `_apply_theme()` when the accent changed
   (repainting both waveforms in passing); when drawing, the three avoid each other and never clash
   into one colour;
4. `config.py`: `WAVE_RANDOM_SECONDS = 8.0` (range 1\~60), `STATUS_SECONDS = 8.0` (range 6\~60),
   `TRACK_MINUTES_MIN = 60`, new `COMPARE_ROWS_MIN/MAX/DEFAULT = 2/10/6`; `DEFAULTS` writes
   `"random"` for the three colours and uses `COMPARE_ROWS_DEFAULT` for `compare_rows`;
5. `_migrate()` raised to **v6**: only configs **still at the old defaults** are changed to the new
   defaults (`green`/`plum`/`orange` → `random`, 10 → 6, 15 → 8, 30 → 8), clamping out-of-range
   hand-edited values back to the new lower bounds in passing (duration < 60 → 60, dwell < 6 → 6);
6. Settings: the `强调色` row moved up before `随机换色间隔`; compare rows 2\~10, the label and tooltip
   both rewritten as "2 rows = currently playing + 1 to compare, 10 rows = currently playing + 9 to
   compare".

**Two things fixed along the way**

1. **The colour hex hint moved to a line of its own**: after all three combos gained
   「随机（默认）」 the first item grew longer and each `ColorCombo`'s `minimumSizeHint()` grew from
   198px to 222px — that row (two labels 240 / 252 + two combos + the hex hint) again reached
   **1234px** in English. `color_hint` was moved to **a separate line below** the colour row
   (English 1059px, Chinese 896px unchanged); it is a reference value anyway and reads better on its
   own line;
2. **Closed windows must not keep recolouring**: with all three random by default, every window
   carries an 8-second `_random_timer`. Old windows still alive in tests kept drawing colours and
   calling `_apply_theme()` inside `processEvents()`, while `theme.set_mode()` is **process-wide** —
   it changes "what theme is now" back to its own config value, so a new window just switched to
   light gets changed back to dark; what the user saw was "clicking Dark / Light does nothing"
   (`test_theme_toggle` red in a full run, green on its own). `closeEvent` stops `_random_timer`: in
   real use there is only one window, but "a closed window does no more work" should hold anyway.

**Now pinned down**

`tests/test_random_colors.py` (13 cases: default 8 seconds / range 1\~60, all three default to
`random`, 「随机（默认）」 first, all three combos have random and the interval works on demand, the
accent's random really re-applies QSS), `test_compare_rows.py` (rows 2\~10, out-of-range clamped to
2), `test_status_seconds.py` (default 8, clamped to 6\~60), `test_settings_ranges.py` (all four ranges
written on the labels), `test_i18n.py` (English 1059px ≤ 1200), `test_theme_mode.py` (in light mode
it compares against the preset **the window itself drew**, not `theme.DEFAULT_*`).

<a id="t86"></a>
## T86. Favorites: a whitelist of paths, a “Favorites only” view and m3u8 export

**Requirement (from the user's words)**

1. every row in the playlist and every photo on the wall can be clicked with a ♥ to "like", clicked
   again to un-like;
2. there is a "only show what I like" view, one for music and one for images;
3. favoriting **does not copy files**; the original stays where it is;
4. favorited songs can be exported into a track list for listening in other players **on this
   computer** (Windows Media Player / VLC) — the list stores local absolute paths, and copied to a
   phone / another machine not one of them plays (T97).

**Why a separate file `favorites.json` and not stuffed into `config.json`**

`config.json` is **settings**: small, hand-editable, with `DEFAULTS` / `version` migration, written
automatically every 3 seconds. Favorites are **user data** whose entries grow to thousands — mixed
together it means rewriting a big blob of JSON every 3 seconds, and "restore defaults" would wipe
favorites along with it. Kept apart: a broken favorites file only loses favorites, settings stay.

What is stored is only **absolute paths** (not symbolic links: `mklink` needs administrator rights /
developer mode, the last thing a portable program wants; and if the user moves the folder in
Explorer, the link breaks with no visible reason).

**Never auto-clean (the same philosophy as the folder list)**

With an external drive unplugged or a NAS switched off, those files are only "temporarily absent";
the program should not decide for the user that "these favorites are no longer wanted". Only two
things change the records: ① the user clicking ♥; ② **our own** buttons really deleting (→
un-favorite) or moving (→ rename) that file.

**Four traps hit**

1. **The bottom button row pushed wider**: at first both 「♥ 收藏」 and 「只看收藏」 were squeezed into
   the photo wall's bottom row, making the English row in a 980 narrow window
   `Open folder / ♥ Favorite / Favorites only / Pause / Full screen / Delete photo` while the right
   column is only 469px — `QHBoxLayout` squeezed silently and the text clipped to `Favorites…` (the
   old T35 trap, and `test_image_caption`'s "rotate follows next" went red too). Fix: 「只看收藏」
   follows the **path caption row** (a 12px small button on the right; the path was going to be
   elided anyway), and the bottom row stays at 8 buttons. When fullscreen collapses the chrome it
   collapses the whole row (`_caption_row`), otherwise the caption would be gone while its button
   still hung on screen.
2. **"The full set is empty" ≠ "not scanned yet"**: `_music_tracks()` used to be
   `self._all_tracks or list(self.playlist.tracks)`, and after unplugging the drive the full set is
   **0 tracks**, so every time it was treated as "not scanned yet" and fell back to the old tracks
   in the playlist — the list could never be emptied. Changed to a separate `_all_tracks_ready`
   flag: once scanned it is True (even if the result is 0 tracks).
3. **After filtering to empty, switching back gives a black wall**: `SlideshowWidget._apply_favorites()`
   cleared `_cur_path` when filtered to 0 images, and switching back to "Show all" only recomputed
   `_images` without refilling an image — the screen stayed black. Now the end says "no current
   image, but the list has images again → `_show_first()`".
4. **That one button hanging in the middle of an empty image library**: the caption row collapses
   entirely when there are no images (`slide_caption.hide()`), but 「只看收藏」 stayed visible —
   with no image folder added, a single 211px button floated in the middle of the right column's
   row, looking like the interface was broken. Now `_sync_image_controls()` decides by
   `slideshow.total_images`: no image at all and **not** in the 「只看收藏」 state → collapse; in the
   「只看收藏」 state keep it (it then reads 「显示全部」, the only way back to the full view).
   Also the height of `_caption_row` was pinned to `SlideCaption.HEIGHT + 1`: with both children
   hidden the row has only sizeHint left to hold it, and `QVBoxLayout` squeezes it to **0 high**,
   making `test_dpi_layout.py::test_no_widget_is_squeezed_to_zero` immediately report "a visible
   widget was squeezed away".

**Things not to do**

* do not add "the file is gone so delete this entry" auto-cleanup to favorites;
* do not call `reload_library()` when switching views (rescanning 15000 tracks takes ten-plus
  seconds; clicking ♥ would wait ten-plus seconds);
* do not write `favorites.json` into `config.json` (see above);
* the export **suffix is chosen by the user** and **the suffix decides the encoding** (T89 corrected
  this item): `.m3u` = UTF-8 **with BOM**, `.m3u8` = UTF-8 **without BOM**. The old sentence
  "`.m3u` is written as system ANSI" was wrong — the suffix does not decide the encoding, our own
  `open(..., encoding=...)` does; the real cause of mojibake was Windows Media Player guessing system
  ANSI when there is no BOM.

**Now pinned down**

`tests/test_favorites.py` (16 cases: save / load round trip, case-insensitive, a broken file only
loses favorites, a failed write returns False and leaves no temp file, rename keeps order, delete is
idempotent, Chinese and `#EXTINF` in m3u8, the geometry of the row-end ♥, switching views does not
rescan, un-favoriting in the favorites view disappears on the spot, reopening the window still
recognises it, exporting an empty list writes no file, headless opens no save dialog, songs only,
filtering the photo wall to empty and switching back has images, favorites are cleared after our own
delete, the two buttons each in their place).

**A trap in a test itself (noted in passing)**: `test_export_headless_does_not_open_a_dialog`
originally only wrote `assert win.export_favorites_m3u() == ""`, relying on the environment's
`QT_QPA_PLATFORM=offscreen` to make `util.headless()` true. In a full `pytest tests` run the previous
module had already set offscreen, so it was green; **running that file alone tipped over** —
`headless()` false → `getSaveFileName()` really popped a modal → the test process hung at that
instant forever (showing as "no output, low CPU, never exits"). So every case verifying "headless
opens no dialog" must `monkeypatch.setattr(main_window_module, "headless", ...)` explicitly (in
`main_window` it is `from ..util import headless`, bound directly, so the patch must go on its own
name, the same treatment as `test_open_dir.py`); do not rely on the environment variable.

<a id="t87"></a>
## T87. During the screensaver the two columns suddenly stop being equal: a long track name widens the left column

**Symptom**

Reported by the user (with screenshots):

1. "the music window on the left is much bigger than the picture window on the right. I never saw
   that before… I worked out when it happened: after this screensaver of mine, it kept playing, and
   after about thirty or forty minutes I came back and the two left / right windows were suddenly
   unequal. A while later they became equal again by themselves."
2. the music-side filter reads 「♥ 收藏」 while the image side reads 「Favorites only」 — the two
   languages do not match; and **neither** has a tooltip, so the user has no idea the feature
   exists.
3. the photo wall's bottom button reads 「♥ 已收藏」, while the playlist row end draws a red heart —
   "make the red heart on the left the primary one; clicking the heart means favorite, not clicking
   means not favorite".

**How it was confirmed**

* A 1400px-wide main window was built and `_left_widget.width()` / `slideshow.parentWidget().width()`
  measured: normally **679 / 679**; after replacing `title_label`'s text with a long track name it
  became **899 / 459** (the right column exactly at its minimum width).
* `title_label.minimumSizeHint().width()` reported **1734** for that long title — `QHBoxLayout` can
  only satisfy the left column's minimum width first and gives what is left to the right column.
* Reproducing when it happens: shuffle lands on **a track with a particularly long title** (a
  filename like `艺术家-曲名(Transcr. …)`); on the next track with a short name the two columns go
  back to 5:5 by themselves — exactly the "a while later it was fine again" the user described. The
  40 minutes of the screensaver were just music playing and had nothing to do with the screensaver
  itself.

**Root cause**

`title_label` is an ordinary `QLabel`. Without eliding or wrapping, a QLabel's `minimumSizeHint()` is
**the width of the whole sentence**; and when `QBoxLayout` distributes space it satisfies each
column's minimum width first — the 5:5 of `root.addWidget(left, 5)` / `addWidget(right, 5)` only
takes effect **after the minimums are met**. So one long title can raise the left column's minimum
width past 1700px and the right column only gets its minimum (459px). The subtitle had taken this
lesson long ago (`sub_label` has `QSizePolicy.Ignored` + elides itself); the track name row was
missed at the time.

**Fix**

1. New `ui/elided_label.py` `ElidedLabel`: `sizeHint()` is computed **from the full text** (shown in
   full when there is room), `minimumSizeHint()` reports **0** horizontally (does not widen the
   layout when squeezed), and `resizeEvent` writes
   `elidedText(..., ElideRight)` for the current width, with `setToolTip(full text)` when elided.
   The track name row now uses it.
2. **Do not use "elidedText first then setText"** (the first version did exactly that and tipped
   over on the spot): a QLabel's `sizeHint()` follows the current text — elide → sizeHint shrinks →
   the layout narrows the label further → more elision, an infinite loop that shrinks itself. Measured
   in a 1200-wide window the title ended up only 60px wide, with even `Nothing playing` elided to
   `Nothing p…` (`test_i18n.py` went red on the spot). `ElidedLabel` separates sizeHint from the
   displayed text, which breaks the loop.
3. The filter buttons on both sides worded alike: Chinese 「只听收藏」/「只看收藏」 (one is songs, one
   is images), English **both `Favorites only`**; both carry a tooltip explaining "what clicking
   does" (a new entry in invariant 21's exception list — four characters alone do not reveal that it
   is a filter switch).
4. The photo wall's favorite button **draws only a heart**: in `ui/heart.py`, `heart_path()` /
   `paint_heart()` is the single drawing, and the row-end ♥ calls it too (`heart_path` was moved over
   from `playlist_panel` in passing). Hollow = not favorited, solid red = favorited, identical in
   both places. The `text()` of `HeartButton` holds one space: **a `QToolButton` with purely empty
   text is 25px high**, while the text buttons beside it are 21px — that one button would raise the
   whole row by 4px (measured in `sizeHint`). The tooltip has two sentences by state ("add this image
   to favorites" / "favorited: click to remove it from favorites").

**Now pinned down**

* `symmix/ui/elided_label.py` (new), `symmix/ui/heart.py` (new), `symmix/ui/main_window.py` (the
  track name uses `ElidedLabel`; `_set_title()` only handles the full text; the favorite button
  became `HeartButton`; the two filters' tooltips are in `_sync_image_controls()`),
  `symmix/ui/playlist_panel.py` (the row-end ♥ calls `heart.paint_heart`; the header one became
  「只听收藏」 + tooltip), `symmix/ui/slideshow.py` + `i18n_catalog.py` (the empty-wall copy and its
  English).
* `tests/test_ui_labels.py::test_long_track_title_elides_instead_of_squeezing_the_photo_wall`
  (1440 → after a long track name the two columns' widths are **identical pixel for pixel**, the
  title ends with `…` and the tooltip is the full text);
  `tests/test_favorites.py::test_favorites_filters_are_worded_and_hinted_the_same` (in both Chinese
  and English the two filters are worded alike and both have tooltips);
  `test_image_favorite_buttons_are_in_their_own_places` gained "only a heart, no text" and the
  tooltips after state changes; `test_ui_labels.py::test_self_explanatory_buttons_have_no_tooltip`
  gained the reverse assertion "the favorite one keeps its tooltip".
* `AGENTS.md` invariants 21 / 38 synced.

<a id="t88"></a>
## T88. After clicking “Show all”, “Next” still plays favorites: the image pool did not widen with the view

**Symptom**

Reported by the user (their words):

> For example, I have favorited 5 images right now and play only the favorites; playing them one by
> one is fine. But if I click "Show all images" and then click next, it does not go straight into
> the full image list; instead it plays those 5 favorited images to the end and only then jumps to
> the full list. And the music favorites on the left do not have this problem. Now when listening to
> favorites it plays only the favorited tracks; as soon as I turn favorites playback off, it plays
> the next track directly and no track has anything to do with favorites any more.

**How it was confirmed**

* `SlideshowWidget` given 6 images of its own with 3 favorited → `set_favorites_only(True)` (1 image
  in front, 2 others packed in the pool) → `set_favorites_only(False)`: in the old code `wall._pool`
  still held **those 2 favorites**, with not one other image able to get in.
* After switching back to "all", calling `_take_path()` 5 times in a row returned only favorites
  (old) / exactly the 5 images in the full set not yet seen (new). This is already pinned in
  `test_switching_back_to_all_widens_the_pool_immediately` (changing `widened` to `False` turns it
  red at once).

**Root cause**

For the pick-up pool, `_apply_favorites()` only did **subtraction**:

```python
keep = {path_key(p) for p in self._images}
self._pool = [p for p in self._pool if path_key(p) in keep]
```

That is right when narrowing (clicking "Favorites only", un-favoriting one image), but when
**widening** (clicking "Show all", favoriting a new image) the pool still holds "the rest of the
favorites", while `_take_path()` only refills from `_images` once the pool is **empty** — so the
remaining favorites get played one by one before any other image has a turn.

Why the music side has no such fault: that side goes **by list index** (`Playlist.next_index()`);
when the view changes, the next "next track" lands directly on the neighbouring position in the new
full set; there is no such thing as "a small hand of cards already prefetched".

**Fix**

When widening, restock the pool with "images not yet seen in this view", and **shuffle once** after
restocking:

```python
widened = len(self._images) > len(old_visible)
self._pool = [p for p in self._pool if path_key(p) in keep]
if widened:
    seen = {keys already in the pool} | {history} | {forward} | {the current image} | {the one being prefetched}
    self._pool += [p for p in self._images if path_key(p) not in seen]
    random.shuffle(self._pool)
```

Three points:

1. **Only add "not yet seen"**: `history` / `forward` / the image already on the wall do not enter
   the pool, otherwise "Next" would replay what was just seen first (conflicting with T53's "walk
   the original path back, then draw new cards").
2. **Shuffle after restocking**: the pool is a shuffled deck by definition (`set_images` / `_take_path`
   both shuffle when refilling); without shuffling the "newly exposed images" are laid out in one
   block after the favorites — the symptom is the same as unfixed, only fewer times.
3. **`_all_images` must not be touched**: switching views remains "picking a subset from the same
   order", and switching back to "all" shows the user the same order as before (T86's established
   behaviour).

**Now pinned down**

* `symmix/ui/slideshow.py`: the `widened` branch + comments in `_apply_favorites()` explaining why
  only "not yet seen" may be added and why it must be shuffled; docstring item ① became "changes
  along with it".
* `tests/test_favorites.py::test_switching_back_to_all_widens_the_pool_immediately` (6 images with
  3 favorited → after switching back to all the pool must hold 5 and include every un-favorited
  image; calling `_take_path()` 5 times in a row uses up exactly those 5). That file now holds 18
  cases.
* `AGENTS.md` invariant 38 gained one item (when the view widens the pool must be restocked too).

<a id="t89"></a>
## T89. The exported list should open in Windows Media Player on double-click: only `.m3u8` was possible

**Symptom**

Reported by the user (their words):

> This can be changed, i.e. when saving you could pick different file suffixes.

The earlier sentence was:

> If you want it to open in Windows Media Player on double-click, I can add one more compatibility:
> save `.m3u` by default and write it as UTF-8 with BOM (Windows respects the BOM, Chinese does not
> come out garbled), with `.m3u8` still available as an option.

In other words, the T86 version made export "only `.m3u8`, suffix and filename hard-coded": in
`getSaveFileName()` there was a single filter `M3U8 播放清单 (*.m3u8 *.m3u)`, the default name
hard-coded to `Symmix 收藏.m3u8`, and the user could neither pick a type in the save dialog nor see
"which one is for which player".

**How it was confirmed**

* Reading the first 3 bytes of the finished file: `.m3u` must be `EF BB BF` (UTF-8 BOM), `.m3u8` must
  **not** be.
* `tests/test_favorites.py::test_write_m3u_picks_the_encoding_from_the_suffix` asserts against the
  bytes; `test_save_dialog_offers_both_suffixes_and_defaults_to_m3u` replaces `QFileDialog` with a
  fake class that only records its arguments and checks "both items are in the combo, the default is
  `.m3u`, and choosing `.m3u8` appends `.m3u8`".

**Root cause**

T86's docstring said "`.m3u` is written as system ANSI, and Chinese turns garbled as soon as it is
saved" — **that sentence was wrong**: the suffix does not decide the encoding, our own
`open(..., encoding="utf-8")` does. The real cause is that **Windows Media Player (the new MSIX
version) guesses the system ANSI encoding when the list has no BOM**, so the same UTF-8 file is
fine in VLC and complete mojibake there; while `.m3u8` is merely the **naming convention** for a
"UTF-8 playlist" (VLC / foobar2000 / iTunes all read it that way) and enforces nothing by itself.

So what was missing was not "the encoding was not chosen right" but **two independent things tied
together by one `encoding="utf-8"`**: the suffix (the user must be able to choose) and the BOM (the
player must be able to recognise it).

**Fix**

1. **The suffix is chosen by the user**: two filters in the save dialog, defaulting to `.m3u`:
   * `M3U 播放清单（Windows 媒体播放器）(*.m3u)` ← the default item, default filename
     `Symmix 收藏.m3u`;
   * `M3U8 播放清单（UTF-8 无 BOM，VLC / foobar2000 / iTunes）(*.m3u8)`.
2. **The suffix decides the encoding**: in `favorites.write_m3u()`,
   `encoding = "utf-8" if path.endswith(".m3u8") else "utf-8-sig"` — `.m3u8` stays without BOM (some
   old players treat the BOM as part of the first line's content, so `#EXTM3U` is not recognised),
   everything else (`.m3u`) gets the BOM (the only "this is UTF-8" hint Windows has).
3. **Appending the suffix is a pure function**: `favorites.with_playlist_suffix(path, preferred)`
   (domain layer, unit-testable): already has `.m3u` / `.m3u8` (case-insensitive) → not one
   character changed; no suffix at all → append the chosen one; some other suffix typed (`.txt`) →
   the user is obeyed there too, never renamed silently. `export_favorites_m3u()` uses its return
   value as the path in the receipt — the filename in the receipt must be the one on disk, and an
   appended `.m3u` must be visible to the user.

**Now pinned down**

* `symmix/favorites.py`: `M3U_SUFFIX` / `M3U8_SUFFIX` / `PLAYLIST_SUFFIXES`,
  `with_playlist_suffix()`, and `write_m3u()` choosing the encoding by suffix (with a comment stating
  the correction "the suffix does not decide the encoding").
* `symmix/ui/main_window.py`: the menu item became `导出收藏的歌曲（M3U / M3U8）…`, the statusTip
  explains which one is for which player; `export_favorites_m3u(target, *, suffix="")` goes through
  the two filters.
* `symmix/ui/i18n_catalog.py`: the new copy (including both filter names) got English, and the old
  four entries were deleted.
* `tests/test_favorites.py` gained 4 cases: encoding by suffix (including the BOM bytes), the suffix
  pure function, exporting with no suffix lands on `.m3u` with a BOM, and the save dialog's two
  filters + default item (22 cases at the time; T90 / T91 / T92 later added up to 25).

<a id="t90"></a>
## T90. In the favorites view the button still says “Favorites only”: the hint says exactly the opposite

**Symptom**

Pointed out by the user with two screenshots (their words):

> The icon in screenshot 2 is "show all", and its tooltip is accurate; in screenshot 1 the wording is
> not very suitable — it should be written in the "show all" style, like "play all", and the tooltip
> should describe it too, something like "click to play all music".

Screenshot 1 = the one on the playlist title row: already switched into "My favorites", yet the
button still says 「只听收藏」 and its tooltip still reads 「点这里可以只听收藏里的歌曲（再点一下恢复
全部）」.
Screenshot 2 = the one on the image side: after switching it says 「显示全部」 and its tooltip says
「点这里恢复显示全部图片」 — both sentences match "what happens when clicked".

**How it was confirmed**

* Favoriting one song → clicking the title-row button → the list title becomes "My favorites", but
  the button text **did not change**: hovering then still reads "click here to only listen to
  favorites", while it is currently in the favorites view — the user is already standing on "the
  result" while the hint is still describing "how to get there".
* `tests/test_favorites.py::test_favorites_toggle_says_what_the_next_click_does` grabs the text +
  one tooltip in each of the two states, once in Chinese and once in English.

**Root cause**

That button's text and tooltip were **written once when the widget was built**
(`setText("只听收藏")` + `setCheckable(True)` + `setToolTip(...)`), after which only the checked
stripe showed the state. The image-side one is rewritten by `_sync_image_controls()` on every
`only` change — the two paths looked different, so only the music side ended up "saying the
opposite of what it does".

A second problem surfaced in passing: a checkbox ticks the four characters "Play all", reading like
"the Play all option is enabled", while what is really lit is the favorites filter — once the text
becomes an action phrase, the checkbox itself becomes a source of ambiguity.

**Fix**

1. **The text states "what it becomes when clicked"**, aligned word for word with the image-side
   one: not in "Favorites only" → the button reads "Play all"; in it → "Favorites only" (English
   `Favorites only` / `Play all`).
2. **The tooltip changes with the state too**: 「点这里只播放收藏里的歌曲（再点一下就是播放全部）」/
   「点这里就会播放全部歌曲」 (one set each in English). The old "click again to restore all" goes
   away with the text, so "the button says Play all while the hint still says Favorites only" no
   longer happens.
3. **It is no longer a checkbox** (`setCheckable(False)`, handling `clicked` instead of `toggled`):
   the same look as the image side's 「只看收藏 / 显示全部」 — it was always an **action** button.
   No state information is lost: the title on the left reads "My favorites / Playlist", plainer
   than a background stripe. The `favoritesToggled` signal stays (its argument = the state wanted
   after the click = `not self._favorites_only`), and the main window's path did not change one
   character.
4. **A language change must recompute**: in `PlaylistPanel.retranslate()`, call
   `_update_favorites_button()` **after** `i18n.localize()`. `localize()` only knows the original
   sentence in the `_zh_text` cache, and a dynamic button that is not recomputed gets the old
   state's sentence written back (hitting the same cache trap the third time, see T47 / invariant
   13).
5. **The receipt "the last track was not favorited" changed its wording too**: 「点「播放全部」就能
   看到它」 (it used to say "untick「只听收藏」" — from this version on it is not a checkbox and not
   called that).

**Now pinned down**

* `symmix/ui/playlist_panel.py`: `_update_favorites_button()` (one text + one tooltip per state),
  `set_favorites_mode()` refreshes text / tooltip / title together, a click computes "the state
  after clicking", and `retranslate()` recomputes once.
* `symmix/ui/main_window.py`: `set_favorites_mode()`'s docstring states that the text is the panel's
  job; the receipt in `_restore_last_track()` names 「播放全部」.
* `symmix/ui/i18n_catalog.py`: `播放全部` = `Play all`, the two new tooltips, the updated receipt,
  and the old 「点这里可以只听收藏里的歌曲（再点一下恢复全部）」 deleted.
* `tests/test_favorites.py`: `test_favorites_toggle_says_what_the_next_click_does` (performs a real
  click via `btn.click()`, checks text and tooltip in both states and with a Chinese / English
  switch, and asserts it is no longer a checkbox); the `isChecked()` assertions in the old
  `test_favorites_filters_are_worded_and_hinted_the_same` /
  `test_favorites_view_switches_without_rescanning` became text assertions; `test_favorites.py`
  later grew to 25 cases along with T91 / T92.

<a id="t91"></a>
## T91. With no images in favorites, “Show all” jumps into the middle of the path row

**Symptom**

The user put two screenshots side by side (their words):

> When there are no images in favorites and I click "show all", this button jumps to roughly the
> middle at the bottom. Look at screenshot 2: if there is at least one image in favorites and I
> click "show all", the button stays at the bottom-right and does not move. So the position of the
> "show all" button is not fixed, and this needs fixing — it should show at the bottom-right.

**How it was confirmed**

* Screenshot 1 (no images in the favorites view): the button is still two hundred-odd pixels from
  the window's right edge, sitting in the middle of the right column; screenshot 2 (favorites has
  images): it hugs the bottom-right corner.
* One measurement settles it (offscreen reproduction in a 1200-wide window): in the all view the
  button's right edge = the path row's right edge = 1186; switched to "Favorites only" with nothing
  favorited, the button's right edge drops to **968** — exactly "half the row width minus the button
  width".

**Root cause**

That `_caption_row` row has only two children: the caption text `slide_caption` (stretch = 1) and
this fixed-width button. With no images in the favorites view, `_sync_slide_caption()` `hide()`s the
caption text, leaving a single fixed-width button in the row; when **no child can eat the remaining
width**, `QHBoxLayout` does not push it to the row's end — it spreads the extra width as spacing
between items, so the button is placed in the (remaining) middle. With images present the caption
holds the stretch, all the extra width goes to it, and the button is at the right end.

**Fix**

When the caption text collapses, `insertSpacerItem()` an `Expanding` blank item in front of it
(`_sync_caption_spacer()`); when the text appears again, `removeItem()` that blank item. The layout
is touched only at the moment "the visibility really changed" (that `isHidden() != (not path)` check
in `_sync_slide_caption()`), not inserted every frame — that would mean re-laying out every frame.

**Now pinned down**

* `symmix/ui/main_window.py`: the two attributes `_caption_layout` / `_caption_spacer` +
  `_sync_caption_spacer()`; `_sync_slide_caption()` calls it in the same branch that toggles
  visibility.
* `tests/test_favorites.py::test_image_favorites_button_never_drifts_to_the_middle`: four states
  (all view / favorites empty / favorites has images / back to all) each measured once for
  "button right edge == path row right edge"; one pixel off turns it red.

<a id="t92"></a>
## T92. The export receipt used red text and reported a wrong “plus N favorite images”

**Symptom**

After exporting favorite songs, the user had a line of red text at the top-left (their words):

> I only have 4 songs right now, two favorited, and one image favorited. But when exporting the M3U
> file, the red notice it gave is unreasonable… first, the number is wrong. Second, exporting songs
> has nothing to do with favorite images; it should not mention what the favorited images are.
> Another problem: an export result like this should be a message. …because the top-left and
> top-right are normally red, and red text is only used when deleting files. So the position and
> colour of the export message feel wrong.

One more in passing: "About → what it can do" never mentioned ♥ favorites, nor that favorited songs
can be exported.

**How it was confirmed**

* A red bar = `NoticeBar` (the left one); in this project it only means "something went wrong with a
  file" (deleted / moved / cannot write); an export success occupying it is wrong in both colour and
  position.
* "plus 7 images" does not match reality: by invariant 38 the favorites list is **never auto-cleaned
  by `isfile()`** — the images the user deleted later are still a row in favorites, so
  `len(favorites.image_paths())` is naturally more than what can be seen on the wall.

**Root cause**

The receipt was written on the principle "saying one more sentence never hurts": `show_notice()` (red
bar) + `set_status()` both written, with `；另有 {count} 张收藏的图片不在里面` appended. But that
sentence has three problems: ① images have **nothing to do** with exporting songs; it answers a
question the user did not ask; ② that `count` is the raw length of the favorites list, which does
not guarantee the files still exist; ③ a success message occupies the "failure" colour.

**Fix**

1. The success receipt keeps one sentence only: `已导出 {count} 首收藏到：{path}`, **not a word about
   images** (one each in Chinese and English).
2. It goes to the **bottom-left status line** and collapses by `status_seconds`; no more
   `show_notice()`. The "no favorite songs yet" line drops to the status line as well — that is
   only a wrong order of operations, not a failure. **Only when the file really cannot be written**
   (`导出失败：…`) does the red bar + `seconds=0` pinned remain (invariant 6's failure class as
   before).
3. "About → what it can do" gained two items: the two ♥ favorites (music at the row end, images at
   the bottom of the wall / then use "Favorites only" on either side) and "favorited songs can be
   exported as M3U / M3U8 for other players". After the addition the English body got longer, so
   `_about_box()`'s minimum body width was raised from 560 to 640 (so a 768-high laptop screen can
   still reach "OK").

**Now pinned down**

* `symmix/ui/main_window.py`: the two receipts of `export_favorites_m3u()`, the two new items in
  `_about_body()`, and `label.setMinimumWidth(640)` in `_about_box()`.
* `symmix/ui/i18n_catalog.py`: English for the two new items, `另有 {count} 张收藏的图片不在里面`
  deleted, and `已导出 {count} 首收藏到：{path}` lost its `{extra}` placeholder.
* `tests/test_favorites.py`: `test_export_writes_only_songs` (the receipt is in the status line,
  **contains no "image"**, and the red bar is empty),
  `test_export_without_favorites_says_so_and_writes_nothing` (likewise),
  `test_about_mentions_favorites_and_export` (one each in Chinese and English; no Chinese mixed into
  the English).

<a id="t93"></a>
## T93. The two “中 / EN” buttons became one: clicking the one in use did nothing

**Symptom**

Pointing at that row of switches (their words):

> Right now this 中 and EN design is unreasonable: although it can be clicked, looking at how our
> interface shows things, two states of one icon would be more reasonable, right? Like light and
> dark, Chinese and English should also be one icon: click once switches off Chinese, click once
> switches off English; and when the mouse is parked there you can see the corresponding hint.
> Actually the current tooltip when the mouse is over 中 is right… but it is already Chinese now, so
> clicking it again does not respond; you have to click the English button to switch to Chinese. So
> I think merging these two into one icon is right.

**How it was confirmed**

* both buttons were `setCheckable(True)`, and `_update_lang_buttons()` set the "current language" one
  to checked; clicking the already checked one still called `set_language(same language)` — not one
  character of the interface changed, which reads as "clicking does nothing".

**Root cause**

Treating language as "two mutually exclusive options" (like radio buttons), while on this interface
it expresses **two states of one switch**; the "Dark / Light" button beside it was already the right
shape — "one button, text states which set is now, tooltip states what clicking becomes" — and the
two disagreed.

**Fix**

1. Only `btn_lang` is left (`objectName` still `headerToggle`, no longer `setCheckable`): the Chinese
   UI writes 「中」 and the English UI writes `EN`; one click calls `toggle_language()` to switch
   between the two.
2. The tooltip keeps the original two sentences (「界面语言：中文（点击切到英文）」/
   「界面语言：English（点击切到中文）」), rewritten by `_update_lang_button()` on every
   `retranslate()` according to the current language.
3. `_update_lang_buttons()` → `_update_lang_button()` (singular), and that call site in
   `retranslate()` follows.

**Now pinned down**

* `symmix/ui/main_window.py`: `btn_lang` / `toggle_language()` / `_update_lang_button()`.
* `tests/test_i18n.py::test_language_is_one_button_that_switches_both_ways`: clicking the same button
  twice returns to Chinese, `language` in `config.json` follows, both tooltips state "which way
  clicking switches", and it asserts it is no longer a checkbox. `test_window_switches_language_live`
  now checks `btn_lang.text() == "EN"`; the two language buttons in
  `test_dir_health.py::test_header_toggles_do_not_take_the_accent_colour` became this one.

<a id="t94"></a>
## T94. Un-favoriting the playing track in the favorites view: the list is empty but the song still sounds

**Symptom**

The user asked about a screenshot (their words):

> This song in the picture was a favorite at the start… I only play favorite tracks, and it was
> playing then. While it was playing I un-favorited it, un-favorited all the favorites. So there are
> no tracks left in the favorites list, and clicking next would not jump to the next track because
> there are no favorite tracks. But the track playing does not disappear automatically and I can
> still play it — that seems unreasonable… it is not in the playlist, but it should not be able to
> keep playing, and the top-left says "Not playing", which also says nothing is playing, yet this
> track can still be played. The behaviour is inconsistent.

The same feedback also had three wordings for the Settings dialog: the labels said "Default play
mode / Default visualisation" while the options did not mark which is the default; after marking
the default on the option the label should become "Play mode / Visualisation"; 「切换动画」→
「切换模式」, 「随机（每次不同）」→「随机切换（默认）」.

**How it was confirmed**

* Three things held at once in the screenshot: the list title "My favorites" with `0 首` beside it,
  "Not playing" at the top-left, the live spectrum still moving, and the whole-track waveform
  stopped at `0:12 / 5:33`. The interface says nothing is playing; there is sound in the ears.
* At code level: `_rebuild_music_view()` uses `playlist.set_tracks(..., keep_current=True)`, and
  `Playlist.set_tracks()` clears `current_index` to `None` when "the current track is not in the new
  set" — the audio path (`engine`) was not touched at all. The next `retranslate()` / any place
  resetting the title reads `playlist.current is None` and writes the title as "Not playing", with
  the previous path still left in the subtitle.

**Root cause**

"Un-favoriting" was treated as a pure view action ("the user clicked favorites, not turned the song
off"), so only the set was swapped and the playing track was left alone. But every other path in
this project is "**a song not in the list may not keep playing**": deleting the playing track → next
track by mode (`_drop_track()`); a whole folder unreachable → `_clear_now_playing()`. The favorites
view was the only exception, which produced this self-contradictory picture.

**Fix**

1. After rebuilding the list, `_rebuild_music_view()` checks one thing: `engine.path` still exists
   but is no longer in the new list, and **this song is still in the full library `_all_tracks`**
   (so it was only filtered out by favorites, not deleted / moved — the delete path `_drop_track()`
   has already worked out the next track, do not grab a track change here) → `_drop_orphan_playback()`.
2. `_drop_orphan_playback()`: if other songs remain in the list, `play_index(0, autoplay=whether it
   was playing)` carries on; if none remain, `_clear_now_playing(hint)` stops cleanly (title "Not
   playing" + subtitle stating "this song is no longer in 'My favorites'"), with the receipt going
   to the bottom-left status line and collapsing by `status_seconds`.
3. `_clear_now_playing(..., stash=False)`: this new parameter makes "un-favorited out of the list"
   **not** record into "resume after replugging" (T67) — otherwise some later rescan would bring it
   back as "the song just playing".
4. Settings dialog: the labels became "Play mode / Visualisation", and the default option carries
   its own suffix (`随机播放（默认）` derived from `config.DEFAULTS["play_mode"]`;
   「B · 频谱柱（Winamp，默认）」); 「切换动画」→「切换模式」, 「随机（每次不同）」→「随机切换（默认）」.
   The new Chinese originals got English (`Shuffle (default)` / `B · Spectrum bars (Winamp, default)`
   / `Random (default)`).
5. In passing, as the user asked, the playlist title-row "Favorites only / Play all" button gained a
   highlight stripe: `setCheckable(True)` + `setChecked(only)` filled in by
   `_update_favorites_button()`, using the existing `QToolButton#headerToggle:checked` (neutral
   background + bold). **Background stripe only, no tick** (a checkable `QToolButton` does not get a
   tick like `QCheckBox`), and the text still states "what it becomes when clicked" (T90's wording
   not changed by one character).

**Now pinned down**

* `symmix/ui/main_window.py`: the check at the end of `_rebuild_music_view()`, `_in_all_tracks()`,
  `_drop_orphan_playback()`, `_clear_now_playing(..., stash=False)`.
* `symmix/ui/playlist_panel.py`: `btn_favorites.setCheckable(True)` + the checked state filled in by
  `_update_favorites_button()` (`blockSignals` guards against a future `toggled` connection).
* `symmix/ui/settings_dialog.py`: `DEFAULT_SUFFIX`, the "Play mode / Visualisation" labels, the
  default option's suffix, 「切换模式」; `("random", "随机切换（默认）")` in `symmix/ui/slideshow.py`.
* `symmix/ui/i18n_catalog.py`: the four new receipts + English for
  `播放模式 / 可视化 / 随机播放（默认） / B · 频谱柱（Winamp，默认） / 随机切换（默认）`, and the old
  three label translations deleted.
* `tests/test_favorites.py`: `test_unfavoriting_the_playing_track_stops_it_when_the_view_empties`
  (really play one → un-favorite → engine cleared, title "Not playing", waveform cleared, the status
  line says it stopped, no "resume after replugging" record),
  `test_unfavoriting_the_playing_track_continues_with_the_next_favorite` (one remains → carries on
  with it), `test_favorites_button_highlights_while_the_view_is_on` (lit on one click, dark on the
  next, and switching the view in code keeps it in sync); the `not isCheckable()` assertion in
  `test_favorites_toggle_says_what_the_next_click_does` became "checkable but draws no tick and is
  not lit at first".
* `tests/test_session.py::test_settings_labels_mark_the_default_option`: only the default option may
  carry 「（默认）」, and the labels must no longer contain "Default play mode / Default visualisation
  / 切换动画".

<a id="t95"></a>
## T95. New transitions / new colours added, yet nothing changes on screen

**Symptom**

The user was asking for a feature, not reporting a fault (their words): "the 6 colours and 9
transitions you recommended are fine, do it as you said; the combo box order goes once round the
colour wheel…; the ordering inside the three colour combo boxes must be identical". But two traps
can make **"added" equal "not added", with no error on screen at all**:

* an animation branch is spelled differently from its key in `TRANSITIONS` (`vblinds` written as
  `v_blinds`): the `else` of `_paint_transition()` is a fade, so "the user picked vertical blinds and
  always sees a fade", with not one line in the log;
* a new colour passed "looks nice" but not the thresholds: two colours a few degrees apart sit side
  by side (picking either shows no change), or brightness / saturation shoot into the neon zone
  (glaring on a dark background).

**How it was confirmed**

* Animations: `for name in TRANSITION_LABELS: w._transition = name; w.grab()` — if any name has no
  branch, what it paints is a fade. The more direct criterion is that "Random" cannot draw it:
  `RANDOM_POOL` is hand-written, and an unregistered new animation means the user picking "Random"
  never sees it.
* Colours: tabulating `QColor(...).lightnessF() / hslSaturationF() / hue()` item by item (measured:
  all 18 colours sit within L 0.49\~0.73 and S ≤0.70, the tightest pair still being amber 39° /
  pale yellow 49°, 10° apart); then confirming the `itemData(i)` sequences of the three combo boxes
  are identical.

**Root cause**

Both are "**list-style code**": `TRANSITIONS` / `RANDOM_POOL` / `WAVE_PRESET_ORDER` /
`_paint_transition()`'s branches / `i18n_catalog`'s English — five things must change together, and
missing one reports nothing.

**Fix**

1. Colours: `theme.WAVE_PRESETS` gained 6 (mint green `#69d3b5` / lake blue `#71b5d0` / magenta
   `#d47dcc` / rose red `#dd8899` / olive green `#b0ca72` / sage green `#9dc8a3`), and
   `WAVE_PRESET_ORDER` was rearranged once round the colour wheel (green → mint → cyan → lake blue →
   mist blue → indigo → mist purple → lotus purple → magenta → lotus pink → rose red → terracotta →
   apricot orange → amber → pale yellow → olive green → sage green → off-white); the three combo
   boxes still fill only from this one tuple, so the order is identical by construction.
2. Animations: `TRANSITIONS` gained 9 (slide up / push / cross zoom / spin in / vertical blinds /
   checkerboard / diagonal wipe / curtain / flash), and **all except Ken Burns** went into
   `RANDOM_POOL`; `_paint_transition()` branches item by item using only translation / clipping /
   opacity + translate-scale-rotate matrices (measured 0.9\~3.2 ms per frame at 1200×760, well within
   the 40 ms budget). The old 「百叶窗」 was renamed 「横向百叶」 in passing (a pair with the new
   「竖向百叶」).

**Now pinned down**

* `symmix/theme.py`: the six new colours + the new `WAVE_PRESET_ORDER` / `WAVE_PRESET_LABELS`.
* `symmix/ui/slideshow.py`: `TRANSITIONS` (16 items), `RANDOM_POOL` (15 items), the 9 new branches
  in `_paint_transition()`.
* `symmix/ui/i18n_catalog.py`: English for 9 animations (`Horizontal/Vertical blinds`,
  `Checkerboard`, `Diagonal wipe`, `Curtain`, `Flash`, `Push`, `Slide up`, `Cross zoom`, `Spin in`)
  + English for 6 colours (`Mint` / `Lake blue` / `Magenta` / `Rose` / `Olive` / `Sage`).
* `tests/test_wave_colors.py`: the count assertion 12 → 18, the hue threshold raised to 17
  non-neutral colours, and `test_the_three_colour_boxes_share_one_order` added (comparing the key and
  text of the three combo boxes item by item).
* `tests/test_render.py`: `test_every_transition_paints_and_is_translated` added (16 names each
  grabbed for one frame at t=0/0.35/0.6/1; `RANDOM_POOL` must equal "all minus random and kenburns";
  every Chinese name has English and the translations contain no Chinese).
* "Twelve presets", "8 transition animations" and "533 cases" in README / AGENTS all synced to
  18 / 16 / 534.

<a id="t96"></a>
## T96. The “current item” row in the combo popup: black text in the dark theme, white text on a light background in the light theme

**Symptom**

Two screenshots reported by the user (the same "full-track waveform colour" combo box):

* dark theme + lotus purple accent: the first row 「随机（默认）」 in the popup has **black** text on
  a purple background (their words: "the text of the row for random is not white, it is black. When
  switching to other options this often happens too. Sometimes there is a black space, sometimes
  white text shows");
* light theme + amber accent: the text of the same row turns **light**, nearly the same colour as
  the background (their words: "after opening the list, the 'random' text is white, matching the
  background, which makes it invisible").

**How it was confirmed**

Grabbing the popup's `viewport()` as an image and inspecting that row pixel by pixel: in the dark
theme the darkest / brightest pixel is `#8d689c` (the background itself), and in the whole row
**not one `#e9edf3` text pixel** exists — the text really was drawn, just drawn as `theme.BG`
(near-black). Grabbing again in the light theme, the brightest pixel at the same position becomes
`#f4f6f8` (near-white).

**Root cause**

Both layers were "guessing" the text colour:

1. `theme._QSS` only set `selection-background-color: {accent_dark}` on
   `QComboBox QAbstractItemView`, **without `selection-color`** — the text colour of that row in an
   ordinary combo box is decided by the palette;
2. `color_combo._ChipDelegate._text_color()` lays out the text itself, with the rule "compute the
   contrast of `theme.BG` and `theme.TEXT` against the background and pick the larger".

And `accent_dark` (accent darkened 28%) meets colours like purple / amber at a relative luminance of
exactly **about 0.18** — the boundary where "white and black text read equally well":
`plum #c491d8` → `#8d689c` gives 3.8:1 against white and 4.2:1 against near-black, so it is judged
black; `#846428` (amber's darker grade) is judged near-white the other way round. **Change the theme
once on the same combo box and the text at the same position switches to the other kind of wrong**,
and both are hard to read.

**Fix**

Replace "guessing" with "computing":

1. `theme.popup_select_color(accent, mode)`: the background = **the accent mixed lightly into the
   panel colour by alpha** (trying `0.34 / 0.28 / 0.22 / 0.16 / 0.10` in turn and taking the first
   whose contrast with `TEXT` is ≥ **4.5:1**), falling back to the plain panel colour if none
   suffices. The colour value is computed by the new pure function `theme.mix(base, top, alpha)`
   (leaving `rgba()` to be composited by the style is unreliable: the three style behaviours on
   child widgets do not agree).
2. QSS became `selection-background-color: {popup_select}; selection-color: {TEXT};` — ordinary
   combo boxes and colour combo boxes follow **one rule**: the text is always the theme text colour.
3. `_ChipDelegate._text_color()` became "always `theme.TEXT`", falling back once on contrast only
   when the host provides an unusual background.

**Now pinned down**

* `symmix/theme.py`: `mix()` / `POPUP_SELECT_MIN_CONTRAST = 4.5` / `popup_select_color()`,
  `stylesheet()` gained a `popup_select` placeholder, and the QSS section gained `selection-color`.
* `symmix/ui/color_combo.py`: `_text_color()` no longer compares sizes.
* Four cases in `tests/test_color_combo.py`: the 4.5:1 threshold for 18 presets × 2 themes, the
  background must not degrade to the panel colour, the selected row's text colour equals
  `theme.TEXT`, and **really grabbing a popup** to see whether the current row has readable pixels.

<a id="t97"></a>
## T97. “About” says “copy the exported list to a phone and listen”

**Symptom**

Reading the body of "About Symmix" (with a screenshot attached):
「收藏的歌曲能导出成播放清单给别的播放器用：「文件」菜单 → 「导出收藏的歌曲（M3U / M3U8）…」，
双击就能用 Windows 媒体播放器 / VLC / 手机打开。」
The user pointed out: "this is unreasonable. Because this program runs on a Windows computer and the
music tracks come from a Windows disk, this m3u file cannot be opened on a phone… do not mention
phones."

**Root cause**

`favorites.write_m3u()` writes **local absolute paths** (`#EXTINF:…` + `E:\Music\xxx.mp3`, one per
line). The same format "opening" on another machine ≠ "playing": the player looks for files
following the paths, and if it cannot find them the whole list is empty. The copy mixed "other
players recognise this format" and "you can listen on another device" into one sentence — and the
latter is a promise we cannot keep.

**Fix**

Removing "phone" from every **user-visible** sentence and saying only "for players on this computer":

1. the "About" body: `…能导出成曲目清单给别的播放器用：…双击就能用 Windows 媒体播放器 / VLC 打开。`
   (the Chinese original is the key in `i18n_catalog.CATALOG`; changing the Chinese must change the
   key and the English translation together, otherwise the English UI spits out the Chinese as is);
2. the File menu's statusTip / the two filter strings of "Save as": the `.m3u8` sentence became
   `VLC / foobar2000 / iTunes`;
3. the domain layer's and README / AGENTS' wording changed in step, stating plainly "the list holds
   local absolute paths; on another machine not one of them plays".

**Now pinned down**

* `symmix/ui/main_window.py`: that sentence in `_about_body()` + `act_export.setStatusTip()` +
  `filter_m3u8`.
* `symmix/ui/i18n_catalog.py`: the Chinese key and the English translation changed together (no
  `phone` in the English either).
* `tests/test_random_colors.py::test_about_never_promises_the_playlist_works_on_a_phone`: the
  "About" body must not contain 「手机」, the feature itself (`M3U`) is still there, and both the key
  and the English translation exist in the catalogue.

<a id="t98"></a>
## T98. The app icon is only five vertical bars, which does not show the program also has a whole photo wall

**Symptom**

Looking at the icon at the top-left of the "About" window (circled in red): "the current program
icon is made of these five green vertical bars, meaning melody, right? But the program's features
are not only listening to songs, you can also look at images. This logo needs improving so it shows
images, or the audio-visual feel of this mix."

**Judgement**

This is not a bug, it is "the icon only tells half the features". The difficulty is **size**: the
taskbar / Explorer list / Alt+Tab take 16\~48px, and the more detail a design has the blurrier it gets
at that scale. So four candidate versions were first **rendered as a comparison image** (a 256
large image + 16/32/64 side by side) before deciding:

| Option | At 16px | Verdict |
|---|---|---|
| Current: five vertical bars | clear | only says "melody", no image |
| Bars + a photo card tilted in | photo blurs into a white blob | most literal, but falls apart at small sizes |
| **Frame + waveform** | **recognisable at a glance** | frame = photo wall, waveform = music, sun = photo; the user chose it |
| Frame + play triangle | clearest | reads like a "video player", weak image feel |
| Split left / right (bars / photo) | the two crowd each other | fine at 32px, indistinguishable at 16px |

**Fix**

`main.app_icon_pixmap()` became "one waveform inside a frame": rounded dark base plate (`#10141a`,
standing up under both system themes) → frame `QRectF(9, 13, 46, 38)` with radius 5 and line width
3.4 → sun at the top-left `(19,23)` r3.2 → a round-capped, rounded-join waveform polyline (`RoundCap`
/ `RoundJoin`, so it does not bunch into a pile of sharp points at small sizes). Colours come only
from `theme.ACCENT`, so the icon follows accent changes by itself. After changing, `tools/make_icon.py`
reruns to generate the 7 sizes of `assets/symmix.ico`, then `build_exe.bat` gives the exe the new one
too (the icon is stuffed into the PE at package time).

**Now pinned down**

* `main.py`: the single drawing (shared by the title bar / taskbar / `.ico`, invariant 25).
* `tests/test_render.py::test_app_icon_is_a_frame_with_five_bars`: the four corners are transparent
  (rounded, not a rectangular base), there is content in the centre, **the middle vertical bar lands
  on the icon's centre**, the accent colour covers enough pixels, `assets/symmix.ico` has **7 sizes**
  and was not hand-edited. (This case used to be called `test_app_icon_is_a_framed_waveform`; T101
  changed the graphic and renamed it along the way.)
* `assets/symmix.ico` regenerated (the old ones were the five-bars version and the waveform version
  respectively).

<a id="t99"></a>
## T99. “Materialize favorites” copies files but not one track appears in the list, and clicking again piles up duplicates

> **T151 update**: the favorites folders later became "only export destinations, not automatically
> added to the music / image folder list": `MainWindow._sync_favorite_dirs()` has been deleted, and
> neither `_apply_settings()` nor `_materialize_done()` touches the folder list any more; item 3
> below and the parts of "Now pinned down" about adding to the list automatically describe the
> approach at the time — T151 governs.

**Symptom**

When this feature was designed, two things "the user is certain to hit" were thought through first
(without waiting for it to really break in the user's hands):

1. favorites are just a list of paths in `favorites.json`; after **copying** songs / images into the
   user-chosen "favorites folders", if those folders are not in the music / image folder list — the
   notice says "copied 12 tracks" while the playlist still holds the same 25 and the photo wall has
   not one more. The user's first reaction is "this feature is fake".
2. the user will **click that menu repeatedly** (5 today, 3 more tomorrow). Without any check,
   `shutil.copy2` every time piles up `歌曲L.wav`, `歌曲L (2).wav`, `歌曲L (3).wav`… in the favorites
   folder — deleting them is more annoying than re-collecting.

**How it was confirmed**

* The list only knows folders: the input of `library.build_tracks()` /
  `SlideshowWidget.set_images()` is the files scanned from `cfg.paths("music"|"image")`, **with no
  other source** — "copied elsewhere but not into the list" is necessarily invisible.
* Idempotence: the return values of two `materialize()` calls (`copied` / `existed`) can be compared
  directly.

**Root cause**

Each of the two has a root cause: ① the library only knows the list; ② "same name" is not "same
copy", and `copy2` carries the source file's **mtime across** — so "size + mtime" is the reliable
basis for "is this copy the one I copied last time"; looking only at the filename either skips a
version the user edited in the favorites folder (same name, different content) as "already there",
or conversely overwrites last time's copy.

**Fix**

1. `symmix/materialize.py` (domain layer, does not import Qt, does not compose Chinese):
   * `check_target()` only returns status codes (`TARGET_EMPTY` / `TARGET_RELATIVE` /
     `TARGET_NOT_DIR` / `TARGET_UNWRITABLE` / `TARGET_OK`), and **a folder that does not exist yet
     counts as OK** (created on the first materialize);
   * `_same_content(dst, src)`: same size **and** `abs(mtime difference) <= SAME_MTIME_TOLERANCE`
     (2 seconds, tolerating the 2-second precision of FAT / network drives) counts as "copied last
     time" → recorded as `existed`;
   * same name, different content → `free_name()` looks for `name (2)…(99)`, and if all are taken it
     records `failed` (no infinite loop, no overwriting);
   * `companions()` only collects lyrics / covers **with the same base name** (`song.mp3` →
     `song.lrc` / `song.jpg`); album-wide covers such as `cover.jpg` / `folder.jpg` are **not
     copied** (in a flat folder they would overwrite each other);
   * a source file not on disk → only goes into `missing`, **does not stop the batch**; a true
     `cancel()` stops, **files already copied stay**; a single file failure is only recorded.
2. `symmix/ui/materialize_job.py`: `MaterializeScan(QThread)` runs the copy (`ui_threads.track()` +
   a `cancel` callback, invariant 26), with `done(dict)` back to the main thread. **Never `copy2`
   hundreds of files on the main thread.**
3. ~~`MainWindow._sync_favorite_dirs()`: adding the two favorites folders to the music / image
   folder list~~ — **reverted by T151**: favorites folders are only export destinations; saving
   settings / finishing materialize must not change the music / image folder list (otherwise the
   folders the user deleted get stuffed back on the next save); to see them the user adds them
   themselves with "Add folder…".
4. The receipt reports numbers only and does not list filenames one by one ("copied 12 favorite songs
   to: … (including 3 lyrics / covers, 2 already in the favorites folder)"), goes to the bottom-left
   status line and collapses by `status_seconds`; **only when a file really failed to copy** does the
   red bar + `set_status(..., seconds=0)` get pinned (a file-safety receipt, invariant 6). With both
   folders empty / no favorites at all, one sentence each: "where to configure" / "click ♥ first".

**Now pinned down**

* `symmix/materialize.py`, `symmix/ui/materialize_job.py`, `symmix/config.py` (config version 7,
  two new keys defaulting to an empty string), `symmix/ui/settings_dialog.py` (the "Favorites
  folders" page; a relative path / path occupied by a file / no permission **blocks saving** with an
  explanation), `symmix/ui/main_window.py` (menu item + `materialize_favorites()`; after T151 no
  longer `_sync_favorite_dirs()`), `symmix/ui/i18n_catalog.py` (English for all the new copy).
* `tests/test_materialize.py` (27 cases, after T151): idempotence, same name different content
  renamed, `(2)…(99)` all taken fails honestly, only same-name lyrics / covers follow, a missing
  source file does not stop the batch, files already copied stay when cancelled, the four target
  status codes, folders created automatically; UI side: neither the config nor deleting a favorites
  folder touches the music / image folder list (T151), end to end both sides arrive with the source
  files untouched, the two "not configured yet / no favorites yet" sentences, the receipt reports
  numbers only, failures get a red bar + pinned.
* `AGENTS.md` invariant 39 and the §8 snapshot, README's "Materialize favorites" section and the test
  table, and this file's index.

<a id="t100"></a>
## T100. With no favorites folders configured, “Materialize favorites” only flashes — no prompt and no result

**Symptom**

The user clicked "File → Materialize favorites (copy to favorites folders)…" for the first time: the
menu closed, the screen flashed, and then nothing — neither a reminder "you have to configure a
folder in Settings first" nor a result "copied N tracks / none copied". All they could do was guess
"is this feature broken?".

**How it was confirmed**

`materialize_favorites()`'s implementation at the time was: both target folders empty →
`check_target()` returns `TARGET_EMPTY` → compose a sentence 「N 张图片没有拷：还没有配收藏图片目录：
点右上角 ⚙ →「收藏目录」挑一个文件夹」 and write it into the **bottom-left status line** (collapses
after `status_seconds`). So strictly speaking "there was text", but: ① it is only a small line on the
status line flashing past; ② the user clicked a menu and their eyes are at the top-left of the
screen — by the time they move their eyes to the bottom-left, that sentence has collapsed already.
The impression is "nothing happened".

**Root cause**

Treating "the user skipped one prerequisite step" as "an informational message". In cases like "the
program cannot continue because a prerequisite configuration is missing", what the user needs is
**an entry to the action** (where to configure), not a sentence that vanishes. There was a precedent
of the same kind: saving "Favorites folders" in Settings **blocks saving** with an explanation when
the path is unusable (T99), while the path "not one is configured" had no matching "block + lead the
way".

**Fix**

1. When `MainWindow.materialize_favorites()` cannot schedule any work (`_materialize_plan()` returns
   empty) it no longer writes the status line directly but goes through `_ask_favorite_dirs()`:
   * **headless (offscreen / automated tests) returns False directly**, without ever `exec()`ing a
     modal (invariant 8);
   * with a UI it pops a `QMessageBox`: title "No favorites folders configured yet", the body
     explains "materializing needs a folder of your own to hold the copies", the informative line
     explains "where clicking goes and what happens after saving", and there are only two buttons —
     **"Go to Settings…"** (the default) and "Cancel".
2. Clicking "Go to Settings…" → `open_settings(page="favorites")`:
   * `open_settings()` now passes `page` to `SettingsDialog` and **returns whether "Save" was
     clicked** (`*_` swallows the `clicked` / `triggered` bool in passing, so it does not clash with
     the keyword parameter);
   * `SettingsDialog(page="favorites")` does `tabs.setCurrentWidget(fav_page)` after building the
     widgets and puts the cursor on the "Favorite music folder" input — a user who clicked "Go to
     Settings" should see exactly those two boxes to fill in.
3. After the user saves and returns, `materialize_favorites()` **reads the two folders again, plans
   the work again and carries this materialize on to the end** (the user's words: "after configuring
   click OK and it carries on"). It really continues only when the folders are configured properly;
   if configured but the path is unusable it still writes the status line as the old explanation, no
   second dialog, no loop.
4. Clicking "Cancel": only writes that "where to configure" line (`⚙ →「收藏目录」`) — no second
   dialog, and no silence either.

**Now pinned down**

* `symmix/ui/main_window.py`: `_ask_favorite_dirs()` / `_favorite_targets()` /
  `_materialize_plan()` / `_favorite_dirs_usable()`, and `open_settings(*_, page="")` returning
  `bool`.
* `symmix/ui/settings_dialog.py`: `SettingsDialog(..., page="favorites")` + `self.tabs` /
  `self.fav_page`.
* `symmix/ui/i18n_catalog.py`: English for the four new sentences (title / body / information line /
  "Go to Settings…").
* Four new cases in `tests/test_materialize.py`: ① no folder configured → prompt → jump to
  `page="favorites"` → after saving and returning **this materialize continues copying by itself**
  (`p1.png` really lands in the target); ② clicking "Cancel" → the Settings window does not open and
  the status line states `⚙ →「收藏目录」`; ③ headless `_ask_favorite_dirs()` returns False directly
  (no dialog); ④ `SettingsDialog(page="favorites")` really stops on the "Favorites folders" page,
  and a normal open still lands on the first page.
* The `_FakeSettings` in `tests/test_session.py` / `tests/test_compare_rows.py` gained the `page`
  parameter (a stand-in must follow the real window's signature, otherwise `open_settings()` passing
  the argument hits `TypeError` at once).

<a id="t101"></a>
## T101. The “frame + waveform” in the app icon reads as a little person standing in a box

**Symptom**

The new icon T98 put in was "a frame + a sun at the top-left + a heartbeat waveform inside". After
seeing it in the "About" window the user said: the pattern is fine, but "it looks a bit unseemly
and brings to mind an indecent image"; the suggestion was **not to have anything in the little box
that looks like a person**, or simply to put the earliest five vertical bars back inside the frame
("the frame stands for images, the five bars inside stand for music").

**How it was confirmed**

Rendering the icon at 16 / 32 / 64 / 128 / 256 into a comparison image: that dot (sun) above with a
polyline (waveform) below running to both sides — visually it is "a head + a body standing in a
frame", and that "person" stands right in the middle of the frame, so the first thing a viewer sees
is the "person", not "photo + music".

**Root cause**

The graphic's meaning relies on "readers associating it themselves": the sun and the polyline each
make sense, but **the composition together** happens to form a human figure. And an icon is tiny,
the user has no context to correct the impression, and the first impression is the lasting one.

**Fix**

1. `main.app_icon_pixmap()` dropped the sun and the polyline and became "a frame + five vertical bars
   inside it":
   * the frame `QRectF(9, 13, 46, 38)` with radius 5 and a 3.4 stroke in `theme.ACCENT` (kept, it
     stands for the photo wall);
   * five bars: `heights = (13, 20, 26, 17, 11)`, centre spacing 7.2, round-capped stroke width 4.4,
     the middle one tallest (= equaliser / music), all inside the frame and scaling along with
     `painter.scale()`;
   * colours still only from `theme.ACCENT`, so the icon follows accent changes by itself; the base
     plate is still `#10141a` with radius 14.
2. `tests/test_render.py`: the case was renamed `test_app_icon_is_a_frame_with_five_bars` and gained
   one assertion — `(32, 32)` must be the accent colour (the middle bar really is drawn in the
   centre, not just an empty frame left).
3. `tools/make_icon.py` regenerates `assets/symmix.ico` (7 sizes); to ship an exe, run
   `build_exe.bat` again (the resource is stuffed into the PE at package time).

**Now pinned down**

* `main.py::app_icon_pixmap()`: the single drawing, shared by the title bar / taskbar / `.ico`
  (invariant 25).
* `tests/test_render.py::test_app_icon_is_a_frame_with_five_bars`: the four corners are transparent,
  there is content in the centre, **the centre is the accent colour (a bar)**, there are enough
  accent pixels, and the `.ico` still has 7 sizes.
* `assets/symmix.ico` regenerated with the new drawing.
* `AGENTS.md` invariant 25 states the lesson "sun + polyline = little person": render a 16/32/64/256
  comparison image first before changing a graphic.

<a id="t102"></a>
## T102. Two kinds of “choose folder” dialog in one program; one looks home-made

**Symptom**

The user sent two screenshots side by side: the dialog from "Music folders → Add folder…" was the
`Look in:` / `Directory:` / `Choose` set (drawn by Qt itself, and in the dark theme the selection
needed QSS added by hand to be visible at all), while "Favorites folders" / "Move files" popped
Windows' own folder dialog (a "This PC / drives" tree on the left, a breadcrumb on top, "Select
Folder" at the bottom). The user's words: "the folder structure looks odd, like something
self-written rather than calling Windows' own".

**How it was confirmed**

Clicking those several buttons on the same machine and looking at what pops up: they look different,
which means two different paths were taken. Grepping `_pick_dirs` / `getExistingDirectory` in the
code lines it up at once.

**Root cause**

One and the same action was written twice:

* "Favorites folders" / "Move files" go through `QFileDialog.getExistingDirectory()` (native dialog,
  single select);
* "Add folder…", to support **multi-select** (T66), built its own `QFileDialog` +
  `DontUseNativeDialog` + `ShowDirsOnly` and changed its internal `QListView` / `QTreeView` to
  `ExtendedSelection` — Qt's non-native mode just looks like that.

**Fix**

Added `symmix/ui/folder_picker.py` so that **the whole program has one look**:

1. single select → `QFileDialog.getExistingDirectory()` (already a native dialog);
2. multi-select → call Windows' own `IFileOpenDialog` directly
   (`FOS_PICKFOLDERS | FOS_ALLOWMULTISELECT | FOS_PATHMUSTEXIST`, `SIGDN_FILESYSPATH` to get the
   disk path back): the system folder dialog has supported Ctrl / Shift multi-select since Vista,
   and Qt's `getExistingDirectory()` simply wrapped it as "one only";
3. only when the COM path does not work (non-Windows, `CoCreateInstance` fails, any exception) does
   it fall back to the old Qt-drawn dialog — **never letting the user fail to choose a folder
   because a native dialog was unavailable**;
4. "the user clicked Cancel" returns `[]` (do not pop a second dialog), "this path is unavailable"
   returns `None` (the caller falls back to the drawn dialog);
5. headless always returns empty and never opens any dialog (invariant 8);
6. the native dialog has none of the "drag / new folder" faults anyway, so T75's conclusion "this
   dialog may only pick folders" still holds (`_lock_picker_views()` still applies on the drawn
   fallback path).

**Now pinned down**

* `symmix/ui/folder_picker.py`: `pick_folders(multi=…)` is the single entry; the "Add folder…",
  "Favorites folders" and "Move files" in `settings_dialog` all go through it.
* `tests/test_dir_health.py`: multi-select still goes through the "scan first then add" gate,
  headless opens no dialog, and when the native dialog is unavailable it falls back to the drawn one
  with drag / new folder still locked.
* `AGENTS.md` §3's directory table gained the responsibility of `ui/folder_picker.py`.

<a id="t103"></a>
## T103. The first “Materialize favorites” run says nothing at the bottom-left

**Symptom**

The user deleted everything in the favorites folder first and then clicked "File → Materialize
favorites": the copy really happened (the files really came back), but not one result line appeared
at the bottom-left — the interface ended as if "nothing was done". Only the **second** click
produced "the favorite songs are all in the favorites folder (6, no duplicate copies)", so they
assumed the first one had failed.

**How it was confirmed**

Looking at the order in `MainWindow._materialize_done()`: it wrote the receipt into the status line
first and then `reload_library()` started a rescan; when the rescan finished, `_library_ready()`
rewrote the whole status line as "Music N tracks · Images N · …" — the "copied N tracks…" sentence
was overwritten exactly. The second click had no files to copy, the receipt was only "all still in
the favorites folder", and this time nothing landed on disk so no rescan started, which is why it
was visible.

**Root cause**

The status line has only one line and two asynchronous actions (copy done / scan done) both want to
write it; the later one wins. After the copy, a rescan is necessary so that "the new copies appear
in the list", and the rescan's summary necessarily arrives late.

**Fix**

`_materialize_done()` records the receipt in `self._status_after_scan = (text, failed)`;
`_library_ready()` reads it, clears it, and **inserts it in front of the scan summary** ("copied 6
favorite songs to: … · Music 15679 tracks · Images 64312"); when a file failed to copy it is pinned
with `seconds=0` (a file-safety receipt).

**Now pinned down**

* `symmix/ui/main_window.py`: `_status_after_scan` + `parts.insert(0, pending)` in
  `_library_ready()`.

<a id="t104"></a>
## T104. With the same name but different content the only option was “save another copy”: the user cannot see the difference nor choose to overwrite

**Symptom**

The favorites folder already holds a file with the same name (the user edited that image in the
favorites folder, or two songs happen to share a name); clicking "Materialize favorites" again only
showed one line in the receipt "N same-name files were saved separately": no way to know how the two
differ (size? duration? resolution?), and no exit for "actually the new one should be used" — to
overwrite you had to delete the old one in Explorer yourself and click again.

**Evidence**

`materialize.free_name()`'s judgement itself is right (same name + same size + same mtime counts as
"already copied last time"), the problem is that after **"content differs" nothing asked anything**:
the `policy` parameter defaults to `CONFLICT_RENAME`, and the UI never switched it to
`CONFLICT_OVERWRITE`; the user cannot see that this switch exists.

**Root cause**

"Never overwrite" is a safety bottom line (invariant 39), but it became the only option by default.
What was missing was the step of laying the two copies out for a human to see: the user does not
know the differences, so cannot decide; with no decision, the only outcome is keeping both copies.

**Fix**

Two passes plus one comparison dialog:

1. Before `MaterializeScan`, `ConflictScan` (`ui/materialize_job.py`) is started and calls
   `materialize.find_conflicts(paths, target, kind)` in the background: it finds the "same name but
   different content" ones by the same criterion as `free_name()` and, in passing, gathers duration
   (mutagen) / resolution and GIF frame count (Pillow) with `media_facts()` — these need to open
   files, and a hundred conflicts on the main thread means a few hundred milliseconds of stutter.
2. With conflicts and a UI, `ui/conflict_dialog.py` pops up: **left = what will be copied in this
   time, right = what already exists in the favorites folder**. **Two visible things come first**:
   music via `viz.PeakPreview` (`decode_audio()` + `compute_peaks()` for the whole-track peaks, the
   same drawing and the same colour as the main window's full-track waveform), images via
   `ThumbPreview` (downsampled while decoding with `QImageReader.setScaledSize()` — a 12-megapixel
   phone photo is 40 ms + 48 MB to decode whole, not worth it just to paint a 132px-high preview).
   Both costs are spent **in the background**: taken by `load_preview()` inside `ConflictScan`, with
   the `QPixmap` built only on the GUI thread by `ThumbPreview.set_image()` (Qt's rule: `QImage` may
   cross threads, `QPixmap` may not). If one side cannot be decoded it draws "cannot read the
   waveform / cannot read the image"; **when neither side can be decoded no empty tracks are drawn**
   (an empty track would be read as "this track is silent"), and the card falls back to a text
   comparison — the dialog must still work; a broken tag on one song must not stop people deciding.
   Below the pictures only the fields that really differ are listed (`materialize.diff_fields()`),
   with two buttons per file: "Overwrite" = left replaces right, "Don't overwrite" = the right one
   untouched and the left renamed `name (2)`; plus "Overwrite all" / "Don't overwrite any (keep all)"
   and "Cancel this materialize".
3. The user's choices are recorded by **filename (lowercase)** into `decisions` and passed to
   `materialize.materialize(..., decisions=...)`: choosing overwrite for one file does not drag
   another along; an unrecognised value is always treated as RENAME (overwriting can only come from
   the user's own click).
4. Headless still copies with the default "keep all" (invariant 8), behaving exactly as before.
5. The receipt gained one sentence "{n} same-name files overwrote the originals per your choice";
   closing the dialog gives "Cancelled this materialize: nothing in the favorites folder was
   touched", starting neither a copy nor a rescan.

**Now pinned down**

* `symmix/materialize.py`: `Conflict` (with `kind` / `source_seconds` / `source_pixels` /
  `source_frames`), `find_conflicts(..., kind)`, `diff_fields()`, `frames` in `media_facts()`,
  `materialize(..., decisions=...)`.
* `symmix/ui/conflict_dialog.py`: `field_rows()` (pure function) + `ConflictDialog` + `ThumbPreview`
  (the painted thumbnail block); `viz.PeakPreview` (a static whole-track waveform sharing the
  amplitude cap and drawing with the full-track waveform).
* `symmix/ui/materialize_job.py`: `ConflictScan` (`done` hands back two one-to-one lists
  `(conflicts, previews)`), `load_preview()` / `conflict_preview()`,
  `MaterializeScan(jobs, decisions, parent)`.
* `symmix/ui/main_window.py`: `_conflicts_ready()` / `_start_materialize()` /
  `_materialize_busy()`; the copy happens only after choosing in the comparison dialog.
* `tests/test_conflict_dialog.py` (16 cases): only differing fields are listed, duration / resolution
  / frame count are obtainable, per-file overwrite affects only its own file, an unrecognised
  decision falls back to "keep all", the buttons in the dialog really record the choice and close the
  dialog, "Overwrite all" / "Cancel", headless shows no dialog, choosing overwrite really replaces
  that file end to end, cancelling copies not one file; the three preview cases: one static waveform
  each on the left and the right (same height, same colour), images go through a downsampled
  thumbnail, and an unreadable one falls back to text without drawing empty tracks.

<a id="t105"></a>
## T105. After “Open folder” the file is not highlighted (and the “one-or-two-second creak” is cleared up on the way)

**Symptom**

1. selecting a song and clicking the row-end "Open folder", or clicking "Open folder" on the photo
   wall: Explorer really does jump to that folder, but **the target file is not selected** — you
   still have to find it among a thousand-odd tracks;
2. the user reported at the same time: after opening the folder, "a little while later (one or two
   seconds) the music creaks and crackles and then it is fine", suspecting that "Open folder" did
   something heavy.

**How it was confirmed (all quantified)**

Three throwaway probes were written, called while a song was playing (`AudioEngine` volume 0, real
device, 44.1 kHz / 1024-frame buffer):

* `subprocess.Popen('explorer /select,…')` itself: returns in 4\~11 ms, the sampling thread (one lap
  per 1 ms) saw a maximum gap of 3.5 ms;
* wrapping the engine callback to record timestamps: the callback interval in the control section
  and after "Open folder" is both **50.2 ms** (stable), `engine.xruns` **+0** throughout;
* switching to `SHOpenFolderAndSelectItems` and measuring again: first call \~150 ms (loading shell
  extensions), then \~12 ms; the GIL gap during the ctypes call is at most 3.5 ms and xruns are still
  +0.

Conclusion: **neither of these two things was done by our code** — there is no blocking inside the
process, and the audio callback never underruns once.

**Root cause**

* Not selected: the command line of `explorer /select,<path>` is **handed to the already running
  explorer process**; when it is busy, or that folder is already open, it often only brings the
  window to the front without selecting;
* The creak: opening a folder with a thousand files makes Explorer enumerate and read thumbnails /
  tags, with Windows Defender and the search indexer scanning along — that competes for CPU / disk
  and is an **out-of-process** cost. (One doubt cleared in passing: running with the F5 debugger
  attached in VSCode is additionally slower; running
  `.\.venv\Scripts\python.exe main.py` directly is not, and it has nothing to do with "VSCode is
  editing code".)

**Fix**

1. `symmix/util.py` gained `_shell_open_and_select()`: `SHParseDisplayName()` +
   `SHOpenFolderAndSelectItems(pidl, 0, NULL, 0)` (the shortcut form in Microsoft's docs for "select
   this item"); in the opened window the target row is **always highlighted**, and an existing
   window is reused;
2. only when it returns False (non-Windows / COM will not start / the path cannot be parsed) does it
   fall back to the `explorer /select` string command (T33's lesson "quotes around the path only"
   still holds);
3. a folder (not a file) still goes through `os.startfile()`; headless always returns False
   (invariants 8 / 16).

**Now pinned down**

* `tests/test_open_dir.py::test_reveal_in_explorer_selects_through_the_shell_api`: when the Shell
  API is available it must **not** go round the command line again;
* `tests/test_open_dir.py::test_reveal_in_explorer_falls_back_to_one_command_string`: the fallback is
  still **one string** whose content equals `explorer_select_command()`;
* `tests/test_open_dir.py::test_reveal_in_explorer_refuses_a_missing_file` keeps guarding "a missing
  file opens no window".

<a id="t106"></a>
## T106. Setting 6 rows in Settings but “Compare” shows only 5, and nobody on screen explains it

**Symptom**

The user set "compare waveform rows" to 6 in Settings, went back to the main window and counted the
list: only 5 (1 currently playing + 4 to compare), and assumed "one is missing / not loaded yet".

**How it was confirmed**

Taking their `favorites.json` out and counting: `tracks` held only 5 songs — the main window was at
that moment in the "My favorites" view, and that view **holds only 5 songs in total**. By invariant
29 the panel never lists one track twice, so 5 rows is everything there is. A throwaway probe then
started the window with the same config (`compare_rows=6`) to verify: with 3640 tracks in the
library it fills 6 rows and `visible_rows == 6`; switched to the "My favorites" view (5 songs) it
shows only 5 — the logic itself is right.

**Root cause**

"why is one row missing" is only explained by `_compare_short_receipt()`, and that is written only
when the user **personally opens** the "Compare" switch (`set_compare_mode(save=True)`). These cases
write nothing: restoring compare mode from config at startup (`save=False`), changing "compare rows"
in Settings, and **after switching views** when the track count changed.

**Fix**

1. The judgement was extracted into the pure function `_compare_short_text()` (returns that sentence
   when an explanation is needed, an empty string otherwise); `_compare_short_receipt()` is only
   "compute it and write one line";
2. Three triggers: opening the "Compare" switch, **that number really changing in Settings**
   (`open_settings()` compares `before_rows`; changing other settings still writes not one word,
   T51), and the end of every rescan summary (`_library_ready()` appends the sentence to `parts`);
3. In the "My favorites" view it says "My favorites", so the user does not think the whole library
   holds only these few songs (the new copy is in `i18n_catalog.CATALOG`).

**Now pinned down**

* `tests/test_compare_rows.py::test_changing_the_row_count_explains_why_rows_are_short`
* `tests/test_compare_rows.py::test_the_hint_names_the_favorites_view`
* `tests/test_compare_rows.py::test_rescan_summary_explains_short_compare_rows`

<a id="t107"></a>
## T107. Favorites themselves hold two files of the same name; materializing asks nobody and one quietly becomes `name (2)`

**Symptom**

The user favorited two songs, from `D:\曲库\` and `E:\备份\` respectively, with the same filename
(both `歌曲I.mp3`, two different recordings). After clicking "File → Materialize favorites" the
favorites folder held `歌曲I.mp3` and `歌曲I (2).mp3` — both are there, but **the program never said
one word** about "your favorites hold two files with the same name", so the user had no way to say
"actually I only want to keep one". When someone asked them "where did this (2) come from", they
could not answer.

**How it was confirmed**

This is not a fault on the T104 path: moving the backup copy out of favorites first and then
materializing still pops the same-name conflict dialog (the favorites vs favorites-folder round is
fine). Looking at the copy order of `materialize()` — it goes through the favorites list in order
calling `free_name()`: the first takes `歌曲I.mp3`, the second finds the name taken with a different
size / mtime and is renamed on the spot to `歌曲I (2).mp3`. In other words on this path **nobody
ever asked the user**; `find_conflicts()` only compares "what will be copied this time vs what
already exists in the favorites folder" and never compares two copies **inside** favorites.

**Root cause**

The favorites folder is a **flat** folder, while the favorites list is a cross-folder whitelist of
paths: two files with the same name in different folders naturally fight over one target name. The
original two rounds (T104's "find conflicts → ask overwrite / keep both → copy") only covered
"source vs target" and missed the "source vs source" dimension.

**Fix**

Materializing became three rounds, the first of which settles the names inside favorites first:

1. `materialize.find_source_duplicates(paths, kind)` groups by **lowercase filename** (Windows
   semantics) and only includes files really still on disk with distinct paths; each group gets
   size / mtime / duration / resolution, and previews are computed by the background thread
   `ui/materialize_job.SourceDupScan` (whole-track decoding must not run on the main thread,
   invariant 26).
2. New window `ui/dup_dialog.py`: **one group per page** (`QStackedWidget`); with 4 files of one
   name the cards **wrap at 3 per row and move down**, and the page scrolls — the dialog never grows
   past the screen, and the bottom line reads "Group k / N (M groups left to decide)". Each copy in
   each group first shows a visible thing (music `viz.PeakPreview` whole-track waveform, images
   `ThumbPreview` thumbnail) + size / modified date / duration / resolution; click "Use this one" to
   choose who keeps the original name (the selected card gets an outline and its button becomes
   `✓ Use this one`).
3. Two buttons: **"Keep this one, un-favorite the rest"** (`DUP_KEEP_ONE`) only removes the other
   copies from the favorites list (`favorites.remove_*()`, **not one byte of the files on disk is
   touched**) and does not copy them either; **"This one keeps the original name, keep the rest"**
   (`DUP_KEEP_ALL`) puts the chosen one first in its group and copies the rest along (so they
   naturally become `name (2)` / `(3)`). Plus "Use 'Keep all' for the rest" to finish in one go.
4. `materialize.plan_sources()` turns that decision into **copy order + a list to un-favorite** (a
   pure function; the UI layer only displays); `MainWindow._apply_source_dups()` persists the
   favorites list and refreshes the row-end ♥ / the photo-wall heart, with the receipt "Removed N
   same-name files from favorites (all files on disk are still in place)".
5. Two guard rails that "never decide for the user": ① no decision (headless / a group the user did
   not reach) always follows "keep all"; ② one name may **be overwritten only once** in this batch —
   with two same-name copies in favorites and "Overwrite" chosen in round two, the second must be
   renamed, otherwise it replaces the copy the first one just copied in (two favorites end up as
   one). Likewise `find_conflicts()` reports only one entry per name (decisions apply by name;
   listing two rows would contradict itself).
6. Headless shows no dialog (invariant 8); closing the dialog = do not copy this time (both the
   favorites list and the favorites folder stay untouched).

**Now pinned down**

* `tests/test_dup_dialog.py` (18 cases): grouping by name for case / order / missing files /
  the same path repeated, `plan_sources()`'s default "change nothing", `keep_one` leaving one, `keep_all`
  putting the chosen one first, `which` pointing wrong falling back to the first, end-to-end copy as
  `name (2)`, **overwrite only applying to the first batch**, `find_conflicts()` reporting only one
  entry per name, the dialog paging through groups / card wrapping / "Use 'Keep all' for the rest" /
  cancel records no decision / minimum width fits that button row in English / the main window side
  builds no dialog when headless and touches not one favorite, "keep one only" copies one end to end
  with a clear receipt, and cancel copies no file and starts no rescan.

<a id="t108"></a>
## T108. After folders are removed from the list, materializing still copies favorites that are “no longer visible”

**Symptom**

The user had collected a lot of images years ago (spread over several image folders) and later
**unchecked / removed** those folders one by one from the list — so "Favorites only" showed only the
few recently favorited ones. Clicking "File → Materialize favorites (copy to favorites folders)…"
again made a few thousand images they had long stopped looking at come flooding into the favorites
folder (along with a pile of songs no longer played). The user's words: "the materialize action does
not match the favorite images currently shown."

Two more reported along with it are about the same row of copy: the list title only said "Playlist"
(only "My favorites" in the favorites view, while the button beside it said "Play all"), and the line
under the photo wall said only "random 11" — the user saw 11 not matching the thousands in the whole
library and asked "where does this 11 come from".

**How it was confirmed**

Those paths in `favorites.json` really were still there (`total` far greater than the count shown in
"Favorites only"), while the folders they live in were no longer in `config.json`'s `image_dirs` /
`music_dirs` (or were in it with `enabled` false). The `_materialize` path used to take the whole
`favorites.image_paths()` / `track_paths()` and copy it, **without anyone ever asking "are these
files still in the list now?"**

**Root cause**

`favorites.json` is an **independent** whitelist of paths (invariant 38) which by design **never
auto-cleans by `isfile()`** — an unplugged drive or a NAS switched off is only "temporarily absent";
deleting records would make the user click ♥ again one by one. But "in the whitelist" and "visible
now" are two things: scanning only knows folders in the list, so favorites on screen = whitelist ∩
folder list, while materialize copied the whole whitelist. With the two criteria disagreeing you get
"a few on screen, thousands copied out".

**Fix**

Materialize copies only the part **still visible now**; not one character of the whitelist is touched:

1. `MainWindow._in_scope(path, which)`: whether this path falls inside the **currently checked and
   enabled** music / image folders (`dirs.covers()` + `cfg.paths(which, enabled_only=True)`, the
   same criterion as `_in_library()` on the move-file side — the latter now calls this one directly,
   do not keep two implementations).
2. `_scoped_favorites()` filters both groups; what is filtered out is **not an error**: the sentence
   reads "N favorite images are not in the current image folders and were not copied this time (add
   those folders back and materialize again)", goes to the bottom-left status line and collapses by
   `status_seconds` (the red bar is reserved for "something went wrong with a file"). When
   everything is filtered out (all favorites in moved-away folders) it still says that sentence and
   starts no thread — do not fall back to "click the menu and nothing happens".
3. Folders added back to the list → those favorites come straight back into "My favorites /
   Favorites only", and one more materialize copies them all. The records are **never auto-deleted**:
   unless the user clicks ♥ to un-favorite, the program does not decide for them.

The same row of copy changed its wording too (named by the user):

* the list title says **the parenthesised version**: "Playlist (All)" / "Playlist (Favorites)". It
  used to say "My favorites" with the button beside it saying "Play all" — one names the set, one
  names the action, leaving you to guess.
* the line under the photo wall: "random show all N" / "random show favorites N". What N is and
  which set N belongs to is said in one sentence; the button on the right still says "what clicking
  turns it into".

**Now pinned down**

* `tests/test_materialize.py` (+2): favorites outside the folders (two images / two songs) **do not
  enter the copy folder**, the favorites list and the source files are untouched byte for byte, and
  the "not in the current…" sentence is in the receipt; when all are outside the folders nothing is
  copied, no thread is started, the status line states the count clearly, and the red bar is not
  used.
* `tests/test_image_caption.py` (+1): `随机显示全部 N 张` ↔ `随机显示收藏 N 张` switching with
  "Favorites only", and the "Paused · " prefix still applies when paused.
* `tests/test_favorites.py::test_favorites_view_switches_without_rescanning`,
  `tests/test_i18n.py::test_window_switches_language_live`: both titles + the English
  `Playlist (All)` / `Playlist (Favorites)`.
* `_two_same_names()` in `tests/test_dup_dialog.py` puts the two same-name songs inside the
  **configured** music folders — outside the list they would already be "invisible", which is what
  the case above verifies.

<a id="t109"></a>
## T109. After a folder is removed from the list, the favorites inside it vanish into thin air

**Symptom**

The user clicked several hundred ♥ (music sitting in the favorites folder, images spread over
several image folders), then **removed** one of those folders in Settings (or only unchecked it) —
and clicking "Favorites only" on either side, that batch was gone out of nowhere. They had never
clicked any "un-favorite", and not one word on screen said why; in fact `favorites.json` had not
lost a single one of those paths.

**How it was confirmed**

The entry count of `favorites.json` was unchanged while `config.json`'s `music_dirs` / `image_dirs`
had one folder fewer (or `enabled` turned `false`). Because favorites on screen are "whitelist ∩
folder list" (last time with T108 materialize copied too much; this time the interface shows too
little — the other side of the same root cause): folders not in the list are not scanned at all, so
those files are naturally not in `_all_tracks` / `_all_images`.

**Root cause**

By design favorites are **never auto-cleaned** (invariant 38): an unplugged drive or a NAS switched
off is only "temporarily absent". But "removing a folder" is a decision the user made about a
**folder**, and the program never asked "what about the ones already favorited inside it" — so of
two equally plausible intentions the program picked one for the user (quietly treating it as
"temporarily not shown"), and after picking it explained not one word. All the user could observe
was "the favorites are gone".

**Fix**

On saving settings **ask once first**, defaulting to the harmless one
(`SettingsDialog._ask_scope_choice()`):

1. There is one criterion only: `favorites.paths_under(items, roots)` judges coverage with
   `dirs.covers()`, **not a string prefix** — otherwise removing `D:\Music` would also count the
   favorites in `D:\Music2`.
2. Three buttons: "Remove folder, keep favorites" (default, Enter) / "Remove and un-favorite these
   N" / "Cancel this save". The body states the consequence of each side (records kept, add the
   folder back and they return; or remove them now, every file on disk stays where it is).
3. **Only act when this save really goes through**: after all validation passes and before
   `accept()` — deleting earlier would mean the user typed a wrong path, clicked OK, saw the window
   still open, and the favorites were already gone.
4. **Headless shows no dialog** and always goes with "keep favorites" (invariant 8); when no
   favorite falls inside a removed folder, not one word is said either.
5. Three receipts: "Removed N songs and M images from favorites (all files on disk are still in
   place)" / "N folders removed from the list: … favorites among them are temporarily hidden
   (records kept, add the folders back and they return)" / cannot write → red bar + `seconds=0`
   pinned (a file-safety receipt, invariant 32). The receipt is first recorded into
   `_status_after_scan`: any change to the folder list triggers a rescan, and writing it directly
   would be overwritten by the scan summary (T103).
6. The confirmation dialog of the irreversible "Remove selected" button also states up front "N of
   them are favorited", so the user knows the consequence before hooking it
   (`DirListEditor.favorited_note()`).
7. After favorites really are removed, `MainWindow.open_settings()` must immediately call
   `_apply_favorites_views()` (and for songs `_rebuild_music_view()` once more): the row-end ♥, the
   photo-wall heart and both "only … favorites" views follow on the spot, **without rescanning the
   disk** (T86 / T94). Rebuilding only the playlist leaves the photo wall still hanging the image
   just un-favorited — the user sees "Settings says it was removed while the wall is still full of
   it".

**Now pinned down**

* `tests/test_favorite_scope.py` (15 cases): the folder boundary of `paths_under()` (`D:\Music` vs
  `D:\Music2`, nested roots deduplicated), batch un-favoriting returning the count, the list
  editor's hint sentence, no dialog when there are no favorites, headless keeping them by default,
  clicking "un-favorite these" touching only that folder and really persisting, clicking "cancel
  this save" writing nothing, the default button being "keep favorites", **not one favorite may be
  deleted when validation fails**, a failed write recorded in `fav_error`, the three receipts
  (removed / only hidden / cannot write must pin), "the receipt survives the rescan", and **after a
  successful save both views follow on the spot** (replaying "un-favorited 1 image" with a fake
  settings window, asserting `slideshow._fav_keys` immediately lost that entry).
* The `_FakeSettings` stand-ins in `tests/test_compare_rows.py` / `tests/test_session.py` gained
  `favorites=` and those four "favorites untouched" attributes (the real `SettingsDialog` gained
  parameters, so the stand-in must follow).

<a id="t110"></a>
## T110. The materialize receipt is too long and the bottom-left is cut in half (plus: the default 8 seconds is not enough for two lines)

**Symptom**

Clicking "File → Materialize favorites", the bottom-left receipt read
「已拷贝 5 首收藏到：… · 已拷贝 7 张收藏图片到：… · 5 首收藏的歌曲不在当前的音乐目录里，这次没有拷…
· 42 张收藏的图片不在当前的图片目录里…」 — too long for one line, and `QLabel` neither wraps nor
indicates it, so **the tail simply disappears** (the part circled in red in the user's screenshot).
All they could see was the front half; "which were not copied and why" was completely invisible.

**How it was confirmed**

`status_label` is an ordinary `QLabel`, `setText()` is given one long sentence, and
`_show_status_row()` only handles show/hide. Setting the same message in a 1000px-wide window,
`status_label.height()` is only one line high (about 13px): without `setWordWrap`, Qt crops the
excess (not even an ellipsis).

**Root cause**

This row has been under the assumption of "a one-line receipt" since T48: the messages were all
short (which track was deleted, moved where). T99's materialize receipt joined 5 result segments
into one sentence, breaking exactly that assumption. And simply calling `setWordWrap(True)` does not
work either: after wrapping, a `QLabel`'s `sizeHint()` reports the width of "the whole sentence laid
out on one line", and a long path (`D:\Symmix\Music\…`) would push the whole window wider (§5-A's
"long text must not widen the window" rules).

**Fix**

1. New widget `StatusLine` in `ui/status_line.py`: `setWordWrap(True)`, but `sizeHint()` /
   `minimumSizeHint()` always report 0 horizontally and the policy is `Ignored` — the width comes
   from the outer layout, and a long path cannot widen the window;
2. at most **two lines**: counting lines at the real width with `QTextLayout`, and beyond two lines
   finding by bisection "the longest prefix that fits in two lines" and appending 「…」. This row
   takes height from the lower half of the left column, and a five-line receipt would squeeze the
   playlist away;
3. the height is computed as `fontMetrics().lineSpacing() × line count`, and when the line count
   changes it calls back `_schedule_fit()` to recompute compare mode's height budget (T23); when
   due the whole row `hide()`s and the height of both lines goes back to the interface;
4. `text()` returns **the complete original** (what is painted is called `shown_text()`): places in
   the main window that "compare it with the original sentence" (withdrawing the "settings could not
   be saved" red bar, judging whether this row has a message) must look at the original, otherwise
   one elided long receipt makes those checks never hold;
5. the default dwell time 8 → **10 seconds** (`STATUS_SECONDS`, range still 6\~60 as set in T68): two
   lines cannot be read in 8 seconds. v7 → v8 in `_migrate()` changes only those **still at the old
   default 8.0** to 10, leaving alone anything the user set (6 / 30 seconds).

**Now pinned down**

* `tests/test_status_line.py` (5 cases): fits in one line stays one line, exactly two lines is not
  elided, over two lines gets 「…」 with the height capped, a real long materialize receipt wraps to
  two lines, the two-line height really gets taller in the window, the whole row collapses when due,
  and `text()` is always the original;
* `tests/test_status_seconds.py` gained "v7's 8 seconds upgrades to 10, 6 / 30 seconds untouched";
* `tests/test_dpi_layout.py` (identical logical geometry item by item at both scalings) and
  `tests/ui_smoke.py` stay all green as before.

<a id="t111"></a>
## T111. Favorites' own same-name files are compared all over again on every materialize

**Symptom**

Favorites held 3 files of the same name (`歌.mp3` from three folders). The first materialize popped a
dialog for the user to decide "who keeps the original name and what happens to the rest", and they
chose "keep all" — the target folder got `歌.mp3` / `歌 (2).mp3` / `歌 (3).mp3`. But **the next
materialize compared them all over again**: 3 cards, 3 waveform previews decoded again, and the user
had to click "keep all" once more. The more same-name files there are, the longer the pointless
wait.

**Root cause**

Round one's criterion (T107) was "are there same-name files in favorites", round two's (T104) was
"is there a same-name file in the favorites folder with different content" — both looked only at
the current disk state and **never remembered decisions the user had already made**. And round two
also missed one place: the `seen` in `find_conflicts()` only recorded a name when "a conflict is
really reported", so with two same-name files in favorites and the first one already a copy of the
one in the target, **the second one was still reported as a conflict** (it is going to be renamed to
`(2)` anyway and never needs another choice from the user).

**Fix**

1. Config key `favorite_dup_order`: `[{"name": "歌.mp3", "paths": [who gets the original name, (2),
   (3)…]}, ...]` (`config.DEFAULTS` gains an empty list default, and v8 in `_migrate()` only raises
   the version number so older configs persist it too);
2. `find_source_duplicates(..., known=…)`: if this name has a record it is **not asked again** (nor
   are previews decoded), and newly favorited same-name files are appended at the end of the record;
3. `plan_sources(paths, decisions, order)`: the order in the record takes priority, anything not in
   the record follows — so a new same-name file naturally gets the next number (with `(2)` `(3)`
   already in the target, it becomes `(4)`);
4. `merge_dup_order()` only appends and never deletes history: if one copy is temporarily
   un-favorited its place is kept, and it returns with the same number;
5. `find_conflicts()`'s `seen.add(name)` moved before the content comparison: one name is spoken for
   only by "the copy with the original name", and when the first copy is identical to the one in the
   target this name has no conflict (renaming same-name duplicates is established behaviour) and
   round two's dialog no longer pops every time;
6. recording the order happens only in `_apply_source_dups()` (when really copying), **stores no
   file content** and does not touch the favorites list.

**Now pinned down**

`tests/test_dup_dialog.py` (23 cases, 5 new): names in `known` are no longer reported as duplicates,
`plan_sources()` sorts per the record and appends new files at the end, `merge_dup_order()` keeps
history and does not blow up on dirty data, a same-name duplicate is not a conflict, and "first
materialize records the order → favorite one more same-name file → no dialog pops, `(3)` appears in
the target, and not one favorite is touched".

<a id="t112"></a>
## T112. Changing tracks has to wait a beat before sound (images pre-decode the next one already, music did not)

**Symptom**

Paging on the photo wall is almost instant: after sitting quiet for 120 ms the next image is decoded
into the cache (T57, measured 41 ms → 0.0x ms). On the music side pressing "Next", or auto-advancing
when a song ends, has to **wait half a beat** before sound. The user's words: "currently playing and
changing songs shows no stutter or delay, right? Images already have a cache; imitate that for music
too."

**How it was confirmed**

`AudioEngine.load()` does only three things: `_reset(keep_stream=True)`, dispatch a `symmix-loader`
thread, return. The whole-track decode (`decode_audio()` + `compute_peaks()`) all happens in that
thread — about 0.1 s for a 4-minute song, over 0.3 s for a high-bitrate file on a cold cache; during
that time `_pcm` is still `None` and the audio callback can only push silence. In other words:
**decoding starts at the moment the button is pressed**, exactly the situation the photo wall was in
before T57.

**Root cause**

The engine layer has no concept of "who is next". `Playlist.peek_next()` has long computed it, but
it was only used by the "Compare" preview; the engine knows nothing about "the next track" and can
only start decoding once the user really switches.

**Fix**

1. `engine.prefetch(path)`: a background thread (`symmix-prefetch`) decodes the next track into
   `(path, pcm, peaks, sr)` and puts it in `_prefetch`, returning immediately. **Only one track is
   kept** (a single tuple, not a dict): a 5-minute song is about 50 MB, keeping ten is 500 MB — that
   is not a cache, that is a memory leak (T19);
2. the budget is computed from **PCM**, not file size (`prefetch_size_ok()` +
   `PREFETCH_MAX_BYTES = 256 MB`): a 320 kbps mp3 expands about 20× when decoded to int16 stereo, and
   a 192 MB audiobook can decode to 850 MB; when `miniaudio.get_file_info()` is unavailable it falls
   back to "the file is no bigger than `MAX_BLOB`";
3. `load()` first calls `_take_prefetch(path)` to **take** the cache (taking it consumes it; the same
   PCM does not occupy memory twice), using it if present and decoding otherwise — that is the third
   parameter of `_load_job(path, token, hint=None)`;
4. at the end of `_refresh_preview()` the main window calls `_prefetch_next_audio()`: the answer
   comes from `peek_next(1)`, the same criterion as the "Compare" panel, so "previewing A while
   pre-decoding B" cannot happen; in sequential play at the last track `peek_next()` is an empty
   list, and then nothing is done;
5. failures are **always silent**: too long / corrupt / drive unplugged are all just "no cache this
   time", and `engine.error` gets not one word — when we really switch to that track `_load_job`
   reports the error as usual, and the UI prompts or skips as it should. This pre-decoding layer must
   not jump ahead and write an error state;
6. `clear_prefetch()` in `close()`: giving that 50 MB back on exit.

**Now pinned down**

`tests/test_audio_prefetch.py` (9 cases): switching to the pre-decoded track calls `decode_audio()`
only once (a counting assertion), the cache holds only one track (the old one is dropped at once when
the guess changes), the track currently playing is not pre-decoded, asking the same path twice
dispatches no second job, a missing / non-audio file leaves the cache empty with `engine.error`
empty, over budget is not pre-decoded, the budget is computed from PCM and not file size, `close()`
clears the cache, and the main window pre-decodes per `peek_next()` and stops after the last track.

<a id="t113"></a>
## T113. Lyrics: cannot be written into the library, one song's lyrics scattered everywhere, old GBK `.lrc` read as mojibake

**Symptom**

Three problems surfaced at once while building the lyrics feature, and each constrained the others:

1. **cannot write into the music folders**. The user's folders may be on a NAS / read-only drive, and
   their layout is organised by them; dropping a `.lrc` in there leaves no way to tell which copy
   they carefully picked and which the program copied (the same attitude as T108's "materialize
   copies only favorites still visible");
2. **one song's lyrics have several sources**: a `歌.lrc` beside the library, a `USLT` in the audio
   tags, and later batch imports / on-device recognition. Who overwrites whom, how the copy the user
   edited is protected — without a ledger it is a mess; a song judged instrumental **has no lyric
   file**, so there must be a place to record that too;
3. **Chinese `.lrc` files hold a huge stock of GBK** (the batch produced in the TTPlayer era): one
   `raw.decode("utf-8")` throws on the first line, and what the user sees is "this song plainly has
   lyrics, yet the program says it does not".

One more UI problem: the lyrics panel is **fixed height** (like the waveforms), so the moment it
appears it takes a slice out of compare mode's already tight height budget — handled badly it
squeezes the last waveform onto the playlist (the old T23 trap).

**How it was confirmed**

* Running a GBK-encoded `.lrc` (`"示例歌词".encode("gb18030")`) through `lyrics.decode_bytes()`:
  strict UTF-8 throws `UnicodeDecodeError` straight away;
* compare mode + 10 waveforms + the lyrics panel open together in a 980×600 window: look at whether
  `viz.height()`, `next_panel.rows()[0].height()`, `playlist_panel.height()` are squeezed through;
* running `dir` in the music folder: we must guarantee **only the files he already had**, not one
  new byte added.

**Root cause**

Lyrics are a mixture of "user data + program-generated", so they must have a **ledger of their own**:

* "computing the path" can tell where lyrics go, but not "who provided this copy and may it be
  overwritten";
* relying on the file system to remember "already analysed" does not hold either: instrumental songs
  have no file, and failed songs need a count (otherwise clicking "analyse 300 songs" starts all over
  again every time);
* the panel's height is not its own to decide: the left column's total height is a hard budget, and
  the priority must be laid down once by the main window (waveform rows → 2 playlist rows → live
  waveform → lyrics, the last one lowest).

**Fix**

1. **One write exit only**: all lyrics (copied from beside the song, exported from embedded tags,
   later imported / recognised) go into `<program folder>\lyrics\` (changeable, config `lyrics_root`,
   empty = default), and the music / image folders are **always read-only** (invariant 40). The
   `.lrc` beside the song is read only, never moved or renamed; we copy a mirror;
2. **Mirrors keep the original folder structure**: `D:\Music\人物N\歌曲H.mp3` →
   `lyrics\music\D\Music\人物N\歌曲H.lrc`. Two songs with the same name in different folders
   therefore do not overwrite each other, and the user opens that folder like opening the library;
   UNC goes to `_unc\server\share\...`, and a path over 240 characters falls back to
   `_long\<sha1[:16]>.lrc` (protecting Windows' MAX_PATH first);
3. **`lyrics\index.json` keeps the ledger**: audio absolute path (`normcase(abspath)`) → relative
   path + state (sidecar / embedded / imported / generated / instrumental / failed) + the audio's
   `mtime` / `size` (old lyrics must be invalidated when a same-name file is replaced by another
   song) + content `hash` (duplicate import detection) + `attempts` (limit 3). Atomic write, `save()`
   returns `bool` and never throws (same as `Config.save()`, T73); a broken file only loses records,
   the user's lyric files are still on disk;
4. **Once `edited` is set, automatic writes never overwrite it**: the copy the user edited by hand
   has the highest priority, and only an explicit "Regenerate" (`force=True`) touches it;
5. **Encoding is tried in the order BOM → UTF-8 → GB18030 → latin-1**: GB18030 decodes almost
   anything, so it must come after strict UTF-8 (putting it first treats mojibake as success);
6. **The panel gets its height last**: in `_fit_compare_frame()` the waveform rows / 2 list rows /
   the live waveform's `VIZ_COMPARE_MIN` are subtracted first, and only the remainder goes to lyrics;
   if it cannot reach `LYRICS_MIN_H` the whole thing collapses. With no lyrics / an untagged song the
   **panel hides** (that 112px goes back to the waveform and list);
7. **Delete / move follow along**: `move_track()` goes through `lyrics.rename()` (mirror files move
   too, the old path leaves no orphan), `delete_track()` goes through `_purge_lyrics_for_deleted_track()`:
   running / queued tasks are stopped, the wait countdown invalidated, and `lyrics.remove()` clears
   the record (including instrumental / failed) together with the `rel` / `base_rel` lyric files (a
   user deleting a file by hand in Explorer is caught by polling / rescanning; a whole unreachable
   folder — an unplugged drive — does not count, the lyrics stay).

**Now pinned down**

`tests/test_lyrics_parse.py` (29 cases: multiple tags expanded, `[offset:±ms]` direction, colon as
decimal point, SRT / plain text, the four encodings, mirror paths for drive letters / UNC / illegal
characters / reserved device names / `_long` fallback, the priority and case handling of
`find_sidecar()`), `tests/test_lyrics_store.py` (19 cases: atomic write, a broken file treated as an
empty table, `edited` not overwritten, rename moving files, delete / forget, the instrumental mark
and its removal, the retry limit, duplicate content detection, a failed write returning False),
`tests/test_lyrics_panel.py` (8 cases: three states, the current line, painting does not blow up, the
light theme, 0 horizontal width), `tests/test_lyrics_pipeline.py` (10 cases: the music folders are
read-only, "collapsed when the switch is off / visible with an explanation where to get lyrics when
ticked even without lyrics", clicking "Analyse" with the component missing only explains where to
get it, the show switch, the instrumental mark visible, track switching, a custom lyrics folder, and
`_on_poll()` really pushing playback position into the panel).

<a id="t114"></a>
## T114. Ticking “Show lyrics panel” shows nothing at all

**Symptom**

The user ticked "Show lyrics panel" in Settings and went back to the main window: **nothing appeared**
between the whole-track waveform and the "Compare" panel, and switching to a song with a `.lrc`
beside it was the same. The other direction: a purely instrumental track was shown by the panel as
"no lyrics yet", and the user thought the program had not found the words, when in fact nobody sings
on that track anyway.

**How it was confirmed**

1. whether `lyrics_show` and `lyrics_enabled` are `true` in `config.json`;
2. switching to that song and looking at the `status` of this path in `lyrics\index.json`:
   `none` = really not found, `instrumental` = judged instrumental, `failed` + `attempts >= 3` =
   retries given up;
3. looking at the lyrics panel's `isHidden()`: the old implementation was "no lyrics → `hide()`", so
   even with the switch ticked the panel stayed invisible.

**Root cause**

Two things mixed together:

* **the height budget treated "no lyrics" as "should not take space"**: `_sync_lyrics()` used to
  `show()` only when "has lyrics / judged instrumental" and `hide()` otherwise. So the user ticked the
  switch, chose a song without lyrics, and on screen there was no evidence of "I am here" — all they
  could conclude was the wrong conclusion "this switch does nothing".
* **"no lyrics" and "instrumental" are two things written the same way**: an empty recognition result
  said "no lyrics yet" straight away. But an empty result could be "nobody sings this" or "the model
  did not hear it clearly"; treating an empty result as instrumental mislabels unaccompanied singing
  and quiet singing.

**Fix**

1. **With the switch on it stays visible** (`set_lyrics_enabled(True)` → the panel `show()`s,
   regardless of lyrics); **only with it off does the whole block collapse**, giving that 112px back
   to the waveform and list. The default is lyrics off (config `version` 9 → 10 made the panel default
   off; from 10 → 11 the two switches merged into `lyrics_enabled`).
2. The empty state with no lyrics changed from "a blank block" to **one line of explanation** stating
   **what is happening now**: "downloading the recognition component…", "recognising this song's
   lyrics on this machine…", "this song has no lyrics yet: a copy will be recognised automatically in
   the background" — so the user sees "the system is working" or "there really are no lyrics" rather
   than a silent panel (from T116 on it no longer teaches the user to click the menu).
3. **Instrumental needs two pieces of evidence** (`asr.looks_instrumental()`): ① no words above the
   confidence threshold in the recognition result; ② the energy share of the voice band (300\~3400 Hz)
   below the threshold (`asr.voice_ratio()`). Only when both hold does it `mark_instrumental()`;
   if only one holds it writes nothing and there is another chance next time. The exit for a
   misjudgement is "File → Clear 'Instrumental' mark (current song)"; clearing only removes the mark
   and does not touch the `edited` lyrics.

**Now pinned down**

`symmix/asr.py` (`voice_ratio()` / `looks_instrumental()` / `to_mono_16k()`),
`symmix/ui/main_window.py` (`_sync_lyrics()` / `_lyrics_hint_text()` / `_unmark_instrumental()`),
`symmix/ui/lyrics_panel.py` (the `empty` state paints that explanation).
`tests/test_asr.py` (19 cases: **a pure sine must score 0.0** — the spectral flatness gate had once
been mis-indented outside `looks_instrumental()` and became dead code, covered by not one test, so a
pure tone was treated as "somebody singing"; also "missing one of the two pieces of evidence means no
mark", and a plain-language sentence when the component is missing),
`tests/test_lyrics_pipeline.py` ("switch off by default / with it on the panel stays visible without
lyrics and states what is happening now / turning the switch on downloads the component
automatically"). The screenshot `02c_lyrics_empty.png` pins the look.

<a id="t115"></a>
## T115. On-device recognition does nothing when clicked, and the component leaves half a file when the download is interrupted

> **From T118 the engine part of this section has been superseded** (Vosk → whisper.cpp, and the
> folders changed from `extras\pkgs` to `extras\whisper` + `models\`). What stays here is the **thread
> of why it was designed this way back then**: a download must end with "temp file + `os.replace`",
> a cancel must clean up, failures must be capped — these rules were kept as they were into today's
> whisper.cpp downloader.

**Symptom**

1. (the UI before T116) clicking "File → Recognise lyrics on device (current song)…" only flashed
   one line at the bottom-left ("the recognition component is not installed yet"), with no download
   entry and no statement of how big it is;
2. clicking "Download recognition component…" (also deleted in T116; now turning the switch on
   downloads automatically) after the network dropped / the download was cancelled halfway: the
   progress was gone, yet `extras\pkgs` kept a `.part` temp file or half a folder, and the next click
   downloaded from scratch;
3. recognition finished and wrote nothing: no `.lrc` appeared in the lyrics folder and `index.json`
   had no record either.

**How it was confirmed**

1. `.\\.venv\\Scripts\\python.exe -c "from symmix import downloader; print(downloader.status())"` —
   `vosk` + `cffi` + the model folder must all be there to count as `ready`; when only half is
   installed `missing_packages()` names them (T116);
2. looking for `*.part` / half a folder in `extras\pkgs`: if present, the last run did not end with
   "temp file + `os.replace`";
3. the recognition line: when `attempts` in `index.json` reaches 3 it becomes `exhausted`, and no
   later automatic run retries (one bad song should not stall every track change three times over).

**Root cause**

* **"not installed" is not an error, but the user cannot see the next step**: early on it only wrote
  one line in the status bar saying "component not installed", with no path to the Settings page /
  download button, so the user thought the feature was broken;
* **a download was not guaranteed to be "all or nothing"**: writing straight to the target filename
  leaves half a `whl` on interruption; unpacking a zip did not strip the top-level directory either,
  so the path `ensure_path()` assembled did not match the real structure and the import failed after
  installing;
* **an empty recognition result ended silently**: no `.lrc` written, no `failed` recorded — the user
  only saw the panel unchanged.

**Fix**

1. **Say everything, but do not block the way**: the line under the switch in Settings → "Lyrics"
   states how big (about 62 MB), where it goes (`<program folder>\extras\pkgs` and `models\`), and
   **that audio never leaves this machine**; from T116 turning the switch on downloads automatically
   (no more "download or not?" confirmation dialog), and headless never downloads.
2. `downloader.download_file()` always writes `<target>.part` first and **only does `os.replace()` as
   the last step**; a cancel (`_Cancelled`) and a network error take the same exit: close the fd →
   delete the `.part` → return `("", "cancelled" | error text)`. The target file is therefore
   **either absent or complete**.
3. `install_wheel()` / `install_model()` **strip the top-level directory matching the package** when
   unpacking, and installing a new version replaces the whole old folder (no `vosk-0.3.44` and
   `vosk-0.3.45` living side by side); a bad zip only returns one line of text, never throws, and
   leaves no half component folder.
4. Recognition runs in `ui/lyrics_job.LyricsJob` (`ui_threads.track()` + a `cancel` callback,
   invariant 26): decode → `to_mono_16k()` → recognise → `words_to_segments()` wrapping →
   `segments_to_lyrics()` → `LyricsStore.write_bytes()` (`source="generated"`). However it ends —
   writing lyrics, judging instrumental or failing — **one record must be written**, otherwise the
   user can never see a different result next time.
5. Failures / abandonment only write the bottom-left status line; **only a real failure to write a
   file** (permissions / disk full) gets the red bar + `seconds=0` pinned.

**Now pinned down**

`symmix/downloader.py` (`status()` / `install_wheel()` / `install_model()` / `download_file()` /
`fetch_package_wheel()` / `ensure_path()`, **stdlib only**), `symmix/asr.py` (`transcribe()` /
`words_to_segments()` / `segments_to_lyrics()`), `symmix/ui/lyrics_job.py` (`LyricsJob` /
`ComponentDownload`, both cancellable).
`tests/test_downloader.py` (19 cases, **not one goes online**: fake responses + a fake `_open`,
asserting "no `.part` left after cancelling", "a bad zip only returns text", "only the wheel usable
on this machine is picked", "`ensure_path()` inserts once", "the whole dependency closure is
downloaded", "packages already installed are not downloaded again"),
`tests/test_asr.py` (`words_to_segments()` wrapping by pauses / character count / seconds, and
low-confidence or field-missing words dropped).

<a id="t116"></a>
## T116. Component installed yet it reports No module named 'srt'; the menu and Settings switches are too fragmented

> **From T118 the component part of this section has been superseded**: the engine became whisper.cpp
> (no longer the `vosk` wheel on PyPI), the component is only "the official runtime zip + the model
> file", and the `import srt` trap in `vosk/__init__.py` disappeared along with the whole Python
> binding. What stays here is the **conclusion**: the install state must be judged by "really works"
> (not "the folder exists"), and the interface keeps only one switch — both still hold today
> (`downloader.status()` needs both the runtime and the model).

**Symptom**

1. Settings said "on-device recognition component: installed", yet every switch to a song without
   lyrics put one line of red text at the top:
   「这首歌的歌词没能生成：识别组件还没装好：No module named 'srt'」;
2. the File menu had "Recognise lyrics on device (current song)…", and Settings had two checkboxes
   (show lyrics panel / recognise songs without lyrics) plus a "Download recognition component…" —
   the user's words: "this menu item 'recognise lyrics on device' should not be there", "one lyrics
   switch is actually enough", "the download-related buttons are not needed. Once 'Enable lyrics' is
   turned on it should just start downloading the related components".

**How it was confirmed**

1. `.\\.venv\\Scripts\\python.exe -c "from symmix import downloader; print(downloader.status(), downloader.missing_packages())"`;
2. `extras\\pkgs` holds only `vosk` without `_cffi_backend*.pyd`, or `import vosk` throws
   `No module named 'srt'` — either means "unpacking vosk" ≠ "the component works".

**Root cause**

* `vosk`'s `__init__.py` starts with `import srt` / `import requests` / `from tqdm import tqdm` (only
  serving "download the model for you" and `SrtResult()`, neither of which we ever use), and the CFFI
  binding also needs `_cffi_backend`; the old `install()` only unpacked the one `vosk` wheel while
  `status()` only looked at "is there a `vosk` folder" — so "installed" was taken as "works".
* recognition is triggered automatically (once the switch is on, every song without lyrics runs once),
  so a **component-level** problem was amplified into "one red line per song" and the user could not
  tell whether the component was missing something or this song had a problem.
* the interface split "show the panel / recognise or not / download the component or not" into three
  actions, and the user explicitly said one switch is enough.

**Fix**

1. **The component reduced to two pieces**: `vosk` + `cffi` (plus the small Chinese model, about
   62 MB). `_native()` in `symmix/asr.py` first registers an **empty shell** `vosk` package in
   `sys.modules` (only giving `__path__`), then loads `vosk/vosk_cffi.py` by file path and does
   `ffi.dlopen(libvosk.dll)` — `vosk/__init__.py` is not executed for a single line, so `srt` /
   `requests` / `tqdm` are not needed at all. `_NativeModel` / `_NativeRecognizer` wrap only the
   `vosk_model_new` / `vosk_recognizer_*` calls; `load_model()` throws `ASRError` and `transcribe()`
   turns it into an error string (never throwing into the thread).
2. `downloader.status()` checks the markers for each of `_PACKAGES` (`vosk`, `cffi`); **missing one
   means "incomplete"**; `install()` downloads only what is missing (skipping what is already
   installed) and returns immediately, without networking a single byte, when everything is
   complete.
3. The interface reduced to **one "Enable lyrics"** switch (`ui/settings_dialog.py`): on = show the
   panel + collect + recognise automatically + download the component if absent
   (`MainWindow._maybe_download_lyrics_components()`). The "recognise lyrics on device" menu item and
   the download button in Settings were both deleted, leaving only the "Clear 'Instrumental' mark"
   exit for misjudgements.
4. Recognition failures no longer smear a red bar: with the component missing it first tries to
   finish the download and only writes the status line; a genuine decode / read failure records one
   `attempts` and explains on the spot (background behaviour must not freeze the whole window).
5. Config `version` 10 → 11: if either `lyrics_show` or `lyrics_enabled` is on they merge into "on",
   and `lyrics_show` is only a legacy-key mirror afterwards.

**Now pinned down**

`tests/test_downloader.py` (missing one dependency is not installed, `_PACKAGES` holds no `srt` /
`requests` / `tqdm`, the whole dependency closure is downloaded, installed packages are not
downloaded again, wheel tag filtering), `tests/test_asr.py` (a missing component gives a plain
`ASRError`, `transcribe()` turns it into an error string), `tests/test_lyrics_pipeline.py` (turning
the switch on downloads automatically, headless does not download, an installed component starts the
recognition thread, v10's two switches merge into one).
Measured verification: with `vosk` + `cffi` in place, `asr.transcribe()` returned word-level results
for a synthetic speech clip without ever executing `vosk/__init__.py`.

<a id="t117"></a>
## T117. After recognition finishes the panel still says “no lyrics yet”, and the lyric file becomes an orphan

**Symptom**

The user tested 《歌曲A》 (`D:\Symmix\Music\示例目录\…\人物H - 歌曲A.mp3`):

1. before the song finished, the `.lrc` in the lyrics folder was already written (recognition is
   faster than playback, which is normal in itself);
2. but the lyrics panel kept saying "this song has no lyrics yet: a copy will be recognised
   automatically in the background (runs offline, audio is not uploaded)" — it did not scroll or
   highlight the current line even at 2:50;
3. opening that `.lrc`, most of the content was filler lines like "的", "的都的", "的的"; the user's
   words: "the content is wrong, way off".

**How it was confirmed**

Checking whether `<program folder>\lyrics\index.json` and the mirror file agree:

* the mirror file exists: `lyrics\music\D\Symmix\Music\…\人物H - 歌曲A.lrc` (940 bytes, mtime in the
  same second as `index.json`);
* in `index.json` there is **no record for this song** (only 「歌曲P」 from the previous recognition)
  — the file is there but the record is gone, so `_load_lyrics()` could only fall into the "no
  lyrics" branch, and of course the panel said "no lyrics yet".

**Root cause**

Two things stacked:

1. `_load_lyrics(path, force=True)` read `if not force and self.lyrics.fresh(path)` — `force` was
   meant only as "do not trust the in-memory cache", yet it skipped the "look in the ledger" step as
   well. Right after writing the file, `_write_generated_lyrics()` calls `_sync_lyrics(force=True)`:
   it cannot read the copy just written → `parsed is None` → the cleanup below for "the record is
   there yet the lyrics cannot be read" calls `forget(path)` on the spot, deleting the record **just
   written** (`save()` writes `index.json` back without this song in the same second). So the `.lrc`
   becomes an orphan nobody claims, and the screen says "no lyrics" forever.
2. `words_to_segments()` had no defence at all against a small model's hallucinations: the Chinese
   small model stably outputs whole filler lines like 「的 / 的都的 / 的的」 on sung sections, which
   push out the few sentences it really heard — looking exactly like "way off".

**Fix**

1. `force` skips only the in-memory cache; looking in the ledger goes on as usual:
   `if self.lyrics.fresh(path): …` (T117's core line);
2. before clearing a record look at the mirror file: only
   `not mirror or not os.path.isfile(mirror) or os.path.getsize(mirror) == 0` does `forget()`. If the
   file is still there, only this screen stays empty — lose the record and that file can never come
   back to the screen again;
3. `asr.is_noise_text()` + a filter at the end of `words_to_segments()`: a line that is only one
   Chinese character, or entirely fillers (`NOISE_CHARS`), as well as immediately adjacent duplicate
   lines, are never written into the `.lrc`; a single Latin letter (`a`) is kept. Note this only
   cures "fillers all over the screen"; it **cannot cure a small model hearing wrong**: the
   recognition result may still be far from the real lyrics (the panel's receipt already says "may
   be inaccurate, you can edit it yourself") — for accuracy put a same-name `.lrc` beside the song.

**Now pinned down**

`symmix/ui/main_window.py` (the lookup condition and the clear-record condition in
`_load_lyrics()`), `symmix/asr.py` (`NOISE_CHARS` / `is_noise_text()` / the cleanup in
`words_to_segments()`), `tests/test_lyrics_pipeline.py`
(`test_generated_lyrics_show_immediately_and_stay_in_the_index` "right after writing it is timed, and
a `force` resync may not fall back to empty or lose the record",
`test_a_broken_mirror_file_does_not_orphan_the_index_entry` "keep the record while the mirror file is
still there, clear it only when really deleted"), `tests/test_asr.py`
(`test_words_to_segments_drops_filler_only_lines_and_adjacent_duplicates`,
`test_is_noise_text_keeps_short_ascii_words`).
README's lyrics section states "the freshly generated `.lrc` shows immediately, filler lines are not
written", and the test count was synced to 755.

<a id="t118"></a>
## T118. On-device lyrics “content is wrong, way off”: Vosk cannot hear words in sung sections, whisper.cpp loves inventing subtitles

**Symptom**

The user tested 《歌曲A》's lyrics panel with the sidecar `.lrc` (which shows after the T117 fix):

1. the timeline is right (line by line following the music), but **the content is way off**: whole
   lines are 「的」「的都的」, the lines really sung cannot be heard; the user's words: "the
   recognised lyric content is wrong, way off";
2. switching to an instrumental (guzheng 《歌曲乙》), recognition does not come back empty-handed but
   invents 「作词作曲 人物A」「中文字幕志愿者」「优优独播剧场」「Amara.org」 out of nothing;
3. after switching to whisper.cpp, the first dozen seconds still invent **subtitle leftovers** like
   「编曲:某人」「制作人:某人」「混音:某人」「监制:某人」, filling the intro line by line.

**How it was confirmed**

Not by reading code but by **comparing the actual results**: pick 4 songs, run each approach, and put
the results side by side:

| Approach | Result |
|---|---|
| Vosk Chinese small model (the original plan) | sung sections almost entirely fillers, sentences do not form speech |
| whisper.cpp + large-v3 q5_0 | sentences form speech, timeline lines up (0.3\~0.5× the track duration: measured a 4 min 15 s song took 120 s, memory peak 2.25 GB) |
| whisper.cpp + turbo (faster) | about 0.16× the duration, but noticeably more wrong characters |

The comparison samples are in `.shots/asr-spike/` (6 files + `REPORT.md`; `/.shots/` is not
committed). Three more **parameter-level** conclusions were all measured — do not "optimise" them
back:

* **VAD off**: with Silero VAD on the model only recognises "speech", and sung sections get clipped
  out entirely — the same song left 15 segments of gibberish (off: 59 usable segments);
* **`-mc 0`**: the default context window makes decoding loop on a small model, singing one sentence
  for 90 seconds;
* **`-l zh` hard-coded**: `-l auto` classifies Chinese songs as Latin, outputting a pile of `ni hao`
  style spellings.

**Root cause**

1. Vosk's small model (`vosk-model-small-cn`) is trained for **speech**: the liaison, held notes,
   music over the voice and reverb of singing are not in its training distribution, and the error
   rate is at the "unusable" level — this is not parameters badly tuned, it is the wrong model tier.
2. the whisper family is clearly better on sung sections, but its training data contains a lot of
   **subtitled video**, so where "nobody sings" it **invents subtitles**: channel names, subtitle
   group credits, cast and crew lists. Those lines even have tidy timestamps (one every 3\~4 seconds),
   so looking at the timeline alone cannot tell.

**Fix**

1. **Change the engine**: `symmix/asr.py` was rewritten entirely to call `whisper-cli.exe`
   (whisper.cpp v1.7.6) + `ggml-large-v3-q5_0.bin`; `downloader.py` now downloads the two pieces
   "runtime zip + model file" (about 1040 MB, extracted to `<program folder>\extras\whisper` and
   `models\`);
2. **Fixed parameters**: `_EXE_FLAGS` has `-l zh` / `-mc 0` / no VAD / `-np` (no progress bar printed);
3. **Three hallucination gates** (`asr._is_credit()`, shared by `filter_lines()` and the UI's
   streaming display): ① `HALLUCINATION` keywords (subtitles / volunteer / lyrics / composed /
   arranged / producer / mixed / supervised / produced / distributed / recorded / mastered / planned
   / coordinated / sung by / artist / album / Amara / subscribe …); ② `CREDIT_COLON`: whole lines of
   `role: name` (only known role words; do not use a generic colon test — 「她说: 别走」 is real
   lyrics); ③ "Title - Artist" within the first 10 seconds (`TITLE_LINE_SECONDS`, a 24-character
   short phrase with ` - `);
4. **Streaming display**: `transcribe(..., on_line=...)` hands sentences to the UI as it runs
   (`LyricsJob.partial`), so the panel does not have to wait for the whole song to finish before
   text appears;
5. **Instrumental still needs two pieces of evidence**: only when the recognition result is empty
   **and** `voice_ratio()` is low may "instrumental" be written.

**Now pinned down**

`symmix/asr.py` (`transcribe()` / `_pump()` / `_is_credit()` / `filter_lines()`, `_EXE_FLAGS`,
`threads()` capped at 8), `symmix/downloader.py` (`status()` needs "runtime + model" both to count as
installed, `.part` + `os.replace`, only 5 files extracted), `symmix/ui/lyrics_job.py` (the `partial`
signal + the same hallucination filter), `tests/test_asr.py` (30 cases: resampling, the voice band,
LRC parsing, telling role lines / intro title lines / real lyric lines with colons apart, the
infinite loop, the whole pipeline with a fake `Popen`), `tests/test_downloader.py` (15 cases: status,
unpacking with the top-level directory stripped, a bad zip, cancelling, filling in only what is
missing).
README's lyrics section and the component size were synced to whisper.cpp / about 1040 MB, test
count 780.

<a id="t119"></a>
## T119. Lyrics “half a beat early / wrong script / switching tracks still recognises the previous one / progress invisible”

**Symptom**

1. the on-device `.lrc` timeline is **always half a beat early**: the line in the song has just
   started and the screen already highlights the next one. The user's words: "the recognised time is
   always a bit early";
2. the user wants **traditional** lyrics (or has a traditional library and wants simplified): before,
   the only way was re-recognising the whole song, and recognising one song takes several minutes —
   rerunning for a few glyphs is completely unacceptable;
3. **switching to the next track** during recognition: the screen keeps saying "recognising this
   song's lyrics on this machine", when it is really recognising the previous one, and this track has
   to wait for the previous one to finish (minutes);
4. while waiting for recognition **no progress is visible at all**: the panel is empty and the status
   line is at the very bottom of the window, so the user thinks the program has hung;
5. the component line in Settings only says "not installed", without saying how much it downloads,
   where to, or whether audio is uploaded.

**Root cause**

1. the **segment start** whisper.cpp outputs is earlier than the real onset: it cuts segments by
   acoustic boundaries, and the breath before the voice and sibilance are inside the segment. This is
   not "not aligned", it is the engine's criterion being half a beat off from human hearing — it
   cannot be changed, only the display can be offset;
2. fixing the timeline once is enough: **the offset is a display quantity only**, and writing it into
   the `.lrc` would corrupt the user's own file (on another machine or another pair of headphones it
   might not suit). Same for script — that is "what glyphs you see", not "what glyphs were
   recognised";
3. `_maybe_auto_lyrics()` does `return` when it sees `job.isRunning()` (at the time to stop two
   threads fighting over the CPU). And `LyricsJob` only returns a result in `done`, while a task
   that is stopped **does not emit `done`**, so "wait for it to exit" has no signal to hang on —
   after switching tracks that song is silently lost;
4. progress was only written in the status line (`set_status`), while the user's eyes are on the
   "no lyrics yet" plate;
5. the disclosure copy was left over from an early version: it only said "component not installed",
   while the numbers and paths came later.

**Fix**

1. **Time offset** (`lyrics_delay`, 0\~3 seconds, default **0.5**, `config.LYRICS_DELAY*`): subtracted
   once in `LyricsPanel.set_position()` (`_pos = raw - offset`), and `set_offset()` recomputes from
   `_raw` when the value changes — the moment the user clicks "Save", the line on screen moves to
   the new position without waiting for the next one. **Affects this screen only, never rewrites the
   `.lrc`**;
2. **Script** (`lyrics_script`: from T135 only `simplified` (default) / `traditional`):
   `symmix/zhconv.py` is a pure function with **its own data tables** (OpenCC's `STCharacters` /
   `TSCharacters` single-character tables + a hand-written polyphonic word list: 头发 / 干净 / 公里 /
   心里 / 干涉 / 干杯 …, see `THIRD-PARTY-NOTICES.md` §4, Apache-2.0). Conversion happens only at the
   moment of **writing lyrics**: `LyricsJob._stream()` converts each line and `done` converts the
   final text once more (the two must use the same script); the setting only affects lyrics newly
   generated on-device afterwards, **changing it no longer batch-rewrites existing files** (the old
   `_convert_generated_scripts()` was deleted by T135); sidecar / embedded / reference / online
   lyrics always stay as written; per-song conversion is written manually into an `.edited.lrc` copy
   by the lyrics card's "Convert script" (see T135);
3. **Stop on track change + queue**: `_start_lyrics_job(path, restart=True)` first does
   `requestInterruption()` and records this song in `_lyrics_pending`; the real exit is taken over by
   `_lyrics_job_finished()` (hooked to **`finished`**, not `done`) to start it again — a stopped task
   has no `done`, so hooking only `done` never gets anyone to call it;
4. **Progress written in two places**: `_lyrics_progress()` does both `set_status` and
   `LyricsPanel.set_progress()` (top-right corner of the card, -1 = clear); `_show_lyrics_progress()`
   is the only exit;
5. **The panel no longer flashes back to the first line**: `set_lyrics()` deliberately **does not
   reset** `_pos` (only recomputes `_anchor`) — during recognition every heard line re-pushes the
   whole lyrics, and after resetting you would have to wait for the poll 100 ms later to get the
   right highlight; what the user saw was the highlight jumping between the first line and the
   current one. Only clearing to empty / instrumental resets to zero;
6. **Disclosure**: the status line in Settings → "Lyrics" has three cases (installed / incomplete /
   not installed), stating the version, model name, about 1040 MB, where it is installed, and that
   audio never leaves this machine; "File → Regenerate lyrics (current song)" is the manual exit
   **not on the batch-conversion path** (`regenerate_lyrics()`, three gates with one plain sentence
   each, not a single modal dialog).

**Now pinned down**

`symmix/zhconv.py` (pure functions + the hand-written word list), `symmix/config.py` (`LYRICS_DELAY*`,
v11 → v12 migration, clamping out-of-range values), `symmix/ui/lyrics_panel.py` (`set_offset` /
`set_progress` / `_raw`, `set_lyrics()` not clearing position), `symmix/ui/lyrics_job.py` (the
`script` parameter, filter then convert before writing), `symmix/ui/main_window.py`
(`_start_lyrics_job(restart=)` / `_lyrics_job_finished` / `_lyrics_progress` / `regenerate_lyrics` /
T135's manual `convert_lyrics_script`), `tests/test_zhconv.py` (9 cases: the word list takes
priority, word segments are not converted twice, round trip, ASCII untouched),
`tests/test_lyrics_panel.py` (+8 cases: offset, the progress badge, re-pushing lyrics does not flash
back, empty lyrics reset to zero), `tests/test_lyrics_pipeline.py` (+4 cases: only the generated copy
is converted / stop and queue on track change / progress written in two places / the three gates'
receipts), `tests/test_core.py` (v11 → v12 migration and clamping).

<a id="t120"></a>
## T120. Extra subtitles in the intro / half a line shown while recognising / lyrics cannot be edited or redone

**Symptom**

1. 《歌曲C》's lyrics begin with three lines 「吉他:人物C」 and 《示例歌名丑》 with three lines
   「制作公司 : 人物D」 — those characters are not visible in the MP3 / FLAC properties; the user
   asked "where did this come from and why several lines".
2. recognition had only reached 10% when the first few lyric lines were put on the panel; while the
   user was skipping through, the rest was not done yet. The user asked for "show it all at once
   after reaching 100%", with progress preferably as a progress bar + percentage.
3. with poor lyric quality there was no exit: you could only delete the record in
   `lyrics\index.json` or edit the `.lrc` in `lyrics\` by hand; the user wants a "Regenerate" button
   and an "Edit lyrics" button (two columns: timestamps grey and read-only, lyrics editable).

**How it was confirmed**

* Listing that MP3's tags with `mutagen`: `TALB / TPE1 / TIT2 / COMM / TEXT / APIC` — **not one
  line contains 「吉他:人物C」**; it comes from subtitles whisper.cpp invents in the few seconds of
  the intro where nobody sings, while `CREDIT_COLON` only knew "lyrics / composed / arranged /
  producer…" and missed instrument players / production companies.
* yet the same MP3's `TEXT` frame holds **a complete LRC with timestamps**
  (`[00:29.12]示例歌词第四句…`), but the encoding bits say Latin-1, so `mutagen` reads it as
  mojibake like `ÌúÑªµ¤ÐÄ` — `read_embedded()` only read `USLT` and not `TEXT`, so this
  hand-proofread lyrics had never been used.
* 《示例歌名丑》 is a FLAC: the tags `mutagen` lists are only `album / artist / title / genre / comment /
  description / encoder`, **no `LYRICS` / `UNSYNCEDLYRICS`** — these lyrics were entirely generated
  on-device (`lyrics\index.json` has `state: generated`, `engine: whisper.cpp`), and poor
  recognition quality is the model's ceiling on sung sections / accompaniment / dialect, not a wrong
  source being read.
* three repeated lines: `LOOP_REPEAT_MAX = 3` allows the same sentence three times in a row
  (guarding against decoding loops of 20+); here whisper emitted the same subtitle once each at
  4 / 5 / 7 seconds.

**Root cause**

1. hallucination filtering listed roles only at the "lyricist / composer" tier and did not count
   **players / production companies / record companies / copyright**; whisper's training data has
   end credits that look like this.
2. `LyricsJob.partial` pushed the whole lyrics to the panel every time a line was heard (in T118, so
   the user would not think it had hung), but what the user really wants is **the whole song
   complete** before showing — half a lyrics misleads skipping.
3. the only UI entry was "Regenerate" in the menu (and it only re-run recognition), with no manual
   editing entry; lyrics bundled with the song (a `.lrc` beside it / embedded `TEXT`) were not
   re-collected when a generated record already existed.

**Fix**

* `CREDIT_COLON` gained guitar / bass / drummer / keyboard / piano / backing vocals / production
  company / record company / distributor / copyright / director / performed by / accompaniment…;
  `HALLUCINATION` gained production company / record company / all rights reserved / unauthorized /
  public account / group number and so on. Real lyrics like 「她说: 别走」 are still kept (no generic
  colon test).
* `LyricsJob` / `asr.transcribe()` gained `prompt` (song name / performer), passed to whisper.cpp
  with `--prompt` to suppress intro credits. **Not a magic cure**: unclear sung sections still get
  it wrong.
* the `job.partial → panel` connection was removed; the panel shows only after `done` / writing to
  disk; progress became a thin progress bar + percentage painted by `LyricsPanel._paint_progress()`
  (below the explanation plate / at the card bottom).
* `lyrics.read_embedded()` gained `SYLT` and "timed `TEXT` frames", and `repair_mojibake()` fixes GBK
  declared as Latin-1; `regenerate_lyrics()` first goes through `_collect_source_lyrics()` (sidecar
  → embedded) and starts recognition only if there is none; a copy with `edited=True` refuses to be
  overwritten.
* two child widget buttons were added at the bottom-right of the panel, "Regenerate" and "Edit
  lyrics"; the edit window `ui/lyrics_edit_dialog.py` is a `QTableWidget` with two columns
  (timestamps read-only grey, lyrics editable), add row / delete row, modal + always on top; saving
  writes only into `<program folder>\lyrics\` and sets `edited=True`.
* the first item of "lyrics script" in Settings was renamed "No conversion (as written in the
  lyrics)": it indeed invited the question "original according to whom" — it means **no simplified /
  traditional conversion**, whatever glyphs the lyric file / embedded tag has is displayed
  (on-device recognition is usually simplified); to unify a whole library pick simplified or
  traditional.

**Now pinned down**

`symmix/asr.py` (extended role words / hallucination words, `--prompt`), `symmix/lyrics.py`
(`repair_mojibake()`, `TEXT` / `SYLT` embedded lyrics), `symmix/ui/lyrics_job.py` (`prompt`),
`symmix/ui/lyrics_panel.py` (the progress bar, the two buttons at the bottom-right,
`_paint_progress()`), `symmix/ui/lyrics_edit_dialog.py` (new), `symmix/ui/main_window.py`
(`_lyrics_prompt` / `_collect_source_lyrics` / `edit_lyrics`, removing the `partial` connection,
`regenerate_lyrics` collecting bundled lyrics first and refusing to overwrite `edited`),
`symmix/ui/settings_dialog.py` (「不转换（按歌词原文）」 + hint), `symmix/theme.py`
(`QToolButton#lyricsAction`), `symmix/ui/i18n_catalog.py`. Tests: `tests/test_asr.py` (+3:
instrument / production company filtered, `--prompt` passed / not passed), `tests/test_lyrics_parse.py`
(+2: GBK mojibake repaired, `TEXT` frame LRC), `tests/test_lyrics_panel.py` (+3: the buttons emit
signals, collapse in a narrow panel, the two progress bar states), `tests/test_lyrics_edit.py`
(7 cases: the read-only time column, editing / adding rows / wrong timestamps, writing only the
mirror and setting `edited`, headless shows no dialog, regenerate uses bundled lyrics first, refuse
to overwrite hand-edited lyrics).
README / README.zh-CN / AGENTS / CHANGELOG synced, total **795 cases** (lyrics chain 152 cases / 8
files).

<a id="t121"></a>
## T121. Buttons still clickable during recognition / switching tracks loses progress / English songs have no lyrics for the first 2 minutes / English words split mid-word

**Symptom**

1. while the lyrics panel was recognising (17% in the screenshot), the two buttons "Regenerate" and
   "Edit lyrics" at the bottom-right were still lit; clicking "Edit lyrics" could only open an empty
   table, and clicking "Regenerate" re-queued the task already running.
2. while recognising A (not yet 100%) the user switched to B manually and a few seconds later back
   to A: all of A's earlier progress was lost and the progress bar started again from 0% (another
   few minutes to wait).
3. for the English song 《Song C》 the generated lyrics only begin at `[02:00.00]`, with the first 2
   minutes empty.
4. English words were cut in the middle into two lines: `Example English line in f` /
   `ront of a word`; a complete sentence split as `Example English line, yes you` / `will`, with a
   lonely `will` on its own line.

**How it was confirmed**

* looking at `lyrics\music\...\003.Song C...lrc`: the first line really is `[02:00.00]...`; running
  whisper.cpp directly on the first 45 seconds, `-l zh` only emitted 「中文字幕提供」 (filtered by
  `HALLUCINATION`) and barely produced English after 30 seconds; switching to `-l en` / `-l auto`
  gave complete English words from second 0.
* looking at the `.lrc` of 《Song A》 / 《Song B》: the line before every break is **exactly 26
  characters** and the next line starts at exactly `+2.40` seconds — that is `asr._split_long()`
  hard-cutting at `MAX_LINE_CHARS = 26`, not whisper's output.

**Root cause**

1. `LyricsPanel` did not disable action buttons by state: with lyrics / without, recognising / idle
   were all clickable.
2. `MainWindow` kept only one `_lyrics_job`; switching tracks went through
   `_start_lyrics_job(..., restart=True)` and directly called `requestInterruption()`, so the old
   task was stopped and the half already computed was lost.
3. the recognition language was hard-coded `LANGUAGE = "zh"` and the prompt was always Chinese. For
   English songs `-l zh` produces hallucinations all over the intro, which after filtering looks
   like "the first 2 minutes were not analysed".
4. `_split_long()` hard-cut at 26 characters for both Chinese and English; Chinese has no spaces so
   it does not matter, English gets cut in the middle of words.

**Fix**

* `LyricsPanel._update_actions()`: enable the two buttons only when `has_lyrics() and _progress < 0`;
  both `set_lyrics()` / `set_progress()` refresh it; `QToolButton#lyricsAction:disabled` greys them.
  `edit_lyrics()` gained a gate refusing when there are no lyrics, and `regenerate_lyrics()` /
  `edit_lyrics()` reply with one reason for a song being recognised too, showing no modal.
* recognition became **multi-route background tasks**: `_lyrics_jobs` (path_key → LyricsJob) +
  `_lyrics_queue` + `_lyrics_progress_by_path`; switching tracks **no longer stops** the old task,
  the new song takes the next route, and only beyond the parallel limit does it queue; when any
  route `finished`, `_pump_lyrics_queue()` starts the next in order; lyrics finished in the
  background are written to disk as usual but do not steal the current song's panel / progress /
  status line (`quiet=not current`). New config `lyrics_parallel` (**1\~5, default 2**, config version
  12 → 13); each task's `-t` thread count is spread by the number of parallel routes
  (`asr.threads() // parallel`), avoiding eating all CPU and affecting playback. (T146 corrected this:
  the spread is by the actual number of "running + queued, capped at `lyrics_parallel`", subtracting
  the allowance already used by running tasks; and `asr.threads()` also leaves 1 core and lets a
  single route use the full budget, no longer cutting a single song down to 1 thread by the
  configured parallel count.)
* the recognition language is guessed from song name / performer / filename (`asr.guess_language()`):
  Chinese characters → `zh`, pure Latin → `auto`; English tracks also use an English `--prompt`.
  Chinese songs still write `zh` (`auto` was measured guessing `la`).
* `_split_long()` branches by language: Chinese keeps wrapping at 26 characters; English uses
  `MAX_LINE_CHARS_LATIN = 60` and wraps at **spaces / words** (`_split_latin()`), keeping even a
  single over-long word whole — never splitting a word; the timestamps of the wrapped second half
  are estimated by their own character counts (English 0.12 s/letter, Chinese 0.092 s/character).

**Now pinned down**

`symmix/asr.py` (`guess_language()` / `_is_latin()` / `_split_latin()` / `_split_long()`,
`transcribe(..., language=, thread_count=)`), `symmix/ui/lyrics_job.py` (`language` /
`thread_count`), `symmix/ui/lyrics_panel.py` (`_update_actions()`), `symmix/theme.py` (the disabled
state), `symmix/ui/main_window.py` (`_lyrics_jobs` / `_lyrics_queue` / `_start_lyrics_job` /
`_launch_lyrics_job` / `_pump_lyrics_queue` / `_lyrics_job_finished` / `_lyrics_language` /
`_lyrics_prompt`, `quiet` writing to disk, clearing the queue and stopping on close),
`symmix/config.py` (`LYRICS_PARALLEL_*`, version 13, migration clamping),
`symmix/ui/settings_dialog.py` ("parallel recognition processes (1\~5)" + hint),
`symmix/ui/i18n_catalog.py`.
Tests: `tests/test_asr.py` (+4: English not split mid-word / over-long wrapped by word / language
guessing / `-l` `-t` overrides), `tests/test_lyrics_panel.py` (+1: greyed with no lyrics / while
recognising, lit after lyrics arrive), `tests/test_lyrics_pipeline.py` (+5 and 1 rewritten: switching
tracks does not stop, queueing and dequeuing at the parallel limit, background writes do not steal
the current screen, background progress does not steal the current progress, English auto / Chinese
zh and the prompt, config default and clamping), `tests/test_lyrics_edit.py` (+1: refuses to open the
editor with no lyrics), `tests/test_settings_ranges.py` (range and label assertions added).
README / README.zh-CN / AGENTS / CHANGELOG synced, total **806 cases** (lyrics chain 163 cases / 8
files).

<a id="t122"></a>
## T122. Long-intro first line squashed to 0 seconds / reference lyrics folder / how to choose on regenerate / hand-edited copy and restore

**Symptom**

1. 《Song A》's English words are no longer split, but the first segment (`Sample English line...`)
   starts at `[00:00.00]` with the second line at `[00:07.20]`, so before the intro has finished the
   first segment has already been shown; from the third line `[00:25.58]` onwards it lines up
   again.
2. the user wants to designate a reference lyrics folder they organized themselves, so the program
   looks up ready-made `.lrc` files there by song name instead of re-recognising every time; Settings
   only had one "lyrics folder", which did not distinguish "where the program writes" from "where
   the user keeps references".
3. when bundled / reference lyrics were used automatically, the screen did not say which file was
   used, so the user did not know whether analysis was still needed or how to switch to another copy
   if unsatisfied.
4. clicking "Regenerate" always either collected ready-made lyrics first or re-ran straight away,
   with no way to explicitly choose "use the song's own" or "let the program analyse".
5. hand-editing lyrics overwrote the `.lrc` in the mirror directly, and there was no way back to the
   original program-generated version if it was messed up.

**How it was confirmed**

* running whisper.cpp directly on the first 45 seconds of 《Song A》: the first stderr segment is
  `[00:00:00.000 --> 00:00:23.720]`, while the `.lrc` only recorded the start `[00:00.00]`; the third
  segment starts at `25.58`. So the text is not wrong — **the first segment's start is squashed to 0
  by the long intro** while its end time is right.
* in the mirror lyrics folder, `歌名.lrc` is seen changed to the user's text after editing; the
  original can no longer be found.

**Root cause**

1. whisper.cpp records the first segment's start as 0 on a long intro / instrumental opening, but an
   `.lrc` only has a start and no end time; `asr` used to read only `.lrc`, so the first line lit up
   from 0 seconds.
2. the config had only `lyrics_root` and no separate reference lyrics folder; `lyrics.py` only had
   sidecar / embedded lookup.
3. `LyricsStore` records stored no `origin` and the panel had no source row; `regenerate_lyrics()`
   had no choice dialog.
4. `edit_lyrics()` went through `write_text(..., force=True)`, overwriting the current `rel`
   directly.

**Fix**

* `asr._SEGMENT` captures both the start and the end time; `_pump()` collects `{start: end}` and
  first runs `retime_leading_silence()`: only for the first line whose start ≤ 0.75 s, compute the
  real start as `end − estimate_speech_seconds(text)`, moving it only when the shift ≥
  `MIN_INTRO_SHIFT` (2 s); with no end time it does nothing and never guesses from the next line;
  then `filter_lines()` wraps. Measured on the same song's first 45 seconds: `11.72 / 18.92 / 25.58`.
  **From T153 the normal path prefers the token start times in the `-ojf` JSON, and this estimation
  is only a fallback when the JSON is missing** (an underestimated slow-song line length pushes the
  first line later, see T153).
* a new config `lyrics_ref_root` (default empty; version 13 → 14); the Settings page split into two
  rows: **program-generated lyrics folder (optional)** and **user-specified reference lyrics folder
  (optional)**. `lyrics.build_reference_index()` recursively scans `.lrc/.srt/.txt` and indexes by
  `normalized_name` / `track_keys` (including variants with a leading track number removed), with
  `.lrc` preferred for the same name; `find_reference_lyrics()` queries the index and
  `LyricsStore.copy_reference()` copies verbatim into the generated folder recording
  `state=reference` + `origin=original file path`. Lookup order: mirror → sidecar → reference folder
  → embedded.
* `LyricsStore.put()` stores `origin`; `LyricsPanel.set_source()` shows "Source: …" permanently at
  the bottom-left of the card; when sidecar / reference / embedded is reused automatically,
  `_lyrics_reuse_notice()` reminds in the status line "no need to re-analyse", without spamming for
  the same source.
* `regenerate_lyrics()` first probes sources read-only with `_available_regenerate_choices()`; with
  more than one and not headless, `_ask_regenerate_choice()` pops a dialog for the user to choose
  (bundled with the song / reference folder / re-analyse in the program / cancel); headless keeps
  "prefer ready-made" and shows no dialog; in this version `edited` still refuses to be overwritten.
* `LyricsStore.write_edit()/write_edit_text()` writes a `歌名.edited.lrc` copy, leaving the original
  at the original `rel`, with the record `rel=copy / base_rel=original / edited=True`; `rename()`
  moves both files together, `forget(delete_file=True)` deletes both, `restore_original()` points
  `rel` back at the original, clears `base_rel` and sets `edited=False` (the copy is kept).
  `LyricsEditDialog` gained "Restore original lyrics" at the bottom-left, its clickability controlled
  by `can_restore()`.

**Now pinned down**

`symmix/asr.py` (`_SEGMENT` end time, `estimate_speech_seconds()`, `retime_leading_silence()`,
`_pump()`), `symmix/lyrics.py` (`edited_rel_path()`, `build_reference_index()`,
`find_reference_lyrics()`), `symmix/lyrics_store.py` (`STATE_REFERENCE` / `origin` / `base_rel` /
`copy_reference()` / `write_edit()` / `restore_original()` / `rename()`),
`symmix/ui/lyrics_panel.py` (`set_source()`), `symmix/ui/lyrics_edit_dialog.py` ("Restore original
lyrics"), `symmix/ui/main_window.py` (source text / reuse notice / the regenerate choice dialog /
edited copy and restore), `symmix/config.py` (`lyrics_ref_root`, version 14),
`symmix/ui/settings_dialog.py` (the two folder rows), `symmix/ui/i18n_catalog.py`.
Tests: `tests/test_asr.py` (+3), `tests/test_lyrics_parse.py` (+1), `tests/test_lyrics_store.py`
(+3), `tests/test_lyrics_pipeline.py` (+6), `tests/test_lyrics_edit.py` (+2),
`tests/test_lyrics_panel.py` (+1).
README / README.zh-CN / AGENTS / CHANGELOG synced, total **829 cases** (lyrics chain 185 cases / 8
files).

---

<a id="t122b"></a>
## T122 (cont.). Embedded USLT has no timeline / time offset delays embedded lyrics / status 72% disagrees with panel 0% / Restore defaults clears folder paths

**Symptom**

1. 《歌曲V》's embedded lyrics have the right content, but the lyrics panel does not scroll and the
   edit window's timestamps are all empty — the whole `[mm:ss.xx]` was treated as ordinary text.
2. the song's own embedded lyric timestamps already lined up (《歌曲W》), but the global "time offset
   0.5 seconds" was applied to it too, pushing it half a beat late instead.
3. when regenerating 《Song A》, the bottom-left status line showed `正在本机识别歌词：72%` while the
   lyrics panel still showed `0%`; a while later the status line started again from 0, with no way to
   tell which song's progress this was.
4. clicking "Restore defaults" in Settings emptied the favorite music / favorite image folders; a
   check on the side showed the move folder, lyrics folder and reference lyrics folder were emptied
   too.

**Root cause**

1. the `USLT` branch of `lyrics.read_embedded()` returned `timed=False` regardless of content; and
   `_load_lyrics()` preferred the static mirror already written, while the new parser did not upgrade
   old records automatically.
2. `_apply_lyrics_style()` pushed `lyrics_delay` to the panel unconditionally, without distinguishing
   the lyrics source.
3. `_lyrics_progress()` wrote only the percentage, not the song name; on a track change
   `_sync_lyrics()` only refreshed the panel and did not clear the previous song's progress message
   left in the status bar (the progress message is `seconds=0`, so it does not go away by itself).
   So the status bar could sit at the previous song's 72% while the panel showed the current song's
   0%, looking like "the same song dropped from 72% back to 0%".
4. `reset_to_defaults()` wrote `move_dir`, `favorites_music_dir`, `favorites_image_dir`,
   `lyrics_root`, `lyrics_ref_root` back to empty strings according to `DEFAULTS`.

**Fix**

* `USLT` first runs `repair_mojibake()`, and if the content contains `_LRC_TIME` it goes through
  `parse_auto()`; only when there really is no timeline is it returned as static lyrics. When
  `_load_lyrics()` meets an old record "state is embedded yet the mirror parses to no timeline", it
  re-reads the tags and, if it finds timed lyrics, upgrades by overwriting our own mirror (the source
  audio file is read-only).
* `MainWindow._lyrics_offset_for(path)`: returns `_lyrics_delay()` only when `STATE_GENERATED` and
  `edited` is false, otherwise 0; `_apply_lyrics_style(path)` pushes the offset according to the
  current track's source. The Settings hint was updated to state "applies only to lyrics generated
  on-device and not hand-edited".
* `_lyrics_progress()` now writes `正在本机识别歌词：{percent}%（{title}）` in the status line (the
  title from the current `track.title`, falling back to the filename); `_lyrics_status_key` records
  which song this progress belongs to, and `set_status()` clears the marker on any new message;
  `_sync_lyrics()` / `_refresh_lyrics_progress_panel()` clear the previous song's leftover progress
  on a track change or when a task ends and none remain; with a current task they refresh the panel
  and status line together through `_lyrics_progress()`.
* `reset_to_defaults()` dropped the write-back of `move_options.path_edit`,
  `fav_options.music_edit/image_edit`, `lyrics_root`, `lyrics_ref_root`, keeping only numeric /
  colour / switch options restored. The notice bar, confirmation dialog and tooltip became "no folder
  path is affected / folder paths untouched".

**Now pinned down**

`symmix/lyrics.py` (`USLT` timeline / mojibake repair), `symmix/ui/main_window.py`
(`_lyrics_offset_for()` / `_apply_lyrics_style(path)` / `_lyrics_title_for()` / `_lyrics_status_key` /
`_sync_lyrics()` / `_lyrics_progress()` / upgrading old static embedded mirrors),
`symmix/ui/settings_dialog.py` (restore defaults leaves folder paths alone + the hint copy),
`symmix/ui/i18n_catalog.py`. Tests: `tests/test_lyrics_parse.py` (+1),
`tests/test_lyrics_pipeline.py` (+4), `tests/test_settings_reset.py` (+1), total **829 cases**
(lyrics chain 185 cases / 8 files).

<a id="t123"></a>
## T123. Scrolling lyrics cover the source line / other languages have not been verified one by one

**Symptom**

1. when 《歌曲W》 uses MP3 embedded lyrics, the bottom-left "Source: embedded lyrics in the song: …"
   row is covered by the lowest scrolling lyric line, the two texts overlapping.
2. apart from Chinese and English, recognition results for Japanese, Korean and other languages have
   never actually been verified; the user does not know whether the interface should say so up
   front.

**Root cause**

1. `LyricsPanel` used to subtract only `SOURCE_H` from the `body` height, but timed lyrics paint a
   few extra lines outward at `center ± line height` for fading, and there was no `setClipRect()`;
   the progress bar and the source row both hugged the same bottom edge and could cover each other.
2. `asr.guess_language()` only had two tiers "contains Chinese characters → `zh`, otherwise →
   `auto`": the model itself supports many languages, but a Japanese title containing Chinese
   characters goes to `zh`; wrapping, noise words and the subtitle hallucination filter were also
   tuned on Chinese and English experience, with no acceptance samples for other languages.

**Fix**

* Extracted `_lyrics_rect()` / `_source_rect()` / `_progress_rect()`: the lyric body shrinks by the
  space reserved at the bottom (16px for the source row, 16px for the progress bar), and painting is
  wrapped in `p.save()` + `setClipRect(body)` … `restore()`; the source row and progress bar each
  take one row and do not cover each other.
* Settings → "Lyrics" gained a sentence "Language note: on-device recognition has mainly been tested
  on Chinese and English; Japanese, Korean and other languages are left to the model to judge and
  have not been verified one by one", with English added to `i18n_catalog`; README.zh-CN / README's
  known limitations state the same (including the technical fact that a Japanese title containing
  Chinese characters is currently sent to the model as `zh`).

**Now pinned down**

`symmix/ui/lyrics_panel.py` (`_lyrics_rect` / `_source_rect` / `_progress_rect` + clipping),
`symmix/ui/settings_dialog.py` (the language note), `symmix/ui/i18n_catalog.py`.
Tests: `tests/test_lyrics_panel.py` (+1: the geometry of scrolling lyrics / progress bar / source row
do not overlap), total **829 cases** (lyrics chain 185 cases / 8 files).

<a id="t124"></a>
## T124. The queue only says “queued” / “01 Song F” intro invents `詞曲 人物A` / no summary progress bottom-left

**Symptom**

1. after setting "parallel recognition processes" to 1\~3 and changing tracks repeatedly, songs over
   the limit only wrote "queued for on-device lyrics recognition…" in the panel, and the user could
   not see which position they were in or how many songs were ahead.
2. the Buddhist chant 《01歌曲F》's recognised `.lrc` begins with two lines 「人物O 詞曲 人物A」,
   which looks like it read another song's lyrics.
3. with multi-route recognition the bottom-left status line only followed the current track showing
   `72%（歌名）`; how far the other songs had got and how many were queued was invisible; and the
   moment a track change or another action occupied the status line, the lyrics summary was gone.

**How it was confirmed**

* checking `lyrics\music\D\Symmix\Music\示例目录\01歌曲F.lrc`: it really contains
  `[00:05.00]人物O 詞曲 人物A` / `[00:06.00]人物O 詞曲 人物A`;
* reading the original `01歌曲F.mp3`'s tags with `mutagen`: only `TIT2=01歌曲F`, `TPE1=佛`, album /
  comment, **no lyrics / no "人物A"**; no `.lrc` in the same folder either;
* the recognition chain decodes **only this one song** into 16 kHz mono PCM and hands it to
  `whisper-cli.exe`, and the mirror folders are per full original path (no same-name overwrite /
  cross-reading); another audio file with the same content produced the same two lines too — this is
  whisper inventing training-data subtitles on a long intro / non-singing section, not reading
  another track;
* checking `asr.HALLUCINATION`: at the time it only had simplified `词曲`; `作詞` / `作曲` were
  included, **traditional `詞曲` was missed**; and `CREDIT_COLON` only knows "role + colon", so the
  whole line 「人物O 詞曲 人物A」 slipped through the filter.

**Root cause**

1. `_start_lyrics_job()` only wrote a fixed sentence when queueing, without computing the real queue
   position; the waiting queue must be FIFO (running + queued earlier all count as ahead), and the
   current track may not cut in line either.
2. `asr.HALLUCINATION`'s role words are inconsistent between simplified and traditional (`词曲` is
   there, `詞曲` is not), so whole-line keyword filtering in `_is_credit()` cannot recognise the
   traditional variant.
3. the status bar had no "lyrics task summary" layer: `_lyrics_progress()` only wrote the current
   track's single-route percentage, and with `seconds=0` it was treated as an ordinary pinned
   message that does not come back automatically after another operation ends.

**Fix**

* `MainWindow._lyrics_queue_ahead()` counts "running + queued earlier" songs (FIFO, no cutting in);
  a new song goes to the end of `_lyrics_queue`, **never touching processes already running in
  `_lyrics_jobs`** (each route is about 2.2 GB; interrupting loses computed progress). The panel
  hint became "queued for on-device lyrics recognition… (N songs ahead…)", re-computed to N-1 at once
  by `_lyrics_job_finished()` when one ahead finishes.
* `asr.HALLUCINATION` gained `詞曲` (keeping simplified `词曲`); `LyricsJob._stream()` and
  `asr.filter_lines()` share `_is_credit()`, which drops the whole line. Existing old `.lrc` files
  need one click of "Regenerate" in the lyrics panel to be rewritten with the new filter.
* added `_lyrics_status_summary()` / `_refresh_lyrics_status()` / `_lyrics_status_tick()`: `_on_poll()`
  refreshes every `LYRICS_STATUS_TICKS` (20 ticks ≈ 2 seconds) with "lyrics recognition running: N
  (song name xx% · song name yy%) · N queued" (the queued count changes with the queue dynamically,
  no longer appending the easily-miscalculated "how many ahead of the current song"); `set_status()`
  records `_status_kind` / `_status_pinned`, the summary yields when another operation temporarily
  occupies the line, and after the temporary message expires `_refresh_status()` automatically
  brings the lyrics summary back; `seconds=0` pinned errors are not overwritten, and with no lyrics
  tasks the whole row collapses.

**Now pinned down**

`symmix/asr.py` (`HALLUCINATION` gained `詞曲`), `symmix/ui/lyrics_job.py` (comment),
`symmix/ui/main_window.py` (dynamic recomputation of the FIFO queue position / the summary status /
temporary yield and restore), `symmix/ui/i18n_catalog.py` (English for the new copy).
Tests: `tests/test_asr.py` (+1: a traditional role line without a colon is dropped),
`tests/test_lyrics_pipeline.py` (+2: FIFO position "5 songs ahead" recomputed down by 1 when one
finishes; the summary status refreshing on a timer / yielding temporarily / restoring / clearing),
total **832 cases** (lyrics chain 188 cases / 8 files). README / README.zh-CN / AGENTS / CHANGELOG
synced.

<a id="t125"></a>
## T125. Whole-track recognition skips the lyrics between 17 and 30 seconds entirely

**Symptom**

《歌曲E》 plainly has lyrics at 17\~30 seconds, yet the generated
`歌词目录\music\D\Symmix\Music\示例专辑\06-歌曲E.lrc` has `[00:30.00]示例歌词` as its first line,
with that whole earlier section blank.

**How it was confirmed**

* running whisper.cpp on the whole track: the first 30 seconds only output 0\~19 seconds of
  「作词 : 人物E / 作曲 : 人物E / 制作公司 : 人物E」 subtitle hallucinations, and after
  `filter_lines()` dropped all of those, the first kept lyric started directly at 30.00 seconds;
* cutting the beginning and rerunning on its own: cutting 0\~40 seconds still occasionally emitted the
  same credits first (still no 17\~30); cutting 10\~40 seconds reliably produced 16.97
  「把一只别人进黄色的鞭盆」 / 17.98 「那会自觉高贵」 / 21.02 「洗头里示例开头四」 / 28.68
  「开头示例歌词」;
* the content after 30 seconds in the whole-track result is right, and the rerun of the beginning
  must not overwrite the whole-track result.

**Root cause**

whisper.cpp decodes in 30-second windows; a long intro (nobody singing for 0\~16 seconds) feeds the
first window training-data intro credits, and the real lyrics after that are skipped along with it.
`_pump()` only did `retime_leading_silence()` + `filter_lines()`, with no re-listening of the
beginning when "the first window only emitted hallucinations". Also, rerunning the whole segment
from 0 seconds can trigger the same credits again, so the long intro at the front has to be skipped.

**Fix**

* `asr.PREFIX_WINDOW_SECONDS = 30.0`, `PREFIX_RETRY_SKIP_SECONDS = 10.0`, `PREFIX_RETRY_SECONDS = 40.0`
  (the numbers were set by measurement; do not change them back to starting at 0 / 45 / 60 seconds
  in passing);
* `needs_prefix_retry(raw_rows, lines)`: reruns only when "nothing was kept in the first 30 seconds,
  yet the model emitted raw lines in the first 30 seconds (hallucinations / fillers filtered out)";
  a long intro with neither lyrics nor hallucinations is not rerun;
* if the condition hits after the first pass, `transcribe()` cuts `10~40 seconds` and runs once more
  (without `on_line`, without streaming progress), shifts the results by `+10.0` seconds and hands
  them to `merge_prefix_rows()`: only sentences before the first line of the main result are filled
  in, and if the boundary repeats / contains each other within 2.5 seconds (28.68 「开头示例歌词」 vs
  30.00 「示例歌词」) the opening line is kept;
* `_pump()` gained `raw_sink` and `finish_progress=False`: the former collects pre-filter raw lines,
  the latter makes progress 100 report only after all reruns finish (so 100% is not shown throughout
  the rerun).

**Now pinned down**

`symmix/asr.py` (`PREFIX_*` / `needs_prefix_retry()` / `merge_prefix_rows()` / `_whisper_args()` /
the prefix rerun in `transcribe()` / `_pump()`), `tests/test_asr.py` (+4: the rerun condition, merging
and boundary de-duplication, the 10\~40 second shifted rerun, no rerun on a long intro). The same
batch added `symmix/ui/lyrics_status.py` (a non-clickable lyrics status slot to the left of the
row-end ♥: external / generated / edited / instrumental / failed / recognising / queued) and
`tests/test_lyrics_status.py` (10 cases: mapping priority, `overlay_live()` overlay priority, slot
geometry not stealing clicks, painting in both themes, the spinner following the phase, the spinner
timer running only while recognising, changing item data only without rebuilding the list, the main
window pushing each state and restoring when the task ends). Total **847 cases** (lyrics chain 202
cases / 9 files). Old `.lrc` files are not rewritten automatically; click "Regenerate" once in the
lyrics panel. README / README.zh-CN / AGENTS / CHANGELOG synced.

<a id="t126"></a>
## T126. An NVIDIA GPU is present but only CPU recognition runs / Settings shows no CPU or GPU info and no device choice

**Symptom**

The user's computer has an NVIDIA GeForce RTX 5070 Laptop GPU, yet "Settings → Lyrics" only shows the
component status, with no hardware information and no device choice; on-device recognition always
goes through `extras\whisper\whisper-cli.exe` (the CPU build), a 4-minute song takes about 1\~2
minutes on CPU, and the GPU sits idle the whole time.

**How it was confirmed**

* `nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader,nounits` outputs
  `NVIDIA GeForce RTX 5070 Laptop GPU, 8151, 616.56`;
* the registry key
  `HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}` holds two
  display adapters (Intel / NVIDIA), and `System32\nvcuda.dll` exists;
* the old `downloader.py` only downloaded `whisper-bin-x64.zip` (5 CPU files) and
  `asr.transcribe()` hard-coded `downloader.exe_path()`; the whole program had no GPU detection and
  no CUDA runtime.

**Root cause**

whisper.cpp's CPU and CUDA are **two different official builds**: the CUDA `whisper-cli.exe` /
`whisper.dll` load `ggml-cuda.dll` + `cublas64_12.dll` + `cublasLt64_12.dll` + `cudart64_12.dll`;
the CPU runtime cannot "auto-discover the graphics card". Before, there was no `hardware.py`
detection, no `lyrics_device` config, and no branch downloading the CUDA runtime.

**Fix**

* Added `symmix/hardware.py` (pure stdlib): CPU model / physical cores / threads / frequency /
  memory; `nvidia-smi` reads the NVIDIA model / VRAM / driver and checks `nvcuda.dll`; integrated
  GPUs are only listed as "other display adapters". The result is cached, avoiding starting
  `nvidia-smi` for every song.
* Settings → "Lyrics" gained a "lyrics recognition device" combo (default CPU) + two lines of local
  CPU / GPU information + a hint: with an NVIDIA GPU it says "you can choose GPU to speed up lyrics
  analysis (usually about 10×; the first time downloads about 423 MB of GPU runtime)"; with CPU only
  the combo holds only CPU and says "no CUDA-capable NVIDIA GPU detected".
* Later adjustment (the user objected to the Settings page height being taken up): the detailed
  local CPU / GPU list (model / cores / memory / VRAM / driver / other display adapters) was deleted;
  with an NVIDIA GPU the combo item reads "GPU (graphics card model)" with only one line of
  explanation below (including "if the system cannot use the GPU for security policy or other
  reasons, it automatically switches to CPU to finish"), with CPU only the combo has just the CPU
  item and no explanation; the collected statistics moved onto the same row as the "Lyrics" heading
  in parentheses.
* `config.py` gained `lyrics_device` (default `"cpu"`, version 15 → 16, anything unrecognised returns
  to CPU).
* `downloader.py`: the GPU runtime uses the official `whisper-cublas-12.4.0-bin-x64.zip`, extracting
  only 9 files into `extras\whisper-cuda`; `install(device="gpu")` also installs the 3.5 MB CPU
  runtime as a fallback; `status/ready/exe_path/component_mb` all accept `device` (default CPU, old
  calls unchanged; GPU totals about 1463 MB).
* `asr.transcribe(..., device="gpu")` picks the GPU `whisper-cli.exe`; when the GPU fails (not
  cancelled) `LyricsJob` automatically reruns once on CPU and marks `gpu_fallback=True`; on receiving
  `gpu_fallback` the main window's `_handle_gpu_fallback()` immediately writes `lyrics_device` back
  to `cpu` in the config (persisted at once) and pins a music-side notice bar telling the user
  "the system temporarily cannot use GPU recognition… automatically switched to CPU and changed the
  recognition device", keeping config and actual behaviour consistent; `_lyrics_device()` /
  `_lyrics_ready()` / `_lyrics_component_mb()` all judge by the current device, and a config saying
  GPU with no GPU detected automatically returns to CPU.
* Measured locally: CPU with 8 threads ran the 225-second 《Song C》 in 149.1 seconds (about 0.66×
  real time); the official CUDA `whisper-cli.exe` was blocked on this machine by Windows 11 "Smart
  App Control" (unsigned new exe hashes are not allowed to run), so the GPU multiplier could not be
  measured locally; the "about 10×" in the UI is a conservative general hint; the program
  automatically falls back to CPU when blocked, so lyrics never get stuck.

**Now pinned down**

`symmix/hardware.py`, `symmix/config.py` (`LYRICS_DEVICE_*` / version 16), `symmix/downloader.py`
(GPU runtime), `symmix/asr.py`, `symmix/ui/lyrics_job.py`, `symmix/ui/settings_dialog.py`,
`symmix/ui/main_window.py`, `symmix/ui/i18n_catalog.py`; `tests/test_hardware_gpu.py` (18 cases:
detection / migration / GPU folders and files / GPU install / asr picking the right exe / background
fallback to CPU / config switching to CPU and notifying on fallback / the Settings page in Chinese and
English and saving / the combo with the graphics card model and the security-policy note /
statistics position). Total **940 cases** (lyrics chain 243 cases / 10 files).
README / README.zh-CN / AGENTS synced.

<a id="t127"></a>
## T127. On-device recognition hears the lyrics wrong / waiting a long time with no lyrics → online lyrics + local anchor calibration (v17)

**Symptom**

whisper.cpp `large-v3-q5_0` still mishears whole lines of slow songs like 《歌曲T》 (homophone wrong
characters, for example), though the timeline is right; tuning model parameters / `--prompt` cannot
fix it reliably. The user wants to look up online lyrics by default first (metadata-only requests, no
audio uploaded), and the original singer's timeline must not be applied directly to a cover version.

**Root cause**

1. before, there was only one path, "on-device recognition", with no online lyrics adapter, cache or
   candidate scoring;
2. online LRC text is usually accurate, but may be the original singer / a cover version, so its
   timeline does not necessarily match the local audio;
3. plain text lyrics have no timeline and cannot be handed straight to the player to scroll.

**Fix**

* Added the pure domain module `symmix/lyrics_online.py` + a static common-character pinyin table
  `symmix/pinyin_data.py` (no new dependency): HTTPS only, timeouts and response size limits, sending
  only title / artist / duration; LRCLIB and Lyrics site A adapters, one source failing does not affect the
  others; cached by path + mtime + size + source list.
* Candidate score = title + artist + duration + cross-source consistency; low confidence counts only
  as a candidate. Timeline handling: with the same artist and a strong match, use local ASR anchors
  to find a global offset (`online_shifted` / `online`); when it is a cover or the artist does not
  match, **never reuse the original timeline directly**, rebuilding instead from local anchors
  (`asr_anchors` / `asr_spread`); plain text also goes through anchor rebuilding.
* `LyricsStore` gained `STATE_ONLINE` and source metadata (`text_source` / `timing_source` /
  `provider` / `timing_offset`), and the UI source row shows "Source: online lyrics (LRCLIB) ·
  timeline rebuilt from on-device anchors"; `edited` lyrics are still never overwritten.
* `OnlineLyricsJob` (`ui/lyrics_job.py`, `ui_threads.track()` + cancel) searches in the background;
  the main window's automatic path queries online first when the lyrics feature is on and the
  environment is not headless, then enters on-device recognition fusion as needed; the lyrics card
  gained a "Online sources…" button (`ui/online_sources_dialog.py`), and Settings → "Lyrics" gained an
  online switch and source list. **T130 has deleted the button / dialog / online switch entirely**
  (the source list is hard-coded as `LRCLIB → Lyrics site A → Lyrics site B`).
* Config version 16 → 17: `lyrics_online_enabled` defaults to `True` (effective only when
  `lyrics_enabled` is on), `lyrics_online_sources` defaults to `["lrclib", "site_a"]`, keeping
  switches and order the user hand-edited. **T130's v17 → v18 migration has deleted those two old
  keys**.

**Now pinned down**

`tests/test_lyrics_online.py` (17 cases) pins: pinyin homophone similarity, source normalisation,
metadata scoring, HTTPS only, adapters sending metadata only and single-source fault tolerance,
caching, global offset calibration, covers not reusing the original timeline, plain-text anchor
alignment, low confidence not overwriting, `online` metadata and cleanup, the v16 → v17 migration,
headless / lyrics-off never going online, main-window persistence and ASR fusion. Total **898 cases**
(lyrics chain 253 cases / 11 files).

<a id="t128"></a>
## T128. Instrumentals can only wait for recognition to fail / the progress bar does not say how long is left

**Symptom**

* instrumentals nobody sings — the guzheng 《歌曲X》, piano pieces, concertos — are still queued for
  on-device recognition and take minutes before being judged instrumental; the user wants to say "this
  is instrumental" on the spot, and there is no entry for it in the UI (only "Clear 'Instrumental'
  mark" after a misjudgement).
* the lyrics card shows only a percentage: not how long it has run nor how long is left; with several
  songs in parallel, the bottom-left summary has only song names + percentages.

**Root cause**

* the automatic criterion needs two pieces of evidence, "recognition result empty + low voice band
  share" (automatic judgement must be conservative); and `voice_ratio()` only looks at the energy
  share in 340\~3000 Hz, where guzheng / piano / erhu / saxophone also fall, and one spoken line in a
  concerto raises the share — it can only be a reference; the final call is the user's.
* whisper.cpp only reports a percentage, no rate / ETA; and marking instrumental by hand is not just
  writing a record: it must at the same time stop the running on-device task, queued items, online
  lookups and the post-start countdown, otherwise a late result overwrites the mark back to lyrics.

**Fix**

* `LyricsPanel` gained a "This is instrumental" button (unified `BTN_H=20`, collapses at
  `ACTIONS_MIN_H=100`; three buttons from T130 on); clickable with no lyrics / while recognising /
  while queued, greyed once marked; `MainWindow.mark_instrumental_manual()` does it all at once:
  stop the on-device task and record `_lyrics_cancelled`, dequeue, stop online lookup, clear
  candidates / tried marks, invalidate the wait countdown, write `state=instrumental` (`engine=user`),
  delete the mirror lyrics, refresh the row end / panel / status line and mention that it can be
  undone in the File menu. The File menu gained "Mark as instrumental (current song)".
* After a restart it is not auto-analysed again: `_maybe_auto_lyrics()` / `_start_online_lyrics_job()`
  / `_online_job_done()` / `_continue_after_online()` / `_lyrics_job_done()` all short-circuit on
  `state == instrumental`; `_load_lyrics()` returns empty directly for an instrumental record (a
  neighbouring `.lrc` / embedded lyrics may not be re-collected to overwrite the conclusion).
  Automatic judgement still does not delete hand-edited lyrics; **the user manually clicking "This is
  instrumental" always takes effect immediately, clearing the hand-edited `.edited.lrc` together with
  the original** (T136 continued); music folders stay read-only.
* Added the pure logic module `symmix/lyrics_timing.py`: `ProgressTiming` records the start time and
  `(time, percentage)` samples, estimating `(100-p)/rate` from the speed over the last 25 seconds;
  a progress regression (GPU → CPU fallback, re-listening the beginning) only resets the speed window
  while "elapsed" keeps accumulating; below 5% or with too few samples it returns `None` (the UI
  writes "estimating"); a stall falls back to the overall average. (From T146 it uses the average
  speed over the whole current stage; the 25-second short window was deleted.)
* Every second (`LYRICS_TIMING_TICKS=10`) `MainWindow` pushes the current track's "elapsed m:ss /
  about N minutes remaining" to the panel; `LyricsPanel._paint_progress()` degrades by available width
  from "elapsed · about N remaining" to "about N left" to percentage only; the status-line recognition
  progress and the 2-second summary also carry remaining time (coarse 5 seconds / whole minutes, no
  false precision); parallel tasks each have a timer keyed by `path_key`.
* Fixed one knock-on trap: places that called `panel.set_progress(-1)` directly now uniformly go
  through `_show_lyrics_progress(-1, path=...)`, otherwise the elapsed text is not cleared when the
  progress bar collapses and the next song carries the previous song's `1:12`.

**Now pinned down**

`symmix/lyrics_timing.py`, `symmix/ui/lyrics_panel.py`, `symmix/ui/main_window.py`,
`symmix/ui/i18n_catalog.py`; `tests/test_lyrics_timing.py` (6 cases),
`tests/test_lyrics_instrumental_manual.py` (6 cases), `tests/test_lyrics_panel.py` (+2 cases).
Total **912 cases** (lyrics chain 267 cases / 13 files). README / README.zh-CN / CHANGELOG synced.

<a id="t129"></a>
## T129. An instrumental declaration shows up as two lyric lines; after marking instrumental, Regenerate and Edit lyrics are greyed out

**Symptom**

* 《示例歌曲N（吉他曲）》 "finished analysing" within 1\~3 seconds of opening, the lyrics card's
  centre keeps showing 「此歌曲为纯音乐请欣赏」 while the bottom-left source says "lyrics embedded in
  the song", and the row-end icon is still the lyrics (external lyrics) icon — it looks as if the
  program found two lyric lines, the second of which says this is instrumental.
* for 《歌曲O》 the lyrics came from online and "This is instrumental" was clicked by mistake: the
  screen immediately became "instrumental (no lyrics)", yet both "Regenerate" and "Edit lyrics" at the
  bottom-right greyed out together, with no way to get the lyrics back.

**How it was confirmed**

Reading that mp3 with `symmix.lyrics.read_embedded()`, the embedded USLT has only three lines:

```
LyricLine(time=0.56, text='示例歌曲N（吉他曲） - 人物M')
LyricLine(time=0.70, text='此歌曲为纯音乐请欣赏')
LyricLine(time=0.87, text='')
```

So on-device recognition did not run (1\~3 seconds could not finish it either), nor did the program
invent it — the file's own "instrumental declaration" was taken as real lyrics.

**Root cause**

* `read_embedded()` returned lyrics whenever the tag was non-empty, without recognising the
  placeholder content "title line + instrumental declaration"; `_load_lyrics()` then collected it
  under `STATE_EMBEDDED` into the mirror folder, and both the panel and the row-end icon showed "has
  lyrics".
* `LyricsPanel._update_actions()` used to decide button availability only by
  `has_lyrics() and _progress < 0`; `has_lyrics()` is false in the instrumental state, so after being
  judged or manually marked instrumental the two buttons greyed out together. And
  `regenerate_lyrics()` / `edit_lyrics()` are short-circuited internally by `state=instrumental` too.

**Fix**

* Added the pure function `lyrics.is_instrumental_placeholder()`: at least one line must be a
  complete instrumental declaration (such as 「此歌曲为纯音乐请欣赏」「纯音乐，请欣赏」「Instrumental」),
  and every other line may only be blank / a title / an artist line (containing ` - ` or matching the
  track's title / artist); a real lyric line singing the words "instrumental" is not misjudged.
* after obtaining content from any source (mirror / sidecar / reference folder / embedded),
  `_load_lyrics()` runs this criterion; on a hit it calls `mark_instrumental(engine=<source state>)`,
  deletes the mirror and returns empty → the panel shows "instrumental (no lyrics)" and the row end
  becomes the instrumental icon; `_available_regenerate_choices()` and `_collect_source_lyrics()` also
  skip such placeholder content, so that "Regenerate" does not take the declaration as "lyrics bundled
  with the song" again.
* instrumentals no longer lock the lyrics buttons: `_update_actions()` also makes "Regenerate / Edit
  lyrics" clickable when `_state == "instrumental"`; after the user chooses a source,
  `regenerate_lyrics()` calls `clear_instrumental()` first and then goes the corresponding path
  (online / on-device / ready-made lyrics); `edit_lyrics()` opens an empty table for an instrumental,
  and saving writes an edited copy that overwrites the instrumental mark (cancelling leaves the record
  unchanged).

**Now pinned down**

`symmix/lyrics.py`, `symmix/ui/lyrics_panel.py`, `symmix/ui/main_window.py`;
`tests/test_lyrics_parse.py` (+1 criterion), `tests/test_lyrics_instrumental_manual.py` (+2 cases:
an embedded declaration judged instrumental automatically + the instrumental buttons clickable /
regenerate clearing the mark / hand-editing overriding the mark). Total **916 cases** (lyrics chain
271 cases / 13 files). README / README.zh-CN / AGENTS / CHANGELOG synced.

* **Superseded by T168 (the editing half)**: “Edit lyrics” is now greyed out for an instrumental track
  and `edit_lyrics()` refuses with one plain sentence; only “Regenerate” stays clickable. See T168.

<a id="t130"></a>
## T130. The online-source button is superfluous / poor coverage for overseas libraries / options still editable with the master switch off

> Note: later T152 narrowed the online sources to **LRCLIB only, fully manually triggered**, and
> deleted the Lyrics site A / Lyrics site B adapters; what follows is the troubleshooting record of that time —
> current behaviour is governed by T152.

**Symptom**

* clicking "Online sources…" at the bottom-right of the lyrics card or in Settings → "Lyrics" showed
  only the built-in LRCLIB / Lyrics site A — the user can add no new source, and deleting one does not make
  the program smarter; it takes up space without doing much ("superfluous").
* Settings made "search lyrics online" a separate checkbox, so the user assumed turning off the
  master switch only hides the panel while the options below can still be changed; for an English /
  non-Chinese library, besides LRCLIB there was only Lyrics site A, which is mostly Chinese songs.
* the "lyrics script" combo was stretched across the whole page by `stretch=1`, while "time offset"
  took a whole row to itself below, making the Settings page look long and loose.

**Root cause**

* the online source list was made an editable config (`lyrics_online_enabled` /
  `lyrics_online_sources` + `OnlineSourcesDialog`), yet the program itself only supports the adapters
  hard-coded into it; so-called "adding a source" could only pick from the built-in list, and
  deleting one left the same set.
* all lyrics widgets in Settings were dropped straight into `lyrics_layout`, with no container for
  "when the master switch is off the whole block below becomes unusable"; and QSS had no `:disabled`
  style for `QLineEdit / QSpinBox / QComboBox / QCheckBox`, so Qt's default grey was almost invisible
  in the dark theme.
* non-Chinese libraries relied on LRCLIB alone before; Lyrics site A has limited coverage for overseas IPs
  / English songs.

**Fix**

* deleted `ui/online_sources_dialog.py`, the lyrics card's `btn_sources` / `sourcesRequested` and the
  Settings online checkbox / "Online sources…" button; `lyrics_online.DEFAULT_SOURCES` is fixed as
  `lrclib → site_a → site_b`, with `SOURCE_URLS` recording the three URLs and shown in Settings.
* added a Lyrics site B adapter (`GET https://api.lyricswebsiteb/v1/{artist}/{title}`, metadata only,
  returning a plain-text candidate; the timeline is still calibrated / rebuilt from local ASR
  anchors).
* config version 17 → 18: the two old keys `lyrics_online_enabled` and `lyrics_online_sources` are
  deleted; `_lyrics_online_enabled()` only looks at "Enable lyrics"; headless still never goes online.
* Settings collects the lyrics options into a `self.lyrics_options` container: when `lyrics_enabled`
  is off the whole block is `setEnabled(False)` and the values in the widgets are kept as they are;
  `theme.py` gained disabled styles (text / background / border darkened together).
* after "Enable lyrics" comes a piece of explanatory text (online first, sending only song name /
  artist / duration, no audio uploaded, on-device recognition when not found); "lyrics script" is
  narrowed by text length with `AdjustToContents` + `QSizePolicy.Maximum` and shares a row with "time
  offset (0\~3 s)".
* in compare mode the lyrics card stays at 88px (below `ACTIONS_MIN_H=100`) and the three action
  buttons collapse as a whole row; tests added to pin it.

**Now pinned down**

`tests/test_lyrics_online.py` (18 cases: the Lyrics site B adapter, fixed sources and URLs, v17 → v18
deleting the keys, headless / switch-off never going online, Settings greyed out + values kept +
script / offset on one row), `tests/test_lyrics_panel.py` (compare mode 88px collapsing the whole
row, no `btn_sources`). Total **916 cases** (lyrics chain 271 cases / 13 files).
README / README.zh-CN / AGENTS / CHANGELOG synced.

<a id="t131"></a>
## T131. Songs with multi-artist tags find no lyrics online

> Note: from T152 online lookup queries LRCLIB only and is manually triggered; the multi-artist
> splitting / retry / scoring logic is still kept, see invariant 40 ⑯.

**Symptom**

* while 《歌曲M》 played, the lyrics card went online first, found no lyrics, and then fell back to
  on-device recognition (the progress bar in screenshot 1 was already at 11%).
* in the file properties (screenshot 2) the title is 「歌曲M」, album 「专辑C」, contributing artists
  `人物P,人物Q,人物R`, duration 4:12 — this song is famous; by rights an online source should not
  miss it.

**How it was confirmed**

* calling `lyrics_online.search_candidates("歌曲M", "人物P,人物Q,人物R;", 252)` with the same
  metadata: before the fix the whole artist string was handed to the three sources as is, LRCLIB /
  Lyrics site B returned nothing, and even when Lyrics site A hit by chance, `metadata_score()` compared the
  whole string with the candidate's 「人物Q」 by sequence similarity and easily judged "artist does
  not match".
* after the fix the same call returns 6 candidates: Lyrics site A 「人物Q / 人物R / 人物P」 (timed,
  score 1.0, `artist_match=True`), 4 LRCLIB candidates such as 「人物Q, 人物R, 人物P」 — no longer
  falling back to on-device recognition alone.

**Root cause**

* a multi-artist tag was submitted as one artist name string; when one source found nothing it did
  not retry with the merged version or individual artists.
* metadata scoring compared the whole string by sequence similarity, so when an online source lists
  only one of them (or in a different order) the correct candidate was judged as artist-mismatched.

**Fix**

* `lyrics_online.split_artists()` splits names on `, ， 、 ; ；`, `/` and `&` with spaces, `feat.` /
  `ft.`, deduplicates and keeps the order; `AC/DC` without spaces is not split.
* `query_variants()` yields "as is → merged with spaces → each artist"; `search_candidates()` tries
  them in order per source, continuing to the next only when the current combination did not obtain
  a candidate "at `MEDIUM_CONFIDENCE` or above **and timed**" (with plain text only it keeps trying,
  see T131 cont.), and stops on a hit. An exception is recorded as one error only when every
  combination of a source returned nothing.
* `metadata_score()` uses `_artist_similarity()` instead: comparing each name by glyph + pinyin, any
  matching artist gives `artist_match=True` (a different order counts too); scoring is still computed
  against the original local title / artist / duration — an individual artist is only a search aid.

**Now pinned down**

`symmix/lyrics_online.py`; four new cases in `tests/test_lyrics_online.py` (multi-artist splitting
does not break `AC/DC`, the order of query variants, multi-member scoring and rejecting the wrong
artist, retrying each artist after the whole string errors hits).

<a id="t131b"></a>
## T131 (cont.). Closing the edges of the online lyrics chain

**Symptom**

* when online only found plain-text lyrics the status line said nothing (the user thought online
  lookup had not run), and then an empty on-device result was even marked instrumental / failed.
* a plain-text candidate with a slightly higher score beat a timed LRC, wasting minutes of on-device
  recognition; when multi-artist queries returned only plain text the other artist variants were not
  tried.
* rapid track changes opened dozens of online threads at once; untimed lyrics could only show the
  first screen; `MAX_STALL_SECONDS` was defined but never took effect; after a same-name audio file
  was replaced the in-memory cache still returned the old lyrics; nobody reported an `index.json`
  write failure.

**Fix**

* `lyrics_online.best_candidate()` prefers a timed candidate with a close score; `search_candidates()`
  stops retrying only after obtaining a "decent and timed" variant; a plain-text candidate writes the
  status line too.
* when ASR fails / returns empty, `_lyrics_job_done()` first tries to adopt a strongly matching
  online candidate; new `lyrics_online_parallel` (5\~20, default 10, config v19) and a FIFO online
  queue.
* `LyricsPanel` supports wheel scrolling for untimed lyrics; `asr._pump()` stops a silent child
  process with `MAX_STALL_SECONDS`; the in-memory cache carries an audio fingerprint; a failed
  `LyricsStore.save()` is pinned by the main window's red bar + status line.

**Now pinned down**

`tests/test_lyrics_online.py` (27 cases) / `tests/test_lyrics_pipeline.py` (51 cases) /
`tests/test_lyrics_panel.py` (26 cases) / `tests/test_asr.py` (46 cases), total **940 cases** (lyrics
chain 242 cases). README / README.zh-CN / AGENTS synced.

<a id="t132"></a>
## T132. The reference lyrics folder overwrites same names / one song receives someone else’s lyrics

**Symptom**

* when the reference lyrics folder holds both `歌名.lrc` and `歌名 (Live).lrc` (or two artist folders
  each with a same-name file), the program always takes one of them, and switching to the other
  version / the other artist with a matching song name changes nothing; it may even take the copy
  whose artist clearly does not match.

**Root cause**

`build_reference_index()` stored "key → single path" as `dict[str, str]`, keeping only one same-name
candidate by extension and path length; and `normalized_name()` stripped the `(...)` version brackets
too, squeezing `歌名` and `歌名 (Live)` into the same key.

**Fix**

* the index became `dict[str, list[ReferenceEntry]]`, keeping every candidate per key; strict keys
  that keep the bracketed version info (`normalized_name_strict()`) and a split "artist - title" key
  were built as well.
* `lookup_reference_lyrics()` disambiguates by filename / the artist in the parent folder, **excluding
  clearly conflicting candidates outright**; on a tie it only applies the `.lrc` > `.srt` > `.txt`
  priority; still undecided returns an empty path plus `ambiguous=N`.
* the main window acts conservatively: on ambiguity it picks none of them and continues with online /
  on-device recognition; the status line and the lyrics card explain "there are N same-name candidates
  in the reference lyrics folder…… none was adopted automatically this time". `find_reference_lyrics()`
  keeps the old return semantics (empty string), while `lookup_reference_lyrics()` serves callers that
  need to prompt.

**Now pinned down**

`tests/test_lyrics_parse.py` (+4: telling versions apart, disambiguating by the folder's artist,
refusing a clear conflict, ambiguity with no evidence) and `tests/test_lyrics_pipeline.py` (+1:
status line / panel hint on ambiguity, reference lyrics not adopted). Total **940 cases**.

<a id="t133"></a>
## T133. The hallucination filter deletes real lyrics as well

**Symptom**

in lyrics generated by on-device recognition, sentences that ordinarily sing words like 「作词 / 演唱 /
专辑 / 翻译」 had the whole line deleted; while real intro subtitles (「作词作曲 人物A」
「人物O 詞曲 人物A」「吉他:人物C」) still need filtering.

**Root cause**

`asr.HALLUCINATION` used to be one big keyword table that dropped a whole line as soon as a role /
media word appeared in it; those words themselves appear in normal lyrics too (「作曲家的眼泪」
「我的专辑」「她演唱的歌」「翻译成风」).

**Fix**

* split into `HALLUCINATION_HARD` (hard hallucinations such as subtitles / volunteers / platform names
  / thanks for watching / unauthorized), `HALLUCINATION_PROMO` (welcome to subscribe / public account
  / WeChat ID / `翻译:` etc., dropping only short lines without lyric punctuation) and the
  `CREDIT_ROLE_TEXT` role word list; `HALLUCINATION` is kept as the union for compatibility with old
  references.
* `_is_credit()` recognises role words only as `role: name` (`CREDIT_COLON`) or as the
  "role name" subtitle bar of `_looks_like_credit_line()` (the whole segment is role words, the line
  is short and has no lyric punctuation); the same word in an ordinary sentence is no longer deleted
  by mistake.
* re-tested internally on real tracks: the first 75 seconds of 《01歌曲F》, of 人物K&人物L's 《歌曲C》
  and of 人物G's 《示例歌名丑》 each run through whisper.cpp: the retained lyrics contain real sentences
  like 「示例歌词…」, with no whole-line deletions by mistake any more.

**Now pinned down**

`symmix/asr.py`; `tests/test_asr.py` (+2: real lyrics containing role / media words are kept,
「她说: 别走」 / 「我的演唱会在冬天」 / 「词不达意的时候」 kept). Total **940 cases**.

<a id="t134"></a>
## T134. GPU falling back to CPU gives no in-app notice / Settings “lyrics collected” is always 0

**Symptom**

* starting recognition on GPU was blocked by a Windows security policy (a system dialog), yet the
  bottom-left was already continuing on CPU; there was no notice inside the program, and long
  afterwards (even after the whole song finished) Settings still wrote "GPU (…)".
* the Settings → "Lyrics" heading kept showing "0 lyrics collected · 0 judged instrumental", yet
  `lyrics\index.json` and `lyrics\` plainly hold many songs' lyrics already.

**Root cause**

* the GPU → CPU fallback's `gpu_fallback` was only handed to the main window in `LyricsJob.done` (when
  the whole CPU rerun had finished); while CPU was still running the config did not switch and no
  notice lit up, and a user opening Settings at that moment still saw GPU.
* the Settings dialog called `_refresh_lyrics_stats()` early, while building the "Lyrics" heading,
  and `self.lyrics_root` input box is created later; `_lyrics_store()` raised `AttributeError`
  accessing it, which got swallowed, so the statistics were always 0.

**Fix**

* `LyricsJob` gained `fallback = Signal(str)`: emitted right after the GPU failure and before the CPU
  rerun starts; the main window's `_lyrics_gpu_fallback_now()` immediately writes `lyrics_device`
  back to CPU (persisted) and pops the left-half notice bar, and if a Settings dialog is open it also
  calls `sync_lyrics_device()` to sync the combo to CPU; the old path in `done` is kept as a
  backstop and, since the config is already CPU, does not notify twice.
* `_refresh_lyrics_stats()` moved to after `lyrics_root` is built; `_lyrics_store()` falls back to
  reading `cfg["lyrics_root"]` when the widget does not exist yet, no longer showing 0 because of an
  early construction exception.

**Now pinned down**

`symmix/ui/lyrics_job.py`, `symmix/ui/main_window.py`, `symmix/ui/settings_dialog.py`;
`tests/test_hardware_gpu.py` extended in three places: the fallback signal comes before the CPU
rerun, the open Settings dialog's combo syncs back to CPU, and the statistics really count from the
local index (1 lyrics + 1 instrumental). Total still **940 cases**.

<a id="t135"></a>
## T135. The script setting reaches too far / per-song simplified–traditional conversion only possible via the global setting

**Symptom**

* the "lyrics script" setting in Settings was called "unify to simplified / traditional", and the
  user assumed it would unify the whole library; in truth it only changes lyrics generated on-device,
  while sidecar `.lrc` / embedded / reference folder / online lyrics stay as they are — the setting's
  semantics contradict themselves.
* changing the setting once batch-rewrote every lyric the program had generated before (the user had
  not meant to touch those songs).
* wanting to convert just one song's lyrics to the other script had no interface entry — only
  changing the global setting and gambling that it rewrites.

**Root cause**

* old T119 made the script a "global lyric-writing setting + batch rewrite of `STATE_GENERATED` on
  saving settings"; it did not cover other sources (nor **should** it overwrite someone else's
  original text), and it turned one option change into a batch operation on existing files.
* the lyrics card only had three action buttons (regenerate / edit / instrumental), with no per-song
  script conversion.

**Fix**

* the setting was narrowed to "Chinese simplified / traditional setting for program-local parsing",
  with only "Simplified Chinese (default) / Traditional Chinese" tiers; config `v19 → v20`: old
  `""` / unrecognised values return to the simplified default, `traditional` is kept; **neither the
  upgrade migration nor saving settings rewrites any existing lyric file**, and
  `_convert_generated_scripts()` and `_lyrics_script_applied` are deleted. `LyricsJob` reads the
  setting once at task start, affecting only this song's newly generated lyrics; sidecar / embedded /
  reference / online lyrics are always saved and displayed as written.
* the lyrics card gained a fourth button "Convert script" (`btn_convert` → `convertRequested` →
  `MainWindow.convert_lyrics_script()`), clickable only with lyrics and while not recognising; any
  source can be converted, but it only writes `<program folder>\lyrics\歌名.edited.lrc`
  (`write_edit_text()`, `edited=True`, the original left at `base_rel`, source folders read-only);
  clicking again converts back on the same copy, and "Restore original lyrics" works as before.
* the direction is decided by `zhconv.auto_target()` from the text itself: Japanese kana
  (U+3040–30FF) / Korean Hangul (U+AC00–D7AF) are skipped; no Chinese characters (pure English /
  digits) means no conversion; with Chinese characters (even mixed with English) it counts
  simplified-only / traditional-only characters and converts towards the other side, refusing with a
  status-line explanation when the counts are equal (cannot decide).
* `lyrics.convert_lyric_text()` hands only the displayed lyric body to `zhconv`: multiple time tags
  per line, metadata like `[ti:]` / `[ar:]`, `[offset:]`, line breaks / indentation and enhanced
  word-level tag positions are all left untouched.
* Settings gained one line of explanation (governs locally generated only; sidecar / embedded /
  reference / online stay as written; per-song uses the card button); the English label was shortened
  to `Script for locally generated lyrics`, keeping the English Settings dialog ≤ 1200px.
* compare mode (88px < `ACTIONS_MIN_H=100`) still collapses all four action buttons as a whole row.

**Now pinned down**

`symmix/zhconv.py` (`normalize_setting()` / `has_han()` / `is_kana_or_hangul()` / `script_counts()` /
`auto_target()` / `auto_convert()`), `symmix/lyrics.py` (`convert_lyric_text()`),
`symmix/config.py` (version 20 / v19 → v20 migration), `symmix/ui/lyrics_job.py`,
`symmix/ui/lyrics_panel.py`, `symmix/ui/main_window.py`, `symmix/ui/settings_dialog.py`,
`symmix/ui/i18n_catalog.py`; `tests/test_zhconv.py` (+3), `tests/test_lyrics_pipeline.py` (+2,
including the setting not rewriting / manual round trip on an edited copy / English·kana·Hangul·tie
refused / the value read at task start / LRC structure preserved), `tests/test_lyrics_panel.py`
(four button signals, disabled state, geometry not overlapping), `tests/test_core.py` (v19 → v20),
`tests/test_settings_reset.py`, `tests/test_lyrics_online.py`.
Total **947 cases** (**949 cases** after T136).

<a id="t136"></a>
## T136. Online lookup takes 5–6 minutes before a hit / album and genre are not searchable / the time offset option is redundant

**Symptom**

* the track 《126.人物F - 歌曲D》 has the tag title `126.人物F - 歌曲D`, artist `人物F`, album
  `歌曲J`, genre `Blues`. Clicking to it with lyrics on, the online lookup did not immediately bring
  back a same-artist lyric, so the panel could only run on-device recognition and took 5\~6 minutes
  (the final source was Lyrics site A, with the timeline rebuilt from on-device anchors).
* typing `歌曲J` or `Blues` in the playlist search box did not find this song — the tag properties
  are plainly in the file.
* Settings → "Lyrics" still has "Time offset (0\~3 s)", when it had already been agreed that no global
  offset is needed.

**How it was confirmed**

* reading the real file tags: `read_tags()` returns
  `title=126.人物F - 歌曲D / artist=人物F / album=歌曲J / genre=Blues / duration=274.86`; but
  `TagCache.put()` stored only title/artist/duration, and `Track` had no album / genre either.
* running `lyrics_online.search_candidates("126.人物F - 歌曲D", "人物F", 274.86)` directly: the raw
  title sent "126." and "人物F -" to the sources along with it; LRCLIB returned 0 entries and Lyrics site A
  only returned two same-name covers by different artists (`人物W` / `人物X`, meta 0.60 / 0.38,
  `artist_match=False`), unusable directly, so it fell back to on-device recognition; only after that
  was the timeline rebuilt with anchors.
* normalising the title to `歌曲D` and querying again: LRCLIB's first entry is exactly
  `歌曲D / 人物F / 275 s`, timed, `meta_score=1.0`, `artist_match=True`, usable directly with no need
  to run on-device recognition at all (not that a txt timeline was obtained — the earlier query had
  simply not matched a same-artist timed version).

**Root cause**

1. the query used the raw tag title, stripping neither the "track number + known artist" prefix nor
   the artist name mixed into candidate titles; `metadata_score()` also computed similarity on the
   raw title.
2. although `tags.read_tags()` read `album`, `TagCache.put()` / `build_tracks()` / `Track` /
   `Playlist.search()` never kept or used it, and there was no genre / year either.
3. the global `lyrics_delay` had been kept since T119 and the display layer uniformly subtracted an
   offset from on-device lyrics too, conflicting with the conclusion "keep only per-song editing".

**Fix**

* `lyrics_online.clean_track_title(title, artist)`: first strips a leading track number (requires an
  explicit separator such as `.` / `、` / `)` so that `2002年的示例歌曲` and `7 Demo Song` are not
  damaged), then strips the known artist's prefix / suffix (`人物F - 歌曲D` / `歌曲D - 人物F` →
  `歌曲D`). `query_variants()` queries with the normalised title, and `metadata_score()` compares both
  sides by the normalised title.
* `tags.read_tags()` gained `album` / `genre` / `year`; `TagCache` gained `CACHE_SCHEMA = 2` (`get()`
  returns a miss for old entries, rereads once and writes back the new structure); `Track` carries
  the three fields; `Playlist.search()`'s hay includes them, and the search box placeholder became
  "Search title / artist / album / genre / year / path…" (English added to the table too).
* the global time offset was removed: config v20 → v21 drops `lyrics_delay`; the `LYRICS_DELAY*`
  constants and defaults, `MainWindow._lyrics_offset_for()` / `_lyrics_delay()`,
  `LyricsPanel.set_offset()` / `offset()` / `_offset` / `_raw` and the Settings page's spin box /
  reset / save logic were deleted; all sources display on the lyric's original timeline, and per-song
  fine-tuning still uses the whole-song time offset in "Edit lyrics" (saved inside the `.edited.lrc`
  copy). The duplicated old script explanation at the bottom of Settings was replaced with the
  current wording, no longer mentioning "no conversion / time offset".
* **T136 cont. (a few interaction edges)**:
  * the user manually clicking "This is instrumental" always takes effect immediately:
    `LyricsStore.mark_instrumental()` gained `allow_edited=True` (passed only by
    `MainWindow.mark_instrumental_manual()`), clearing the hand-edited `.edited.lrc` together with
    the original and writing `state=instrumental`; **automatic judgement still refuses to overwrite
    hand-edited lyrics by default**. Before, clicking this button after "Convert script" / a
    hand-edited copy did nothing and only worked after "Restore original lyrics".
  * Settings → "Lyrics": the sentence after the master switch merged "with it on the panel shows /
    sidecar and embedded are collected directly / otherwise online first without uploading audio /
    then on-device recognition showing only at 100%" into one line (deleting the old whole
    "With it on: show the lyrics panel…" paragraph); the old duplicated "script setting" paragraph was
    deleted. (The position of the collected statistics is in T137: first put back in parentheses
    after the "Lyrics" heading, with the simplified–traditional explanation left alone below the
    "Chinese simplified / traditional setting for program-local parsing" combo.)

**Now pinned down**

`tests/test_lyrics_online.py` (`clean_track_title` / normalised query / full metadata score / Settings
no longer has the time offset, +2), `tests/test_tags.py` (album / genre / year + old cache schema
reread, +1), `tests/test_playlist.py` (album / genre / year search, +1), `tests/test_lyrics_panel.py`
(global offset API removed, original timeline followed, -2 net), `tests/test_core.py` (v20 → v21
dropping the old key), `tests/test_lyrics_pipeline.py` (each source follows its original timeline),
`tests/test_i18n.py` (the new placeholder text), `tests/test_lyrics_instrumental_manual.py` (manual
"This is instrumental" clearing the hand-edited copy too), `tests/test_lyrics_store.py` (refused by
default / allowed with `allow_edited=True`), `tests/test_hardware_gpu.py`.
Total **949 cases** (**950 cases** after T137).

<a id="t137"></a>
## T137. Statistics belong after the Lyrics heading / “Remove selected” must act on highlighted rows and support multi-select

**Symptom**

* in Settings → "Lyrics", the collected statistics (`已收录 265 首歌词 · 51 首判定为纯音乐`) were
  merged into the explanation paragraph of the "Chinese simplified–traditional setting" below; the
  user wants them back after the top "Lyrics" heading, in parentheses.
* in Settings → "Music folders / Image folders": checking a row (✓) and clicking a row (highlighted
  selection) are two separate states, and "Remove selected" deleted by check state rather than by
  selection; batch-deleting several folders had no Ctrl / Shift multi-select or drag selection, only
  clicking checkboxes row by row.

**Root cause**

* T136 cont., to save height, stuffed the statistics into `lyrics_script_hint` (written in the same
  label as the simplified–traditional explanation).
* T64, to fix "`currentItem()` only looks at one row", changed "Remove selected" to go by
  `checkState()`; but the user's intuition of "selected" is the highlighted selection in the list, and
  `DropDirList` was still the default `SingleSelection`.

**Fix**

* `SettingsDialog`: the heading row became a `QHBoxLayout` with `lyrics_stats` right after
  `lyrics_title` ("Lyrics"), the text in parentheses: `（已收录 {n} 首歌词 · {m} 首判定为纯音乐）`;
  `_refresh_lyrics_stats()` writes only that label. `lyrics_script_hint` keeps only the scope
  explanation for Chinese simplified–traditional.
* `DropDirList`: `setDragEnabled(False)` + `setSelectionMode(ExtendedSelection)` (still only accepts
  external drops, no internal reordering); supports single click, Ctrl / Shift + click multi-select,
  and click-drag range selection.
* `DirListEditor._remove()`: changed to `_selected_paths()` (`selectedItems()` sorted by row); with
  nothing selected it prompts "no folder is selected in the list yet… click the folder to remove
  first (hold Ctrl / Shift for multi-select, or drag to select several)"; `checked_paths()` /
  `_checked_paths()` are kept for "taking part in scanning / favorites scope". The note under the
  list now reads "checked folders take part in scanning; 'Remove selected' removes the folders
  selected in the list…".

**Now pinned down**

`tests/test_settings_dir_gate.py` (removing by selection, checked but not selected is not removed,
selected but not checked is still removed, nothing selected removes nothing, `ExtendedSelection` +
QTest single click / Ctrl / Shift / drag multi-select, +1 net),
`tests/test_hardware_gpu.py` (the statistics in parentheses after the heading, the explanation no
longer carries statistics), `tests/test_lyrics_online.py` (statistics and explanation separated),
`tests/test_i18n_source.py` (the new entries).
Total **950 cases** (**954 cases** after T138).

<a id="t138"></a>
## T138. Plugging in earphones while on speakers takes minutes to switch / an instrumental is shown as small grey text

**Symptom**

* listening through the speakers, after plugging in earphones Windows has switched to them, yet the
  program keeps playing through the speakers for several minutes, and only switching the device once
  in Settings or clicking "Refresh devices" helps.
* the instrumental card's centre is a line of small grey text "instrumental (no lyrics)" that neither
  follows the theme / accent colour nor stands out; the user wants it centred like the sentence
  "此歌曲为没有填词的纯音乐，请您欣赏。" in other players, without adding a `00:00` timeline.

**Root cause**

* PortAudio's device table and default index come from the snapshot at `Pa_Initialize()` (T77). After
  plugging earphones into the speakers, `sd.default.device` may still return the old index, and
  `_sync_device_now()` only compared `wanted == _stream_dev` (plus the device name) to conclude "the
  device did not change" and return False; before, only the user clicking "Refresh devices" caused
  re-enumeration.
* the instrumental branch shared `theme.MUTED` grey text and normal weight with the empty state, and
  its colour was not `_color` either, so it did not change with the theme / lyrics colour.

**Fix**

* `audio_devices.system_default_output_id()`: uses Windows Core Audio's
  `IMMDeviceEnumerator::GetDefaultAudioEndpoint` to get **the** system default playback endpoint ID
  at this moment (Windows only; COM failing / non-Windows returns an empty string, never throwing).
  When following system default, `AudioEngine._sync_device_now()` compares this ID and, if it
  changed, calls `_refresh_devices_now()` (close stream → `terminate` + `initialize` to re-enumerate
  → reopen on the new default); an explicitly specified output device is unaffected; after switching
  once the next poll does not rebuild repeatedly.
* `LyricsPanel`'s `instrumental` branch uses `_bold_body_font()` + `self._color` and draws
  `tr("此歌曲为没有填词的纯音乐，请您欣赏。")` centred; one fixed sentence, not scrolling with playback
  progress. The `empty` state stays grey explanatory text, its colour likewise pushed in by
  `_apply_lyrics_style()` on theme / lyrics colour changes.

**T138 cont. (buttons must not grey out while recognising)**

* Symptom: at 19% recognition progress the card still said 「此歌曲为没有填词的纯音乐，请您欣赏。」,
  and the two buttons "Regenerate" / "This is instrumental" at the bottom-right were both grey — the
  user could neither stop and start over nor record it as instrumental.
* Root cause: `_update_actions()` greyed out "Regenerate / Edit" together while `_progress >= 0`, and
  `btn_instrumental` greyed out while `_state == "instrumental"`; meanwhile `regenerate_lyrics()`
  simply replied "recognising: wait until it finishes to regenerate" when there was an active task.
  In the previous version, clicking "Regenerate" on an instrumental only cleared the ledger without
  clearing the panel state, so the instrumental conclusion hung over the whole recognition process and
  locked both buttons.
* Fix: while recognising, `btn_regen` / `btn_instrumental` stay clickable (`btn_edit` / `btn_convert`
  still wait for recognition to end); `regenerate_lyrics()` no longer blocks on an active task but
  goes through `_start_lyrics_job(path, force=True, restart=True)` to stop the old task and reschedule;
  choosing ready-made lyrics / online stops and dequeues through `_interrupt_lyrics_for()` (without
  registering `_lyrics_cancelled`, so an online result sharing the key is not blocked); clicking
  regenerate on a song marked instrumental clears the panel conclusion on the spot with
  `set_lyrics(None, instrumental=False)`; `mark_instrumental_manual()` keeps stopping active tasks
  rather than replying "already marked".

**Now pinned down**

`tests/test_device_loss.py` (a change of the Windows default endpoint triggers re-enumeration and
lands on the earphones; an explicitly specified device is not stolen by the Windows default, +2),
`tests/test_lyrics_panel.py` (the instrumental sentence fixed, bold, and its pixel colour changing
with `set_color()`, +1; both buttons clickable while recognising, edit / convert still grey),
`tests/test_lyrics_pipeline.py` (clicking "Regenerate" while recognising stops the old task and
reschedules with force, +1), `tests/test_lyrics_instrumental_manual.py` (regenerate withdraws the
instrumental conclusion on the spot), `tests/test_i18n_source.py` (the new copy has English).
Total **954 cases**.

<a id="t139"></a>
## T139. Wanting to zoom into image details / auto-advance will not wait

**Symptom**

* wanting to zoom into a photo's details on the photo wall, only the system magnifier could be used;
  left-clicking an image does nothing.
* while zoomed in the slideshow timer was still running and the view was switched to the next image
  halfway through; conversely, a casual click on "Next / Prev" for a quick look was misjudged as
  "looking carefully" and paused.

**Root cause**

* `SlideshowWidget` only had the two composite results "1× fit / fill", with no zoom or pan state;
  `mousePressEvent` only did `setFocus()`.
* pausing had only the manual button as an entry; the rotate button only changes the angle and does
  not touch `_paused`, so the timer kept running while studying an image.
* scaling the already composited 1× `_cur` directly would be blurry at 8×; putting it into `_cache`
  would break the existing "cache 4\~24 images / pre-decode the next" budget.

**Fix (T139, the criteria the user confirmed)**

1. `SlideshowWidget` gained the in-memory `_zoom` / `_zoom_pan` / `_zoom_detail`:
   * the wheel zooms anchored at the mouse position, `1× → ZOOM_MAX(8×)`, `ZOOM_STEP = 1.25`;
     scrolling further at 1× changes no state and does not pause.
   * at 1× it still goes entirely through the original `_pixmap / _compose` (animations / Ken Burns /
     pre-decoding unchanged); only at `zoom > 1` is `_load_zoom_detail()` decoded on demand (side
     capped at `DETAIL_MAX_SIDE = 4096`, only the current one kept, **not entering `_cache / _src`**).
   * after zooming, left-drag pans, with `_clamp_pan()` clamping the pan inside
     `(base*zoom - widget)/2`; dragging at 1× is inert.
   * cursor: `ArrowCursor` at 1× (T45's "clicking the image does nothing" still holds),
     `OpenHandCursor` when zoomed, `ClosedHandCursor` while dragging.
2. **Auto-pause**: when the wheel really changes the zoom, and when a rotate button succeeds
   (`rotate_current`), call `set_paused(True)` and emit `pauseChanged` → the button text immediately
   becomes "Resume photos"; **"◀ Prev / Next ▶" does not touch the timer or the pause state**
   (pausing keeps paging paused; paging while running only resets this round's timer). Clicking
   "Resume photos" resumes the slideshow but **keeps the current zoom / rotation**.
3. **Zoom cleared**: changing image (`_begin_show` / `_show_first`), rotating, deleting
   (`drop_current`), a missing file (`_drop_gone`), changing the image set (`set_images` / `set_fit`)
   all call `_reset_zoom()`; while zoomed, `_schedule_prefetch` / `_prefetch_next` / `_prefetch_prev`
   are all skipped and resume at 1×.
4. **No new widget for the hint**: `MainWindow._sync_slide_caption()` still pushes the same caption
   line, wrapping one more layer `trf("正在查看 {percent}% · {rest}", …)` around the paused prefix when
   zoomed, for example `正在查看 125% · 已暂停 · 随机显示全部 58 张`
   (English `Viewing 125% · Paused · Random order · all 58 photos`).
5. **Usable in fullscreen too**: fullscreen only collapses the left column, and wheel / drag events
   still land on `SlideshowWidget`.

**Now pinned down**

`tests/test_image_zoom.py` (13 cases): wheel zoom 1.25× + auto-pause + the hand cursor / scrolling at
1× does not pause / the 8× ceiling / anchored at the mouse / dragging at 1× inert / zoomed dragging
clamped / keeping paused after releasing the drag / resume keeping the zoom and clearing it on image
change / rotate·delete·missing file·switching set clearing it / ignoring the wheel during an animation
/ the detail image not entering `_cache` and no pre-decoding while zoomed / dragging a two-colour
image really moving the boundary / the main window caption in Chinese and English and the button text
/ zoom and drag in fullscreen. Total **967 cases**.

<a id="t140"></a>
## T140. Image notes will not save / a successful save is covered by another notice / switching filters secretly rescans

**Symptom**

* while writing a note for an image the slideshow kept switching images, and the photo jumped away
  halfway through writing.
* when `notes.json` could not be written (read-only folder / disk full), the UI first popped a red
  bar, and immediately afterwards the status line became "saved the note for this image"; or the user
  simply had no idea the note was not saved.
* if "Notes only" recomputed by rescanning the disk, thousands of images would take ten-plus seconds;
  with both note filters empty the screen went all black without saying why.
* drawing the note on the photo would cover the lower edge; stuffing it into the bottom button row
  would squeeze the buttons in a narrow English 980 window (T35).

**Root cause**

1. notes are **user data**: mixed into the 3-second auto-saved `config.json` they would be slow and
   easily wiped by "restore defaults", so they must have their own `notes.json` (same as favorites
   T86), and a failed write must be reported on the spot per invariant 32.
2. on a failed save, the success receipt at the end of the saving flow overwrote the
   `set_status(..., seconds=0)` before it into "saved" — the user only saw success.
3. if the image filter recomputed by rescanning folders, it would break the established "switching
   views does not rescan the disk" rule (T86).
4. after the fullscreen chrome collapses, a note bar that shows itself on every tick according to
   "is there a note now" would pop out by itself and break fullscreen; and if the fullscreen idle
   timer kept running while the note editor is open, the chrome underneath would vanish mid-editing.

**Fix (T140)**

1. Added `symmix/notes.py`: `path_key()` case-insensitive, 500-character truncation, atomic write,
   `save()` returns bool and never throws; `set(path, "")` equals clearing. **Never auto-cleans**: an
   image deleted to the Recycle Bin keeps its record; only an explicit clear deletes it.
2. UI: `ui/note_bar.SlideNoteBar` is a **three-line viewport** (`LINES = 3`, height = top/bottom
   padding + 3 × body bold `lineSpacing()`, no hard-coded pixels; the body font shares
   `ui/text_style.body_font()`'s 1.2× size with lyrics), placed between the image and the caption
   row; wrapping preserves the user's own line breaks. ≤3 lines display statically; >3 lines hold at
   the top for 1.5 seconds, then scroll one line every 4 seconds (no pause between lines, otherwise
   one line would take 5.5 seconds), and at the end hold 1.5 seconds then jump back to the first line
   (option A); the current line is bold and uses `_lyrics_color()` (the same colour chain as the
   current lyric line), other lines use `theme.TEXT`; the timer runs only when there are more than
   three lines and the bar is visible, and stops when hidden. `ui/note_bar.NoteEditDialog` uses a
   `QTextEdit` + a `0 / 500` counter + Save / Cancel / Clear note.
   **"Note" goes into the bottom button row, right before "Resume photos"** (it acts on the current
   image, at the same level as Prev / Next / Resume; T140 revision); the path row has the three fixed
   filters **Notes only / Favorites only / Show all**, with "Show all" always pinned to the row end
   (T91).
3. "Note" calls `set_paused(True)` before opening the dialog; after save / cancel it does not resume
   automatically and still waits for "Resume photos". On a failed save **no success receipt is
   written**: the red bar + the failure text pinned in the status line stay on screen.
4. `SlideshowWidget`'s three filters are **mutually exclusive** (all / favorites only / notes only):
   turning one on turns the other off, **there is no intersection of two at once**; all recompute from
   the in-memory full set, never rescanning; when filtering leaves nothing, the wall gives the reason
   and the path row keeps "Show all" as the way back. If a hand-edited config has both true, notes
   only wins. **The music side is likewise split into two fixed buttons "Favorites only / Play all"**
   (the active one with a lit background stripe, Chinese and English entries in step).
5. fullscreen `_set_photo_chrome()` tracks state with `_fs_chrome`, and `_sync_slide_note()` does not
   show the note bar while the chrome is collapsed; while the editor is open `_fs_timer` is stopped
   and closing it calls `_wake_photo_chrome()` to restart the timer.
6. **Pausing the slideshow does not stop note scrolling** (pause only means the image does not
   change; a long note still has to be read); changing image / editing the note returns to the first
   line (even when two images' note text is identical it must reset explicitly). `ui/text_style.py`
   extracts "body enlarged 1.2×" out of the lyrics card for shared use, so the two font sizes cannot
   drift apart.

**Now pinned down**

`symmix/notes.py`, `symmix/ui/note_bar.py`, `symmix/ui/text_style.py` (the shared 1.2× body font for
lyrics / notes), `symmix/ui/slideshow.py` (three filters mutually exclusive and the empty state),
`symmix/ui/main_window.py` (save / clear / auto-pause / fullscreen chrome / failure notices / the
three filters / note bar colours and reset on image change), `symmix/ui/lyrics_panel.py` (switching to
the shared font function), `symmix/ui/playlist_panel.py` (the two fixed buttons Favorites only / Play
all), `symmix/config.py` (`notes_only_image` default false, mutually exclusive with the favorites
filter), `symmix/theme.py` (QTextEdit and `slideFooter:checked` styles), `symmix/ui/i18n_catalog.py`
(Chinese and English entries).
`tests/test_image_notes.py` (22 cases): persistence and case-insensitivity / broken file / write
failure / 500-character truncation / the three-line viewport height computed from line spacing /
preserving line breaks / the 4-second step and 1.5-second hold scrolling loop and returning to the
top / the current line following the lyric colour / still scrolling while the slideshow is paused /
clearing / clicking Note auto-pauses and stays paused / the editor counter and buttons / write failure
red bar and status line / the Note button before "Resume photos" in the bottom row / the three filters
mutually exclusive and not rescanning / the empty-state explanation and way back / deleting an image
keeps its note / fullscreen chrome linkage / not widening a narrow 980 window / long text rendering.
Total **989 cases**.

<a id="t141"></a>
## T141. The Settings window opens a little low by default / view buttons take the wrong colour

**Symptom**

* the Settings window opens a little low by default; without changing its size the user wants the
  default position raised by about one line of text.
* the playlist's "Favorites only / Play all / Play playlist ▾" and the photo wall's "Notes only /
  Favorites only / Show all" light up in the UI accent colour (which also tints the current lyric
  line) instead of the full-track waveform colour the user circled (`viz_color_bar`) — when the
  accent or the random colour changes the two do not match.

**Root cause**

1. the Settings window used Qt's default parent-centred position, with no separate upward offset;
   the window size and page layout are fine in themselves, with no need to switch to a scroll area or
   redo the size arithmetic.
2. `theme.stylesheet()` only knows one `accent` colour value, and `[accentToggle="true"]`'s
   `background` in QSS follows it too; `viz_color_bar` was only a value for custom-painted waveforms
   and never entered QSS.

**Fix**

1. The Settings window's page structure, size and layout were restored, no longer wrapped in a
   `QScrollArea`; only on first show in `SettingsDialog.showEvent()` is the window moved up by
   `2 * fontMetrics().height()` (two lines of text), with the top edge clamped inside the available
   screen area; afterwards a position the user dragged / resized to is not taken over.
2. `theme.stylesheet(accent=None, mode=None, bar=None)` gained `bar` (the full-track waveform preset
   name): `[accentToggle="true"]`'s `:checked` / `[active="true"]` (including `:hover`) use
   `{toggle}` / `{toggle_hover}` taken from `bar`'s colour (falling back to `accent` only when not
   passed); `MainWindow._apply_theme()` passes `self._color_name("bar")`, `_applied_bar` records the
   last full-track waveform colour separately, and `_rotate_random_colors()` also goes through
   `_apply_theme()` to re-apply QSS when `bar` changes by random.
3. Only those 6 buttons are marked `accentToggle`; the top-right "Dark / Light" still uses `soft2`
   neutral background (T67).

**Now pinned down**

`symmix/ui/settings_dialog.py` (`showEvent` moving up two lines of text on first show),
`symmix/theme.py` (`stylesheet(..., bar=)` and the `toggle` placeholders),
`symmix/ui/main_window.py` (`_applied_bar` / `_apply_theme` / `_rotate_random_colors`).
`tests/test_favorites.py::test_active_view_buttons_use_the_dynamic_bar_colour` pins "the 6 buttons
follow `viz_color_bar`, not the accent, the top-right is not tinted, and the main window really
passes bar to QSS". Total stays at **1021 cases**.

<a id="t142"></a>
## T142. “About” misses user playlists and photo notes / questions about MIT commercial use and attribution / bilingual docs easy to change on one side

**Symptom**

* a screenshot from the user pointed out that "About → what it can do" does not mention the two major
  features added later, `user playlists` and `photo notes`.
* the user asked: does MIT allow others to modify it, commercialise it or even sell it? Must a
  commercial version show the author's name? Can we add a sentence to `LICENSE` like "please keep my
  name for commercial use"? Should we make a Chinese licence version?
* the user asked: if `CHANGELOG.md` / `AGENTS.md` / `TROUBLESHOOTING.md` are all translated into
  English, how will AI tools know both languages must be changed, which one first, and how to judge
  which version to change?

**Root cause**

1. "About" is the product capability notice board, and new features (T140 photo notes, user
   playlists) were only written into README / CHANGELOG and never added to `_about_body()`; a longer
   English body also pushes the QMessageBox taller.
2. MIT's standard text only requires "keep the copyright notice and the licence notice", not
   prominent attribution in the UI; attaching conditions to the standard text stops it being standard
   MIT, so the legal boundary must be stated clearly in README and the Chinese reference translation,
   without editing the original text.
3. bilingual docs were missing a hard rule AI can follow: nothing said "English is the baseline /
   factual changes change both in the same batch / find the paired file first", and no test checked
   paired files, top cross-links and index registration.

**Fix (T142)**

1. `_about_body()` gained two concise items: music user playlists (right-click to add / create new +
   the "Play playlist ▾" to the right of the search box), photo notes (the bottom "Note" writes up
   to 500 characters + a fixed three lines outside the image + "Notes only"); `i18n_catalog.CATALOG`
   gained English; `_about_box()`'s minimum body width 900 → 1100, English still ≤760px high.
2. Added `LICENSE.zh-CN.md`, an unofficial Chinese reference translation, stating at the top "the
   English `LICENSE` governs"; the original `LICENSE` is untouched. Both READMEs gained the link to
   the Chinese translation and the note on commercial use / attribution boundaries.
3. `AGENTS.md` gained §0 "Document language and bilingual sync (AI must read)": `NAME.md` (English) is
   the default / source of truth, `NAME.zh-CN.md` is the Chinese mirror; before changing a doc find
   the paired file and read both; factual changes must change both in the same batch; change English
   first then sync Chinese; if the author gives a Chinese draft first, finish the English before
   committing; only pure language fixes may touch one side. The doc index / maintenance contract in
   both READMEs states the same rule.
4. `tests/test_docs_bilingual.py` checks that every `*.zh-CN.md` in the root has an English pair, top
   cross-links, that the Chinese licence translation points at `LICENSE`, and that both README indexes
   register the paired docs and the two licence files.

**Now pinned down**

`tests/test_i18n.py::test_about_body_mentions_user_playlists_and_photo_notes` (Chinese and English
assertions + no Chinese mixed into the English), `tests/test_docs_bilingual.py` (pairing /
cross-links / index). Total **1027 cases**.

<a id="t143"></a>
## T143. Text clipped on the right of the About window / leftover Chinese and mnemonics in the English Settings / not 18 transitions / Settings window a bit higher again

**Symptom**

* user's screenshot: a small piece of text on the right of the About window is not shown at all in
  either language (sentences like 「只看收藏」 are cut off), and there is no comfortable padding left
  or right.
* user's screenshot: on the English Settings → "Lyrics" page the two "Choose…" buttons are still
  Chinese; the single-track duration limit spin box shows "180 分钟" instead of English; the tab reads
  `Playback display` (missing `&` or looking like a missing word).
* the user pointed out: there are 18 base colours, and "Random (default)" randomises among those 18
  rather than being a 19th colour; image transitions currently number 17 plus Ken Burns — either add
  one or delete Ken Burns and add two real transitions.
* user's screenshot: the Settings window's default position should be raised another half line of
  text.

**Root cause**

1. `_about_box()` fixed the body QLabel's minimum width at 1100 with no maximum width. On high-DPI
   screens at 175% / 200% the available logical width is only \~1097 / 960px, so the QMessageBox is
   clamped narrower by the screen while the QLabel still lays out at 1100 — cutting off the right side
   outright; the layout's default right margin is only 11px.
2. the English catalogue was missing the two entries `"选择…"` and `" 分钟"`; the tab's English was
   written `"Playback & display"` and Qt swallows `&` as a mnemonic (not shown, and it underlines the
   next letter). The `QAbstractSpinBox` branch of `i18n.localize()` itself is fine; the catalogue was
   missing entries.
3. Ken Burns is a **continuous slow zoom**, not a one-shot transition; mixed into the `TRANSITIONS`
   combo it makes people think "there are 18 transitions in total" when it is really 16 real
   transitions + Ken Burns; and it does not take part in "Random" either.
4. T141's `showEvent` moved up only `2 * fontMetrics().height()`; the user wants two and a half
   lines.

**Fix (T143)**

1. `_about_box()` became **narrowed to the available screen width + fixed width and height the same
   value + explicit wrapping**: `_about_available_width()` / `_about_body_width()` give
   `min(1000, max(560, screen width - 140))`, `label.setFixedWidth()`, `label.setWordWrap(True)`,
   and the QMessageBox layout keeps 18px left and right. Nothing is clipped on high-DPI narrow
   screens, while a normal 1366 screen still uses 1000px width (English height stays ≤760px).
2. `i18n_catalog.CATALOG` gained `"选择…": "Choose…"` and `" 分钟": " min"`; the tab became
   `Playback and display` (no `&`, and the `Settings → Playback and display` in the long hint was
   synced too).
3. Ken Burns was judged not to be a "transition": removed from `TRANSITIONS` / `_paint_transition` /
   `_on_tick` / `_paint_current`, and two real transitions were added, **rectangle reveal (`box`) /
   diamond reveal (`diamond`)**, both entering `RANDOM_POOL` with English; now there are **18 real
   transitions** and the combo has 19 items = random + 18, with "Random (default)" **not a 19th
   transition**. Config `version` 22 → 23: the old value `kenburns` migrates to `fade`, the rest
   untouched; the Settings "fit" hint no longer mentions Ken Burns. Both READMEs now write
   **18 colours** and state plainly "Random (default) is not a 19th colour, it only picks one of
   these 18 at random".
4. the Settings window's first-show upward offset became a pure function `settings_initial_y()`:
   `y - (5 * line height) // 2` (two and a half lines), still clamped inside the available screen
   area; `showEvent` calls it.

**Now pinned down**

`tests/test_i18n.py`: About window height ≤760 at 1366 wide, body width fixed at 820 on a 960 narrow
screen with sizeHint ≤960, left / right padding ≥18, explicit wrapping; the English Settings page has
two "Choose…", `long_spin.suffix() == " min"`, and the tab is `Playback and display` with no `&`.
`tests/test_core.py::test_config_migrates_v22_kenburns_to_fade` (the v22 → v23 migration).
`tests/test_render.py::test_every_transition_paints_and_is_translated` updated to 18 real transitions
and the random pool equal to all minus random.
`tests/test_session.py::test_settings_initial_y_is_two_and_a_half_lines_higher`.
Total **1027 cases**.

<a id="t144"></a>
## T144. “Save” at the bottom of Settings clipped on small screens / restored main window size exceeds the available area

**Symptom**

* on the user's VMware the logical resolution is about 1597×839 (1920×1080 @150%, usable width close
  to 1280×680): after opening "Settings" the bottom row "Restore defaults / Cancel / Save" runs off
  screen, and has to be dragged up to be clickable.
* on the same machine, after the main window restores its previous 1200×680, the title bar / bottom
  edge may also be partly hidden by the taskbar.

**How it was confirmed**

* printing `SettingsDialog`'s `resize(680, 580)`, `minimumSizeHint()`, `sizeHint()` offscreen:
  `minimumSizeHint = 896×654`, `sizeHint = 896×817`; measuring each page's natural content height:
  lyrics 843, playback & display 535, images 400, music 407, favorites 214 — the lyrics page alone
  pushes the whole window's minimum height past 600.
* the bottom buttons and the `QTabWidget` sit in the same root `QVBoxLayout`, and when the height is
  insufficient `QHBoxLayout` first squeezes / clips the last row that has no stretch; what is seen on
  screen is buttons pushed out of the window rather than content scrolling.

**Root cause**

1. the page content's natural height has no upper-bound backstop: the lyrics page is 843px, a small
   screen has no scroll area, and once the window height is held up by the minimum hint, the excess
   content can only squeeze the bottom row.
2. the window did not compute its size / position from the available screen area:
   `resize(680, 580)` was only an initial value, and `showEvent` only called `settings_initial_y()` for
   the Y coordinate, with nothing for the height or bottom edge.
3. T141 once removed the `QScrollArea` (at the time only to move the position up; the pages were fine
   as they were) without adding "what about small screens"; this item adds that half back rather than
   reverting T141's position correction.

**Fix (T144)**

1. `SettingsDialog._scroll_page()` wraps each tab page (music / images / favorites / lyrics / playback
   & display) in a `QScrollArea(widgetResizable=True, frameShape=NoFrame, scrollbars AsNeeded)`; the
   bottom button row stays in the root layout outside the scroll area. `self.fav_page` /
   `self.lyrics_page` point at the scroll areas themselves (in tests `isAncestorOf()` /
   `findChildren()` still reach the inner pages as usual).
2. Added the pure function `settings_dialog_size(content_w, content_h, avail_w, avail_h)`: width
   `max(900, content_w)`, height `clamp(content_h, 420, 640)`, then narrowed by `avail_w - 40` /
   `avail_h - 80`; when the screen is too small even for the minimum width and height, it hugs the
   screen and never goes off it. `settings_dialog_position()` clamps x / y inside the available area's
   four edges after `settings_initial_y()`. On first show, `showEvent` goes through
   `_fit_to_screen()` → `setFixedSize()` (option A: fixed size, not left to dragging).
3. **The content width must be measured after localisation + wrapping**: `QLabel.setText()` only
   queues a `LayoutRequest`, so reading `minimumSizeHint()` immediately gets the stale pre-translation
   Chinese cache (measuring 864 in English → the window is set too narrow and the page scrolls
   horizontally). `_measure_content()` first does `invalidate()` + `activate()` on each page's layout
   and then takes the largest `minimumSizeHint().width()`, adding
   `SETTINGS_DIALOG_CHROME_W = 48` (root layout padding + tab border + scrollbar); `_fit_to_screen()`
   calls it once before each show. Measured content: Chinese 912, English 1000 (offscreen has no font;
   with real fonts 1059 is still within 1280 - 40).
4. Measured at 1280×680: the window is 912×600, all three bottom buttons are inside `dialog.rect()`;
   the lyrics page has `verticalScrollBar().maximum() = 215` (scrollable on small screens), and the
   other Chinese pages do not scroll horizontally; at 1920×1080 the height is still capped at 640.
5. Main window (`symmix/ui/main_window.py`): added
   `clamp_main_window_size(width, height, avail_w, avail_h)`, narrowing the `window` size restored
   from config to the primary screen's available area, leaving `MAIN_WINDOW_FRAME_W = 16` /
   `MAIN_WINDOW_FRAME_H = 40` for the frame and title bar, while keeping the `980×600` minimum and the
   `1200×680` default cap. It does not auto-maximise and does not touch any layout constant
   (`LYRICS_MIN_H` / `PLAYLIST_MIN_H` / `VIZ_COMPARE_MIN` as before).

**Now pinned down**

`symmix/ui/settings_dialog.py` (5 pages in scroll areas + bottom buttons separate +
`settings_dialog_size` / `settings_dialog_position` / `screen_available_size` / `_measure_content` /
`_fit_to_screen`), `symmix/ui/main_window.py` (`clamp_main_window_size` and clamping the restored size
at startup).
`tests/test_settings_dialog_size.py` (7 cases): the pure-function size (1280×680 shortens the height,
English width, a tiny screen does not overflow), the position clamped to four edges, the restored main
window size (1280 shortens the height / still keeps 980×600), the real dialog at 1280×680 is fixed
size + all three bottom buttons inside the window rectangle + the lyrics page scrolls vertically +
Chinese does not scroll horizontally, English does not scroll horizontally at 1280, at 1920×1080 the
height is capped at 640 and short pages get no scrollbar, and **both Chinese and English windows are
fixed at 900 wide with no horizontal scrolling on any page**.
`tests/test_i18n.py::test_settings_dialog_fits_a_1280_screen_in_english` now measures
`_content_width` (the scroll area leaves `minimumSizeHint()` only a few hundred pixels, so the old
assertion can no longer catch a width regression).

### T144 cont. The English Settings window runs right up to the screen's right edge (actual narrowest content 932)

**Symptom**

* with the user's VMware at 1597×839 / 150% scaling, opening "Settings" in the English UI: the window
  is much wider than in Chinese, with its right edge almost touching the screen's right edge; the
  first long hint on the page is stretched into one whole line. The Chinese width is acceptable.

**Root cause**

1. layouts hidden in unshown tab pages only compute their minimum width with the real font after the
   first `show()`. T144's `_measure_content()` only measured `minimumSizeHint()`, but re-measuring in
   `showEvent` showed:
   * on the "Music folders" page the English `CheckBox` text for "enable move file" is one line of
     864px, plus page padding 20 = 884, plus `SETTINGS_DIALOG_CHROME_W=48` → **932px**;
   * on the "Playback & display" page the row with "single-track duration limit + memory limit" side
     by side: two English labels 348 + 276, two spin boxes minimum 120×2, spacing 14 + default spacing
     → row minimum **920px**, plus page padding 32 → **952px**;
   * on the "Image folders" page `cache_hint` has no wrapping, and the Chinese sentence pushes that
     page to 844 + 20 = **864px**.
2. `QLabel.setWordWrap(True)` only drops the minimum width to the longest word, `QCheckBox` does not
   wrap, and the spin box row has no wrappable item either — as long as fixed-width widgets sit side
   by side in the last row, the whole page's minimum width cannot come down.

**Fix (T144 cont.)**

1. The English translation for "enable move file" was shortened to
   `Enable “Move file” (adds a “Move” button to each row)` (the Chinese original untouched, the
   feature and tooltip unchanged, `i18n_catalog.py` synced).
2. The playback page split "single-track duration limit" and "memory limit" into two rows, each with
   `addStretch(1)`; one more row of height, and the page is in a scroll area anyway. The two rows'
   minimum widths are each below 470px.
3. `cache_hint` gets `setWordWrap(True)` at construction; the Chinese window is wide enough to still
   show one line.
4. Re-measured (after a real `show()`): Chinese content narrowed to 840, English 834 (both including
   the 48 frame), the window is fixed at 900 wide on both 1920×1080 and 1280×680, and all 5 pages have
   `horizontalScrollBar().maximum() == 0`. `tests/test_settings_dialog_size.py` gained case 7 pinning
   "both Chinese and English 900 wide, no page scrolls horizontally".

Total **1038 cases**.

<a id="t145"></a>
## T145. Downloading the lyrics recognition component in China reports WinError 10061 (connection refused)

**Symptom**

* inside VMware online lyrics lookup works fine (Lyrics site A / LRCLIB / Lyrics site B), but after turning on
  "Enable lyrics" the top red bar reports:
  `识别组件没下载成功：<urlopen error [WinError 10061] 由于目标计算机积极拒绝，无法连接。>`
* the error does not say which file or which source was tried; toggling the switch again gives the
  same result.

**Root cause**

1. the component download goes to two overseas domains, an entirely different network path from the
   lyrics sites:
   * the runtime zip (CPU 3.5 MB / GPU 423 MB) comes from
     `github.com/ggml-org/whisper.cpp/releases/...`, which 302-redirects to
     `release-assets.githubusercontent.com`;
   * the 1.03 GB model comes from
     `huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-q5_0.bin`.
   Direct access to HuggingFace from mainland networks does not work in the first place, and GitHub
   Releases are intermittent; being able to look up lyrics does not mean those two domains are
   reachable. `10061` means refused by the target / intermediate network, not a program decode or zip
   problem.
2. `install()` called `download_file(a single URL)` once per file, with no candidate sources and no
   fallback; the error string carried only the raw `urlopen` text, so neither user nor author knew
   whether it was stuck on the runtime or the model.

**Fix (T145)**

1. `symmix/downloader.py` gained candidate lists (all https, versions and filenames unchanged):
   * `WHISPER_ZIP_URLS` / `GPU_ZIP_URLS`: official GitHub first, then `ghproxy.net` / `gh-proxy.com`;
   * `MODEL_URLS`: `hf-mirror.com` first (directly reachable in China; from overseas it 308s back to
     the official site), official HuggingFace as the fallback.
2. Added `_download_first(urls, dest, ...)`: tries in order and returns on the first success; any
   `cancelled` returns upwards at once (no further mirrors tried); if all fail it joins
   `hostname: error` together. The top-level `WHISPER_ZIP_URL` / `GPU_ZIP_URL` / `MODEL_URL` constants
   are kept for tests and docs.
3. `install()` switched entirely to `_download_first()`; the failure string is prefixed with the
   filename, for example `whisper-bin-x64.zip: github.com: ...; ghproxy.net: ...` or
   `ggml-large-v3-q5_0.bin: hf-mirror.com: ...; huggingface.co: ...`; cancelling still returns exactly
   `"cancelled"` (`ComponentDownload` relies on that value to exit quietly).
4. `tests/test_downloader.py` gained 4 cases (the mirror list and official source kept / first source
   failing falls back automatically / cancelling does not continue and all-fail reports multiple hosts
   / an install failure names the file), **not one goes online**.
5. Measured connections (dev machine): the `github.com` release 200 after 302 (3,675,974 bytes),
   `hf-mirror.com` model first byte 206 (1,081,140,203 bytes), `ghproxy.net` / `gh-proxy.com` both 200
   with the same length; the old failure in VMware only needs the fallback order to continue
   downloading (an already installed runtime is not downloaded again).

Total **1038 cases**.

<a id="t146"></a>
## T146. A single recognition route only gets 1 thread (CPU mostly idle) / the estimate jumps between ten-plus minutes and tens of seconds

**Symptom**

* on-device recognition of one song takes ten-plus minutes, yet Task Manager / VMware shows CPU and
  memory mostly idle;
* the estimated remaining time jumps back and forth: the user measured 《歌曲S》 at 57% saying "about
  16 minutes", and less than two minutes later at 77% it became "about 20 seconds".

**How it was confirmed**

* recognising a single song on a 4-core machine, Task Manager showed only 1 logical core running;
  `asr.threads()` returned 2, and the main window divided it by the configured `lyrics_parallel`
  (default 2) down to 1;
* watching the progress bar: whisper.cpp only reports a step every 30-second audio window, and while
  24 seconds only advanced 1%, `ProgressTiming`'s last-25-second window computed the speed as
  0.04%/s → ETA stretched to 16 minutes; the next step jumped 19% in one go and blew up the window
  speed → ETA dropped to 20 seconds.

**Root cause**

1. threads were divided twice: `asr.threads()` first kept only half by `cores // 2`, then
   `_launch_lyrics_job()` divided again by the **configured limit** instead of **the number of
   processes actually running at the same time**; with only one task it still spread by two routes,
   leaving 1 thread on 4 cores.
2. the ETA used a short 25-second window: whisper.cpp's progress jumps in blocks (one 30-second
   window at a time), and a short window amplifies the jump into a huge swing between tens of minutes
   and tens of seconds.

**Fix (T146)**

1. `asr.threads()` became `max(1, min(8, cores - 1))` (4 cores → 3, 8 cores → 7, 32 cores capped at
   8), leaving 1 logical core for playback / the UI;
2. `MainWindow._launch_lyrics_job()` spreads by
   `batch = min(lyrics_parallel, running + queued + 1)` and subtracts the `thread_count` already
   claimed by tasks running in `_lyrics_jobs` (at least 1 thread), so a single route uses the full
   budget and multiple routes stay within the budget in total;
3. `ProgressTiming` dropped the 25-second window and uses the average speed of the whole current
   stage `(current% - stage start%) / stage time`; a progress regression still resets the stage start
   point while `elapsed` keeps accumulating; below 5% / too few samples still returns `None` (the UI
   writes "estimating").

**Now pinned down**

`symmix/asr.py` (`threads()`), `symmix/ui/main_window.py` (`_launch_lyrics_job()`),
`symmix/lyrics_timing.py` (`ProgressTiming`); `tests/test_asr.py` (+1: the thread budget is cores - 1
capped at 8), `tests/test_lyrics_timing.py` (+1: ETA does not swing hugely when pausing 25 seconds and
then jumping 19 steps), `tests/test_lyrics_pipeline.py` (+2: a single route uses the full budget / a
second route only gets the remaining allowance once the budget is taken).

Total **1042 cases**.

<a id="t147"></a>
## T147. After clicking “Regenerate” the old lyrics hang on screen / old sidecar lyrics are pulled back automatically

**Symptom**

* after clicking "Regenerate" and choosing "re-analyse" or "search online", the old lyrics stay on
  the lyrics card until the new result arrives and overwrite them (for those minutes the user thinks
  nothing happened, or that the program did not clear them);
* after hand-editing the lyrics (`.edited.lrc`) and regenerating, the old record's `edited=True` /
  `base_rel` linger onto the newly collected lyrics, and the next round treats it as a hand-edited
  copy again;
* if anything calls `_sync_lyrics()` during the re-analysis, `_load_lyrics()` re-collects the old
  lyrics from the neighbouring `.lrc` / embedded / reference folder into the ledger and puts them back
  on screen;
* a late `done` from an old online thread writes an old result onto a song already cleared and
  restarted; and choosing online manually also hits the in-process search cache, so clicking "online"
  again on the same song always gets the first, old result.

**Root cause**

1. `regenerate_lyrics()` did not clear the old state; it relied on `write_text(force=True)`
  overwriting when the new result arrives;
2. `_load_lyrics()`'s priority is "ledger → sidecar → reference → embedded", so clearing the record
  immediately copies the old sidecar again;
3. after clearing, `_arm_lyrics_wait()` saw "no lyrics" and put the 15-second auto-recognition
  countdown back;
4. `_online_job_done()` only checked `_lyrics_cancelled`, with no sender identity check;
  `search_candidates()`'s `_SEARCH_CACHE` is a deterministic hit (the key holds path + mtime + size +
  source list).

**Fix (T147)**

* added `_reset_lyrics_for_regenerate(path)`: cancels on-device / online / queued / countdown,
  `lyrics.remove()` + a fallback unlink of the mirror and `.edited.lrc`, clears progress / timing /
  candidates / force / attempted, and records this song in the in-memory-only
  `_lyrics_regenerating` set;
* `_load_lyrics()` returns empty directly for `_lyrics_regenerating` (unaffected by `force`);
  `_arm_lyrics_wait()` skips it; `_lyrics_empty_hint()` writes a dedicated "regenerating / searching
  online" hint;
* **`regenerate_lyrics()` rewritten**: the `edited` early-exit gate at the top was deleted; the
  choice dialog's wording states "after confirming, the old lyrics for this song in the program will
  be cleared first (including any copy you hand-edited)"; before clearing, a read-only validation
  runs (is the ready-made source still there, is the component installed, does online have a title
  and a source), and cancelling or failing validation touches not one character;
* `_lyrics_job_done()` / `_write_generated_lyrics()` / `_write_online_merge()` / `_mark_instrumental()`
  call `discard(key)`; on failure the mark is released, the normal empty-song logic restored and the
  key added to `_online_attempted` (no automatic fallback to online in this run); after the component
  finishes installing, `_resume_pending_regeneration()` carries on automatically;
* `_online_job_done()` gained a `sender is _online_jobs[key]` check (tests calling it directly with
  sender None still pass); `search_candidates(..., force=False)` / `OnlineLyricsJob(..., force=False)`
  pass through to `_launch_online_job(force=True)`, bypassing `_SEARCH_CACHE` for a real re-query;
* tests: a new `tests/test_lyrics_regenerate.py` with 11 cases (immediacy of clearing / sidecar not
  pulled back / no countdown armed / the hint text / cancel touches nothing / source gone / component
  not installed / failure releases and blocks automatic online / success written to disk / old
  hand-edited state cleared / online force and old candidate clearing / a late old online task ignored
  / resuming after download completes / cache bypass); the hand-edit protection case in
  `tests/test_lyrics_edit.py` was rewritten as "after confirming the source, clear the hand-edited
  copy too"; `tests/test_i18n_source.py` has English for the new entries. Total **1057 cases**.

<a id="t148"></a>
## T148. Text clipped on the right of the About window / a permanent hint row bottom-left of the playlist

**Symptom**

* long sentences in the "About Symmix" window body run to the window's right edge and are cut off at
  the end, with no padding on the right (user's screenshot feedback);
* in the main window, a permanently present "click the row-end 「打开目录」… 「删除」… click 「♥」 to
  favorite" operation hint sits at the bottom-left of the playlist, while the buttons already carry
  their text — it occupies a row of height all the time and gets in the way (the user explicitly
  asked for it not to be shown).

**Root cause**

1. the "About" body QLabel used to be fixed to a computed width (`setFixedWidth`), so when the window
   was clamped narrower by the screen / high DPI the label still laid out at the original width,
   pushing text on the right outside the window to be clipped; the right side also kept only the same
   18px as the left;
2. the bottom-left hint row is a permanent `QLabel` of `PlaylistPanel`, counted in `compact_height()`'s
   height arithmetic as well.

**Fix (T148)**

* `_about_box()` switched to `_AboutBox(QMessageBox)`: in `showEvent` it pins the window width to the
  actual width (so relayout does not make the window shake back and forth), then relayouts the body as
  "window width − left icon / padding − 36px right padding"; the layout's right margin went from 18px
  to 36px; on a narrow screen / high DPI the body narrows with the window instead of being clipped;
* `PlaylistPanel` deleted `_hint` / `_hint_full` / `_update_hint()` / `_elide_hint()` / `HINT_GAP`
  and the hint row's entry in `compact_height()`; `set_move_enabled()` / `retranslate()` /
  `resizeEvent()` no longer maintain it. The move / open folder / delete / favorite buttons state the
  action themselves, which is enough;
* tests: the narrow-screen case in `tests/test_i18n.py` gained "right margin ≥36, body-to-window right
  margin ≥30 when really shown"; `tests/test_open_dir.py` / `test_move.py` / `test_ui_labels.py` now
  pin "the panel has no `_hint`, the list carries no tooltip". Total stays at **1057 cases**.

<a id="t149"></a>
## T149. Enlarged fonts leave the playlist with 2–3 rows / the live waveform takes a third of the left column

**Symptom**

* after the interface fonts (titles / list rows etc.) were enlarged to 1.2×, each playlist row became
  44px; at 1200×680 the track list's visible area was only 72px, about **1.64 rows** (and only 3.64
  rows at 1400×900), so searching / finding a song showed only two or three entries (user feedback with
  a screenshot: the circled blank above the title bar is too tall, and the spectrum takes nearly a
  third of the left column);
* before enlarging the fonts the same window showed 4\~5 rows normally, so it is not the list row
  itself but the blocks above it eating the height.

**Measured and root cause**

Measured at 1200×680 / 1400×900 (`QT_SCALE_FACTOR=1`, offscreen): left column 613 / 833px:

| Block | 1200×680 height | 1400×900 height | Note |
|---|---:|---:|---|
| header | 53 | 53 | content is only 35px: `QHBoxLayout` did not set explicit margins and kept Qt's default `(9,9,9,9)`, wasting 9px top and bottom |
| viz | **229** | **361** | `left_layout.addWidget(self.viz, 3)` + normal mode `maximumHeight = WIDGET_MAX_H`; `stretch=3` sucks up all spare height (37%\~43%) |
| transport | 62 | 62 | fixed |
| waveform | 76 | 76 | fixed (`WAVE_BAR_HEIGHT`) |
| playlist | 153 | 241 | list viewport 72 / 160px → 1.64 / 3.64 rows (row height 44px) |

**Fix (T149)**

1. in `symmix/ui/main_window.py`, `header.setContentsMargins(0, 0, 0, 0)` when building the header:
   title / path / right buttons move up 9px together, and the header goes 53 → 35px (saving 18px);
   `_fit_compare_frame()` already computes from `header_widget.sizeHint().height()`, so compare mode's
   height arithmetic follows automatically, nothing hard-coded;
2. added `MainWindow.VIZ_NORMAL_MAX_H = 120`: `_build_ui()` sets
   `self.viz.setMaximumHeight(self.VIZ_NORMAL_MAX_H)`, and the `set_compare_mode(False)` branch uses
   it in place of `WIDGET_MAX_H`; compare mode stays `VIZ_COMPARE_H = 104`;
3. `WAVE_BAR_HEIGHT` in `symmix/ui/viz.py` 76 → **68** (another 8px saved; `(68−22)/2 = 23 ≥
   WAVE_AMP_MAX(16)`, so peak amplitude is not flattened);
4. result (1200×680 normal mode): header 35 / viz 120 / transport 62 / waveform 68 / playlist 288 →
   list viewport **207px ≈ 4.7 rows**; at 1400×900 the viewport is 427px ≈ 9.7 rows (with lyrics on,
   about 1.5 rows at 1200×680 and about 6.4 rows at 1400×900 — 136px of lyrics is a fixed height).
5. tests: `tests/test_next_preview.py` gained
   `test_default_window_shows_at_least_four_playlist_rows` (viewport ≥ 4×44 at 1200×680,
   `viz.height() ≤ VIZ_NORMAL_MAX_H`, header < 53px), and the toggle / default-off cases pin
   `viz.maximumHeight() == VIZ_NORMAL_MAX_H`; the other 25 cases became 26, total **1058 cases**.
   Screenshot review: `01_idle.png` (4 rows + half), `13_compare_off.png` (4 rows), `02b_lyrics.png`
   and `12_compare_on.png` show no overlap.

**Follow-up (T149 cont. / T150, currently 1058 cases)**: 120px was judged by the user as "the spectrum
/ ripples got a lot smaller", so it became `120 + ROW_HEIGHT` (44) = **164px** (rather than squashing
the visualisation, show one row fewer); and the fault where collapsing the playlist with ☰ left freed
height not taken by the live waveform (a blank band in the middle of the left column) was fixed too,
see T150.

<a id="t150"></a>
## T150. The capped live waveform is too small / collapsing the playlist leaves a big blank

**Symptom**

* at 1200×680 in normal mode, after T149 capped the live waveform at 120px the spectrum bars /
  oscilloscope were much shorter than before the font enlargement; the user reported "a lot smaller"
  and wants it taller (rather, show one row fewer in the playlist);
* after collapsing the playlist with ☰, the freed space was not taken over by the live waveform: the
  spectrum / oscilloscope stayed at the old cap with a big blank background / an empty band below, as
  if part of the interface were missing.

**Measured and root cause**

Measured at 1200×680 (`QT_SCALE_FACTOR=1`, offscreen): left column 613px, with the fixed blocks header
35 / transport 62 / waveform 68 / gaps 3×10 = 30, the rest going to the live waveform and playlist:

| State | Live waveform | Playlist | Note |
|---|---:|---:|---|
| normal, list shown (T149's 120px version) | 120 | 355 (viewport 207 ≈ 4.7 rows) | user finds the spectrum / ripples too small |
| normal, list shown (T149 cont.'s 164px version) | **164** | 244 (viewport 163 ≈ 3.7 rows) | still fully shows 3 rows; about 5.9 rows at 1400×900 with lyrics |
| normal, list collapsed with ☰ (old) | 120 (stuck at the cap) | 0 | available height should be 418px, **298px spread out as blank by the layout** |
| normal, list collapsed with ☰ (fixed) | **418** | 0 | the live waveform takes all the freed height, no empty band |

Two root causes: ① the cap was a hard-coded 120px, unrelated to the playlist's visibility; ② with the
list hidden the left column's only stretchable item is the live waveform, but `setMaximumHeight(120)`
pinned it, so `QVBoxLayout` could not give it the extra 298px and could only leave a big blank in the
layout.

**Fix (T149 cont. / T150)**

1. `symmix/ui/main_window.py`: `VIZ_NORMAL_MAX_H = 120 + ROW_HEIGHT` (importing
   `playlist_panel.ROW_HEIGHT` = 44, giving **164px**), writing "trade one track row for visualisation
   height" as an explicit formula;
2. added `MainWindow._sync_normal_viz_cap()`: cap `VIZ_NORMAL_MAX_H` when the list is shown, raised to
   `WIDGET_MAX_H` when the list is hidden; compare mode (`chk_compare` ticked) and a closed window
   return directly; afterwards `layout.invalidate()` + `_schedule_fit()`, so compare mode's height
   arithmetic is recomputed;
3. three call sites: `toggle_playlist_panel()`, the `set_compare_mode(False)` branch, and the
   `Show`/`Hide` events for `playlist_panel` in `eventFilter()` (covering paths that call
   `setVisible()` directly, such as restoring from fullscreen);
4. tests: `tests/test_next_preview.py` replaced the four-row case with
   `test_default_window_gives_one_more_row_to_the_live_panel` (cap == 120+ROW_HEIGHT, viz reaches the
   cap, 1200×680 still ≥3 rows, 1400×900 with lyrics ≥5 rows) and added
   `test_hiding_playlist_lets_the_live_waveform_take_the_freed_height` (no gap on either path: the
   button / direct `setVisible`, compare mode still pinned at 104px); 26 → **27 cases**, total
   **1058 cases**. Screenshot review: `13_compare_off.png` (viz 164, list about 3.7 rows),
   `07_no_playlist.png` (viz filling the whole column), `02b_lyrics.png` and `12_compare_on.png` show
   no overlap.

Most of the traps in this project were not "read out of the code" but forced out by the process
below. When a new problem comes up, follow it:

1. **First work out whether it is a Python exception or a native crash.**
   Traceback / an entry in `symmix_error.log` → Python level; the process vanishing with an empty log →
   go to Event Viewer and look for `0xc0000005` (see [T7](#t7)).
2. **Quantify the symptom.** Do not say "a bit laggy": measure "469 ms/frame" or "xruns = 37", then
   write that number as a test assertion (`test_render.py` and `smoke_audio_ui.py` came about this
   way).
3. **Write a minimal reproduction.** Without starting the whole interface, call `AudioEngine.load()` /
   `move_file()` / `VizWidget.render()` from a 20-line script, to confirm whether the problem is in the
   engine, in pure logic or in the UI.
4. **Bisect the scene.** Turn the visualisation off and see whether it still stutters (separating
   drawing from audio); switch to wav and see whether it still errors (separating the decoder from the
   file); change the sample rate and see whether the crash reproduces (separating stream reuse from
   open/close).
5. **Pin it down right after fixing.** What can be automated goes into `pytest` (including quantified
   thresholds); what cannot goes into a `tests/ui_smoke.py` screenshot plus a record in this document of
   "how it was found back then", so the same class of problem does not cost another round of time.

<a id="t151"></a>
## T151. A deleted favorites folder comes back by itself when settings are saved

**Symptom**

In "Settings → Music / Image folders" the user deleted the two materialized rows
`Symmix收藏音乐` / `Symmix收藏图片`, clicked "Save", opened Settings again, and those two rows were
back — they could not be deleted however often they were removed; and after every materialize they
came back too.

**How it was confirmed**

* `favorites_music_dir` / `favorites_image_dir` in `config.json` still point at those two folders;
* at the end of `MainWindow._apply_settings()` there is an unconditional call to
  `MainWindow._sync_favorite_dirs()`, and `open_settings()` calls `_apply_settings()` on Save no
  matter what the user changed; that function calls `dirs.plan_add()` for each
  `favorites_*_dir` and, seeing the folder not in the list, adds it back;
* `_materialize_done()` calls the same function too (topping the list up once more when a copy
  finishes).

**Root cause**

early T99 designed "Materialize favorites" as "after copying, automatically add the favorites folders
to the list so they show up at once", and put the sync into every settings save. Later the user made
it explicit: favorites folders are only **export destinations** (a backup drive / another folder) and
should not become part of the library / photo wall by default. As long as `favorites_*_dir` is
configured, the two rows the user manually deletes from the list will certainly be added back by the
next `_apply_settings()`.

**Fix**

1. deleted `MainWindow._sync_favorite_dirs()`, removed the calls in `_apply_settings()` and
   `_materialize_done()`, and the "added to playback folders: …" fragment of the receipt;
   `_materialize_done()` only rescans **the current list** when files landed on disk.
2. the note in Settings → "Favorites folders" became: "These two folders are only export
   destinations and are not added to the music / image folders above automatically; to see them in
   the playlist and photo wall, add them yourself on the corresponding folder pages."
   (`i18n_catalog` English synced)
3. docs synced: invariant 39, the "Materialize favorites" section of both READMEs, CHANGELOG.
4. `tests/test_materialize.py`: deleted 3 `_sync_favorite_dirs` cases and added 3 regressions:
   after configuring favorites folders `_apply_settings()` does not change the folder list; after
   deleting the favorites folders from the list, consecutive `_apply_settings()` calls keep them
   deleted; materializing copies to both sides while the favorites folders are still not in the list.
   28 → **27 cases**, total **1058 cases**.

**Now pinned down**

* `symmix/ui/main_window.py` (no longer syncing the folder list automatically),
  `symmix/ui/settings_dialog.py`, `symmix/ui/i18n_catalog.py`, `symmix/config.py`,
  `symmix/materialize.py`.
* 3 T151 regression cases in `tests/test_materialize.py`.
* `AGENTS.md` invariant 39 (②), `README.md` / `README.zh-CN.md`, `CHANGELOG.md` and this index.

<a id="t152"></a>
## T152. Online lyrics used non-public web endpoints, queried the network automatically, with too high concurrency and an unclear client identity

**Symptom / background**

for coverage, the early online lyrics feature called Lyrics site A's web JSON interface
(`music.lyricswebsitea.com/api/...`) and Lyrics site B, and with "Enable lyrics" on it automatically queried online
first when tracks changed before falling back to on-device recognition; the default concurrency was
10, with no request interval and no 429 handling. Calling non-public web interfaces without an API key
or clear public documentation, querying the network automatically and making unrestrained requests
carries risks around interface stability, the provider's terms and public statements (privacy /
compliance / public release description); the user also cannot see when the network is accessed.

**Root cause**

1. `lyrics_online.py` had `SOURCE_SITE_A` / `SOURCE_SITE_B` and their fetchers, with
   `DEFAULT_SOURCES` fixed to those three; earlier T130 also tied network access to the master switch,
   and `_maybe_auto_lyrics()` would call the online task first by itself.
2. `OnlineLyricsJob` opened 10 concurrent routes, and `_http_get_json()` only carried a simple UA,
   with no rate limit and no retry semantics.
3. the tests carried real lyric samples, which should be replaced with fictitious text before going
   public.

**Fix (final implementation = LRCLIB only, manually triggered, rate-limited)**

1. **Only the LRCLIB public API is kept**: the Lyrics site A / Lyrics site B adapters, constants and
   `_FETCHERS` entries are deleted; `DEFAULT_SOURCES = BUILTIN_SOURCES = ("lrclib",)`, and
   `SOURCE_URLS` holds only `https://lrclib.net`.
2. **Fully manual triggering**: `_maybe_auto_lyrics()` lost its automatic online branch and only does
   local collection and on-device recognition; `OnlineLyricsJob` starts only when the user explicitly
   chooses "Search lyrics online (LRCLIB)" in the "Regenerate" source dialog (with an empty track too,
   "Regenerate" can be clicked as the manual entry); `_lyrics_empty_hint()` / the Settings page / the
   "About" copy were updated in step.
3. **Compliant client**: `USER_AGENT` carries `Symmix/<version> (<project home>; ...)`;
   `_http_get_json()` calls `_throttle()` before each request (`MIN_REQUEST_INTERVAL = 0.75` seconds
   per request, about 80 per minute, below LRCLIB's guidance of about 90 per minute for identified
   clients); on 429 / 503 it parses `Retry-After` (seconds or an HTTP date) and retries at most
   `MAX_HTTP_RETRIES = 2` times with each wait capped at 30 seconds; only title / artist / duration
   are sent, audio is never uploaded.
4. **Config v23 → v24**: `lyrics_online_parallel` narrowed to **1\~5, default 2** (the old default 10
   migrates to 2, hand-edited out-of-range values are clamped); the no-longer-needed
   `_online_attempted` is deleted; the Settings note became LRCLIB-only / manual triggering /
   rate-limited.
5. **Tests and samples**: `tests/test_lyrics_online.py` now asserts only LRCLIB, that the old sources
   are deleted, the UA, the 0.75-second throttle, the 429 `Retry-After` retry, the config v23 → v24
   migration, **that the automatic path never goes online even with a UI**, and the Settings page copy
   and greyed state; `tests/test_lyrics_panel.py` now pins that "Regenerate" is clickable with an
   empty track; real lyric samples were replaced with fictitious text. Still **29 cases** (2 old source
   cases deleted, 2 throttle / retry cases added), total **1058 cases**.

**Now pinned down**

* `symmix/lyrics_online.py`, `symmix/config.py`, `symmix/ui/main_window.py`,
  `symmix/ui/lyrics_panel.py`, `symmix/ui/settings_dialog.py`, `symmix/ui/i18n_catalog.py`.
* `tests/test_lyrics_online.py`, `tests/test_lyrics_panel.py`, `tests/test_lyrics_regenerate.py`,
  `tests/test_settings_ranges.py`, `tests/test_random_colors.py`.
* `AGENTS.md` invariant 40 (⑮), `README.md` / `README.zh-CN.md`, `CHANGELOG.md` and this index.

<a id="t153"></a>
## T153. Slow songs: the first line is 4–5 s late; the token timestamp is the real start of the voice

**Symptom**

《人物I - 歌曲B》 starts singing 「示例歌词第一句十个字」 at about 1 second, yet the first line of the
on-device `.lrc` is `[00:05.36]`, so the lyric highlight lags the sound by 4\~5 seconds; later lines
also generally come about 0.5\~0.7 seconds earlier than the real voice. The user suspected a recent
regression or a random one; in fact slow songs are all affected by the same formula.

**How it was confirmed**

* running whisper.cpp directly and looking at the raw output:
  `[00:00.00 --> 00:06.36] 示例歌词第一句十个字`, with the `.lrc` start at `00:00.00`; the same
  stderr's end time `6.36` is accurate.
* opening the full JSON from `-ojf` to look at token timestamps: the first real token after `[_BEG_]`
  is 「你是」 with `offsets.from = 710` (0.71 seconds), 「我」 1.48 seconds … the second real token
  「让」 6.85 seconds.
* recomputing the old formula: `estimate_speech_seconds("示例歌词第一句十个字")` by 10 characters ×
  0.092 s ≈ 1.00 s, and `6.36 − 1.00 = 5.36`, matching the screenshot character for character.

**Root cause**

1. whisper.cpp's `.lrc` / segment-level timestamps only give "segment start, segment end", which is
   not the real start of the voice: the first segment's start is often squashed to `0.00` by a long
   intro, and later segments' starts usually take the previous segment's end point (also early).
2. `retime_leading_silence()` added in T122 inferred the first line's start with "segment end −
   character count × 0.092 s", an estimate that only suits fast, near-recitation speech. A slow song
   can sing 10 characters over 5 seconds, yet it is estimated at 1 second, pushing the first line
   almost to the end of the sentence. It is not a recent regression nor random: every slow song whose
   first segment start is ≤ 0.75 s hits it.
3. later sentences do not go through the first-line correction and take the `.lrc` segment start
   directly, so they generally come about half a second before the real token start.

**Fix**

1. `asr._whisper_args()` adds `-ojf` alongside `-olrc`, making whisper.cpp output the full JSON with
   `tokens`.
2. added `asr.parse_full_json()`: reads `transcription[*].tokens[*].offsets.from`, skipping special
   tokens like `[_BEG_]` / `[_TT_...]`, and takes the first real token's start per segment; the
   sentence text still uses the segment-level `text` (token text in the JSON may split Chinese
   characters in half). Bad JSON / empty content returns an empty list, never throwing.
3. `asr._pump()` prefers the JSON token lines; only when the JSON file is missing or parsing yields
   nothing does it fall back to the old `.lrc` + `retime_leading_silence()` logic. The prefix rerun
   (T125) also goes through `_pump()`, and token times plus the 10-second offset are still accurate.
4. measured new output for the same song's first 40 seconds:
   `0.71 / 6.85 / 12.32 / 18.44 / 24.37 / 28.70 / 31.86`, matching the actual voice onset and each
   sentence's start in the audio; old `.lrc` files are not rewritten automatically — click
   "Regenerate" once in the lyrics panel.

**Now pinned down**

* `symmix/asr.py` (`-ojf`, `parse_full_json()`, `_first_token_start()`, `_pump()` preferring token
  lines, `retime_leading_silence()` demoted to a fallback).
* `tests/test_asr.py` 49 → **51 cases**: `parse_full_json()` taking the first token start / skipping
  special tokens / bad JSON not throwing; `_pump()` taking 0.71 and 6.85 instead of 5.36 in the
  《歌曲B》 sample, and asserting `-ojf` is in the arguments.
* total **1058 → 1060 cases**; `AGENTS.md` invariant 40 (⑨), `README.md` / `README.zh-CN.md`,
  `CHANGELOG.md` and this index synced.

<a id="t154"></a>
## T154. Lyrics source priority is unclear / several local copies are silently mis-picked / the automatic flow never queries online first

**Symptom**

* the user asked "why does this song use the sidecar `.lrc` instead of the lyrics embedded in my
  file? Which one actually takes priority?": the old automatic order in `_load_lyrics()` was
  "mirror → sidecar → reference folder → embedded", the opposite of the expected "embedded → sidecar
  → reference folder".
* when one song has embedded lyrics and a sidecar / reference copy at the same time, the program
  **silently picked one** and wrote it into the mirror; the user neither knew another version existed
  nor had a chance to choose; and after choosing once there was nowhere to remember it.
* "Regenerate" merged sidecar and embedded into one `builtin` option, so when a `.lrc` sits beside the
  song the embedded lyrics were invisible; several sources were also mixed together at the top level,
  with no way to switch to another local copy.
* with no local lyrics at all, the automatic path ran on-device recognition straight away (minutes)
  without querying LRCLIB once after the "auto-fetch lyrics wait".

**Root cause**

1. `_load_lyrics()` used the old order (sidecar first, as set in T122) and wrote the first copy found
   with `copy_*` straight to disk, with no "list the candidates first" step.
2. `lyrics_store.index.json` only recorded "the one in effect now", with no candidate set and nowhere
   to remember the user's confirmed choice.
3. `_available_regenerate_choices()` compressed the source into two values `builtin` / `reference`,
   unable to express "embedded / which sidecar / which reference copy" nor each one's timeline / line
   count.
4. after T152 the automatic flow only did on-device recognition; `_continue_after_online()` called
   back into `_maybe_auto_lyrics()`, and letting it go online automatically would form the loop
   "online → no result → online again".

**Fix (T154)**

1. **Priority fixed and centralised into one read-only probe**:
   `lyrics.collect_local_lyrics_sources()` returns candidates in the order **embedded → same-name
   files beside it (all `.lrc/.srt/.txt`) → reference folder**, carrying
   `kind/path/name/timed/lines/placeholder/key`; the mirror (edited copy / confirmed choice) is still
   put first by `_load_lyrics()`, so "hand-edited / confirmed" always takes priority.
2. **Never pick on its own when there are several**: on seeing several with no valid `source_choice`,
   `_load_lyrics()` only records `source_candidates` / `source_candidates_sig` (in-memory
   `_lyrics_pending_local` + `index.json`) and returns empty; the current track accumulates actual
   playback time under the wait, and when due `_resolve_pending_local_lyrics()` asks once; background
   tracks only record without popping a dialog, and headless takes the first. The chosen one is
   written to `source_choice` / `source_choice_sig` and stays preferred forever as long as it is
   still a candidate (a newly appearing higher-priority source does not override it; if the mirror is
   lost it is rebuilt according to the choice).
3. **Automatic flow**: no local lyrics → wait expires → if not headless and the master switch is on,
   `_online_attempted` guarantees **one online query per song per round** → a strong match with a
   timeline is adopted directly; plain text / no result / failure → `_start_auto_asr()`;
   `_continue_after_online()` goes straight to on-device and no longer calls back
   `_maybe_auto_lyrics()` (retrying after a recognition failure does not return to online either).
   Headless still never goes online.
4. **Two-level choice on "Regenerate"**: added `ui/lyrics_source_dialog.py`
   (`RegenerateChoiceDialog` + `LocalLyricsChoiceDialog`). The top level has three fixed options
   "local lyrics / online (LRCLIB) / generate locally", with the local button written by 0 / 1 /
   several copies as "Local lyrics (no usable source, disabled)" / "Local lyrics (embedded lyrics)" /
   "Local lyrics (N available)"; with local chosen and several copies, a second-level list opens
   showing type / filename / timed or not / line count, with the previous choice only highlighted as
   default and changeable. Cancelling the second level or the top level touches no old lyrics and
   does not fall through to online or on-device generation; a single local source is adopted
   directly.
5. **Settings states the limits**: the wait item was renamed "Auto-fetch lyrics wait (10\~30 s)",
   explaining it covers both automatic online lookup and on-device recognition and asks when several
   local copies exist at expiry; the online concurrency note states that 0.75 seconds is a global
   throttle (it does not get faster with a higher concurrency setting), the 429/503 backoff, and the
   two entries automatic / manual.

**Now pinned down**

* `symmix/lyrics.py` (`LocalLyricsSource`, `collect_local_lyrics_sources()`,
  `local_sources_signature()`), `symmix/lyrics_store.py` (`source_candidates` / `source_choice`
  optional fields, `remember_*`, `put()` clearing old fields), `symmix/ui/lyrics_source_dialog.py`
  (new), `symmix/ui/main_window.py` (`_load_lyrics` / `_resolve_pending_local_lyrics` /
  `_maybe_auto_lyrics` / `_continue_after_online` / `_available_regenerate_choices` /
  `_collect_source_lyrics`), `symmix/ui/settings_dialog.py` and `i18n_catalog.py` (copy + English).
* a new `tests/test_lyrics_sources.py` with 12 cases; `tests/test_lyrics_online.py` changed the
  automatic flow to "after waiting, query online once then on-device" and pins the Settings note;
  `tests/test_lyrics_pipeline.py` updated the top-level option assertions.
  Total **1060 → 1072 cases**.
* `AGENTS.md` invariant 40 (⑲), both READMEs, `CHANGELOG.md` and this index synced.

<a id="t155"></a>
## T155. 6 compare rows by default is crowded, 10 rows are unreadable, and right-click can only compare what plays next

**Symptom**

* "Compare" defaulting to 6 rows (1 playing + 5 compared) already crowds the left column badly; the
  range could go up to 10 rows, squeezing row heights down to 26\~52px so the peaks look like a thin
  band and loudness cannot be compared at all.
* the playlist right-click menu only had "add to existing playlist / create new playlist / maintain
  playlists"; to compare a specific few tracks (or a few tracks + the current one) on one screen you
  could only wait and hope they happened to be among "what plays next".
* when opening a compare group temporarily, writing `compare_mode` / `compare_rows` into the config
  along the way would make the next launch reuse a one-off choice, quietly overwriting the user's
  saved defaults.
* with 5 tracks selected the right-click menu still carried "compare with currently playing music",
  and with 1 selected it showed "compare these 1 track": although greyed and unclickable, they take a
  row and look like "the feature exists but is unavailable right now", which misleads (user feedback
  from testing; with 5 selected the former is over the limit and with 1 selected the latter has
  nothing to compare, so neither should appear in the menu at all).

**Root cause**

1. `compare_rows`'s range is 2\~10 with default 6, yet the panel has one single row height / amplitude
   criterion (`WAVE_AMP_MAX`): with many rows each only has 30\~50px left, and with few rows the space
   is not given back to the waveforms either.
2. `NextUpPanel` only knows "what plays next" from `peek_next()`, with no way to express "fix this set
   of paths".
3. the right-click menu had no compare entry; reusing `set_compare_mode(True)` / changing
   `compare_rows` temporarily would persist into `config.json`, turning a temporary session into a
   persistent setting. And adding both compare items to the menu and then `setEnabled(False)` still
   leaves an invalid one taking a row (grey text is not obvious enough in a dark menu), read as "the
   feature exists".

**Fix (T155)**

1. **The config is narrowed to 2\~5, default 2** (`config.py`: `COMPARE_ROWS_MIN/MAX = 2/5`,
   `COMPARE_ROWS_DEFAULT = 2`, `DEFAULTS["version"] = 25`, v24 → v25 migration: 3 kept, 6 / 10
   clamped to 5, invalid values back to 2). 2 is "currently playing + 1 to compare", 5 is the ceiling
   (1 playing + 4 compared); 1 is still not offered.
2. **Fewer rows means bigger rows, always equal height and amplitude on one screen**: `NextUpPanel`
   gained `MAX_ROWS = 4` / `TOTAL_ROWS = 5`, `ROW_MAX_H_2 = 96` / `ROW_MAX_H_3 = 76` /
   `ROW_MAX_H_MANY = 52`, `AMP_CAP_2 = 32` / `AMP_CAP_3 = 24` / `AMP_CAP_MANY = 16`, banded uniformly
   by `row_max_height(rows)` / `row_amp_cap(rows)`; `_fit_compare_frame()` takes the band by the
   number of rows actually visible — at 1200×680 about 96px for 2 rows, 76px for 3, 52px for 4, and
   5 rows slightly shrink to about 48px because the total height is insufficient (still equal height
   and amplitude, never taller than 4 rows), with the extra height going to the live waveform /
   playlist by the existing priority.
3. **The context menu lists only currently valid sibling actions** (not a submenu):
   `_compare_selection_state()` decides which entries appear in `track_context_menu()` — an invalid
   one is not added to the menu at all (not greyed), and when both are invalid not even the separator
   is added:
   * "Compare with currently playing music": the current track is playing and **not** in the
     selection, with 1\~4 selected (current + selection = 2\~5); when the current track is already in
     the selection this entry is not shown ("compare these N" already keeps the current first, so
     it duplicates);
   * "Compare these N tracks": 2\~5 selected compared with each other.
   So selecting 1 track never shows "compare this 1 track", and selecting all 5 never shows the
   over-limit grey "compare with currently playing music".
4. **A fixed group draws only the selected tracks**: `NextUpPanel.set_fixed_paths()` pins a set of
   paths and `refresh()` takes the fixed branch, neither reading `peek_next()` nor filling rows; row
   1 is always the current track (clicking another in the group only moves the current to row 1).
   `compare_selected()` first calls `play_index(first, autoplay=True, manual=True)` to play the
   earliest selected track when the current is not in the selection; when it already is, playback is
   not restarted.
5. **The session is temporary and never writes config** (`_fixed_compare_paths` /
   `_fixed_compare_prev_on`, invariant 44): if Compare was off on entry, `set_compare_mode(True,
   save=False)`; on exit the whole block collapses; if it was on, exiting returns to normal automatic
   compare using the saved `compare_rows`. `compare_with_current()` / `compare_selected()` /
   `_start_fixed_compare()` never write `compare_rows`, and a temporary opening does not write
   `compare_mode` either; saving settings during a session does not interrupt it (`_apply_settings()`
   only syncs the hint text).
6. **Exit conditions**: `_refresh_preview()` calls `_validate_fixed_compare()` — playback leaving the
   group / fewer than 2 tracks left in the list / the current track gone / members vanishing after a
   rescan all make `_leave_fixed_compare()` restore as before (collapsing the whole block if Compare
   was off originally); the user unchecking the "Compare" checkbox ends the session and drops the
   fixed group too. While a fixed group exists, `_compare_short_text()` returns an empty string: what
   is on screen is exactly what the user picked, so there is no "fewer rows than Settings".
7. the "About" sentence was synced to "compare 2\~5 whole-track static waveforms side by side"
   (`i18n_catalog` Chinese and English changed together).

**Now pinned down**

* `symmix/config.py`, `symmix/ui/viz.py` (`MAX_ROWS` / `TOTAL_ROWS` / banded row heights and
  amplitude caps / `set_fixed_paths()` / the fixed branch of `refresh()`),
  `symmix/ui/main_window.py` (context menu, `compare_with_current()` / `compare_selected()`, the
  temporary session state machine, adaptive `_fit_compare_frame()`), `symmix/ui/settings_dialog.py`,
  `symmix/ui/i18n_catalog.py`.
* a new `tests/test_fixed_compare.py` with 12 cases: config and the v24 → v25 migration, the menu
  showing only valid compare items (1 selected means no "compare this 1 track", 5 selected means no
  grey "with current", no duplicate when the current is in the group), triggering starts a fixed
  session and writes no config, the current goes first, `compare_selected()` auto-plays the first
  track, no restart when the current is in the group, a temporary 5 rows does not change the saved 3
  and returns to automatic compare on leaving, re-arranging when the track changes within the group,
  exiting when members vanish after a rescan, each band's row height / amplitude cap, and 2 rows > 3
  rows > 4\~5 rows in real height.
* `tests/test_compare_rows.py` / `test_next_preview.py` / `test_settings_ranges.py` /
  `test_wave_colors.py` updated to the 2\~5 criteria; the compare case in `tests/dpi_probe.py` uses 5
  rows for the most complex height arithmetic. Total **1083 cases** (a new
  `test_fixed_compare.py` with 12 cases).
* `AGENTS.md` invariants 28 / 29 / the new 44, both READMEs, `CHANGELOG.md` and this index synced.

<a id="t156"></a>
## T156. After a music folder is removed or cleared, playlist entries outside the library still show and still play

**Symptom**

* after removing a music folder from the list in Settings (or unchecking it), the playlist records
  remain, and the list still carries songs from that folder that still play when clicked; those files
  are currently outside the library, yet the playlist looks unaffected.
* more extremely: after clearing **all** music folders and rescanning, the Settings page's music
  folder list is already empty, yet "Play playlist" still shows the old songs and clicking play still
  plays them; the playlist count in the menu still shows the old number too.
* the user reads this as "the playlist did not delete automatically, and some files in the playlist
  were deleted while others were not — inconsistent state".

**Root cause**

when `MainWindow._music_tracks()` maps a user playlist to tracks, besides taking tracks by path from
`_all_tracks` (the scan result of currently enabled music folders), there was also a fallback:

```python
elif os.path.isfile(str(raw)):
    out.append(Track(path=str(raw)))
```

Its intention was "the file is on disk but was just moved in and not rescanned yet, still give a
playable track". But `os.path.isfile()` only looks at the file itself, **without checking at all
whether this path still belongs to a currently enabled music folder** (nor whether the file has been
scanned into the current library). So after a folder is removed / cleared, as long as the file still
lies on disk, the playlist view builds a fresh `Track` from the raw path and puts it back on the list:
it shows, it plays, and the menu count is always computed from the raw records — inconsistent with the
"show only tracks that match the current library" criterion of the "All / Favorites" views.

**Fix (T156)**

1. **The `os.path.isfile()` fallback is gone**: added
   `MainWindow._playlist_tracks_in_library(item)`, which only takes the intersection of the playlist
   records and `_all_tracks` via `fav_store.path_key()` (`_all_tracks` only contains files scanned
   from currently enabled music folders); the playlist branch of `_music_tracks()` uses it directly.
   The raw playlist records stay in `data\playlists.json` (user data is not auto-deleted) and come
   back in the original order once the original folder is added back and rescanned.
2. **The menu count follows the current library**: `_push_playlists()` attaches the filtered `tracks`
   and the raw `total_count` to each playlist handed to the panel;
   `PlaylistPanel.set_playlists()` / `_rebuild_playlist_menu()` count only playable entries, and when
   raw records exist but not one is playable right now it shows
   "{name} (no playable songs right now)" and greys it out, instead of "(N tracks)" opening to 0 or
   pretending "(empty)". Greyed text must use the theme's `MUTED` grey and must not light the accent
   background on hover (`theme._QSS` gained the theme text colour for `QMenu::item` +
   `QMenu::item:disabled` / `:disabled:selected`, the latter two written after `:selected`),
   otherwise a disabled item still shows in a highlight colour and looks clickable. `_library_ready()`
   calls `_push_playlists()` after a rescan to refresh the menu.
3. **The empty view has two wordings**: when a playlist's raw records are non-empty but the current
   intersection is empty, `_empty_hint_text()` writes "the songs in this playlist are all outside the
   current music folders: add the original folders back in Settings → 'Music folders'; the playlist
   records are kept and will reappear once the files are scanned"; the "still empty" receipt of
   `play_playlist()` likewise became "the N songs in playlist 'X' are all outside the current music
   folders…". A truly empty playlist never added to keeps the original "right-click to add" hint.

**Now pinned down**

* `symmix/ui/main_window.py` (`_playlist_tracks_in_library()`, `_music_tracks()`,
  `_push_playlists()`, `play_playlist()`, `_empty_hint_text()`, `_library_ready()`),
  `symmix/ui/playlist_panel.py` (`set_playlists()` keeping `total_count`, the menu labels),
  `symmix/ui/i18n_catalog.py` (English for the three new sentences).
* `tests/test_user_playlist_ui.py` gained 2 cases (22 in total):
  * after clearing all music folders and rescanning: playlist records not deleted, the list empty,
    the menu showing "no playable songs right now" and greyed, and both the empty view and the
    switching receipt saying "outside the current music folders";
  * removing only one folder (the other still there): the playlist keeps only the track still in the
    library (out-of-scope files still on disk are not pushed back), the menu count becomes 1, and
    adding the folder back restores all tracks in the original order.
* total **1085 cases**. `AGENTS.md` invariant 43 / both READMEs / `CHANGELOG.md` synced.

<a id="t157"></a>
## T157. With a multi-selection you can only delete one by one and cannot batch-mark instrumentals

**Symptom**

* the playlist plainly supports Ctrl / Shift multi-select, yet the right-click menu only had the
  playlist and "Compare" entries; deleting the selected few at once meant clicking the row-end
  "Delete" one by one; "open folder" and cleaning up in Explorer was the only way to do it in bulk.
* marking a batch of instrumentals as instrumental also meant switching to each one and clicking
  "This is instrumental" on the lyrics card.
* calling the single-track `delete_track()` in a loop directly would rebuild the whole list, write
  `config.json` and flash a status line for every song, and when deleting the currently playing track
  it would compute "the next track" as another song that is also about to be deleted.

**Root cause**

the right-click menu is assembled only by `track_context_menu()` with the three playlist items and
the compare actions; deleting / marking instrumental had only single-track entries (the row-end
button, the lyrics card button), with no batch method.

**Fix (T157)**

1. **The two batch actions appear only with 2 or more selected**: `track_context_menu()` collects
   valid indices with `_batch_track_indices()`; with `≥2` it adds "Delete selected N tracks…"
   (always last in the menu) and, when the lyrics feature is on, "Mark selected N tracks as
   instrumental…"; a single track still uses the original entries, no new shortcut is added, and the
   `Delete` key still deletes nothing.
2. **The confirmation defaults to No**: both use `QMessageBox.Yes | No` with default `No`; headless
   shows no modal and proceeds as confirmed (tests can shortcut with `confirm=False`); cancelling
   touches not one byte.
3. **`MainWindow.delete_tracks(indices, confirm=True)` does not loop the single-track delete**:
   first resolve indices → paths, delete the non-current tracks first and **the currently playing one
   last** (so `_next_path_after()` sees a list with the other selected items already removed); a
   missing file is only removed from the list and counted; a file that fails to delete stays in the
   list with the red bar + status line `seconds=0` pinned (naming the file and the reason); finally
   the list is refreshed once, config written once and one receipt sent; favorites / user playlists /
   lyrics tasks and mirrors are cleared for the tracks **really removed** via
   `_forget_removed_tracks()` + `_purge_lyrics_for_deleted_track()`.
4. **`MainWindow.mark_selected_instrumental(indices, confirm=True)`**: shares
   `_cancel_lyrics_work_for()` with the single-track path (stop on-device / online / queued / wait
   countdown; late results ignored via `_lyrics_cancelled`); already marked with no active task is
   skipped and counted; the rest are written in one pass with
   `LyricsStore.mark_instrumental_many()` (`forget(..., save=False)` + `put(..., save=False)` + a
   final `save()`), refreshing the row-end icons once; if the currently playing track is in the
   selection the lyrics panel's conclusion / progress is withdrawn in step. The confirmation states
   that the program's lyric files (including edited copies) will be deleted while the audio and any
   neighbouring `.lrc` stay untouched; mistakes can be fixed per track on the lyrics card with
   "Regenerate / Edit lyrics".
5. **Chinese and English catalogue**: the menu, confirmation dialogs and success / failure receipts
   for deleting / batch instrumental were all added to `i18n_catalog.CATALOG`.

**Now pinned down**

* `symmix/lyrics_store.py` (`forget(..., save=False)`, `mark_instrumental_many()`),
  `symmix/ui/main_window.py` (`_batch_track_indices()`, `delete_tracks()`,
  `_forget_removed_tracks()`, `_batch_delete_summary()`, `_show_delete_tracks_result()`,
  `_cancel_lyrics_work_for()`, `mark_selected_instrumental()`, the two right-click menu items),
  `symmix/ui/i18n_catalog.py`.
* `tests/test_delete.py` 14 → 20 cases (the menu appears only with multi-select, cancelling changes
  nothing, with the current + next both selected it continues with a surviving track, a partial
  failure keeps files and pins, already-missing files are removed and counted, favorites / playlists
  / lyrics cleanup); `tests/test_lyrics_instrumental_manual.py` 9 → 12 cases (the menu toggle,
  skipping already-marked + clearing the edited copy while audio / sidecar stay untouched + persisted,
  the confirmation defaulting to No and headless showing no dialog). Total **1094 cases**.
  `AGENTS.md` invariant 45 / both READMEs / `CHANGELOG.md` synced.

<a id="t158"></a>
## T158. A pure piano track gets `Terima kasih telah menonton` and other invented “lyrics” from Whisper

**Symptom**

* the pure piano track `Sample_Piano_02_B.mp3` (256 seconds, tag `genre=Piano`) generated by CapCut,
  after on-device recognition produced 9 lines of lyrics:
  `I am so happy to be able to share my life with you all` (repeated 3 times),
  `Terima kasih telah menonton!` (repeated many times),
  `Sampai jumpa di video selanjutnya`; those are what the Edit lyrics dialog shows, with
  `index.json` recording `state=generated`, `engine=whisper.cpp`.
* other instrumentals in the same folder also produced `Zither Harp` (repeated every 30 seconds) and
  `盗音:人物J` (3 times in a row); only the few the user manually clicked "This is instrumental" on
  were marked `state=instrumental`.

**How it was confirmed (no backdoor, the component was not replaced)**

* actually decoding `Sample_Piano_02_B.mp3`: 44.1 kHz stereo → 16 kHz mono, 256.0 seconds,
  `asr.voice_ratio() = 0.00099` (0.1%, far below `VOICE_MIN_RATIO = 0.55`); compared with real voice
  samples `Sample_Song_01_CH.mp3 = 0.0403`, `Sample_Song_02_EN.mp3 = 0.0316`,
  `.shots/asr-exp/song16k.wav = 0.1098`. A piano track has virtually no voice-band energy.
* component hashes checked one by one (consistent with the official release channels):
  * `whisper-bin-x64.zip` (GitHub `ggml-org/whisper.cpp` release `v1.7.6`) has SHA-256
    `0d2eca299c248f965bd0341bcb219db4b433c7f0c0ce2200d4df85765e8156a9`; the local unpacked
    `whisper-cli.exe` / `whisper.dll` / `ggml.dll` / `ggml-cpu.dll` / `ggml-base.dll` hashes match the
    zip members **one by one** (`b7c6dc2e…` / `bbeceed3…` / `f91ef57c…` / `341ed96e…` / `e912e190…`).
  * `ggml-large-v3-q5_0.bin` has SHA-256
    `d75795ecff3f83b5faa89d1900604ad8c780abd5739fae406de19f23ecd98ad1` (1,081,140,203 bytes),
    matching HuggingFace `ggerganov/whisper.cpp`'s LFS oid exactly.
  * `asr.py` only hands the locally decoded 16 kHz PCM temp WAV to `whisper-cli.exe`, never going
    online and never modifying the audio; `downloader.py` only downloads fixed filenames from
    official GitHub / HuggingFace (and domestic mirrors).
* the same phenomenon exists widely in the community (training-data bias / hallucination on
  non-speech segments of the Whisper model, not a backdoor in this program):
  * [bradautomates/claude-video#222](https://github.com/bradautomates/claude-video/issues/222):
    a dialogue-free cartoon was given `Terima kasih telah menonton!` by Whisper, described there as
    "one of Whisper's best-known hallucinations on silence and music", noting the same sentence
    repeats about every 30 seconds.
  * [khairulharu/sos-allert-be#54](https://github.com/khairulharu/sos-allert-be/issues/54):
    silent / ambient-noise recordings recognised as `Terima kasih telah menonton!`, `Hai` and so on.
  * [faisalburhanudin/tutur#7](https://github.com/faisalburhanudin/tutur/issues/7): non-speech
    synthetic audio hallucinated by Whisper into `Terima kasih telah menonton`.
  * [openai/whisper#1783](https://github.com/openai/whisper/discussions/1783) "Whisper Models are
    Poisoned?": users recorded a large model looping channel promo subtitles over silence / soft
    music openings, concluding that subtitle ads are bound to silence / soft music in the training
    data (not a malicious backdoor).
  * [openai/whisper#928](https://github.com/openai/whisper/discussions/928): `Amara.org` subtitles
    and "Thank you for watching" hallucinations as the music fades out.
* further measurement: with `-l auto` on `Sample_Piano_02_B`, whisper.cpp guessed the language as
  `jw` (p=0.306) and emitted `Pancasila` several times in the first 30 seconds; `Sample_Song_01_CH`
  was guessed as `zh` (p=0.996) and produced lyrics normally.

**Root cause**

1. `MainWindow._lyrics_job_done()` used to put
   `if segments: _write_generated_lyrics(...); return` **before** the instrumental check; as long as
   Whisper invented even one segment on a piano track, the instrumental check never ran.
2. `asr.looks_instrumental()` itself also required `not segments`, with no tier for "has segments but
   all hallucination"; the existing `HALLUCINATION_HARD` only covered Chinese subtitle / thanks for
   watching type words, missing foreign-language outro boilerplate like Indonesian, and repetitive
   low-information subtitles like `Zither Harp` or `盗音:…`.

**Fix (T158)**

* `asr.HALLUCINATION_BOILERPLATE` collects multilingual outro boilerplate (Indonesian
  `Terima kasih … menonton` / `Sampai jumpa di video selanjutnya`, English `I am so happy …` /
  `thank(s) for watching` / `see you … next video`, plus Spanish / Portuguese / French / German /
  Russian / Japanese / Korean / Vietnamese); it does **not** hard-delete line by line, only acting on
  the whole batch when the whole result looks like hallucination, so real lyrics containing "thank
  you for watching" are not deleted by mistake.
* added `asr.looks_like_hallucination(segments, duration=…)`: all outro boilerplate, repeated-line
  share ≥ 50%, or a track of ≥60 seconds left with only one sentence (measured on `Zither Harp` /
  `盗音:…`) is judged hallucination.
* `asr.looks_instrumental(segments, ratio, duration=…)`: first requires `ratio < VOICE_MIN_RATIO`
  (if the voice band looks like a voice it never counts), then accepts "empty result" or
  "hallucination result". **Never judge instrumental from a low `voice_ratio` alone**: real voice in
  `Sample_Song_01_CH` is only 0.04, yet its lyrics are dozens of non-repeating real sentences.
* `MainWindow._lyrics_job_done()` moved the instrumental check before writing to disk and passes the
  `seconds` given by `LyricsJob` into the check; on a hit it clears the online candidates and goes
  through `_mark_instrumental()`, writing not one `.lrc`.
* the duplicated dead code left at the end of `asr.py` inside `_pump()` was deleted in passing.

**Now pinned down**

* `symmix/asr.py` (`HALLUCINATION_BOILERPLATE`, `looks_like_hallucination()`,
  `looks_instrumental(..., duration=…)`), `symmix/ui/main_window.py` (the check order in
  `_lyrics_job_done()`).
* `tests/test_asr.py` 51 → 54 cases (recognising a piano hallucination segment, a real voice with low
  ratio not being misjudged, the three-evidence combinations); `tests/test_lyrics_pipeline.py`
  59 → 61 cases (a piano hallucination segment recorded as instrumental without writing `.lrc`, low
  ratio real lyrics written as usual). Total **1143 cases**. `AGENTS.md` invariant 40 / both READMEs
  / `CHANGELOG.md` synced.
* old generated `.lrc` files are not rewritten automatically: click "This is instrumental" or
  "Regenerate" on the lyrics card (the source audio is untouched).

<a id="t159"></a>
## T159. English playlist maintenance window clips its buttons / long playlist names push out of the left column / the single-select context menu also offers delete

**Symptom**

* after switching to English, in the "Manage playlists" window the button text of
  `Remove from playlist` / `Remove from Favorites` / `New…` / `Rename…` / `Export…` / `Delete…` is
  squeezed and clipped in half; the five track buttons packed into one row push the right column past
  860px, which the default window (originally 940×600) cannot hold.
* playlist names were allowed up to 40 characters, and a 20-Chinese-character name was cut off with
  an ellipsis in the left list (the user cannot see the name they typed in full).
* with only one playlist selected in the left column, the right-click menu also offered "Delete
  playlist…", easy to slip and delete a whole playlist.

**Root cause**

* the buttons' `minimumSizeHint()` was not pinned, so `QHBoxLayout` silently narrowed them and elided
  the text when space ran out; the five track buttons in one row had a total width exceeding the
  window's available width.
* the name limit (40) was set for the early, wider left column; the left column's minimum width is
  only 340px, which cannot hold 20 Chinese characters (about 360px).
* the context menu took the same delete branch for single and multiple selection.

**Fix (T159)**

* the window's default size grew to 1200×640 (minimum 1100×560), with the left column's minimum width
  at 460px; the left-column buttons, the track buttons and Cancel / Save all have their minimum width
  pinned to `sizeHint().width()`.
* the five track buttons were split into two rows: the four sort buttons in one row, `Remove from
  playlist / Remove from Favorites` alone on a second row, right-aligned; `btn_remove` re-pins its
  minimum width after switching between the two texts.
* `user_playlists.NAME_MAX` narrowed from 40 to **20 characters** (counted by character, the same
  limit for Chinese / English); the copy changed from 「字」 to "characters", the input shows an error
  immediately when over 20 characters and it disappears as soon as it is back in range.
* the left column's context menu adds the delete entry only with multiple selection (≥2); single
  selection has only export; renaming is still allowed for a single selection.

**Now pinned down**

* `symmix/user_playlists.py`, `symmix/ui/playlist_name_dialog.py`,
  `symmix/ui/playlist_manager_dialog.py`, `symmix/ui/i18n_catalog.py`.
* `tests/test_unified_playlists.py` gained the English button widths, a longest 20-character playlist
  name being visible, and no delete in the single-select context menu; `tests/test_user_playlists.py`
  gained the 20-character boundary (same limit for CJK / Latin);
  `tests/test_user_playlist_ui.py` gained the immediate over-length hint while typing.
* `AGENTS.md` invariant 43 / §8, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` synced.

> T160 corrected two of these: the five track buttons went back to one row; the left column's
> single-select context menu is empty, and deleting requires at least two user playlists.

<a id="t160"></a>
## T160. The Export button in playlist maintenance does nothing / context-menu delete edges / five track buttons split into two rows

**Symptom**

* in "Manage playlists", selecting only "Favorites (2 tracks)" and clicking **Export…** did nothing at
  all, with no Save As dialog either.
* with only "Favorites" selected in the left column there was still "Export selected…" in the
  right-click menu; with Favorites + one user playlist the context menu showed "Delete selected 1
  playlist…" (the user considers delete to need at least two deletable playlists, and favorites do
  not count).
* on the right, the four sort buttons and "Remove from playlist" sat on two rows, not on the same
  horizontal line.
* the four left-column buttons carried trailing ellipses (`New… / Rename… / Export… / Delete…`),
  inconsistent with the program's other buttons; and the bottom note "changes are first kept in this
  window" did not say which window (there are actually two lists, left and right).

**Root cause**

* `self.btn_export.clicked.connect(self._on_export)` connected Qt's `clicked(bool checked)` straight
  to `_on_export(ids=None)`: on click `checked=False` was taken as `ids=False`,
  `export_items(False)` returned empty, so it `return`ed — the button was effectively dead (tests
  calling `_on_export()` by hand could not catch it).
* the Save As / choose folder dialogs used the main window as parent; the maintenance window is modal
  so the file dialog hid behind it, also looking like nothing happened.
* the context menu check was `deletable and len(chosen) > 1`: "Favorites" counted into the selected
  count, so Favorites + one playlist (only 1 deletable object) showed delete too.
* earlier the five buttons were split into two rows to avoid the total English width exceeding the
  right column; but the user cares more about the same horizontal line.

**Fix (T160)**

* `btn_export.clicked` now connects to `lambda _checked=False: self._on_export()`, and `_on_export()`
  normalises a `bool`-shaped `ids` to `None`; `export_paths_m3u()` / `export_paths_m3u_many()` gained
  `parent`, and the maintenance window parents the file dialogs to itself (`manage_playlists()` passes
  it in with `dialog_ref`).
* the left-column context menu: `len(chosen) < 2` returns an empty menu directly; the delete entry
  requires `len(deletable) >= 2` (`deletable` excludes `FAVORITES_ID`).
* the four track buttons and "Remove from playlist" went back into one `QHBoxLayout` (spacing 4px);
  the English sort buttons use the short words `Up / Down / Top / Bottom` with full explanations in
  tooltips, and `Remove from Favorites` still fits; the minimum window width is 1200, avoiding clipped
  text again in a narrow window.
* the left-column buttons became 「新建 / 重命名 / 导出 / 删除」 (English `New / Rename / Export /
  Delete`); the bottom note became "any change in either list above takes effect only after clicking
  'Save' at the bottom-right…" (T161 later corrected "written into the playlist file" to "takes
  effect", since deleting a playlist is part of that same save action too).

**Now pinned down**

* `symmix/ui/playlist_manager_dialog.py`, `symmix/ui/main_window.py`, `symmix/ui/i18n_catalog.py`.
* `tests/test_unified_playlists.py` gained: clicking Export in the maintenance window really writes a
  file and the file dialog's parent is the maintenance window, the context-menu edges for single
  select / Favorites + one / Favorites + two, no ellipsis on the four left-column buttons, the five
  track buttons on one row, the new bottom note; the English button widths and a longest 20-character
  playlist name staying visible continue to be pinned.
* `AGENTS.md` invariant 43 / §8, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` synced.

<a id="t161"></a>
## T161. The main list can only sort ascending, never descending

**Symptom**

* user feedback: the main list's sorting (by duration, for example) is ascending by default with short
  tracks first, but there is no way to switch to descending; each option in the combo box is just a
  name, with no indication of ascending / descending and no convenient way to flip.
* in the same round of feedback, the maintenance window's bottom note reading "…takes effect only
  after clicking 'Save' at the bottom-right to write the playlist file" is not accurate enough:
  deleting a playlist also takes effect only on save, so "takes effect" is more reasonable than
  "write the playlist file".

**Root cause**

* `sort_tracks()` only had ascending logic, and the config only stored `playlist_sort` (the sorting
  mode), with no direction item; the combo box added only one item per mode, so direction could not
  be chosen.
* the bottom note only described "writing the file" and did not cover modifications like deleting a
  playlist, which also take effect only on save.

**Fix (T161)**

* `playlist.py` gained `sort_choices()` / `sort_label()` / `sort_choice_key()` /
  `parse_sort_choice()`: each mode produces two items `↑` ascending and `↓` descending, with the
  arrow written after the option text; `sort_tracks(..., descending=True)` reverses only entries that
  have a value, with empty values such as missing title / artist / duration 0 / empty year staying
  last in both ascending and descending.
* `config.py` gained `playlist_sort_desc` (default `false`, accepts only bool), version v28 → v29;
  `MainWindow._music_tracks()` passes the direction to `sort_tracks()`,
  `set_playlist_sort(mode, descending)` writes the config and re-sorts; `PlaylistPanel.sortChanged`
  became `Signal(str, bool)`, and `set_sort_mode(mode, descending)` fills in the matching item
  exactly. User playlists still keep manual order and the sort box is disabled.
* the maintenance window's bottom note became "…takes effect only after clicking 'Save' at the
  bottom-right…", with the Chinese and English catalogue synced.

**Now pinned down**

* `symmix/playlist.py`, `symmix/ui/playlist_panel.py`, `symmix/ui/main_window.py`,
  `symmix/config.py`, `symmix/ui/i18n_catalog.py`, `symmix/ui/playlist_manager_dialog.py`.
* `tests/test_unified_playlists.py` gained: the descending pure function (empty values still last),
  all options carrying an arrow and keys round-tripping, `playlist_sort_desc` written to config / a
  real `QComboBox` signal switching back to ascending, the v28 → v29 migration defaulting to
  ascending and keeping newer versions; the original total 1141 → **1143 cases**.
* `AGENTS.md` §46 / the config version note / the test count, `README.md` / `README.zh-CN.md`,
  `CHANGELOG.md` synced.

<a id="t162"></a>
## T162. Track titles with an album-name + track-number prefix find nothing online and fall back to on-device recognition

**Symptom**

* a track whose tag title looks like `AlbumA02-SongG` (album name + 2-digit track number + `-`,
  the way album-folder rips are often named) never gets online lyrics: the automatic flow waits,
  queries LRCLIB once, gets 0 results, and falls back to several minutes of on-device recognition.
* querying the same song by its bare title returns plenty of synced candidates, so this is not a
  network or environment problem.

**How it was confirmed**

* reproduced with the real auto flow (`_maybe_auto_lyrics`, headless off, live network): LRCLIB
  answered HTTP 200, but `/api/search` with `track_name=AlbumA02-SongG&artist_name=ArtistG`
  returned 0 results;
* LRCLIB's search is a literal match — `track_name=SongG&artist_name=ArtistG` returned 14 synced
  hits, `metadata_score` against the local metadata was 1.000, `artist_match=True`, and
  `adopt_timed_candidate(...).adopted=True`;
* `lyrics_online._LEADING_TRACK_NO` only strips *leading* numbers (`126.`), so
  `query_variants('AlbumA02-SongG', 'ArtistG')` produced just the one dirty pair.

**Root cause**

* `clean_track_title()` handled "leading track number" and "known artist prefix / suffix", but not
  "album name + embedded track number + separator" glued into the title; the query string stayed
  dirty and LRCLIB's literal search matched nothing.

**Fix (T162)**

* `lyrics_online.py` gained `_ALBUM_TRACK_PREFIX` and `_strip_album_track_prefix()`: strips exactly
  one high-confidence prefix shaped "name (contains at least one letter, no whitespace /
  separator) + 1–4 digit track number + separator (`-–—_|.、`) + remaining title". `clean_track_title()`
  runs it after the leading-number / artist steps (then strips the artist affix once more), so both
  the query string and the metadata comparison see the bare title.
* ordinary numeric titles (`2002年的示例歌曲`, `7 Demo Song`), numeric-only strings (`123-456`) and
  normal `Song - Artist` forms stay untouched.

**Now pinned down**

* `symmix/lyrics_online.py`.
* `tests/test_lyrics_online.py` gained 2 cases: the dirty title cleaned to the bare title + variant
  list (`query_variants`), and `search_candidates` querying the bare title and adopting the synced
  candidate with `meta_score == 1.0`; total **1145 cases**.
* `AGENTS.md` invariant 40 / §8, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` synced.

## T163. Online lookup misses a song whose online artist name is misspelled, and falls back to minutes of on-device recognition

**Symptom**

* a track with complete local tags (title + artist) gets no online lyrics: the automatic flow waits, queries
  LRCLIB once, adopts nothing, and starts a 2–3 minute on-device recognition run;
* querying LRCLIB by title + artist returns only a plain-text record whose artist is written slightly
  differently (e.g. local `歌甲`, online `歌乙`), while the timed record LRCLIB does have is only found when
  the song is queried by title alone;
* a library whose tags only carry the title (or only the artist) also finds nothing, even though the
  filename is already `Artist - Title` or `Title - Artist`.

**How it was confirmed**

* live LRCLIB: `track_name=歌曲甲&artist_name=歌甲` returned only a plain-text record (`artistName=歌乙`);
  `track_name=歌曲甲` alone returned the synced record. `metadata_score` against the misspelled artist was
  0.886 but `artist_match` was false (`_artist_similarity` returned 0.54 < 0.72), so neither
  `adopt_timed_candidate()` nor `merge_with_asr()` was willing to keep it;
* `query_variants()` never issued a title-only query, so the synced record was never fetched;
* tags without an artist fell back to a single query with an empty artist only when the title carried
  `" - "`, and a filename such as `歌甲 - 歌曲甲 (Live)` was never parsed into (title, artist) at all.

**Root cause**

* one query per hypothesis `(title, artist)` was the only path; when the online artist name is wrong there
  is no second chance even though the lyrics text itself is identical;
* metadata came only from tags; nothing repaired a missing title / artist from the filename, and nothing
  could corroborate an aliased artist through the album field.

**Fix (T163)**

* all rules and thresholds live in `symmix/lyrics_online.py` (module docstring + constants block):
  `TITLE_MATCH_MIN 0.99`, `DURATION_MATCH_TOLERANCE 2.5`, `STRICT_ARTIST_MIN 0.72`,
  `ALIAS_ARTIST_MIN 0.50`, `TEXT_MATCH_MIN 0.90`, `ASR_TEXT_MIN_SIM 0.35`,
  `FILENAME_HYPOTHESIS_MAX 4`, `ALBUM_MATCH_MIN 0.85`;
* **metadata assembly** (`metadata_hypotheses()` / `filename_tokens()` / `strip_filename_suffixes()`):
  complete tags are used as-is; a missing field is filled from the filename (trailing `(Live)` / `（伴奏）`
  / `[HQ]` suffixes stripped first; separators `- – — _ | · ~`; pure-Chinese stems may split on spaces,
  mixed CN/EN only at the Chinese-run ↔ Latin-run boundary, pure English untouched; tokens equal /
  contained in an existing tag field cannot fill the missing field);
* **two-round query**: round 1 per hypothesis adopts immediately on timed + title match + duration within
  2.5 s + artist ≥ 0.72; any round-1 candidate with `meta_score ≥ 0.55` becomes reference text. Round 2
  (only if round 1 did not adopt) queries title-only: with reference text a text similarity ≥ 0.90 adopts
  its timestamps (`note.kind="text_match"`); without one, artist ≥ 0.50 **and** album corroboration
  (`album_corroborates()`: candidate album contains the local artist name, or both albums are similar)
  adopts it (`note.kind="alias_artist"`). Alias-adopted candidates carry `alias_adopted=True` and are
  exempt from the `meta ≥ 0.78` gate in `adopt_timed_candidate()` / `merge_with_asr()`;
* **ASR gate**: when the artist is not strictly matched (and not alias-adopted), online text is kept only
  if its similarity with the on-device recognition text is ≥ 0.35;
* **script normalisation** (`_cmp_text()`, `text_similarity()`): title / lyric / recognition comparisons
  convert traditional → simplified before normalising; files on disk keep their original script;
* **source line**: optional `note` in `lyrics_store.put()` / `write_bytes()` and `MergeResult`; the STATE_ONLINE
  branch of `_lyrics_origin_text()` appends e.g. `artist name spelled differently (歌乙) · lyric text matches
  a version by this artist available on this PC (99%) · if not satisfied, click "Regenerate" → "Generate on
  this PC"` (zh/en added to `i18n_catalog`), and the same sentence is appended to the adoption status receipt;
* `OnlineLyricsJob` carries `stem` / `album` to `search_candidates(..., stem=, album=)`; the main window builds
  the hypotheses through `_online_hypotheses()` / `_online_extra_meta()` while `_online_meta()` stays a
  3-tuple (tests monkeypatch it);
* manual 「Regenerate → Generate on this PC」 adds the key back to `_online_attempted`, so a failed manual
  analysis never lets the automatic flow quietly query online again.

**Now pinned down**

* `symmix/lyrics_online.py`, `symmix/lyrics_store.py`, `symmix/ui/lyrics_job.py`, `symmix/ui/main_window.py`,
  `symmix/ui/i18n_catalog.py`.
* `tests/test_lyrics_online.py` gained 15 cases (script normalisation, filename suffixes/tokens,
  metadata hypotheses incl. collision rules, album corroboration, both round-2 adoption paths, text /
  duration rejection, filename repair query, single-word title-only query, ASR similarity gate, store note
  round-trip, source-line / status-line explanation, job stem/album, main-window hypotheses helper), 46 in
  total; `tests/test_lyrics_regenerate.py` gained 1 case (manual analyze blocks automatic online lookup),
  12 in total; full suite **1161 cases**.
* `AGENTS.md` invariant 40 ⑳ / §8, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` synced.

## T164. Pure-English `Artist-Title` filenames are not split, so libraries with incomplete tags cannot find lyrics online

**Symptom**

* a library whose files are named `Artist A-Title A` or `Artist D_Artist G-Title F`
  and whose tags miss the title / artist (or have neither) is queried with the **whole filename as
  the title**: LRCLIB returns nothing and the automatic flow falls back to whole-track on-device
  recognition;
* a three-segment filename like `401 - Artist S - Title M (1960)` was split into
  `['401', 'Artist S - Title M']` (track number kept, artist glued to the title);
* `Various Artists` / `Classical Artists` / `群星` were sent as the artist name — LRCLIB has no such
  artist, so the request is wasted;
* an untagged file whose name carries a bracket suffix (`示例艺术家-示例歌名乙(Live)`) was not split at all:
  the scanner fills the title with the raw filename including `(Live)`, so it no longer equalled the
  suffix-stripped stem and T163 kept it as a “real tag”;
* a mojibake tag title (`ӭ`) or a tag that is just `-` produced **no** hypothesis at all, and a
  kana-only title (`てすと歌名`) was normalised to the empty string.

**How it was confirmed** (offline evaluation over the whole 5249-file library under
`D:\Symmix\Music`, no network)

* pure English without a spaced separator: 960 single-hyphen stems (`Artist-Title`), 102 `_` + hyphen,
  172 `_` only, 24 multi-hyphen. T163 could only split 56/267 of 示例专辑01, 57/210 of 示例专辑02,
  15/37 of 示例专辑;
* after the fix: untagged files that yield a `(title, artist)` pair 1573 → 1946 of 2065 (94.2%);
  every tagged file recovers its own tags (2721 both / 91 title-only / 372 of 373 artist-only);
* `2002年的示例歌曲` / `7 Demo Song` / `123-456` / `Self-Control` stay untouched.

**Root cause**

* the pure-English branch only accepted separators **with spaces around them** (`_FN_SEP_SPACED`), so
  a hyphen without spaces never became a boundary;
* leading track numbers only recognised `[n] (n) n. n、 n)` — not `401 - ` nor the zero-padded `01示例曲目`;
* bracket suffixes were only stripped from the stem, never compared against the raw-filename title the
  scanner falls back to.

**Fix (T164)**

* `filename_token_lists()` returns **all** candidate splits; `filename_tokens()` keeps returning the
  first one (backwards compatible). Shared pre-processing: bracketed suffix → unclosed trailing bracket
  (`Song (Live`) → copy suffix (`Title E-1`, at most two digits so `Band-182` stays) → leading track
  number (`401 - `, `01示例曲目`) → T162 album prefix (a prefix shorter than 4 normalised characters such
  as `X21-` is no longer eaten);
* one pipeline, two branches by script: Chinese keeps the T163 rules; pure English takes at most
  **two boundaries** — spaced separator / `| · ~` first, then the **first** and **last** hyphen
  (`Artist O-P-Title K`, `Artist Q-777_Artist R-Title L`), otherwise the first `_`
  (`Artist N_Piano Sonata…`). `_` left of the boundary means multiple artists (`Artist D、Artist G`,
  split by `query_variants()`); pure English still never splits on spaces; a single hyphen with no
  whitespace at all (`Self-Control` / `Alpha-Beta`) keeps both readings (whole title first, then
  swapped); with a single boundary the whole string is appended as a last-resort title-only hypothesis;
* generic artists (`Various Artists` / `Classical Artists` / `群星` / `V.A.` …) are treated as “no artist”;
* `_stem_halves()`: when the main window split the filename on `" - "` (so `示例歌名 - 示例艺术家` arrives
  as artist 示例歌名 / title 示例艺术家), the tag order is tried first and the filename-derived order is
  appended after it;
* the “tag title is just the filename” check compares both the raw stem and the suffix-stripped stem;
  a tag containing no readable characters (`ӭ`, `-`) counts as missing; `_NORM_BAD` / `_CJK` keep kana
  and Hangul so kana / Korean titles are not normalised away.
* **Superseded by T167**: the pure-English branch no longer offers two boundaries; a spaced separator is
  the only boundary when present, else the **last** hyphen (earlier hyphens belong to the artist name),
  and `--` runs count as title text. See T167.

**Now pinned down**

* `symmix/lyrics_online.py`.
* `tests/test_lyrics_online.py` gained 5 cases (51 total): English hyphen / underscore splitting and
  multi-artist `_`, track-number / bracket cases with negative cases (`123-456`, `Band-182`,
  `Self-Control`, `7 Demo Song`), generic artists, stem-derived tags + unusable tags, kana / Hangul.
  Full suite **1166 cases**.
* `AGENTS.md` invariant 40 ⑳ / §8, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` synced.

## T165. A title-only file finds timed LRCLIB lyrics yet still falls back to on-device recognition, and a traditional-Chinese filename finds nothing

**Symptom**

* `示例歌名丑.mp3` (tag has only the title, no artist / album) waits, queries LRCLIB once, then still starts
  a whole-track on-device recognition run — even though LRCLIB returns 12 timed records for that title;
* `示例歌名丑.mp3` (traditional-Chinese title) returns **0** records: the literal query never reaches the
  simplified records LRCLIB stores;
* when the automatic flow does use an online result, the 46-line adopted record loses to 48-line
  same-name records, so the window receives a non-adopted candidate and falls back to ASR anyway.

**How it was confirmed** (offline, real LRCLIB response captured once into a fake fetcher)

* `_fetch_lrclib("示例歌名丑", "", 332.832)` returned 12 timed records: an inverted-field dirty record
  (`trackName=人物G`, `artistName=示例歌名丑`), the official `示例歌名丑 / 人物G / 专辑A / 333.0s` (46 lines)
  and 48-line duplicates (`Dao Lang` …); local tags for `示例歌名丑.mp3` are `title=示例歌名丑, artist=""`;
* with no local artist, `metadata_score()` returns `artist_ok=False` for every candidate, so `strict_ok()`
  (which required `artist_sim >= STRICT_ARTIST_MIN` **and** `artist_ok`) could never adopt in round 1;
* round 2 did adopt the right candidate (`alias_adopted=True, note.kind="text_match", match=0.991`),
  but the closing sort `(score, timed, len(lines))` and `best_candidate()` knew nothing about
  `alias_adopted`, so the 48-line non-adopted duplicate came out first and
  `adopt_timed_candidate()` returned `needs_asr`;
* `search_candidates("示例歌名丑", "", 332.832)` issued only the traditional query and returned `N=0`;
  `zhconv.to_simplified("示例歌名丑") == "示例歌名丑"`.

**Root cause**

* round 1 demanded an artist match even when the library has no artist tag at all;
* adoption state (`alias_adopted`) was never considered when ranking / picking the result to use;
* online queries were sent verbatim, so traditional titles never reached the simplified records;
* when several candidates qualified, the first one returned was used instead of the one with the
  closest duration.

**Fix (T165)**

* all rules stay in `symmix/lyrics_online.py` (module docstring + constants):
  `artist_unknown = not any(artist for every hypothesis)` relaxes **only** the round-1 artist gate —
  then `strict_ok()` is timed + `_duration_close()` + `title_ratio >= TITLE_MATCH_MIN`; when any
  hypothesis carries an artist, the artist match is still required;
* title-only adoption sets `OnlineCandidate.title_only=True` + `note={"kind": "title_only",
  "online_artist": …}` and raises `score` to `STRONG_CONFIDENCE`; `_is_adopted()` (alias_adopted or
  title_only) is honoured by `adopt_timed_candidate()`, `merge_with_asr()`, `best_candidate()` and the
  closing sort (adopted candidates always come first);
* `_pick_closest_duration()` gathers **all** qualifying candidates in the round (round 1 and round 2)
  and picks the one with the smallest `|local duration - candidate duration|`; ties break by meta score,
  score, text-match preference, line count;
* query-time script variants: `is_chinese_meta()` (Han characters, no kana / Hangul),
  `title_script_variants()` (simplified → traditional → original, deduplicated literally) and
  `script_query_variants()` (pairs with artist variants, then `query_variants()` unchanged); round 1
  stops once a variant yields a qualifying candidate, round 2 expands the title-only queries the same
  way and stops after simplified yields a decent timed candidate; on-disk lyrics / metadata keep their
  original script;
* `symmix/ui/main_window.py::_online_note_text()` explains title-only adoption
  (`本机没有歌手标签，按歌名与时长匹配采用（在线歌手：…）` and its English) and no longer says
  “artist name spelled differently” when the local file has no artist; both sentences added to
  `i18n_catalog.CATALOG`.

**Now pinned down**

* `symmix/lyrics_online.py`, `symmix/ui/main_window.py`, `symmix/ui/i18n_catalog.py`.
* `tests/test_lyrics_online.py` gained 11 cases (62 total): title-only round-1 adoption of the
  《示例歌名丑》shape (dirty record ignored, closest-duration official record wins, no round 2, no ASR),
  title / duration thresholds still enforced, closest-duration pick in round 1 among qualified
  candidates, artist-present path still requires a strict artist match, round-2 closest-duration pick
  with adopted candidate sorted first, `best_candidate()` prefers adopted over longer non-adopted,
  script-variant helpers / ordering, traditional filename queries simplified first (and falls back to
  traditional when simplified is empty), round-2 title variants simplified → traditional, `title_only`
  dict round-trip + `merge_with_asr`, and the source-line / status-line explanation. Full suite
  **1177 cases**.
* `AGENTS.md` invariant 40 ⑳ / §8, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` synced.

## T166. Three-part Chinese filename yields no usable title / an “instrumental” online record falls back to on-device ASR / stray “Generate on this PC” hint

**Symptom**

* `人物G-专辑A09-示例歌名壬.mp3` (tag title = the filename itself, no artist) could not find lyrics online — the
  title was treated as missing, but the filename was split into `人物G` + `专辑A09 示例歌名壬`, so LRCLIB received
  a title that does not exist;
* `Composer A_Sample Piece in A-flat major, No. 1.mp3` (local 2:14) matched an LRCLIB record `2:11 · Instrumental`
  whose plain lyrics are only `This track is instrumental`; the program then ran on-device recognition and
  Whisper invented a screen of Welsh-like lyrics on a pure piano piece;
* the lyrics source line for `示例歌名丑.mp3` ended with `… → 「本地生成」`, which the user could not trace
  back to anything and asked to remove.

**How it was confirmed** (offline)

* `tags.read_tags()` for `人物G-专辑A09-示例歌名壬.mp3` returns `title="人物G-专辑A09-示例歌名壬", artist=""`;
  `filename_token_lists()` returned only `[["人物G", "专辑A09 示例歌名壬"]]`;
* `tags.read_tags()` for the Composer A file returns `title="Sample Piece in A-flat major, No. 1"`,
  `artist="Composer A"`, `duration=134.45`; the LRCLIB record is `Performer A / 131.0 s` with plain
  lyrics `This track is instrumental` — not timed and 3.45 s away from the local duration, so the old
  round-1 gate (`timed` + 2.5 s + artist) could never adopt it, and the old placeholder regex did not
  recognise `This track is instrumental`;
* `_online_note_text()` appended `如不满意可点「重新生成」→「本地生成」` to every online explanation.

**Root cause**

* the Chinese filename rule merged everything after the first separator into the title, so an
  `artist - album+track - title` filename never produced the title;
* a pure instrumental declaration from the source was treated as ordinary (non-timed) lyric text, so it
  was neither adoptable nor recognised as a conclusion;
* the placeholder regex only knew `This song is instrumental` / `Instrumental`, not LRCLIB's wording;
* the trailing hint duplicated what the “Regenerate” dialog already says, and long notes are middle-elided
  anyway.

**Fix (T166)**

* `_chinese_token_lists()`: three or more segments now yield `[first, last]` first and keep the old merged
  fallback; two segments unchanged. `filename_tokens("人物G-专辑A09-示例歌名壬") == ["人物G", "示例歌名壬"]`;
* `lyrics._INSTRUMENTAL_NOTICE` also accepts `This track is instrumental` / `This is instrumental` /
  `Instrumental track|version` and a trailing period (`is_instrumental_placeholder()` otherwise unchanged —
  other lines must still be title / artist);
* `lyrics_online`: `INSTRUMENTAL_DURATION_TOLERANCE = 5.0`, `_candidate_is_instrumental()`,
  `OnlineCandidate.instrumental` (dict round-trip), `_duration_close(..., tolerance=…)`, `_is_preferred()`;
  in `search_candidates()` only when neither round adopted real lyrics is a placeholder candidate with
  title match ≥ `TITLE_MATCH_MIN` + duration within 5 s marked `instrumental=True` +
  `note={"kind": "instrumental", "online_artist": …}` + score ≥ `STRONG_CONFIDENCE`;
  `best_candidate()` and the closing sort put preferred candidates first; `adopt_timed_candidate()` /
  `merge_with_asr()` still refuse to adopt the declaration as lyrics;
* `MainWindow._online_job_done()` → `_mark_online_instrumental()` writes `state=instrumental`
  (`engine="online"`), clears pending work, refreshes the row icon, and for the current track writes
  “online lyrics (LRCLIB) say this track is instrumental; marked as instrumental so it will not be
  analyzed again” (zh + en in `i18n_catalog`); on-device ASR is never started; hand-edited lyrics stay
  protected (`mark_instrumental` default);
* `_online_note_text()` no longer appends the hint sentence; its catalog entry was deleted.

**Now pinned down**

* `symmix/lyrics_online.py`, `symmix/lyrics.py`, `symmix/ui/main_window.py`, `symmix/ui/i18n_catalog.py`.
* `tests/test_lyrics_online.py` gained 6 cases (68 total): three-part Chinese filename tokens /
  hypotheses, search adopting (示例歌名壬, 人物G), the instrumental placeholder marked rather than adopted as
  lyrics (+ dict round-trip), title / duration thresholds for the placeholder, real timed lyrics always
  winning over a placeholder, and the window marking the song instrumental without starting ASR;
  `tests/test_lyrics_parse.py` gained 1 case (39 total) for the LRCLIB wording. Full suite **1184 cases**.
* `AGENTS.md` invariant 40 ㉑ / §8, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` / `CHANGELOG.zh-CN.md` synced.


## T167. Pure-English `Artist-Title` names try several boundaries and rank the wrong one first

**Symptom**

* `Band-T - Title Q` and `Artist W - Title T` (spaced separator, with a hyphen inside the
  artist name) produced extra hypotheses: `Band` / `T - Title Q` (the hyphen inside `Band-T`
  was treated as a boundary) and a useless `("Artist W - Title T", "")` whole-string title-only query;
* `Artist X-Y-Title U`, `Artist O-P-Title K`, `X21-Title R` put the **wrong** split first
  (`Artist X` / `Y-Title U`, `Artist O` / `P-Title K`): the first hyphen was ranked ahead of the last;
* `Title--O` (in `418 - Artist U - Title--O (1969)`) was split at the double
  dash into `Title` / `O`, shifting the artist as well.

**How it was confirmed**

* `filename_token_lists("Band-T - Title Q")` returned `[["Band-T", "Title Q"],
  ["Band", "T - Title Q"]]`, and `metadata_hypotheses` also produced
  `("Artist W - Title T", "")`;
* `filename_token_lists("Artist X-Y-Title U")[0] == ["Artist X", "Y-Title U"]` — the highest-priority
  hypothesis was the wrong one;
* `filename_token_lists("Title--O")` did not stay as one token.

**Root cause**

* T164's pure-English branch collected **up to two** boundaries and pushed the **first** hyphen before
  the last one, so a hyphen inside the artist name (`Band-T`, `Artist X-Y`, `Artist O-P`) became the
  primary cut;
* after a spaced separator the branch still tried hyphens and still appended a whole-string title-only
  fallback, both of which can only waste a request;
* consecutive `--` were counted as a single hyphen boundary.

**Fix (T167)**

* `_english_token_lists()` picks **exactly one** boundary by confidence:
  ① a spaced separator (` - ` / ` | ` / `·` / ` ~ `) is the **only** boundary when present — no hyphen
  boundary, no whole-string fallback; ② otherwise the **last** hyphen (earlier hyphens belong to the
  artist name); a run of consecutive dashes (`--`) is not a boundary, it is title text; ③ no hyphen at
  all → the first `_` as before;
* a single hyphen with no whitespace (`Self-Control` / `Alpha-Beta`) still keeps whole-title first then
  swapped, `123-456` / `Band-182` stay unsplit, and the whole-string fallback is appended only when
  exactly one hyphen boundary was recognised (`Self-induced Split`);
* `_` left of the boundary still joins multiple artists with `、`; pure English still never splits on
  spaces.

**Now pinned down**

* `symmix/lyrics_online.py`.
* `tests/test_lyrics_online.py` gained 3 cases (71 total): a spaced separator is the only boundary and
  no whole string is appended; the last hyphen is the boundary, never the first (`Artist X-Y-Title U`,
  `Artist O-P-Title K`, `Artist O-P-Title K`, `Artist Q-777_Artist R-Title L`,
  `X21-Title R`); consecutive dashes are not a boundary. Full suite **1187 cases**.
* `AGENTS.md` invariant 40 ⑳ / §8, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` / `CHANGELOG.zh-CN.md` synced.

## T168. After a song is judged instrumental, “Edit lyrics” is still clickable and lets you write lyrics by hand

**Symptom**

* `Piano_02_A.mp3` (a piano piece) is already marked instrumental — the lyrics card shows the fixed
  sentence “This song is instrumental with no lyrics; please enjoy.” and the row end shows the
  instrumental icon — yet the “Edit lyrics” button at the bottom-right of the card is still enabled;
  clicking it opens the two-column editor (an old edited copy / an empty table) and lets the user save
  lyrics for a track that has already been concluded to have none.
* The same happens for every route that writes `state=instrumental`: on-device analysis, the manual
  “This is instrumental” button, or an LRCLIB record whose text is only `This track is instrumental`
  (`engine=online`, T166).

**How it was confirmed**

* `LyricsPanel._update_actions()` enabled `btn_edit` with `has_lyrics() or instrumental`;
* `MainWindow.edit_lyrics()` had a branch for `lyrics.state(path) == STATE_INSTRUMENTAL` that opened an
  empty `lrc.Lyrics()` table on purpose, so saving an edited copy would overwrite the instrumental mark
  (T129);
* records in `data\lyrics\index.json` for `Piano_02_A.mp3` showed `state=instrumental` while the button
  was still lit in the screenshot.

**Root cause**

* T129 deliberately kept “Regenerate / Edit lyrics” clickable for instrumentals so that a mistaken
  instrumental mark could be recovered. Keeping “Edit lyrics” enabled made the conclusion contradictory:
  “this song has no lyrics” next to a hand-written lyric file / an `edited` record. “Regenerate” alone
  is the right exit — it clears the mark and asks for a source again (searching again may still find
  nothing, which is fine).

**Fix (T168)**

* `LyricsPanel._update_actions()`: `btn_edit` is enabled only for `has_lyrics() and not recognizing`;
  an instrumental track has no lyrics whatever its `engine`, so “Edit lyrics” stays greyed.
  “Regenerate” stays clickable for instrumentals (`regenerate_lyrics()` still calls
  `clear_instrumental()` first and then goes online / on-device / ready-made lyrics).
* `MainWindow.edit_lyrics()`: the `STATE_INSTRUMENTAL` branch that opened an empty table was replaced
  by a plain refusal — status line “这首歌已被认定为纯音乐：不能编辑歌词（想再找一遍请点「重新生成」）”
  (English entry added to `i18n_catalog`), no dialog, no record or file touched.

**Now pinned down**

* `symmix/ui/lyrics_panel.py`, `symmix/ui/main_window.py`, `symmix/ui/i18n_catalog.py`.
* `tests/test_lyrics_panel.py` (the instrumental panel keeps “Edit lyrics” disabled);
  `tests/test_lyrics_instrumental_manual.py` (the T129 case rewritten for T168: “Edit lyrics” greyed,
  `edit_lyrics()` refuses without opening a dialog for manual and online marks, “Regenerate” still
  clears the mark). Full suite **1187 cases**.
* `AGENTS.md` invariant 40 ⑭, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` / `CHANGELOG.zh-CN.md` synced.

## T169. Filenames stacked with copy markers (` - 副本` × N / ` - Copy`) find no online lyrics and fall back to on-device recognition

**Symptom**

* In `local\示例目录\`,
  `SampleArtist_Sample Piece in A-flat major, No. 1 - 副本 - 副本 - 副本 - 副本.mp3` and
  `123456_Sample Piece in A-flat major, No. 1 - 副本 × 5.mp3` (tags: title = the whole filename,
  artist empty, duration 134.45 s, genre `Classical`) never got the LRCLIB `instrumental: true`
  record and fell back to minutes of on-device recognition;
* the same folder also has ` - Copy - Copy` and `… - Copy.mp3 - 副本 - 副本` variants, all behaving
  the same way.

**Evidence**

* `MainWindow._online_meta()` splits the filename title on the first ` - `: artist becomes
  `SampleArtist_Sample Piece in A-flat major, No. 1` and title becomes `副本 - 副本 - 副本 - 副本`;
* `strip_filename_suffixes()` did not recognise `副本 / 拷贝 / 拷貝 / Copy`, so
  `filename_token_lists()` took the CJK branch because of the residual `副本` and produced tokens like
  `['SampleArtist', '副本']`;
* `123456_Sample Piece…` was not stripped either: `_LEADING_TRACK_NO` allowed only 1–4 digits and required
  a space after `_`;
* the clean title probe `Sample Piece in A-flat major, No. 1` with no artist returns
  `Performer A / 131.0 s / instrumental: true` — 3.45 s from the local duration, exactly what the
  T166 5-second tolerance is for.

**Root cause**

* copy markers were never recognised, so every hypothesis sent to LRCLIB was dirty;
* additionally a word-internal hyphen (`A-flat`) was taken as the pure-English filename boundary,
  splitting `Composer A_Sample Piece in A-flat major…` into `Composer A、Sample Piece in A` / `flat major…`.

**Fix (T169)**

* `strip_filename_suffixes()` loops over a new `_FN_COPY_MARK`: `副本 / 拷贝 / 拷貝 / Copy` (optional
  `(N)` index, optional trailing half extension such as `.mp3`; CJK markers allow a space or hyphen
  separator, ASCII `Copy` requires `-` / `_`); real titles (`副本之歌`, `Hard Copy`) stay untouched;
* `_LEADING_TRACK_NO` also strips `\d{1,6}_` (`123456_…`);
* `_english_token_lists()` ignores hyphens followed by a lowercase letter (`A-flat` / `F-sharp`), so
  the `_` boundary (or the whole title) wins;
* `metadata_hypotheses()` drops the fake tag pair when `_is_copy_marker_text(tag_title)` and
  `_tag_is_filename_split(tag_title, tag_artist, stem)` both hold, letting filename-derived hypotheses
  run cleanly.

**Now pinned down**

* `symmix/lyrics_online.py`.
* `tests/test_lyrics_online.py` gained 5 cases (76 total): all copy markers stripped (`副本` / `拷贝` /
  `拷貝` / `Copy`, `(2)`, half `.mp3` in the middle), glued leading `123456_`, word-internal hyphen not
  a boundary, copied sample piece metadata hypotheses, and both copied sample piece files adopting the online
  instrumental record. Full suite **1192 cases**.
* `AGENTS.md` invariant 40 ⑳, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` / `CHANGELOG.zh-CN.md` synced.

## T170. A tag title ending with `(Live)` only gets plain text from LRCLIB and falls back to on-device recognition

**Symptom**

* `示例歌名癸 (Live) - 示例艺术家.flac` (tag title `示例歌名癸 (Live)`, artist `示例艺术家`, duration 257.94 s)
  never adopts online lyrics and falls back to on-device recognition; the screenshot showed the
  progress stuck at 6%.

**Evidence**

* `metadata_hypotheses("示例歌名癸 (Live)", "示例艺术家", "示例歌名癸 (Live) - 示例艺术家")` returned only
  `[("示例歌名癸 (Live)", "示例艺术家")]`;
* LRCLIB probes: querying `示例歌名癸 (Live)` + `示例艺术家` returns 7 records, **all plain text** (0
  timed); title-only returns 9 records, 0 timed; the clean title `示例歌名癸` + `示例艺术家` returns 12
  records with **11 timed** (258.56 / 259.0 / 259.88 / 260.0 s; the closest 258.56 s is 0.62 s from
  the local duration, inside `DURATION_MATCH_TOLERANCE`);
* `adopt_timed_candidate()` requires `timed`, so untimed text cannot be adopted → `_continue_after_online()`
  falls back to ASR;
* control case: `72.示例艺术家 - 示例歌名癸` works because `clean_track_title()` turns it into `示例歌名癸`.

**Root cause**

* `strip_filename_suffixes()` strips `(Live)` only at the **end of a filename stem**, while a real
  tag title goes through `clean_track_title()` — track numbers / artist affixes / album+track
  prefixes only, **no bracket stripping**;
* `(Live)` sits mid-filename (`示例歌名癸 (Live) - 示例艺术家`), so `strip_filename_suffixes(stem)` cannot
  remove it either and `_stem_halves()` sees no fake tag pair to repair;
* with tags present `metadata_hypotheses()` only added `(tag_title, tag_artist)`.

**Fix (T170)**

* `metadata_hypotheses()` → `add()` now appends `(strip_filename_suffixes(title), artist)` whenever
  the stripped title differs from the original, so `(Live)` / `（伴奏）` / `[HQ]` / half brackets / copy
  markers all yield **two** hypotheses: original first, clean title second (an extra query hypothesis
  only — local metadata and on-disk lyrics are never rewritten);
* round 1 tries the original hypothesis first; when it only gets plain text it moves on to the clean
  hypothesis and adopts the timed clean record (best candidate, `timing_source=online`).

**Now pinned down**

* `symmix/lyrics_online.py`.
* `tests/test_lyrics_online.py` gained 2 cases (78 total): bracket suffix in the tag title also
  produces the clean hypothesis (`(Live)` / `（伴奏）` / `[HQ]`, filename-derived path too, original
  still first), and the `(Live)` search fetches the clean title and adopts the timed lyrics. Full
  suite **1194 cases**.
* `AGENTS.md` invariant 40 ⑳, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` / `CHANGELOG.zh-CN.md` synced.

## T171. A garbled tag title that still contains a Latin fragment is shown as-is and finds no online lyrics

**Symptom**

* `てすと歌手-てすと歌名乙.wma` (folder `356首付费绝版歌曲【转存即听】`) shows
  ``֥Щ`ɣinstrumental`` as its title in the top-left header and in the playlist row — “garbled +
  instrumental” instead of the Japanese filename;
* pressing “Regenerate” finds nothing online and falls back to on-device recognition (the screenshot
  was stuck at 6%).

**How it was confirmed**

* `mutagen` (`easy=True`) on the file returns title ``֥Щ`ɣinstrumental`` and artist `['', 'ԭ']`; the
  file also stores `Title = <title>\x00<author>` and `WM/EncodingSettings = 'Lavf59.6.100'`, and the
  raw attribute bytes in the file are `a5 05 29 04 60 00 63 02 …` — the original Japanese bytes are
  gone, so no re-encoding can recover them;
* six more files in the same folder carry the same class of garbage (`ӭ`, `Ч`, `ө֮`, `ֽ ku`,
  `11 ףգ`, `ѻ- Ԥı(2012 DJQQ Club M`);
* `read_tags()` returned that string verbatim, so `metadata_hypotheses()` only produced the garbage
  title (with `てすと歌手` attached) and the filename-derived `(てすと歌名乙, てすと歌手)` was
  never generated;
* LRCLIB probe: `てすと歌名乙` + `てすと歌手` returns timed records (218 s vs local 217.66 s).

**Root cause**

* `repair_mojibake()` only handles “declared latin-1, really GBK / UTF-8”; this corruption is
  unrecoverable and has to be *recognised* rather than repaired;
* “is this tag readable” was decided by `_WORD.search(tag_title)` (does it contain one Latin letter /
  digit / CJK character) — the word `instrumental` satisfied it, so the garbage was kept as a real
  tag and the filename hypotheses were never produced;
* `read_tags()` / `build_tracks()` only fell back to the filename when the title was **empty**, so a
  garbled but non-empty title was displayed everywhere.

**Fix (T171)**

* `symmix/tags.py` gains `looks_garbled()` (pure function): positive evidence only — two unrelated
  script blocks in one string (Hebrew + Cyrillic, Hebrew + Armenian, Cyrillic + Cyrillic Supplement),
  a rare block (Hebrew / Armenian / Arabic / IPA extensions / …) mixed with Latin letters, digits or
  CJK, or a string made of nothing but one odd script and shorter than 3 characters (`ӭ`, `Ч`). Real
  Russian / Greek titles and “Cyrillic / Greek + Latin” mixes (`DJ Клуб`) stay untouched; the
  documented cost is a 1\~2 character pure Russian / Greek title falling back to the filename;
* `read_tags()` runs `_clean_tag()` (repair, then the garbled check) on title / artist / album /
  genre; `build_tracks()` clears garbled values already sitting in an old `cache.json` and writes
  them back (no manual rescan needed); `metadata_hypotheses()` drops a garbled tag title / artist so
  the filename supplies the hypotheses;
* result: the title shows the filename stem `てすと歌手-てすと歌名乙`, and the online query splits
  it on the hyphen into `(てすと歌名乙, てすと歌手)` → LRCLIB's timed record is adopted directly
  instead of running on-device recognition.

**Now pinned down**

* `symmix/tags.py`, `symmix/library.py`, `symmix/lyrics_online.py`.
* `tests/test_tags.py` gained 3 cases (11 total): `looks_garbled()` on the real garbage strings plus
  Russian / Greek / Japanese / Chinese controls, `read_tags()` falling back to the filename, and an
  old cache entry cleared and written back.
* `tests/test_lyrics_online.py` gained 2 cases (80 total): the garbled title yields the
  filename-split hypotheses, and that split adopts the timed LRCLIB record. Full suite **1199 cases**.
* `AGENTS.md` invariant 40 ⑳, `README.md` / `README.zh-CN.md`, `CHANGELOG.md` / `CHANGELOG.zh-CN.md` synced.

## T172. The lyrics panel's “Source:” line and empty-lyrics hint stay in the old language after switching UI language

**Symptom**

The user switched the UI language with the top-right 中 / EN button while a song with lyrics was
playing. The four buttons on the lyrics card became English, but the bottom-left line still read
“来源：歌曲旁边的歌词文件：…” (Chinese) and a track without lyrics kept the old Chinese explanation
(“这首歌还没有歌词：再播放 N 秒后会自动查找歌词…”). Switching back to Chinese froze an English source
line the same way — neither line ever followed the language button.

**How it was confirmed**

* `MainWindow._sync_lyrics()` builds the finished sentence through `_lyrics_source_text()` /
  `_lyrics_empty_hint()` and pushes it into the panel (`LyricsPanel.set_source()` / `set_hint()` store
  the string in `_source` / `_hint`; `_paint_source()` / `paintEvent()` paint it as-is).
* `MainWindow.retranslate()` calls `i18n.localize(self)` (scans widget text / tooltips / combo items
  only) and `lyrics_panel.retranslate()` (resets the four action buttons and calls `update()`).
  Neither touches the two strings stored in Python attributes.
* The English catalog entries (`来源：{origin}` → `Source: {origin}`, the empty-wait hint, …) already
  exist, so this was a refresh bug, not a missing translation.

**Root cause**

Anything stored as a finished string in a Python attribute is invisible to `localize()`; the lyrics
card's two dynamic lines were only ever pushed once on `_sync_lyrics()` (track change / settings /
rescan), so they stayed in whichever language was active at that moment.

**Fix (T172)**

* `MainWindow._refresh_lyrics_panel_texts()` re-renders both strings from memory (ledger entry +
  current task state): when the current track has lyrics it calls `panel.set_source(
  _lyrics_source_text(path))`, otherwise clears `set_source("")`; then `panel.set_hint(
  _lyrics_empty_hint())`.
* `MainWindow.retranslate()` calls it right after `lyrics_panel.retranslate()`.
* It deliberately does **not** call `_sync_lyrics()`: that has side effects (arms the post-start wait
  countdown, refreshes row-end lyric icons, writes the “已复用…” receipt, re-pushes progress). Switching
  language must only re-render text.
* No disk scan, no playlist rebuild, no status-bar write.

**Now pinned down**

* `symmix/ui/main_window.py`: `_refresh_lyrics_panel_texts()` + the call in `retranslate()`.
* `tests/test_lyrics_pipeline.py` gained 3 cases (64 total): the sidecar source line switched
  zh→en→zh; generated + edited-copy source lines (including the nested “edited from …” origin) switch
  both ways; the empty-lyrics hint switches language while the status bar, wait countdown and lyric
  jobs stay untouched. Full suite **1209 cases**.

## T173. A status-bar receipt stays in the old language after switching UI language (pinned errors never change)

**Symptom**

A receipt sitting in the bottom-left status line (for example “已在资源管理器里打开：…” or a pinned
`seconds=0` error such as “删除失败：b.wav（磁盘写入失败）· 文件还在硬盘上”) stayed in Chinese after the
UI was switched to English. Temporary receipts lingered in the old language until their timer ran
out; pinned errors never went away, so they stayed in the old language forever.

**How it was confirmed**

* `MainWindow.set_status(text, seconds)` received an already-composed string; `tr()` / `trf()` were
  evaluated at the moment of the event and the result was stored in `status_label` (via
  `StatusLine.setText()`), with no template kept.
* `retranslate()` only cleared the `_status_auto` case; explicit messages (`_status_kind ==
  "message"`) were never rebuilt.
* A second latent bug: `i18n.localize()` treats every `QLabel` as static text and caches the first
  receipt it ever sees in the `_zh_text` property. Switching language later could write that old
  receipt back over a newer one (most visible on untranslatable pinned messages).

**Root cause**

Receipts are finished strings, so a language switch cannot translate them; and the static-text
scanner must not touch the dynamic status label at all.

**Fix (T173)**

* `symmix/ui/i18n.py` gains `Rebuildable` (`str` subclass), `Translated` (returned by `tr()` /
  `trf()`; remembers the Chinese template and kwargs, `render()` re-renders in the current language
  and recursively re-renders nested `Translated` arguments), `join_text(sep, parts)` (returns a
  rebuildable joined string when any part is rebuildable) and `+` / `__radd__` on `Rebuildable`
  preserving rebuildability for concatenations. Behavior stays identical to plain `str` (comparison /
  hash / formatting / JSON).
* `MainWindow.set_status()` stores the object in `_status_source`; `retranslate()` calls the new
  `_retranslate_status()`:
  * auto state: unchanged — only clears when non-empty (`T51`: never write on an empty auto status);
  * lyrics live summary (`_status_kind == "lyrics"`): rebuild from current tasks
    (`_refresh_lyrics_status()`), collapse when none;
  * a traceable receipt: `source.render()` updates the label text in place **without touching
    `_status_timer`** (remaining dwell time unchanged) or `_status_kind` / `_status_pinned`;
  * an untraceable temporary receipt: collapsed like the top notice bar (it was “that sentence at
    that time”);
  * an untraceable `seconds=0` pinned error: **kept** (a file-safety receipt must never vanish; this
    is the only case allowed to stay in the old language).
* `StatusLine` sets `_i18n_dynamic`, and `i18n.localize()` skips the `QLabel` text scan for widgets
  carrying that property, so a receipt is never cached as `_zh_text` and resurrected later.
* The main receipt builders now compose with `i18n.join_text()` (`_lyrics_status_summary`,
  `_library_ready` scan summary, `_batch_delete_summary`, `_show_delete_tracks_result`,
  `_favorite_scope_receipt`, `_materialize_receipt` / `_materialize_done`, `_drop_scan` notes,
  batch move / companion receipts) so multi-part receipts also re-render as a whole.

**Now pinned down**

* `symmix/ui/i18n.py`, `symmix/ui/main_window.py`, `symmix/ui/status_line.py`.
* `tests/test_status_i18n.py` (7 cases): `trf()` template + nested kwargs re-render; `join_text()` /
  `+` rebuildability; temporary receipt re-renders without restarting its timer; pinned error
  re-renders and stays pinned/visible; joined receipt re-renders as a whole; untraceable temporary
  receipt collapses; untraceable pinned text is kept and not resurrected by `localize()`'s cache.
* `tests/test_lyrics_pipeline.py` +3 (T172). Full suite **1209 cases**.

<a id="t174"></a>
## T174. An LRCLIB `instrumental: true` record of a same-name different version marks 《示例歌名辛》 instrumental and stops recognition

**Symptom**

Measured on 《示例歌名辛》 (示例艺术家, FLAC, 239 s): the lyrics card immediately showed
“此歌曲为没有填词的纯音乐，请您欣赏。” and the row-end icon became the instrumental icon; the song
was never analyzed again even though it really has singing.

**How it was confirmed**

* The local `data\lyrics\index.json` entry was `state=instrumental, engine=online, confidence=0.547`;
* LRCLIB returned a different song with the same name: `示例歌名辛 / 人物丁 / 282 s / instrumental: true`;
* the local 239 s and the candidate 282 s differ by 43 s — far beyond T166's 5-second tolerance,
  so it should never have been accepted;
* local decoding works (0.13 s), `asr.voice_ratio()` was 0.2018 for the whole track and
  0.10\~0.26 across sampled sections, so there is clearly singing; no sidecar `.lrc` / embedded lyrics.

**Root cause**

`_fetch_lrclib()` marked the candidate `instrumental=True` (as a verdict) as soon as it saw
`instrumental: true`. The T166 gate in `search_candidates()` only marked the *qualifying* candidate
`instrumental=True` again and **never cleared the flag on candidates that failed the gate**;
`_is_preferred()` then ranked it first by that field and `MainWindow._online_job_done()` wrote
`state=instrumental` as soon as it saw `cand.instrumental` (even with `confidence` 0.547), without
ever running on-device recognition. In short: the source declaration and the verified verdict shared
one field, so the gate was toothless.

**Fix (T174)**

* `OnlineCandidate` is split into two fields: `instrumental_declared` (the **source claim**, from
  `instrumental: true` or a single `This track is instrumental` line) and `instrumental` (the
  **verified verdict**); `_fetch_lrclib()` only sets `instrumental_declared=True`, `to_dict()` /
  `candidate_from_dict()` round-trip both, and an empty-text candidate is still valid when it carries
  a declaration;
* anything returned by `_FETCHERS` counts as a claim: `fetch()` moves a candidate carrying
  `instrumental=True` into `instrumental_declared`; only the gate in `search_candidates()`
  (neither round adopted real lyrics + title match ≥ `TITLE_MATCH_MIN` + duration within
  `INSTRUMENTAL_DURATION_TOLERANCE` (5 s)) sets `instrumental=True` (keeping
  `instrumental_declared=True` as provenance);
* `_is_preferred()` honours only a **verified** `instrumental` (plus the adopted `alias_adopted` /
  `title_only`), so an unverified declaration is no longer ranked first;
* `adopt_timed_candidate()` / `merge_with_asr()` return “not adopted” immediately when
  `_candidate_is_instrumental()` is true — verified or not, the declaration is never written as lyrics;
* the main window only trusts a verified `instrumental`; an unverified declaration goes on to
  on-device recognition as usual.

**Now pinned down**

* `symmix/lyrics_online.py`: `OnlineCandidate.instrumental_declared`, `to_dict()` /
  `candidate_from_dict()`, `_fetch_lrclib()`, the `fetch()` normalisation, the T166 gate,
  `_is_preferred()`, `_candidate_is_instrumental()`, and the `adopt_timed_candidate()` /
  `merge_with_asr()` guards; the module docstring gained the T174 / T175 sections.
* `tests/test_lyrics_online.py` +5 cases: `示例歌名辛 / 人物丁 / 282 s` is never a verdict;
  `_fetch_lrclib()` only marks the declaration; verified / unverified declarations are never adopted
  as lyrics; dict round-trip keeps both fields; the main window ignores an unverified declaration
  (no mark, no sample check, continues recognition).

<a id="t175"></a>
## T175. An online instrumental verdict was never checked against the local audio, so a misjudged song is never analyzed again

**Symptom**

Even after T174 separates “claim” from “verdict”, whenever a source record happens to match the
title and duration (or is the same instrumental declaration), the program still marks the song
instrumental forever on the source's word alone: on-device recognition never runs again, the row-end
icon / panel conclusion / status receipt all say instrumental, and the user can only undo it from
the File menu.

**How it was confirmed**

* `MainWindow._mark_online_instrumental()` wrote `state=instrumental, engine=online` directly with
  no local audio evidence; the local whole-track decode and `asr.voice_ratio()` were available but
  never used here.

**Fix (T175)**

* `symmix/asr.py` gains a group of **internal constants** at the top (no Settings UI, no config key):
  `ONLINE_INSTRUMENTAL_LOCAL_CHECK = True`, `ONLINE_INSTRUMENTAL_SAMPLE_RATIO = 0.5`,
  `ONLINE_INSTRUMENTAL_SAMPLE_REGION = "spread"` (also `start` / `middle` / `end`),
  `ONLINE_INSTRUMENTAL_SAMPLE_BLOCK_SECONDS = 10.0`,
  `ONLINE_INSTRUMENTAL_SAMPLE_MAX_FRAMES = 80`,
  `ONLINE_INSTRUMENTAL_SAMPLE_VOICE_MIN_RATIO = 0.02`;
* pure functions: `sample_windows()` (windows by duration × ratio: default 10-second blocks spread
  evenly — first block starts at 0 s, last block ends at the track end; short tracks get one block,
  invalid durations return `[]`), `sampled_voice_ratios()` (calls `voice_ratio()` per block, at most
  80 frames each) and `sampled_has_voice()` (**any** block with voice-band ratio ≥ threshold counts
  as “has voice”; returns `{"has_voice", "ratio", "ratios", "windows"}`);
* `ui/lyrics_job.py` gains `InstrumentalSampleJob` (`ui_threads.track()`, cancellable; only decodes
  and computes ratios in the thread — no recognition, no file writes); wiring lives in
  `MainWindow._start_instrumental_sample_check()` / `_instrumental_sample_done()`:
  * no voice heard → only then call `_mark_online_instrumental()` (hand-edited lyrics stay protected);
  * voice heard → discard the online verdict (clear `_online_candidates`), write one status sentence
    “联网说这首歌是纯音乐，但本机抽样听到了人声：继续本机识别歌词…” (English in `i18n_catalog`),
    and continue with `_continue_after_online()` on-device recognition;
  * sample check failed (decode error…) → cannot prove “no one is singing”, so conservatively continue
    on-device recognition as well — never mark instrumental;
  * background tracks (not currently playing) are handled silently with no status receipt; delete /
    manual instrumental mark / regenerate cancel the thread and pending candidate through
    `_drop_instrumental_sample()`, late results are ignored via `_lyrics_cancelled` and
    `state=instrumental`; closing the window interrupts it too.

**Now pinned down**

* `symmix/asr.py`, `symmix/ui/lyrics_job.py`, `symmix/ui/main_window.py`,
  `symmix/ui/i18n_catalog.py`.
* `tests/test_asr.py` +6 cases (50 % even spread with start / end boundaries, short and invalid
  durations, `start/middle/end`, 16 kHz slicing, any-block threshold rule, real noise vs pure sine);
  `tests/test_lyrics_pipeline.py` +7 cases (voice found continues recognition, failed check is
  conservative, internal switch can be turned off, background track stays silent, late result after
  cancel / manual mark is ignored, cancel interrupts the thread and clears pending,
  `InstrumentalSampleJob` on a real pure-tone WAV); the T166 window case in
  `tests/test_lyrics_online.py` now uses the synchronous sample stub (no voice heard). Full suite
  **1227 cases**.

<a id="t176"></a>
## T176. Several records share one lyric text with different durations; dedup kept the first (wrong length), so 《示例歌名庚》 never adopts online lyrics

**Symptom**

Playing `D:\...\测试目录2\人物T - 示例歌名庚.mp3` (tag title = filename, no artist tag, 211.55 s) the
lyrics card still says “这首歌还没有歌词：到点后会先联网查 LRCLIB，没有结果再由本机识别…”, and on-device
recognition then runs for minutes — although LRCLIB has a timed record
(`https://lrclib.net/tracks/32452665`, 示例歌名庚 / 人物T / 211 s / synced lyrics).

**Evidence**

* `tags.read_tags()` on the file: `{'title': '人物T - 示例歌名庚', 'artist': '', 'duration': 211.55}`.
  `metadata_hypotheses()` repairs that correctly to `[('示例歌名庚', '人物T'), ('人物T', '示例歌名庚')]`
  and the first query really is `track_name=示例歌名庚&artist_name=人物T`.
* That query returns 20 records, the first 12 are parsed, and **10 of them carry a byte-identical
  `syncedLyrics`** while their durations are 202 / 209 / 210 / 210.6 / 210.7 / 211 ×3 / 213 /
  214.8 / 215 s (one lyric text re-uploaded under many albums).
* `search_candidates()` ended with a de-duplication by
  `(source, title, artist, _norm(text)[:120])` that used to keep **whichever came first** — record
  0 (202 s, 9.55 s away from the local length, so it fails `DURATION_MATCH_TOLERANCE` 2.5 s) — and
  threw away the 211 s record round 1 had already picked with `_pick_closest_duration()`.
* The main window therefore only received a plain-text candidate (211.69 s, no timeline) plus the
  202 s timed one; `adopt_timed_candidate()` refused both (`timed=False` / duration off), the status
  line said “联网找到纯文本歌词（LRCLIB），正在用本机识别时间轴校准…”, and the flow fell back to a
  minutes-long on-device recognition.

**Fix (T176)**

* new pure function `_dedup_rank(cand, duration)`: preferred (adopted / verified instrumental) →
  score → timed → closer to the local duration → more lines;
* the de-duplication in `search_candidates()` keeps the **higher-ranked** duplicate instead of the
  first one, and the candidate that was actually adopted (`cand is adopted`) is never dropped;
* the list handed to the main window now starts with the 211 s timed record and
  `adopt_timed_candidate()` adopts it directly — no recognition needed.

**Now pinned down**

* `symmix/lyrics_online.py` (`_dedup_rank()`, the de-duplication block in `search_candidates()`,
  module docstring T176 section).
* `tests/test_lyrics_online.py` +2 cases: identical lyric texts at 202 s / 211 s keep the 211 s
  timed one first and it is adopted; an adopted (title-only) candidate is never dropped by dedup.
  Full suite **1229 cases**.

## Appendix C: template for a new troubleshooting entry

```markdown
## T<number>. One-line symptom

**Symptom**

(What does the user see? The exact error text, the UI behaviour, after which operation it appeared.)

**How it was confirmed**

(The basis for the judgement: which command, which log line, which field in Event Viewer.)

**Root cause**

(Why it happens, as far into the mechanism as possible.)

**Fix**

(What the user should do / how we changed it.)

**Now pinned down**

(Which file was changed; which test was added and what it asserts; where README was synced.)
```

After adding one, remember:

1. add a row to the [Index](#index) at the top of this document;
2. add a row pointing at the new number in README.md's "Quick reference".
