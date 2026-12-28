# Changelog

[中文](CHANGELOG.zh-CN.md) ｜ **English**

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
versioning follows [Semantic Versioning](https://semver.org/).

## [1.2.0] — 2026-12-28

> **Online lyrics: the same lyric text is filed under many durations — de-duplication now keeps the version matching the local length (T176)**:
> ① measured on 《示例歌名庚》 (`人物T - 示例歌名庚.mp3`, tag title = filename, no artist tag, 211.55 s): LRCLIB returns 20 records for `track_name=示例歌名庚&artist_name=人物T`, the first 12 are parsed and **10 of them share a byte-identical `syncedLyrics`** while their durations are 202\~215 s;
> ② the de-duplication at the end of `search_candidates()` used to keep **whichever came first** (202 s, 9.55 s away from the local length, failing `DURATION_MATCH_TOLERANCE` 2.5 s) and discarded the 211 s record round 1 had already picked with `_pick_closest_duration()` — the main window only received a plain-text candidate, `adopt_timed_candidate()` refused it, and the flow fell back to a minutes-long on-device recognition;
> ③ new pure function `_dedup_rank(cand, duration)` (preferred → score → timed → closer to the local duration → more lines) decides which duplicate survives, and the actually adopted candidate (`cand is adopted`) is never dropped;
> ④ regression: `test_lyrics_online.py` +2 (87 total); full suite **1229 cases**.

> **Online instrumental: the source declaration is no longer a verdict, and a local 50 % sampled re-check runs before accepting it (T174 / T175)**:
> ① measured on 《示例歌名辛》 (示例艺术家, FLAC, 239 s): the song was marked instrumental and never recognized again — LRCLIB returned a same-name different version `示例歌名辛 / 人物丁 / 282 s / instrumental: true`; `_fetch_lrclib()` set `instrumental=True` as soon as it saw `instrumental: true`, the T166 title + 5-second duration gate only marked the qualifying candidate again and **never cleared the flag on candidates that failed the gate**, `_is_preferred()` ranked it first, and `MainWindow._online_job_done()` used it as a verdict (even with `confidence` 0.547);
> ② `OnlineCandidate` splits into `instrumental_declared` (**source claim**) and `instrumental` (**verified verdict**): `_fetch_lrclib()` only sets the declaration, `fetch()` moves any `instrumental=True` coming out of `_FETCHERS` into the declaration, and only the T166 gate (neither round adopted real lyrics + title match ≥ `TITLE_MATCH_MIN` + duration within `INSTRUMENTAL_DURATION_TOLERANCE` 5 s) sets the verdict; `_is_preferred()` honours only the verified flag, `adopt_timed_candidate()` / `merge_with_asr()` never adopt a declaration as lyrics, `to_dict()` / `candidate_from_dict()` round-trip both fields (an empty-text candidate carrying a declaration stays valid);
> ③ passing the gate is not enough: `symmix/asr.py` gains a group of **internal policy constants** (no Settings UI, no config key): `ONLINE_INSTRUMENTAL_LOCAL_CHECK = True`, `ONLINE_INSTRUMENTAL_SAMPLE_RATIO = 0.5`, `ONLINE_INSTRUMENTAL_SAMPLE_REGION = "spread"` (also `start` / `middle` / `end`), `ONLINE_INSTRUMENTAL_SAMPLE_BLOCK_SECONDS = 10.0`, `ONLINE_INSTRUMENTAL_SAMPLE_MAX_FRAMES = 80`, `ONLINE_INSTRUMENTAL_SAMPLE_VOICE_MIN_RATIO = 0.02`; pure functions `sample_windows()` (10-second blocks spread evenly: first block starts at 0 s, last block ends at the track end, short tracks get one block), `sampled_voice_ratios()` and `sampled_has_voice()` (**any** block with voice-band ratio ≥ threshold counts as “has voice”); measured: the FLAC decodes in 0.13 s, whole-track `voice_ratio` 0.2018, sections 0.10\~0.26 — there really is singing;
> ④ `ui/lyrics_job.py` gains `InstrumentalSampleJob` (`ui_threads.track()`, cancellable; decode + ratios only, no recognition, no file writes); `MainWindow._online_job_done()` no longer marks instrumental directly: no voice heard → only then `_mark_online_instrumental()`; voice heard (or the check itself failed — which cannot prove “no one is singing”) → discard the online verdict, write “联网说这首歌是纯音乐，但本机抽样听到了人声：继续本机识别歌词…” (English in `i18n_catalog`) and continue on-device recognition; background tracks stay silent; delete / manual instrumental mark / regenerate cancel the thread via `_drop_instrumental_sample()`, late results are ignored via `_lyrics_cancelled` and `state=instrumental`, and closing the window interrupts it too;
> ⑤ regression: `test_asr.py` +6 (60 total) + `test_lyrics_online.py` +5 (85 total) + `test_lyrics_pipeline.py` +7 (71 total); full suite **1227 cases**.

> **Garbled tag titles that contain a Latin fragment fall back to the filename (T171)**:
> ① `てすと歌手-てすと歌名乙.wma` showed ``֥Щ`ɣinstrumental`` as its title in the header and the playlist, and online lookup found nothing (fell back to on-device recognition): the converted WMA folder `356首付费绝版歌曲【转存即听】` stores titles that are only remnants of bytes decoded with the wrong codec (``֥Щ`ɣinstrumental``, `ӭ`, `Ч`, `ө֮`, `11 ףգ`, `ѻ- Ԥı(2012 DJQQ Club M`) and the original bytes are gone — `repair_mojibake()` only covers “declared latin-1, really GBK / UTF-8”;
> ② the old “is there one readable character” test let a garbled title through whenever it contained Latin letters (`instrumental`), so `metadata_hypotheses()` queried the whole gibberish string instead of the filename;
> ③ new `tags.looks_garbled()` (pure function, positive evidence only: two unrelated script blocks in one string / a rare block such as Hebrew, Armenian, Arabic, IPA extensions mixed with Latin, digits or CJK / one odd script shorter than 3 characters) — real Russian / Greek titles and `DJ Клуб`-style mixes stay untouched; `read_tags()` blanks a garbled title / artist / album / genre (`_clean_tag()`), `build_tracks()` clears the values already in an old `cache.json` and saves them back, `metadata_hypotheses()` drops a garbled tag title / artist;
> ④ the title now shows the filename stem (Japanese, not “garbled + instrumental”), and the online query splits `てすと歌手-てすと歌名乙` on the hyphen into `(てすと歌名乙, てすと歌手)` — LRCLIB has timed records (218 s vs local 217.66 s), so “Regenerate” adopts timed lyrics directly;
> ⑤ regression: `test_tags.py` +3 (11 total) + `test_lyrics_online.py` +2 (80 total); full suite **1199 cases**.

> **Online lyrics: a tag title with a bracket suffix (`示例歌名癸 (Live)`) also tries the clean title (T170)**:
> ① `示例歌名癸 (Live) - 示例艺术家.flac` (tag title `示例歌名癸 (Live)`, artist `示例艺术家`, local duration 257.94 s) always fell back to on-device recognition (stuck at 6%): `clean_track_title()` strips track numbers / artist affixes / album prefixes but no brackets, and `(Live)` sits mid-filename so `_stem_halves()` saw no fake tag either — the only hypothesis was `(示例歌名癸 (Live), 示例艺术家)`;
> ② LRCLIB has only plain text for the `(Live)` title (7 records, 0 timed) while the clean `示例歌名癸` has 11 timed records (closest 258.56 s, 0.62 s away), so `adopt_timed_candidate()` could not adopt anything;
> ③ `metadata_hypotheses()` → `add()` now lists **both** the original title and the bracket-stripped clean title (original first: a real live-version lyric still wins); `(Live)` / `（伴奏）` / `[HQ]` / half brackets / copy markers all go through the same `strip_filename_suffixes()`; it is only an extra query hypothesis — local metadata and on-disk lyrics are untouched;
> ④ regression: `test_lyrics_online.py` +2 (78 total); full suite **1194 cases**.

> **Online lyrics: filenames stacked with copy markers are stripped clean (T169)**:
> ① `SampleArtist_Sample Piece in A-flat major, No. 1 - 副本 - 副本 - 副本 - 副本.mp3` and `123456_Sample Piece in A-flat major, No. 1 - 副本 × 5.mp3` (tag title = the whole filename, no artist) never got the LRCLIB `instrumental: true` record: `_online_meta()` split the filename on the first ` - ` and turned the copy markers into the “title”, so everything sent to LRCLIB was dirty and the flow fell back to minutes of on-device recognition;
> ② `strip_filename_suffixes()` now loops over `_FN_COPY_MARK` and strips **all** copy markers (`副本` / `拷贝` / `拷貝` / `Copy`, optional `(2)` index, optional half extension like ` - Copy.mp3`); real titles (`副本之歌`, `Hard Copy`) stay;
> ③ `_LEADING_TRACK_NO` also strips `\d{1,6}_` (`123456_…`), and `_english_token_lists()` no longer treats a word-internal hyphen (`A-flat` / `F-sharp`) as a boundary;
> ④ `metadata_hypotheses()` drops the fake tag pair (`_is_copy_marker_text()` + `_tag_is_filename_split()`) so filename-derived hypotheses run; both copied sample piece files now adopt the LRCLIB instrumental record directly;
> ⑤ regression: `test_lyrics_online.py` +5 (76 total); full suite **1192 cases**.

> **Lyrics: a track judged instrumental can no longer be hand-edited (T168)**:
> ① after `Piano_02_A.mp3` was marked instrumental (the card already shows the fixed instrumental sentence and the row end the instrumental icon), the “Edit lyrics” button at the bottom-right was still enabled and opened the editor (an old edited copy / an empty table); on-device judgment, the manual “This is instrumental” button and LRCLIB's `This track is instrumental` (`engine=online`) all share the same `STATE_INSTRUMENTAL` record;
> ② `LyricsPanel._update_actions()` now enables “Edit lyrics” only for `has_lyrics() and not recognizing` — an instrumental track keeps “Regenerate” clickable but “Edit lyrics” is greyed;
> ③ `MainWindow.edit_lyrics()` refuses an instrumental track with one status sentence — “这首歌已被认定为纯音乐：不能编辑歌词（想再找一遍请点「重新生成」）” (English added to `i18n_catalog`), no dialog, no record or file touched;
> ④ regression: `test_lyrics_panel.py` +1 assertion, `test_lyrics_instrumental_manual.py` T129 case rewritten for T168 (manual and online marks); full suite **1187 cases**.

> **Online lyrics: pure-English `Artist-Title` names pick exactly one boundary (T167)**:
> ① T164 offered up to **two** hyphen boundaries and ranked the **first** hyphen ahead of the last, so
> `Band-T - Title Q` also split `Band` / `T - Title Q`, `Artist W - Title T` appended a
> useless whole-string title-only hypothesis, and `Artist X-Y-Title U` / `Artist O-P-Title K` put the
> wrong split first;
> ② `_english_token_lists()` now picks **one** boundary by confidence: a spaced separator (` - ` / ` | ` / `·` / ` ~ `)
> is the only boundary when present (no hyphen boundary, no whole-string fallback), else the **last** hyphen
> (earlier hyphens belong to the artist name), `--` runs (`Title--O`) are title text, and no
> hyphen at all falls back to the first `_` as before;
> ③ a single hyphen with no whitespace (`Self-Control` / `Alpha-Beta`) keeps whole-title first then swapped,
> `123-456` / `Band-182` stay unsplit, and the whole-string fallback is appended only when exactly one
> hyphen boundary was recognised; `_` left of the boundary still joins multiple artists with `、`;
> ④ regression: `test_lyrics_online.py` +3 (71 total); full suite **1187 cases**.

> **Online lyrics: three-part Chinese filenames, the LRCLIB “instrumental” declaration, and the stray “Generate on this PC” hint (T166)**:
> ① `人物G-专辑A09-示例歌名壬.mp3` (tag title is the filename, no artist) used to query `专辑A09 示例歌名壬` and find nothing; `_chinese_token_lists()` now offers `[first, last]` first (artist 人物G / title 示例歌名壬) and keeps the merged fallback;
> ② LRCLIB records for instrumental tracks contain only `This track is instrumental`: when neither round adopted real lyrics and the title matches within `TITLE_MATCH_MIN` plus the duration is within `INSTRUMENTAL_DURATION_TOLERANCE` (5 s), the candidate is marked `instrumental=True` / `note.kind="instrumental"` and ranked first (`_is_preferred()`); `MainWindow._mark_online_instrumental()` writes `state=instrumental` (`engine="online"`) and never starts on-device ASR (the Composer A sample piece used to get hallucinated lyrics); `adopt_timed_candidate()` / `merge_with_asr()` still refuse to write the declaration as lyrics, real timed lyrics always win, and hand-edited lyrics stay protected;
> ③ `lyrics.is_instrumental_placeholder()` also accepts `This track is instrumental` / `This is instrumental` / `Instrumental track|version` (and a trailing period);
> ④ the source line / status receipt no longer append “if not satisfied, click Regenerate → Generate on this PC” (the catalog entry was deleted);
> ⑤ regression: `test_lyrics_online.py` +6 (68 total), `test_lyrics_parse.py` +1 (39 total); full suite **1184 cases**.

> **Online lyrics: title-only files now adopt timed LRCLIB lyrics, traditional-Chinese titles are queried in both scripts, and the closest-duration candidate wins (T165)**:
> ① measured on `示例歌名丑.mp3` (tag only has the title, no artist): LRCLIB returns 12 timed records, yet the
> automatic flow still fell back to minutes of on-device recognition because `artist_ok` is always false
> without a local artist, and the round-2 adopted candidate lost the final sort to longer non-adopted duplicates;
> ② `示例歌名丑.mp3` (traditional title) returned 0 records because the query was sent verbatim;
> ③ round 1 relaxes the artist gate **only** when every metadata hypothesis has no artist (timed + title match +
> duration close); such adoptions set `OnlineCandidate.title_only=True` (with `note.kind="title_only"`), honoured by
> `adopt_timed_candidate()` / `merge_with_asr()` / `best_candidate()` / the closing sort like `alias_adopted`;
> ④ `_pick_closest_duration()` gathers all qualifying candidates in each round and picks the smallest
> `|local duration - candidate duration|` (ties: meta score, score, text match, line count);
> ⑤ `is_chinese_meta()` / `title_script_variants()` / `script_query_variants()` send simplified → traditional →
> original query variants (deduplicated literally, `query_variants()` semantics unchanged, on-disk text untouched),
> stopping once a variant yields a qualifying candidate;
> ⑥ the source line / status receipt explain “no artist tag on this PC; adopted by matching title and duration”
> (zh + en added to `i18n_catalog`);
> ⑦ regression: `test_lyrics_online.py` +11 (62 total); full suite **1177 cases**.

> **Unified UI font-size scale (`typography.py`)**:
> ① every QSS and self-painted widget font size now comes from one semantic token table × `FONT_SCALE = 1.2`
> (body 12 → 14 px, small 11 → 13 px, list subtitle 10 → 12 px, action button 10 → 12 px, title 17 → 20 px);
> ② transport-bar icons stay at the fixed 17 / 22 px the user confirmed, and the About body stays 12 px so it still fits a 768-high laptop screen;
> ③ no `setPointSize` remains in self-painted widgets, removing the old QSS-px vs pt mismatch;
> ④ regression: `tests/test_typography.py` (4 cases); full suite **1166 cases**.

> **Online lyrics: pure-English `Artist-Title` filenames are now split (T164)**:
> ① sax / violin / guitar libraries name files `Artist A-Title A` and their tags often miss the artist;
> T163 only split on separators **with spaces around them**, so the whole filename went out as the title and
> LRCLIB returned nothing;
> ② `filename_token_lists()` returns up to two boundary candidates — spaced separator / `| · ~`, else the
> **first and last hyphen** (`Artist O-P-Title K`, `Artist Q-777_Artist R-Title L`), else the
> first `_` (`Artist N_Piano Sonata…`); `_` left of the boundary joins multiple artists with `、`
> (`Artist D、Artist G`); pure English never splits on spaces; a single hyphen with no whitespace
> (`Self-Control` / `Alpha-Beta`) keeps whole-title first then swapped;
> ③ leading track numbers now also strip `401 - ` and zero-padded `01示例曲目`; an unclosed trailing bracket and
> a `-1` copy suffix are removed before splitting (`123-456`, `Band-182`, `7 Demo Song` stay untouched);
> ④ generic artists (`Various Artists` / `Classical Artists` / `群星`) count as “no artist”;
> `_stem_halves()` fixes the `" - "` split the main window performs (`示例歌名 - 示例艺术家` used to be queried
> backwards); the “tag title is just the filename” check compares the raw stem (fixes untagged `…(Live)`
> files T163 left unsplit); unreadable tags (`ӭ`, `-`) fall back to the filename; kana / Hangul are kept in
> normalisation;
> ⑤ offline evaluation over the whole 5249-file library under `D:\Symmix\Music`: untagged files yielding a
> `(title, artist)` pair 1573 → 1946 of 2065 (94.2%), every tagged file recovers its own tags;
> ⑥ regression: `test_lyrics_online.py` +5 (51 total); full suite **1166 cases**.

> **Online lyrics: two-round query + filename metadata repair when the online artist name is misspelled (T163)**:
> ① measured on *歌曲甲* (local `歌甲`, online `歌乙`): title + artist returned only a plain-text record,
> the timed record was only found by title alone, so the automatic flow fell back to 2–3 min on-device recognition;
> ② `lyrics_online.py` repairs missing title / artist from the filename (`metadata_hypotheses()`, strips
> `(Live)` / `（伴奏）` / `[HQ]` suffixes, conflict tokens ignored); round 1 adopts immediately on timed +
> title match + duration within 2.5 s + artist ≥ 0.72 and keeps any `meta_score ≥ 0.55` candidate as reference
> text; round 2 (only if round 1 did not adopt) queries title-only — text similarity ≥ 0.90 or artist ≥ 0.50
> plus album corroboration adopts its timestamps and sets `alias_adopted` (exempt from the `meta ≥ 0.78` gate);
> ③ scripts are normalised (traditional → simplified) for comparison only, an ASR similarity gate (≥ 0.35)
> protects non-matching artists, and the source line / status receipt explain the adoption
> (`artist name spelled differently (歌乙) · lyric text matches a version by this artist available on this PC (99%)`);
> ④ manual “Regenerate → Generate on this PC” blocks automatic online lookup for the rest of that round;
> ⑤ regression: `test_lyrics_online.py` +15 (46 total), `test_lyrics_regenerate.py` +1 (12 total); full suite **1161 cases**.

> **Online lyrics: track titles with an album-name + track-number prefix now resolve online (T162)**:
> ① `lyrics_online.clean_track_title()` / `_strip_album_track_prefix()` strip one high-confidence prefix
> shaped "album name + 1–4 digit track number + separator" (`AlbumA02-SongG` → `SongG`); LRCLIB's
> search is a literal match, so the dirty prefix used to return 0 results and the automatic flow fell
> back to whole-track on-device recognition;
> ② ordinary numeric titles (`2002年的示例歌曲` / `7 Demo Song`), numeric-only strings (`123-456`) and
> normal `Song - Artist` forms stay untouched;
> ③ regression: `test_lyrics_online.py` adds the dirty-title cleaning / variant-list case and a
> `search_candidates` query + adoption assertion; total **1145 cases**.

> **Launcher merge: `run.bat` folded into the same-named `Symmix.bat`, leaving a single double-click entry**:
> ① when the environment is already set up, keep launching with `python.exe` and a hidden console (avoiding Windows Smart App Control blocking the unsigned `pythonw.exe`);
> ② first-run bootstrap (find Python → create `.venv` → `pip install -r requirements.txt`, `pause` with the reason on failure) is merged into `Symmix.bat`;
> ③ delete `run.bat`, keep `Symmix.bat --shortcut` for the desktop shortcut; README / troubleshooting docs / script hints all updated in sync;
> ④ the old `run.bat` instructions no longer apply; existing shortcuts / scripts should be repointed to `Symmix.bat`.

> **Main-list sort now supports ascending / descending (T161)**:
> ① the sort dropdown offers an `↑` ascending / `↓` descending pair for every mode (default order, title, artist, duration, album, genre, year),
> the arrow written directly after the item text so one pick switches direction;
> ② descending only reverses entries that have a value; empty values such as missing artist / duration 0 / empty year stay last in both ascending and descending;
> only the "All / Favorites" view is sorted; user playlists keep their manual order and the sort box stays disabled in the playlist view;
> ③ new config `playlist_sort_desc` (default `false` = ascending, accepts only bool, config v28 → v29);
> old configs default to ascending and do not change the existing display order;
> ④ the maintenance window's bottom note is corrected from "only then writes the playlist file" to "only then takes effect" (deleting a playlist is also a save-to-apply action);
> ⑤ regression: `test_unified_playlists.py` adds the descending pure function, arrows on every option, config migration, and switching a real dropdown back to ascending; total **1143 cases**.

> **Playlist maintenance window: Export button did nothing / right-click delete and single-selection bounds / five track buttons on one row / remove trailing ellipses from labels (T160)**:
> ① fixed "Export" button click doing nothing: the `False` from `clicked(bool)` was treated as the selected list, and `export_items(False)` returned empty right away;
> the Save As / folder dialogs are also parented to the maintenance window (previously the main window, so a modal maintenance window hid them);
> ② the left-column four buttons become "New / Rename / Export / Delete" (English `New / Rename / Export / Delete`, trailing ellipses removed);
> ③ the left-column context menu only appears with ≥2 items selected; the delete item only appears when at least **two user playlists** are selected
> ("Favorites" is not a deletable object: Favorites + one playlist shows no delete, Favorites + two playlists deletes only the two);
> ④ the right-side four sort buttons and "Remove from playlist" are back on **one row** (English sort uses short Up / Down / Top / Bottom words + tooltips),
> window minimum size 1200×560, no text clipping in English;
> ⑤ the bottom note is changed to "Any change in the two lists above takes effect only after clicking 'Save' at the bottom-right…" (T161 updates the wording);
> ⑥ regression: `test_unified_playlists.py` adds the maintenance-window single-track export parent window / export success, right-click menu bounds, no button ellipses and one-row layout.

> **Playlist maintenance window and playlist-name rules in English UI (T159)**:
> ① the "Maintain playlists…" window is enlarged by default to 1200×640 (min 1100×560), left column min 460px, button min widths locked to the text;
> the right-side four sort buttons sit on one row, "Remove from playlist" on its own right-aligned row, so English labels are no longer clipped;
> ② the playlist name limit is lowered from 40 to **20 characters** (counted by characters, same limit for Chinese / English, so the left column fully shows the longest name);
> the hint becomes "at most 20 characters / 最多 20 个字符", with a live over-length warning while typing;
> ③ the left-column context menu no longer shows delete when only one playlist is selected; delete is only enabled for multi-select (≥2) (rename still allowed for single selection);
> ④ regression: `test_user_playlists.py` / `test_user_playlist_ui.py` add character bounds and live validation,
> `test_unified_playlists.py` adds English button width, longest-name visibility and single-select context-menu cases.

> **Fix pure-piano tracks being hallucinated into lyrics like "Terima kasih telah menonton" by Whisper (T158)**:
> ① measured `D:\Symmix\Music\Sample_Piano_02_B.mp3` has `voice_ratio` of only 0.00099 (real singing samples 0.04\~0.11),
> yet Whisper fabricated multilingual outro boilerplate on speechless music from its training data; the 5 local files incl. `whisper-cli.exe` match the hash of the members inside the GitHub `v1.7.6` official zip, and `ggml-large-v3-q5_0.bin` matches the HuggingFace official LFS oid,
> confirming a known model hallucination, not a backdoor or replaced component;
> ② `asr.HALLUCINATION_BOILERPLATE` collects multilingual outro boilerplate, adds `looks_like_hallucination()`
> (all boilerplate / repeated-line ratio ≥ 50% / ≥60 seconds leaving only the same line), while `looks_instrumental()` still first requires
> `voice_ratio < VOICE_MIN_RATIO` then accepts "empty result or hallucinated result", so low-ratio real singing like `Sample_Song_01_CH` is
> not misjudged as pure music;
> ③ `MainWindow._lyrics_job_done()` moves the instrumental decision ahead of "write to disk when there are segments" (the old order was reversed,
> so the instrumental decision never ran for non-empty segments); on a hit it clears online candidates and marks `state=instrumental`, writes no `.lrc`,
> and passes the task duration `seconds` into the decision;
> ④ regression: `test_asr.py` 51 → 54 cases, `test_lyrics_pipeline.py` 59 → 61 cases, total **1141 cases**;
> old `.lrc` files are not rewritten automatically; click "This is instrumental" or "Regenerate" in the lyrics card.

> **Playlist maintenance window left-column multi-select / multi-select export to a chosen folder / multi-select delete skips Favorites**:
> ① the left-column playlist list supports Ctrl / Shift multi-select; "Rename…" is only usable for a single user playlist, "Delete…" is usable when at least one
> user playlist is included ("My favorites" can be selected and exported, but is always skipped on delete; with only Favorites selected, delete is unavailable);
> ② the left-column context menu offers "Export selected…" and "Delete selected N playlists…" based on the selection set, and the confirmation says favorites will not be deleted;
> ③ multi-select export shows the folder dialog only once, writing one `.m3u` per selected playlist (Favorites' file name is `Symmix 收藏.m3u`,
> the currently shown list keeps the right-side WYSIWYG order); empty playlists are skipped and explained in the receipt, same names within the batch get ` (2)` automatically,
> no saved playlist record is changed; single-select export still uses the original "Save As";
> ④ regression: `test_unified_playlists.py` adds 5 cases (left-column multi-select button state, multi-select delete skips favorites, context menu,
> multi-select export end-to-end, de-duplicating same names in a batch), total **1134 cases**.

> **Unified export / playlist maintenance merging Favorites / main-list sort / batch move / optional FFmpeg extended decoding**:
> ① the "File" menu becomes "Export playlist (M3U / M3U8)…": first choose "My favorites" or a user playlist, then Save As;
> keep `.m3u` UTF-8 with BOM / `.m3u8` without BOM, empty list writes no file; the maintenance window adds "Export…", exporting the right-side
> list currently seen (incl. unsaved edits, without changing saved records);
> ② the playlist maintenance window is enlarged by default to 940×600, left column wider, the left and right blocks each in a bordered panel; the left button row becomes
> "New… / Rename… / Export… / Delete…" (Export before Delete). At the top is the fixed "My favorites" (cannot be
> renamed / deleted), supporting batch "Remove from favorites" and right-click "Add to favorites / Un-favorite"; only Save writes back
> `data/favorites.json` (image favorites untouched); Cancel does not touch a single byte;
> ③ the main list adds a sort dropdown: Default (folder + filename) / Title / Artist / Duration / Album / **Genre** / Year
> (the redundant "By folder" is dropped); it only changes the display order, user playlists keep manual order and the sort box is disabled in the playlist view
> (config `playlist_sort`, v26 → v27 migrates the old value `directory` back to default; v27 → v28 adds
> `extended_audio_stats_seen`, so people who already had extended formats enabled before the upgrade also get the statistics once);
> ④ right-click with ≥2 selected and "Move files" enabled and a usable target folder shows "Move selected N tracks…": pre-checks same-name conflicts, confirmation defaults to No,
> never overwrites; on failure the original file stays in place with a pinned receipt;
> ⑤ a new optional "Enable extended audio formats" (off by default, config `extended_audio_enabled`): the first time it is turned on it auto-downloads FFmpeg
> (\~110 MB) into `<program folder>\extras\ffmpeg` (`.part` + atomic replace, cancellable), and only then scans / decodes
> `m4a / aac / wma / ape` etc.; while off it keeps skipping and hints in the scan summary, and non-headless shows the friendly reminder once pointing to Settings;
> the rescan after download / turning the switch on reports the stats in the status bar and a dialog "Now supporting N extended-format audio files that could not be recognized before
> (M4A X, AAC Y…)"; download verification becomes **SHA-256 + FFmpeg version double check**: prefer upstream `.sha256` /
> `.ver` (official source and mirrors tried in turn), only falling back to the pinned baseline if all fail; hash or version mismatch never overwrites the existing component, switch mirror
> and retry; only after passing is the `.ffmpeg-old-*` backup used for atomic replace; Settings → "Playback and display" adds "Re-download / update FFmpeg…"
> (forced re-download after confirmation, becomes "Cancel download" while downloading, progress and failure reason shown right on the Settings page, old component kept on failure);
> ⑥ revert the LRCLIB app-ID UI / config / request header mistakenly added last round: no registration, the identified `User-Agent` + 0.75-second throttling
> is enough; keep the `Retry-After` jitter; `tests/test_lyrics_online.py` back to 29 cases;
> ⑦ **Favorites pinned as the implicit playlist**: the top of the right-click "Add to existing playlist" submenu is "Favorites", the multi-select main menu adds an entry
> "Add selected N to favorites" (existing favorites stay in place, new favorites appended in selection order); the top of "Play playlist ▾"
> is "My favorites"; when the local machine has ffmpeg.exe the tests generate real m4a / aac / wma on the spot and run both decode paths (the app itself
> generates no media files). `test_unified_playlists.py` (10 → 15) and `test_extended_audio.py` (10 → 20),
> total **1129 cases**.

> **Right-click multi-select supports "Delete selected N" and "Mark selected N as instrumental" (T157)**:
> ① with 2+ tracks multi-selected (Ctrl / Shift) in the playlist, the right-click menu shows "Delete selected N tracks…" and (when the lyrics feature is on)
> "Mark selected N tracks as instrumental…"; single tracks still use the row-end delete button / lyrics card button, no new shortcut is added, `Delete` still deletes nothing;
> both confirmation dialogs use "Yes / No" defaulting to "No", headless shows no modal, and Cancel touches not a single byte;
> ② `MainWindow.delete_tracks()` does not loop calling the single-track `delete_track()`: first resolve indices → paths, delete non-current tracks first,
> the currently playing one last (so the next track is not picked onto another soon-to-be-deleted track); rebuild the list once / write config once / emit one receipt;
> already-missing files are only removed and counted; files that fail to delete stay in the list with the red bar + status bar `seconds=0` pinned (naming the file and reason);
> favorites, user playlists, lyrics tasks / waits / mirrors are cleared together for the tracks actually removed;
> ③ `MainWindow.mark_selected_instrumental()` shares `_cancel_lyrics_work_for()` with the single-track path, skips already-marked ones and counts them,
> uses `LyricsStore.mark_instrumental_many()` to write `index.json` once; the confirmation states the program lyric files (incl. the edited copy)
> will be deleted while audio and the neighboring `.lrc` stay untouched; if the currently playing track is selected, the lyrics panel conclusion / progress is withdrawn in sync;
> ④ `tests/test_delete.py` 14 → 20 cases, `tests/test_lyrics_instrumental_manual.py` 9 → 12 cases; total **1094 cases**.

> **A playlist shows only tracks in the current music folders (T156)**:
> ① remove the fallback in `_music_tracks()` that pushed raw out-of-folder paths back via `os.path.isfile()`, and change to
> `_playlist_tracks_in_library()` taking only the intersection of playlist records and the current `_all_tracks` (enabled music-folder scan result);
> after a music folder is removed / unchecked / all cleared, old playlist entries no longer show or play; the playlist's raw records
> still stay in `data\playlists.json` and recover in original order after adding the folders back and rescanning;
> ② the count beside "Play playlist ▾" counts only currently playable ones (`_push_playlists()` passes `tracks` and `total_count`);
> after the original folder is removed that row shows "No playable songs right now" and is greyed with the theme `MUTED` (hovering does not light the accent background), and `_library_ready()` refreshes the menu after rescanning;
> the empty-playlist view and switch receipt distinguish "never added songs" from "songs are not in the current music folders" (hinting to add the folders back);
> ③ `tests/test_user_playlist_ui.py` adds 2 cases (22 total) covering clearing all folders / removing only one folder /
> adding the folder back to recover; total **1085 cases**.

> **Compare revamp: default 2 rows (max 5) adaptive row height + right-click temporary fixed compare (T155)**:
> ① `compare_rows` range narrowed to **2\~5**, default **2** (config v24 → v25: 3 kept, 6 / 10 → 5, invalid → 2);
> fewer rows means bigger rows — 2 rows max 96px / amplitude 32px, 3 rows 76px / 24px, 4\~5 rows 52px / 16px, always equal height
> and amplitude on screen (at 1200×680 5 rows shrink slightly to about 48px due to total height, never exceeding 4 rows in reverse);
> ② the playlist right-click adds two sibling actions "Compare with currently playing music" / "Compare these N tracks", listing **only currently valid actions**
> (selecting 1 track shows no "Compare this 1 track", selecting all 5 shows no over-limit "with current playing" grey item, and when the current one is already in the group the former is not shown again);
> the fixed group draws only the selected 2\~5 tracks,
> fills no rows, with the current playing first; `compare_selected()` auto-plays the earliest track in the list when the current one is not in the group;
> ③ right-click compare is a **temporary session**: it never writes `compare_rows`, nor `compare_mode` when opened temporarily; when playback leaves the group /
> a member is deleted or lost after rescan / fewer than 2 remain / the switch is turned off by hand, it restores the state before the session (if it was already on, returns to normal automatic compare
> using the saved default row count);
> ④ `NextUpPanel` adds fixed-path rendering and the `row_max_height()` / `row_amp_cap()` banding entries;
> new `tests/test_fixed_compare.py` 12 cases, `test_compare_rows.py` / `test_next_preview.py` /
> `test_wave_colors.py` / `test_settings_ranges.py` updated to the 2\~5 range, `tests/dpi_probe.py` compare case fixed at 5 rows;
> ⑤ the "About" text becomes "Compare 2\~5 whole-track static waveforms side by side". Total **1083 cases**.

> **Lyrics source priority reordering + two-level choice + automatic online lookup (T154)**:
> ① the local order is fixed to **embedded → neighboring same-name file → reference lyrics folder**, with the mirror (user-edited copy / confirmed choice) always first;
> ② when there are multiple local copies, don't pick arbitrarily: only record candidates (`index.json` gains optional fields `source_candidates` / `source_candidates_sig` /
> `source_choice` / `source_choice_sig`), and after the current track accumulates actual playback time under "auto-fetch lyrics wait" it asks once and remembers; background tracks only record and do not pop up; headless takes the first in fixed order;
> ③ in the automatic flow, when there are no local lyrics, after waiting it **first queries LRCLIB online once automatically**, and only continues to on-device recognition when there is no result or only plain text;
> each song queries online once per round, and a recognition failure does not go back online (the old gates for `.lrc` / instrumental / failure limit still apply); headless still does not go online;
> ④ "Regenerate" becomes two-level: top level **Local lyrics / Online (LRCLIB) / Local generation**, with the local button stating its state by 0 / 1 / multiple;
> with multiple copies it opens a second-level list (type / filename / timed or not / line count), and the previous choice is only the default highlight, changeable; cancelling the second-level choice
> does not fall through to online or on-device generation, nor clear old lyrics;
> ⑤ the Settings wait item is renamed "Auto-fetch lyrics wait (10\~30 s)" and states it covers both automatic online and on-device recognition; the online note states
> the 0.75-second global throttle does not get faster with higher concurrency. New `symmix/ui/lyrics_source_dialog.py`, `tests/test_lyrics_sources.py`
> 12 cases; `test_lyrics_online.py` updates the automatic-flow and settings assertions, `test_lyrics_pipeline.py` updates the top-level option assertions;
> total **1060 → 1072 cases**.
>

> **On-device recognition first-line now uses whisper.cpp token timestamps, fixing slow songs' first line being 4\~5 s late (T153)**:
> The old logic only read the segment start from `.lrc` and reverse-inferred the first line with "segment end − char count × 0.092 s"; "Song B"'s first segment
> `0.00 → 6.36` sang for over 5 s was estimated as 1 s, pushing the first line to `00:05.36` (actual onset about `0.71` s).
> `asr._whisper_args()` adds `-ojf`; `asr.parse_full_json()` reads each segment's first real token's
> `tokens[*].offsets.from` (skipping `[_BEG_]` / `[_TT_...]`), `_pump()` prefers the token start, and only when JSON is
> missing / corrupt does it fall back to the old `retime_leading_silence()`; from the 2nd line on, the segment start is also replaced by the real token
> start (generally 0.5\~0.7 s earlier). Measured on "Song B" the first 40 seconds output `0.71 / 6.85 / 12.32 / 18.44 / ...`;
> old `.lrc` files are not rewritten automatically; click "Regenerate" once. `tests/test_asr.py` 49 → 51 cases, total **1060 cases**.
>
> **Online lyrics query only LRCLIB, fully manual trigger, request throttling respected (T152)**:
> Delete the Lyrics site A / Lyrics site B adapters and all automatic online logic; `lyrics_online` keeps only the LRCLIB
> public HTTPS API (`/api/search`, sending only title / artist / duration, never uploading audio). With the lyrics feature on,
> the automatic path only does local collection and on-device recognition; only when the user explicitly chooses "Search lyrics online (LRCLIB)" in "Regenerate"
> does it send requests (with an empty track "Regenerate" is still clickable, as the manual entry). The client `User-Agent` carries the app version and project homepage;
> before each request a 0.75-second serial throttle (\~80/min, below LRCLIB's \~90/min guidance for identified clients);
> on 429 / 503 it reads `Retry-After` and retries at most 2 times (single cap 30 seconds). Config v23 → v24 narrows
> `lyrics_online_parallel` to 1\~5, default 2 (old default 10 migrates to 2), deletes `_online_attempted`;
> Settings page / "About" / disclaimer and the Chinese-English catalog are all updated to LRCLIB-only and manual-trigger wording. Tests switch to fictional lyric samples;
> `test_lyrics_online.py` 29 cases pin it (old sources deleted, throttling, 429 retry, automatic path not going online, v23 → v24 migration);
> total **1058 cases**.
>
> **Favorites folders are no longer auto-added to the music / image folder list (T151)**:
> The two favorites folders of "Materialize favorites" are only export destinations; delete `MainWindow._sync_favorite_dirs()` and its calls in
> `_apply_settings()` / `_materialize_done()`, and update the "added to playback folders" receipt and the Settings page
> hint wording in sync. After the user deletes `Symmix收藏音乐 / Symmix收藏图片` in Settings and saves, they are no longer
> auto-added back; to see the copies, add the folders yourself via "Add folder…" on the corresponding folder page. `tests/test_materialize.py`
> 28 → 27 cases, total **1058 cases**.
>

> **"Regenerate lyrics" clears old lyrics before rebuilding after confirming the source (T147)**:
> ① `regenerate_lyrics()` drops the old `edited` early-exit gate; after confirming the source it immediately calls
>    `_reset_lyrics_for_regenerate()` to clear the index record (incl. `edited` / `base_rel`), mirror files
>    (the original + `.edited.lrc` manual copy), old on-device / online tasks, queued items and the post-start countdown; the choice dialog wording
>    also states that old lyrics (incl. the manual copy) will be cleared, and the music folders are read-only, not a single byte touched;
> ② before clearing it does a read-only validation (is the ready-made source still there / is the component installed / does online have title and source); cancelling or failing validation
>    touches nothing; after the component finishes downloading, `_resume_pending_regeneration()` automatically continues the rerun;
> ③ the in-memory set `_lyrics_regenerating` makes `_load_lyrics()` not pull old sidecar `.lrc` / embedded /
>    reference-folder lyrics back during regeneration, `_arm_lyrics_wait()` starts no countdown, and the lyrics card shows a "regenerating /
>    searching online" dedicated hint; on result write or failure it releases the mark; after a failed re-analysis this run does not auto-go-online again;
> ④ `_online_job_done()` ignores late results from old online tasks by sender; manual online selection goes through
>    `search_candidates(..., force=True)` / `OnlineLyricsJob(force=True)` to bypass the in-process search cache
>    and really re-query once (new results still written back to the cache);
> ⑤ new `tests/test_lyrics_regenerate.py` 11 cases, reworks `tests/test_lyrics_edit.py` manual-edit cases,
>    total **1053 cases**.
>
> **Single-route on-device recognition no longer has its threads cut, remaining time no longer jumps (T146)**:
> ① `asr.threads()` becomes `min(8, max(1, cores - 1))`; `MainWindow._launch_lyrics_job()` spreads threads across the routes **actually running at the same time**
>    (running + queued, cap still `lyrics_parallel`) and deducts the thread budget already used by running tasks:
>    a 4-core single song gets 3 threads (previously only 1 with default parallel 2), so CPU is no longer idle on a VM;
> ② `ProgressTiming` uses **the average speed over the whole current stage** to estimate remaining time (the 25-second short window is removed),
>    so when whisper.cpp steps in 30-second windows there is no more 16 minutes at 57% then 20 seconds at 77% jumping;
> ③ `test_asr.py` +1, `test_lyrics_timing.py` +1, `test_lyrics_pipeline.py` +2, total **1042 cases**.
>
> **Settings window fixed size + in-page scrolling, small screens no longer clip the bottom buttons (T144 / T144 continued)**:
> ① all 5 tabs are wrapped in a `QScrollArea`, the bottom "Restore defaults / Cancel / Save" stay outside the scroll area;
> ② new pure functions `settings_dialog_size(content_w, content_h, avail_w, avail_h)` and
>    `settings_dialog_position(...)`: the window is sized to a fixed size from the screen's available area (height cap 640, width takes the larger of the content's minimum width and
>    900, leaving margins on all sides), 600 tall on a 1280×680 logical screen; **after T144 continued both Chinese and English are a fixed 900 wide**;
> ③ content width is recomputed with `invalidate()/activate()` after localization + wrapping (to avoid measuring stale cache);
> ④ the main window's restored last size is also clamped to the available screen (`clamp_main_window_size`, still keeping min 980×600 and
>    default cap 1200×680);
> ⑤ **the English settings window is no longer pushed to the screen's right edge by long sentences (T144 continued)**: the playback page "single-track duration + memory limit" side-by-side row
>    has min width 920px and the whole page 952px, split into two rows; the "Enable move files" English switch text is shortened; image page cache hints are all
>    allowed to wrap (previously the Chinese pushed that page to 864px); Chinese and English content min widths drop to 840 / 834 (with 48 borders), the window
>    stays a stable 900 wide. New `tests/test_settings_dialog_size.py` 7 cases, total **1038 cases**.
>

> **Recognition component download gains a domestic mirror fallback, no VPN needed in China (T145)**:
> ① the 1 GB model first goes to `hf-mirror.com`, and falls back to the official HuggingFace on failure; the GitHub runtime packages (CPU / GPU)
> keep the official source, and on rejection try `ghproxy.net` / `gh-proxy.com` in turn; all sources are https, same version / filename;
> ② `install()` uniformly goes through `_download_first()`: on the first source failing it auto-tries the next, cancel stops immediately, and on total failure the error string
> names the file and every host (e.g. `whisper-bin-x64.zip: github.com: ...; ghproxy.net: ...`);
> ③ `test_downloader.py` adds 4 cases (mirror list / auto fallback / cancel does not continue / error names hosts), total **1038 cases**.
>
> **"About" / English settings page / 18 transitions and 18 colors / settings window raised another half row (T143)**:
> ① the "About" body no longer hard-codes min width 1100: it narrows to the screen's available logical width (`min(1000, max(560, screen width - 140))`)
> and explicitly wraps, fixing min=max, with 18px left/right margins — 175% / 200% high-DPI screens no longer clip the right-side text;
> ② the English settings page adds `选择… → Choose…`, `分钟 → min`, and the tab `Playback and display`
> (no `&`, to avoid being swallowed as a mnemonic by Qt); ③ delete Ken Burns (a continuous slow zoom, not a one-shot transition),
> add **rectangular reveal / diamond reveal** two real transitions, now **18 real transitions** (dropdown 19 items = Random + 18,
> "Random (default)" is not a 19th transition); config v22→v23 migrates the old `kenburns` to `fade`;
> README (Chinese & English) clearly states **18 colors / 18 transitions**, Random (default) just picks one of these 18;
> ④ the settings window's initial upward shift becomes two and a half font heights (`settings_initial_y()`, the top edge still clamped on screen).
> **1027 automated tests all green** (adds narrow-screen About, English settings page, v22 migration, settings window position 4 cases).
>

> **"About" adds user playlists and image notes / MIT unofficial Chinese reference / bilingual sync rules**: ① `_about_body()` adds two concise notes (the user-playlist entry "Play playlist ▾" and right-click add; the image-note entry "Note", 500 chars, fixed three lines and "Notes only"), Chinese-English catalog updated in sync; body width lower bound 900 → 1100, keeping the English body height ≤760px (`tests/test_i18n.py` adds 1 case); ② new `LICENSE.zh-CN.md` unofficial Chinese reference translation (the standard English `LICENSE` original unchanged word for word; stating MIT allows commercial use / redistribution must keep the copyright and license notice / no additional attribution conditions may be added to the standard MIT text), README (both languages) and doc index cross-linked; ③ new §0 "Document language and bilingual sync": the English `NAME.md` is the source of truth, change English first then sync `.zh-CN.md`, fact changes must update both files in the same change, written into AGENTS and both READMEs, `tests/test_docs_bilingual.py` adds 1 case checking paired file existence / top cross-links / index registration. **1027 automated tests all green**.
>
> **Documentation and UI wrap-up (bilingual README / 16 transitions / online lyrics disclaimer)**: ① both READMEs fill in the three major capabilities added later under "what this program mainly does" (lyrics from multiple sources, image notes / notes-only / wheel zoom-drag, user playlists and playlist-only playback), the first-use steps add "image folder → Add folder…", the online note becomes "offline by default; only after enabling lyrics does it download the recognition component on demand and prefer online lyric search", the transition animation becomes **16 real transitions + Ken Burns slow zoom** (adds the 16th "Vertical flip / 上下翻页", entering the random pool; dropdown 18 items = Random + 16 transitions + Ken Burns); ② the online lyrics disclaimer is written into README (English Disclaimer / 免责声明), the program About window, the lyrics card source line (appending "public-site lyrics, for personal study only, no commercial use" after the online source), and the Settings → "Lyrics" online-source note; ③ the doc index adds the correspondence of Chinese & English READMEs and clarifies "new docs are added in pairs as `NAME.md` English default + `NAME.zh-CN.md` Chinese; long engineering docs are translated in batches"; this round first lands `THIRD-PARTY-NOTICES.md` and `PHILOSOPHY.md` as "English default + `.zh-CN.md` Chinese copy", keeping both Chinese originals and cross-linking, and the README doc indexes are updated in sync; ④ known limitations state m4a / aac / wma / ape are still not built in this version and the exe size cost of FFmpeg / PyAV (about 80\~150 MB, single-file exe may reach 140\~200 MB). **1021 automated tests all green** (assertions merged into existing cases, no new test count).
>

> **User playlists**: the music side adds a third view (All / Favorites / Playlist), data stored in `data\playlists.json`
> (atomic write, broken file treated as empty, write failure gets red bar + status bar pinned, not stuffed into `config.json`; config v21 → v22 adds
> `active_playlist_id` to remember the last viewed playlist). To the right of the search box a new **"Play playlist ▾"** is added: lists playlists
> (with counts, empty ones greyed, the current one ticked) + "New playlist…" / "Maintain playlists…". The list supports Ctrl / Shift
> multi-select; **right-click** selected tracks → "Add to existing playlist ▸" or "Create new playlist…", auto dedupe and case-insensitive comparison,
> skipping songs already in the playlist with an honest receipt. The **"Maintain playlists…"** window can create / rename / delete playlists, drag-sort on the right
> or move up / move down / move to top / move to bottom / remove from playlist (**the right track list supports Ctrl / Shift multi-select**; multi-select move-to-top / move-to-bottom places them as a block at the very front / back in original selection order, move-up / move-down shifts each by one and keeps relative order); edits are on an in-memory copy, only clicking "Save" writes to disk, and clicking "Cancel" touches not a single
> byte, missing files are marked "(file not found)" but not auto-deleted. Views are mutually exclusive, switching recomputes only from the in-memory full set without rescanning the disk,
> if the currently playing song is still in the new playlist playback continues, if not it continues to the next / stops cleanly per T94; when the program deletes / moves files the playlist
> records are removed / repathed accordingly, unplugging a drive does not change records.
> **Current-view buttons follow the full-track waveform color (T141)**: stopping in a user-playlist view lights "Play playlist ▾" in solid full-track waveform color +
> dark ink text; the currently active one of "Favorites only / Play all" and the image-side "Notes only / Favorites only / Show all" likewise follows
> `viz_color_bar` (changes together when the full-track waveform randomizes / switches preset, **no longer mixed with the lyric / UI accent color**;
> the top-right "Dark / Light" keeps a neutral background).
> **Settings window default position raised slightly (T141)**: window size and page layout stay the same; only on first open it is lifted
> two lines of text above Qt's default position (top edge clamped within the screen's available area), no longer turning the page into a scroll area.
> **1021 automated tests all green** (adds `tests/test_user_playlists.py` 8 cases + `tests/test_user_playlist_ui.py` 20 cases).

> **Image notes (T140: text notes + three mutually exclusive filters)**: `notes.json` separately stores image path → note text
> (atomic write, broken file does not crash, write failure right-half red bar + status bar pinned), **never auto-cleaned** (a deleted image can be restored from the Recycle Bin;
> records are deleted only via "Clear note" or saving empty). **The "Note" button sits in the bottom button row, right before "Resume photos"**
> (an action on the current image, same level as Prev / Next / Resume); the caption row's right end is split into three fixed buttons:
> **Notes only / Favorites only / Show all** (mutually exclusive single choice, the active one lit, all with tooltips; no "favorited AND noted"
> intersection, and no "clear notes filter"). Clicking "Note" **auto-pauses the slideshow**; the editor is a `QTextEdit` +
> `0 / 500` counter + Save / Cancel / Clear note, staying paused after save / cancel. Notes are displayed outside the image in a
> **fixed three-line viewport** (height = top/bottom padding + 3 × body line height, computed from font `lineSpacing`, not hard-coded pixels;
> layout preserves the user's own line breaks). At most three lines display statically; beyond three lines it **holds 1.5 s at the start**, then every **4 s**
> smoothly scrolls up one line (no pause between lines, otherwise one line would take 5.5 s), and after holding 1.5 s at the end jumps back to the start (option A). **The current line is bold and follows the current lyric-line color chain**
> (default / random accent, auto-darkened in light theme), other lines use the theme text color; **notes keep scrolling while the slideshow is paused**
> (pause only stops image changes). It collapses together when fullscreen chrome is collapsed.
> **The music-side header row is also split into two fixed buttons: Favorites only / Play all** (the active one lit), aligned left/right with the image side.
> Switching filters recomputes only from the in-memory full set without rescanning the disk; when filtered empty there is a reason and a "Show all" way back. **989 automated tests all green** (`tests/test_image_notes.py` 22 cases).
>

> **Photo wall (T139: wheel zoom / drag when zoomed / auto-pause)**: the photo wall supports mouse-wheel zoom anchored at the mouse position
> (1× → 8×, 1.25× per step); when zoomed, hold the left button to drag-pan and clamp to bounds, never dragging the image out of the viewport;
> at 1× dragging does nothing. Cursor: arrow at 1×, open hand when zoomed, closed hand while dragging. **The wheel actually changing zoom** and
> clicking "↺ counterclockwise / ↻ clockwise" auto-pause the slideshow (button becomes "Resume photos"); "◀ Prev / Next ▶"
> is just a quick look and does not affect the timer / pause state; clicking Resume resumes the slideshow but keeps the current zoom, resetting on image change / rotate / delete / file loss /
> switching image set. The caption row shows "Viewing N% · …" before the paused prefix (English synced). 1× uses the original
> `_pixmap / _compose` path; when zoomed a separate high-resolution detail image is decoded (not into the slideshow cache), and next-image pre-decoding is skipped while zoomed;
> zoom and drag also work in fullscreen. **967 automated tests all green** (adds `tests/test_image_zoom.py` 13 cases).

> **Lyrics / search (T136: online title normalization, album·genre·year search, remove global time offset)**:
> Before online query, `lyrics_online.clean_track_title()` strips track numbers and known artist prefixes from the tag title
> (`126.ArtistF - SongD` → `SongD`, `2002年的示例歌曲` / `7 Demo Song` untouched), and `metadata_score()`
> compares both sides by normalized title; measured LRCLIB returns a same-artist timed LRC (score 1.0), no longer falling back to 5\~6 minutes
> of on-device recognition. The tag layer adds `album` / `genre` / `year`, `TagCache` rises to `CACHE_SCHEMA = 2` (old cache
> auto-rereads once), `Track` and `Playlist.search()` support these three together, the search box placeholder is updated in sync
> (`SongJ`, `Blues` can both find "Song D"). **Delete the global "time offset" in Settings**: config
> v20 → v21 drops `lyrics_delay`, `LYRICS_DELAY*` / `_lyrics_offset_for()` /
> `LyricsPanel.set_offset()` are all deleted, all sources display on the original lyric timeline (per-song fine-tuning still goes through the whole-song time offset in "Edit lyrics",
> saved as a manual copy). **T136 continued**: a user manually clicking "This is instrumental" always takes effect immediately
> (clearing the manual `.edited.lrc` together with the original; automatic detection still by default protects manual lyrics); Settings → "Lyrics" master-switch
> explanation merged into one, deleting the duplicate old "script setting" paragraph; search placeholder adds "year".
> **949 automated tests all green** (`test_lyrics_online.py` +2, `test_tags.py` +1, `test_playlist.py` +1,
> `test_lyrics_panel.py` -2). The statistics position and folder-list interaction wrap-up is in the next T137 item.
>

> **Settings UI / folder list (T137: lyrics stats back in the title parentheses, "Remove selected" follows the list selection)**:
> Settings → "Lyrics" collected statistics move back to the same row after the "Lyrics" heading, wrapped in parentheses
> (`(N lyrics collected · M marked instrumental)`), and the Chinese simplified/traditional scope note stays alone below the dropdown;
> the folder list enables `ExtendedSelection` (single click single-select, Ctrl / Shift + click multi-select, click-drag range-select),
> "Remove selected" deletes by the list's highlighted selection (no longer by check state; check state only means included in scan); when nothing is selected it
> prompts to select first. **950 automated tests all green** (`test_settings_dir_gate.py` +1, settings-page stats / note separation and
> new catalog entries synced).

> **Audio device / lyrics panel (T138: auto-follow on plugging earphones + instrumental shown prominently)**: new
> `audio_devices.system_default_output_id()` discovers system default output changes via the Windows Core Audio endpoint ID
> (PortAudio's default index is just a `Pa_Initialize()` snapshot and may never update); when following the system default, if the engine finds the endpoint
> changed it re-enumerates and reopens the stream; specified devices are unaffected, and after switching it does not rebuild repeatedly. Instrumental draws a fixed line in the center of the lyrics panel
> "This song is instrumental with no lyrics; please enjoy." (bold + follows the current lyric color / theme, no timeline), no longer the grey
> small text "Instrumental (no lyrics)". **During recognition "Regenerate" and "This is instrumental" stay clickable** (T138 continued): Regenerate
> interrupts the old task and reschedules (when a ready-made / online source is chosen it interrupts the old task then switches source), clicking instrumental immediately interrupts and records the mark;
> clicking Regenerate on an instrumental immediately withdraws the panel's instrumental conclusion, while "Edit lyrics / Convert script" still wait for recognition to end.
> **954 automated tests all green** (`test_device_loss.py` +2, `test_lyrics_pipeline.py` +1,
> `test_lyrics_panel.py` +1, new catalog entries synced).

> **Lyrics (T135: script setting only governs on-device generation + per-song manual "Convert script")**: the script setting in Settings is narrowed to
> "Chinese simplified/traditional setting for local parsing" (Simplified Chinese (default) / Traditional Chinese, config v19 → v20: old empty value /
> bad value return to simplified, `traditional` kept), **only affecting newly generated on-device lyrics afterwards**; changing settings and upgrade migration both
> no longer batch-rewrite existing lyrics; sidecar `.lrc` / embedded / reference folder / online lyrics are all saved and displayed as-is.
> The lyrics card's bottom-right adds a fourth button "Convert script": it decides direction from the text itself (Japanese kana / Korean Hangul
> skipped, pure English / digits not converted, direction decided by counting simplified-only / traditional-only chars, refusing with an explanation on a tie), writing only
> `<program folder>\lyrics\song title.edited.lrc` manual copy (original kept, restorable, clicking again converts back),
> time tags / `[ti:]` / `[offset:]` / line-break structure kept verbatim. **947 automated tests all green**
> (`test_zhconv.py` +3, `test_lyrics_pipeline.py` +2, `test_lyrics_panel.py` four-button geometry).
>

> **Lyrics (T131: multi-artist tag online lookup)**: multi-artist tags like "Song M"'s `人物P,人物Q,人物R;`
> no longer treat the whole string as one artist name. Online query tries "as-is → merged with spaces → each artist" in turn, stopping once a combination
> obtains a decent candidate; metadata scoring compares names individually (glyph + pinyin), any matching member counts as an artist match,
> different order also counts, and scoring is still against the local original metadata. Measured Lyrics site A returns a timed "人物Q / 人物R / 人物P"
> candidate (score 1.0), LRCLIB returns another 4. `tests/test_lyrics_online.py` +4 cases, **924 automated tests all green**.

> **Lyrics (T130: online sources fixed, settings master-switch linkage, script / offset on one row)**: the lyrics card drops the "Online source…" button;
> the settings page drops the "Search lyrics online" checkbox and the "Online source…" button and deletes `ui/online_sources_dialog.py` — the
> online sources are fixed built-in as **LRCLIB → Lyrics site A → Lyrics site B** (adds a Lyrics site B plain-text adapter for overseas catalogs;
> the settings page directly shows all three URLs), no longer letting the user edit the list. Config v17 → v18 drops the `lyrics_online_enabled` /
> `lyrics_online_sources` two old keys; online lookup only takes effect when "Enable lyrics" is on; that switch becomes a paragraph of note text after it
> (prefer online for accurate lyrics, fall back to on-device recognition if not found). **When the master switch is off, all options below are greyed as a block and saved values are kept as-is**;
> the "Lyrics script" dropdown is narrowed to the text length and placed on the same row as "Time offset (0\~3 s)"; in compare mode the lyrics card's three action buttons stay collapsed.
> **916 automated tests all green** (lyrics chain 271 cases / 13 files).

> **Lyrics (T128: "This is instrumental" + recognition elapsed / remaining time)**: the lyrics card's bottom-right adds a "This is instrumental" button
> (clickable with no lyrics / while recognizing / while queued, greyed once marked); the "File" menu adds "Mark as instrumental (current song)" in sync;
> clicking it immediately stops this song's on-device recognition, queued items, online query and the post-start wait countdown, writes `state=instrumental`
> (`engine=user`) into `lyrics\index.json`, deletes the mirror lyrics, refreshes the row-end / panel icon, and the status line hints it can be undone in the menu;
> restarting the program also no longer auto-analyzes; a manually edited `.edited.lrc` is still protected (refuses to mark with an explanation); music / image folders are read-only.
> Next to the recognition progress bar and in the bottom-left summary a new "elapsed m:ss · about N minutes remaining" is added, estimated by the recent 25-second speed, progress regression only resets
> the speed window while "elapsed" keeps accumulating, insufficient samples write "estimating", and at narrow widths it automatically degrades to "about … left" / percentage only;
> refreshed every second with polling. New `symmix/lyrics_timing.py`, `tests/test_lyrics_timing.py` (6 cases),
> `tests/test_lyrics_instrumental_manual.py` (8 cases), `test_lyrics_panel.py` +2 cases, `test_lyrics_parse.py` +1 case.
> **T129 fix**: embedded / sidecar lyrics with only "song name - artist" + "this song is instrumental please enjoy" are treated as instrumental
> (`is_instrumental_placeholder()`, the panel and row end both show instrumental), no longer taken as two lyric lines; after marking instrumental
> "Regenerate" "Edit lyrics" stay clickable, Regenerate first clears the mark then goes through online / on-device / ready-made lyrics, edit lets you hand-fill and override the mark.
> **916 automated tests all green** (lyrics chain 271 cases / 13 files).
>

> **Lyrics (v17: online lyrics + local anchor calibration)**: after enabling the lyrics feature it queries online lyric sources first by default (`lyrics_online_enabled`,
> `lyrics_online_sources` default `["lrclib", "site_a"]`), **sending only title / artist / duration, never uploading audio**;
> turning off the lyrics feature or the online switch makes it fully offline, and headless sends no request. Online timelines are adopted directly only when the artist matches and metadata strongly matches /
> or a global offset is computed from local ASR anchors; covers / mismatched artists / plain-text lyrics rebuild the timeline from local ASR anchors,
> low-confidence candidates do not override on-device results; user-edited `edited` lyrics are never overwritten. New `symmix/lyrics_online.py`,
> static pinyin table `pinyin_data.py`, background `OnlineLyricsJob`, the lyrics card "Online source…" button, and the settings online switch /
> source list management; `LyricsStore` adds `STATE_ONLINE` and source metadata (the source line shows the provider and timeline calibration status).
> **898 automated tests all green** (lyrics chain 253 cases / 11 files, new `tests/test_lyrics_online.py` 17 cases; `tests/test_lyrics_edit.py` 12 cases).
> **Edit lyrics**: the time buttons can shift the whole current song earlier / later by 0.1, 0.5, 1 s or reset (saved to `.edited.lrc`, not touching the global offset; disabled for plain-text lyrics).

> **Lyrics (T126: CPU / GPU detection and recognition device selection)**: Settings → "Lyrics" now lists the local CPU (model / cores /
> threads / frequency / memory) and NVIDIA GPU (model / VRAM / driver; integrated GPU is only listed as "other display adapters"), and provides a
> "Lyrics recognition device" dropdown: default CPU; on a CPU-only machine the dropdown has only CPU; with an available NVIDIA GPU it hints
> "You can choose GPU to speed up lyrics analysis (usually about 10×; first time downloads about 423 MB of GPU runtime)". `lyrics_device`
> config default `"cpu"` (version 15 → 16, unrecognized returns to CPU); the GPU runtime (9 files of the official CUDA 12.4 build)
> downloads to `extras\whisper-cuda`, coexisting with the CPU runtime; when GPU fails to start (e.g. blocked by Windows Smart App Control)
> the background task automatically retries on CPU, so lyrics never get stuck; meanwhile the main window immediately writes `lyrics_device` in config back to `cpu`
> and shows a notice bar telling the user, keeping settings and actual behavior consistent. **879 automated tests all green** (lyrics chain 234 cases /
> 10 files, new `tests/test_hardware_gpu.py` 17 cases).
>

> **Lyrics (T125: whole-track recognition missing the opening 17\~30 s lyrics)**: the user measured "Song E" has lyrics at 17\~30 s, but the generated
> `.lrc`'s first line starts at 30.00 s — whisper.cpp's first 30-second window was filled with "lyrics / production company" intro hallucinations, and
> the real lyrics were skipped wholesale. Now `needs_prefix_retry()` triggers only when "no lyrics retained in the first 30 s, but the model emitted raw lines that were filtered":
> it skips the first 10 s (most prone to inducing hallucinations) and re-listens to 10\~40 s separately (`PREFIX_RETRY_SKIP_SECONDS` /
> `PREFIX_RETRY_SECONDS` fixed by measurement), shifts the result by `+10s` and fills only before the whole-track result's first line, keeping the opening retry line on boundary duplicates;
> long intros with no hallucination do not run an extra pass. Old `.lrc` needs one "Regenerate" click in the lyrics panel.
> **UI**: the transport bar icon size 14 → 17px, main play button 18 → 22px (about +20%), applied only to
> `QFrame#transportBar`, the title bar / settings window buttons unchanged.
> **UI**: to the left of the row-end ♥ a non-clickable lyrics status icon is added (external lyrics / generated / edited copy / instrumental / failed, plus two runtime states: recognizing spinner / queued hourglass; `ui/lyrics_status.py`), runtime states overlay the persisted state, and the spinner timer only runs while there are recognizing rows.
> **847 automated tests all green** (lyrics chain 202 cases, T113–T125).

> **Lyrics (T124: queue position, bottom-left summary progress, traditional-role hallucination)**: the user measured three things —
> ① after parallel recognition is full, the queue only writes "queued", with no idea how many are ahead; now the wait queue is FIFO (**no cutting in line,
> no interrupting already-running tasks**), the panel writes "N songs ahead" (running + earlier queued, decremented dynamically as each ahead completes);
> ② "01 Song F" has "人物O 詞曲 人物A" in the intro — not misreading another track, but whisper
> fabricating training-data subtitles on a long intro with no vocals; `HALLUCINATION` previously collected only simplified `词曲` and missed traditional
> `詞曲`, now added and dropped whole-line; ③ the bottom-left summarizes "N running (song name + percentage) + N queued" every 2 seconds
> (the queue count changes dynamically, no longer repeating "how many ahead of the current song"), other actions can temporarily occupy it and it auto-reconnects,
> and with no lyrics tasks the whole row collapses (`seconds=0` errors still pinned).
> **832 automated tests all green** (lyrics chain 188 cases, T113–T124).

> **Lyrics (T122 continued 2: source line no longer covered by subtitles, multilingual scope clarified)**: the user measured "Song W"
> with embedded lyrics, the bottom line of scrolling subtitles pressed into the bottom-left "Source: …"; now timed / static lyrics are strictly clipped by `_lyrics_rect()`,
> leaving one row each at the bottom for the source line and the progress bar. Additionally, in Settings → "Lyrics" page and README "Known limitations"
> a language note is added: on-device recognition is mainly tested in Chinese and English, other languages such as Japanese / Korean are judged by the model itself,
> not yet individually verified. **829 automated tests all green** (lyrics chain 185 cases, T113–T122).
>

> **Lyrics (Phase 7: long-intro alignment, reference lyrics folder, visible source, selectable regenerate, restorable manual copy)** (T122):
> the user measured and added requirements — ① **long-intro first-line misalignment**: whisper writes the first segment start as `00:00.00`
> (measured "Song A" first segment ends at `23.72`), the first segment finishes before the intro does; now it collects each segment's end time from stderr,
> and moves only the first line to "end − estimated text duration" (the same song becomes `11.72 / 18.92 / 25.58`),
> short lines that normally start at 0 s are untouched; ② **two lyric folders separated**: Settings → "Lyrics" is renamed
> **program-generated lyrics folder (optional)**, and below it adds **user-specified reference lyrics folder (optional)** (`lyrics_ref_root`,
> config version 13 → 14, read-only, recursively finds `.lrc / .srt / .txt` by song name / filename, same-name prefers `.lrc`),
> lookup order: mirror → sidecar → reference folder → embedded; ③ **source visible**: the lyrics card bottom-left always shows "Source: …",
> and when auto-reusing sidecar / reference / embedded the status line reminds "reused … (no need to re-analyze; if unsatisfied click 'Regenerate' and choose again)";
> ④ **"Regenerate" asks the source first**: with ready-made lyrics it pops a dialog for the user to choose "bundled with song / in reference lyrics folder / let the program
> re-analyze" (cancel = change nothing; headless still prefers ready-made and pops no dialog); ⑤ **manual edit saved as a copy**:
> saving writes `song title.edited.lrc`, the program-generated / collected original stays untouched; ⑥ the edit window's bottom-left adds
> **"Restore original lyrics"**, switching the active file back to the original (rewriting no content, the copy kept); on rename / move the original and
> copy move together. **829 automated tests all green** (lyrics chain 185 cases, T113–T122).

> **Lyrics (T122 continued: embedded timeline, offset per source, progress with song name, restore-defaults leaves folders alone)**: the user measured five problems —
> ① **embedded USLT has a timeline but does not move**: "Song V"'s USLT holds a full `[mm:ss.xx]` LRC, old code always
> returned it as static text; now it detects the timeline first and passes it to `parse_auto()`, and old static mirrors auto-upgrade to timed when re-read;
> ② **time offset only for on-device generation**: `_lyrics_offset_for()` only subtracts
> `lyrics_delay` from `STATE_GENERATED` and non-manually-edited lyrics; sidecar / reference folder / embedded / manual copy offset 0, embedded lyrics no longer pushed late by half a beat;
> ③ **progress status line carries song name**: `正在本机识别歌词：72%（歌名）` (recognizing lyrics on-device: 72% (song name)), switching tracks clears the previous song's leftover progress status,
> the currently recognizing song's panel and status line sync from the same source, no more "panel 0% / status line 72%";
> ④ **restore-defaults does not touch any folder path**: music / image lists, move folder, favorites music / image folders, lyrics folder,
> reference lyrics folder all kept; only numbers / colors / switches etc. options are reset (`test_settings_reset.py` 7 cases pin it).
>

> **Lyrics (Phase 6: button states, parallel background recognition, English recognition and wrapping)** (T121): the user measured five problems —
> ① **two buttons greyed during recognition**: "Regenerate" "Edit lyrics" are clickable only when "lyrics already exist and not recognizing",
> editing / regenerating answers a plain sentence for a song with no lyrics or recognizing; ② **switching songs no longer loses progress**: recognition becomes multi-route background tasks,
> switching to B keeps A running to 100% in the background, the new song opens another route, queuing only beyond the cap; new config `lyrics_parallel`
> (1\~5, default 2, each route about 2.3 GB memory), thread count spread across parallel routes without affecting playback; background-completed lyrics write silently to disk,
> not stealing the current song's panel / progress / status line; ③ **English songs have no lyrics in the first 2 minutes**: language guessed from song name / filename,
> Chinese characters → `zh`, pure Latin → `auto` (English songs also use an English prompt); ④⑤ **English words split / sentences broken**:
> `_split_long()` uses a 60-character cap for English and wraps by word, never splitting `front` into `f` / `ront`,
> nor breaking `sample words` into `yes you` / `will`. Config `version` 12 → 13.
> **806 automated tests all green** (lyrics chain 163 cases, T113–T121).

> **Lyrics (Phase 5: hallucination gaps, show only at 100%, editable / regenerable)** (T120): the user measured
> "Song C" intro shows three lines "guitar: 人物C", "Song G" three lines "production company : 人物D", and
> during recognition it showed half the lyrics. This phase: ① **hallucination filter adds instrumental performers / production company** (`CREDIT_COLON`
> and `HALLUCINATION`), and passes song name / singer as `--prompt` to whisper.cpp;
> ② **show lyrics only at 100%**, progress becomes a progress bar + percentage in the panel;
> ③ **two buttons at the panel bottom-right**: "Regenerate" first collects the song's own lyrics (adds support for a full
> LRC in ID3 `TEXT` frames / `SYLT`, and fixes GBK mojibake declared as Latin-1), otherwise starts recognition; the `edited` one refuses overwrite;
> "Edit lyrics" opens a two-column table window (timestamps read-only grey, lyrics editable, add / delete rows, modal always-on-top), writing only
> `<program folder>\lyrics\` and setting `edited=True`; ④ the first item of "Lyrics script" in Settings is renamed
> **"Do not convert (keep original lyrics)"**, with its meaning stated. **795 automated tests all green** (lyrics chain 152 cases,
> T113–T120).

> **Lyrics (Phase 4: script and time offset take effect in place, switching songs no longer waits for the previous, progress visible)** (T119): the user reported
> recognized timing is **always half a beat early**, and wanting traditional / simplified lyrics meant re-recognizing the whole song (several minutes). This phase:
> ① **time offset** (`lyrics_delay`, 0\~3 s, default 0.5) is subtracted only on the panel, **never rewriting `.lrc`**;
> ② **script** (`lyrics_script`: keep original / simplified / traditional) is converted only at the moment of writing (`symmix/zhconv.py`,
> OpenCC single-character table + hand-written polyphonic word list), changing settings **only rewrites the on-device generated ones**, manually edited, sidecar / embedded
> are not touched a single byte; ③ **switching songs interrupts the previous song's recognition and queues this one** (an interrupted task does not emit `done`,
> the queue is driven by `finished`); ④ **progress drawn at the card top-right** (the status line writes a copy too);
> ⑤ **re-pushing lyrics no longer flashes the highlight back to the first line**; ⑥ the settings component status states version / model / capacity / path /
> pure-CPU time and "audio never leaves this machine", the "File" menu adds "Regenerate lyrics (current song)".
> Config `version` 11 → 12. **780 automated tests all green** (lyrics chain 137 cases,
> T113 / T114 / T115 / T116 / T117 / T118 / T119).
>

> **Lyrics (Phase 3: switch on-device recognition to whisper.cpp)**: the user measured "Song A": Vosk's Chinese small model can barely make out words on singing sections,
> whole lines are "的" "的都的", in the user's words "the content is wrong, way off"; after switching to whisper another class of
> problem appeared — where nobody sings it fabricates subtitles ("作词作曲 人物A" "中文字幕志愿者" "编曲:某人"). This phase:
> ① **engine switched to whisper.cpp** (official v1.7.6 Windows build + `ggml-large-v3-q5_0.bin`, about 1040 MB,
> extracted to `<program folder>\extras\whisper` and `models\`, audio still never leaves this machine); ② **parameters fixed by measurement**:
> VAD off (it only recognizes speech, singing sections get clipped wholesale), `-mc 0` (the default context window freezes on a single line sung for 90 s),
> `-l zh` hard-coded (`auto` classifies Chinese songs as Latin); ③ **three hallucination gates** (role keywords / known roles'
> `role: name` / the first 10 s "song - artist"), real lyrics with colons ("she said: don't go") are kept as usual;
> ④ **during recognition it puts lines onto the panel one by one** (`LyricsJob.partial`). **759 automated tests all green**
> (lyrics chain 117 cases, T113 / T114 / T115 / T116 / T117 / T118).

> **Lyrics (Phase 2: one switch, next-step hint when no lyrics, on-device recognition available)**: Phase 1 built the lyrics card,
> but it took 112px blank at startup and disappeared wholesale when there were no lyrics — the user turned the switch on yet saw nothing, thinking the switch was broken.
> This phase fills in three things: ① **the panel is collapsed by default** (config `version` 9 → 10, only changing "still at the old default true" to false);
> ② **instrumental needs two pieces of evidence** before writing "Instrumental (no lyrics)" — recognition result empty **and** the
> voice-band (300\~3400 Hz) energy ratio also low, misjudgment can be undone in the "File" menu;
> ③ **a song without lyrics can be listened to on-device once and generate a timed LRC**: optional component (official `vosk` +
> CFFI runtime `cffi` + Chinese small model, about 62 MB) downloaded on demand to `<program folder>\extras\pkgs` and `models\`,
> **audio never leaves this machine**, off by default.
>
> At wrap-up, per user feedback three more changes (T116): **the switch becomes a single "Enable lyrics"** (`lyrics_show` and
> `lyrics_enabled` merged, config `version` 10 → 11) — on = show panel + auto-collect + auto-recognize +
> **auto-download when the component is missing**, the "Download recognition component…" button in Settings and "Recognize lyrics on-device" in the "File" menu
> are both deleted (user: "one lyrics switch is actually enough"); **the component is only `vosk` + `cffi` two pieces**,
> the recognition layer calls the CFFI binding directly, **not executing `vosk/__init__.py`** — that file's `import srt`
> had made the "installed" component report `No module named 'srt'` for every song; `status()` judges
> "incomplete" when one dependency is missing and auto-completes it. **751 automated tests all green** (lyrics chain 109 cases, T113 / T114 / T115 / T116).
>

### Added

* On-device recognition domain layer `symmix/asr.py` (**no Qt dependency / reads no config**):
  `to_mono_16k()` (44.1k stereo mean mixdown → 16k, returns as-is if already in the format the user wants),
  `voice_ratio()` (voice-band energy ratio, **a spectral-flatness gate** judges pure tones / broadband noise as 0),
  `looks_instrumental()` (instrumental only when both pieces of evidence agree), `transcribe()`,
  `words_to_segments()` (wrap by pause / char count / seconds, dropping low-confidence and words missing `start`/`end`),
  `segments_to_lyrics()` (sort, write `source="generated"`, hand to `lyrics.to_lrc()` to write to disk).
  **Directly loads `vosk/vosk_cffi.py` to call `libvosk.dll`** (`_native()` / `_NativeModel` /
  `_NativeRecognizer`), bypassing `vosk/__init__.py` (T116).
* Component download `symmix/downloader.py` (**stdlib only**): `status()` needs **`vosk` + `cffi` + model**
  all present to count as installed, `fetch_package_wheel()` queries PyPI by package name and picks only wheels usable on this machine
  (pure Python / `py3-none-win_amd64` / cp tag matching this interpreter), `download_file()` streams to
  `.part` and **does `os.replace()` only at the last step**, `install_wheel()` / `install_model()` strips the zip's
  same-named top directory, a bad zip returns text only, `ensure_path()` inserts a directory at most once and only if it really exists,
  **already-installed packages are not re-downloaded**.
* Background thread `symmix/ui/lyrics_job.py`: `LyricsJob` / `ComponentDownload` both go through
  `ui_threads.track()` + `cancel` callback and can be interrupted on window close (invariant 26).
* "File" menu adds **"Undo 'Instrumental' mark (current song)"** (the exit for a misjudgment);
  **no** "Recognize lyrics on-device" entry — recognition is background behavior after the switch is on (T116).
* Settings → "Lyrics": **a single "Enable lyrics"** (off by default) + one component status line + lyrics folder and collected stats.
* Config items `lyrics_enabled` (master switch, off by default) / `lyrics_show` (legacy key mirror) / `lyrics_analyze_scope`
  reserved; `version` 9 → 10 → 11.
* Tests: `tests/test_asr.py` (17 → 19 cases), `tests/test_downloader.py` (14 → 19 cases,
  **not a single one goes online**), `tests/test_lyrics_pipeline.py` (8 → 10 → 15 cases);
  screenshots `02c_lyrics_empty.png` (the hint plate when the switch is on but no lyrics), `08d_settings_lyrics.png` (new settings page).

### Fixed

* **Ticked "Show lyrics panel" yet nothing appeared** (T114): the old logic was "hide when no lyrics"; now it stays
  visible once on, and states "what is happening now" when there are no lyrics; likewise "No lyrics yet" no longer poses as "instrumental".
* **Clicking recognize does nothing / interrupted download leaves a half file** (T115): both download and extraction guarantee "either complete or nonexistent";
  the result (write lyrics / instrumental / failure) records an entry.
* **The component is "installed" yet every song reports "No module named 'srt'"** (T116): the root cause is `vosk`'s
  `__init__.py` does `import srt` / `requests` / `tqdm` on import, while the old version only unpacked the one `vosk`
  wheel and judged "installed". Now the component only downloads `vosk` + `cffi`, the recognition layer calls the CFFI binding directly,
  `status()` judges "incomplete" when one dependency is missing and auto-completes; a missing component also no longer smears a red bar at the top.

### Phase 1 (same batch, T113)

* Lyrics domain layer `symmix/lyrics.py`: LRC / SRT / plain-text parsing (multi-time-tag expansion, `[offset:±ms]`,
  colon as decimal point, enhanced word-level tags ignored first), decoding by BOM / UTF-8 / GB18030,
  `find_sidecar()` (case-insensitive, `.lrc` > `.srt` > `.txt`), mirror paths and `to_lrc()`.
* Lyrics index `symmix/lyrics_store.py` + `lyrics\index.json`: atomic write, broken file treated as empty table,
  state machine (sidecar / embedded / imported / generated / instrumental / failed),
  `edited` protection, `rename()` moves the mirror, `mark_instrumental()` / `clear_instrumental()`,
  `attempts` limit 3, `content_owners()` duplicate-content detection.
* Custom-painted lyrics card `symmix/ui/lyrics_panel.py`: current-line highlight, distance fade, proportional scroll by time,
  `No lyrics yet` / `Instrumental (no lyrics)` two empty states, horizontal `sizeHint` reports 0 (long lyrics do not widen the window).
* Main window: `_sync_lyrics()` (refresh after track change / rescan / settings change / materialize), `_on_poll()` advances position,
  in compare mode the **lowest-priority** height budget (collapses if it does not fit), delete only drops the record, move moves the mirror together.
* Settings window adds the "Lyrics" page (`lyrics_show` / `lyrics_root`), config `version` 8 → 9
  (add-only: `lyrics_enabled` off by default, `lyrics_asr_engine` / `lyrics_analyze_scope`
  reserved for on-demand recognition; `lyrics_show` was on by default then, changed to off by default in Phase 2 above).

## [1.1.0] — 2026-12-13

> **This release fills in "actions with invisible consequences" one by one**: switching tracks decodes the next one first (T112), favorites no longer
> vanish from under you when a folder is moved out (T109), materialize favorites remembers the same-name order you set (T111), long receipts wrap to two lines
> and are no longer truncated (T110). **642 automated tests all green**, plus screenshot smoke, drawing benchmark, 15000-track library
> benchmark and audible smoke script as a backstop.

### Added

* **Title and count state clearly "which set you are looking at"** (T108): the playlist title becomes
  "Playlist (All)" / "Playlist (Favorites)", the line below the photo wall becomes "Random show all N" /
  "Random show favorites N". Previously the title only said "Playlist" (in favorites view only "My favorites" while the button beside it said
  "Play all"), the caption only said "Random 11" — the user saw 11 not matching the thousands in the library and
  had to guess where the number came from. Now the left says "what it is", the right button says "what clicking does".

* **When favorites themselves contain two same-name files, materialize asks you first** (T107): the favorites folder is a flat folder;
  if both `D:\Library\SongI.mp3` and `E:\Backup\SongI.mp3` are favorited, only one can keep the original name —
  previously the program copied in favorite order, whoever came first took the original name and the second **silently** became `SongI (2).mp3`,
  the user neither knew a pair of same-name files was hidden in favorites nor had a chance to say "keep only one of these".
  Now materialize has three rounds; the first lets favorites settle the name themselves: it shows **"Duplicate names in favorites"**, one group per page
  (with 4 or more copies of a name the cards wrap down and the page scrolls; the bottom says "Group k / N"),
  each copy first shows something visible (whole-track waveform / thumbnail) + size / modified date / duration,
  click "Use this one" to choose who keeps the original name, then two buttons decide the rest:
  **"Keep this one, un-favorite the rest"** (only removed from the favorites list, the files on disk untouched byte for byte and
  not copied in either) or **"This one keeps the original name, keep the rest"** (the rest copied as `name (2)`, `(3)`…),
  plus "Use 'Keep all' for the rest" to finish all at once. Anything not confirmed by you goes to "keep all" —
  never un-favorite on your behalf; a name can also be overwritten only once in the same batch (otherwise the second "Overwrite" would replace
  the copy the first just copied in).

* **Same-name conflicts now show a "Same-name file" comparison box, letting you choose overwrite or keep both** (T104): when materializing, if the favorites folder
  already has a same-name file with different content (you edited that image in the favorites folder, or two songs happen to share a name),
  previously it only silently renamed and saved a second copy, the user neither saw where the two differ nor had an exit to "actually use the newer one".
  Now before copying it scans once in the background (`ConflictScan` → `materialize.find_conflicts()`), and on conflict lays the two out:
  **left = what will be copied in now, right = what already exists in the favorites folder**; above the numbers it puts two **visible things** —
  music draws a **whole-track waveform** (same drawing method as the main full-track waveform), images draw a **thumbnail** (`QImageReader` downsamples in place,
  not decoding the full original), and a side that cannot be decoded draws "Cannot read…" and the card falls back to text comparison;
  below are only fields that **really differ** —
  size / modified date are common, music adds **duration**, images add **resolution / GIF frame count**; each file has two buttons
  "Overwrite" (left replaces right) / "Don't overwrite (keep both)" (right untouched, left renamed `name (2)`), plus
  "Overwrite all" / "Don't overwrite any (keep all)" / "Cancel this materialize" (closing the box = not a single file copied).
  The default **is still never overwrite**, overwriting can only come from your own click; headless shows no box and copies with "keep all" as before;
  the receipt adds "N same-name files overwrote the originals per your choice".

* **Switching tracks no longer waits for full-track decoding** (T112): the photo wall already decoded the next image into cache when idle (T57);
  the music side now does the same — while playing this track it decodes the **next one** (the answer from `peek_next()`, the same as
  the "Compare" preview) into memory in the background, so pressing "next" or auto-continuing after a track ends is just a table lookup. The cache **keeps only one track**
  (about 50 MB; audiobooks / live recordings that would exceed 256 MB decoded are not pre-decoded); a decode failure just means "no cache this time", playback as usual,
  released on program exit.
* **"About" adds "Materialize favorites"**: that feature hides in the "File" menu; without stating it the user cannot find it.

* **When removing a folder in Settings, it first asks once what to do with the favorites inside** (T109): favorites are a path whitelist and by
  design never disappear just because "the folder is not in the list", yet favorites on screen are "whitelist ∩ list" — removing one
  folder makes a batch of its favorites vanish from "My favorites" for no visible reason, with no cause shown and nowhere to decide.
  Now on saving settings, once any folder is removed / unchecked, it shows a three-way choice once:
  **"Remove folder, keep favorites" (default)**, "Remove and un-favorite these N", "Cancel this save".
  Choosing "keep" does not touch a single byte of the records and merely hides them for now (materialize skips them too); choosing "cancel" changes only the
  favorites list, not a single file on disk, and the receipt writes "Removed N songs / M images from favorites (files on disk
  are all still in place)"; and records are deleted **only after saving really passes validation and you click OK** — validation failing or
  cancelling midway loses not a single heart. Headless always takes the default branch and shows no box.
* **Materialize favorites remembers the same-name order you set** (T111): when favorites have two same-name files, the first round asks who keeps
  the original name (T107); after you answer, the order is recorded in `favorite_dup_order`, and the next materialize copies per memory without re-decoding
  previews or popping the box. Newly favorited same-name files later append at the end and naturally get `(3)` `(4)`…; a copy temporarily
  un-favorited comes back with the same number when re-added.

### Fixed

* **The long receipt at the bottom-left is no longer cut off** (T110): the materialize favorites receipt must report "how many copied, how many
  lyrics / covers, how many already there, how many overwritten per your choice" at once; if one line does not fit it got its tail cut off. Now
  `StatusLine` in `ui/status_line.py` sits in that spot: if one line does not fit it wraps to **two lines** (only adds "…" beyond two lines),
  `text()` is always the full original text, horizontally always reports 0 width (long paths must not widen the window), and a line-count change
  triggers a compare-mode height recalculation; on expiry the whole row collapses and both lines' height is given back. Incidentally the default dwell time is raised
  from 8 to **10 seconds** (config `version` up to 8: only changing those still at the old default 8.0 to 10.0,
  anything you adjusted is untouched).

* **Materialize only copies favorites that are "still visible now"** (T108): favorites records are a path whitelist, by design they do not disappear because you
  move a folder out of the list (unplugged drive / NAS off is only "temporarily absent"), yet "Favorites only" on screen
  only shows those in the **current music / image folders**. Thus this happened: thousands favorited years ago,
  their folders later removed one by one, then clicking "Materialize favorites", thousands of long-unseen images were all copied out —
  the user's original words "the materialize action does not match the favorite images currently shown". Now materialize first runs
  `_in_scope()` (only the currently checked-enabled music / image folders); excluded ones just get one line
  "N favorited images are not in the current image folders and were not copied this time (add those folders back and materialize again)",
  on the bottom-left status line; **the favorites list is not touched a single character** — add the folder back and those favorites return immediately.
  When none remain it still says this and starts no copy thread (never fall back to "click the menu and nothing happens").
  The audio side follows the same path, fixed together.

* **"Open folder" now selects that file on the spot** (T105): `explorer /select,<path>` is handed to the **already-running**
  explorer process; when it is busy / when that folder is already open it often only brings the window forward and does not select,
  the user still has to find it among a thousand-plus songs. Changed to the Shell's `SHOpenFolderAndSelectItems` (official "open and select",
  reusing an existing window), falling back to the original command line only on failure. Incidentally measured the user-reported "a creak or two after opening the folder":
  this path only takes 4\~12 ms in-process, releases the GIL during ctypes (max sample gap 3.5 ms), engine `xruns` +0 throughout,
  so the program is not busy (see T105 for details).

* **The first "Materialize favorites" run finally has a receipt at the bottom-left** (T103): after copying it rescans once,
  the scan summary pushed the whole "Copied N songs…" sentence out, the user saw "click the menu, it flashed and was gone".
  Now the receipt is recorded in `_status_after_scan`, placed **first** in the scan summary by `_library_ready()`.
* **Explain why "compare row count" does not match the rows on screen** (T106): Settings says 6 rows but the left column has only 5
  (was in the "My favorites" view with 5 songs total, the panel does not repeat the same song), with not a word of explanation on screen.
  Now opening "Compare", changing this number in Settings, and after every rescan will each add one line
  "Only 5 songs in 'My favorites': 5 waveforms on screen (6 in Settings)".
* **"Choose folder" unified to Windows' own box** (T102): previously "Add folder…" showed the Qt-drawn box
  (`Look in:` / `Choose`) while "Favorites folder" / "Move files" showed the native system box — two looks for one action.
  Now single-select uses `getExistingDirectory()`, multi-select uses the native `IFileOpenDialog`
  (`FOS_PICKFOLDERS | FOS_ALLOWMULTISELECT`), falling back to the drawn box only if COM is unavailable.

* **"Refresh devices" now really re-enumerates audio devices** (T77): PortAudio's device table is a snapshot at the moment of
  `Pa_Initialize()`; the old button only queried the old table again, so a Bluetooth speaker "makes sound yet cannot be refreshed into the list; only quitting and restarting shows it".
  Now in the audio thread it closes the stream first, re-enumerates with `terminate` + `initialize`, then opens the stream back with the original settings
  (playback uninterrupted), and "Follow system default" also follows the new device right away.
* **After moving the currently playing track, the top-left full path changes to the new folder immediately** (T78): previously only the playlist refreshed,
  the two header lines updated only on the next track switch, looking like "the list and the title each say their own thing".
* **After the Bluetooth speaker powers off, the sound reconnects to the built-in speaker by itself** (T79): when the speaker powers off PortAudio stops the stream,
  and opening may fail clearing the stream to None, while `sync_output_device()` short-circuited after that — so the program stayed silent and
  the user had to "switch to another output then switch back to follow system default". Also, device identity was previously compared only by index; after re-enumeration
  the speaker may land on the Bluetooth speaker's old index and be misjudged as "device unchanged". Now when the stream is gone / stopped it reopens
  by itself in the audio thread (only when there is a track and it was playing; stopped / finished / exiting never opens a stream out of thin air), and besides index it also compares
  the device name (`audio_devices.name_at()`).

### Added / Changed

* **"Materialize favorites": copy favorited songs / images to two folders of your choice** (T99):
  "File" menu → "Materialize favorites (copy to favorites folders)…"; the two folders are in **Settings → "Favorites folders"**
  (one for music, one for images, both can be left empty, created automatically on the first materialize). Four rules:
  **copy only, never move** (source files untouched byte for byte), **never overwrite same-name files** (same name + same size + same mtime
  counts as "already copied last time" and is skipped, so repeating is idempotent; different content is renamed `name (2)` to keep your version),
  **lyrics / covers only follow same-name files** (`cover.jpg` / `folder.jpg` are not copied),
  **the two favorites folders auto-enter the music / image folder list** (idempotent, not added if the folder does not exist) —
  otherwise you get "the receipt says copied, yet not a single one is added to the list". The receipt reports numbers only, on the bottom-left status line;
  only when files really fail to copy does it get the red bar + pinned. Copying runs in a background thread and is politely interrupted on window close (already-copied files stay).
* **New app icon: the photo frame holds five vertical bars** (T98 → T101): when the user saw the "About" window they pointed out "it's not just for listening to music, it can also view images, this logo needs improving"; the first version became "frame + sun + a heartbeat waveform", but got read as "a little person standing in a box" (sun like a head, polyline like a body), and they named it to change. Now the frame draws the earliest five vertical bars (equalizer = music, frame = photo wall), horizontal and vertical with no ambiguity; `assets/symmix.ico` has been regenerated in 7 sizes with the same drawing (the exe icon needs `build_exe.bat` rerun to change).

### Fixed (UI and interaction)

* **Clicking "Materialize favorites" before configuring "Favorites folders" no longer just flashes** (T100): previously it just wrote one line
  "where to configure" to the bottom-left; by the time the user moved their gaze from the menu to the bottom-left, that line was already gone — it looked like "this feature is broken".
  Now when no usable favorites folder exists it pops one sentence "No favorites folder is configured yet", with the button **"Go to Settings…"**:
  clicking it **lands directly on Settings → "Favorites folders"** (cursor in the first input box), and after saving and returning **this materialize run continues by itself
  to completion**, no need to click the menu again; clicking "Cancel" is not silent either — the status line still says ⚙ → "Favorites folders".

* **When favorites have no images, "Show all" no longer floats to the middle of the caption row** (T91): that row has only the caption text
  (stretch) and this button; when the favorites view is empty the caption hides — the remaining fixed-width button cannot take the remaining
  width, so `QHBoxLayout` spreads the extra width as spacing and places the button in the middle of the row;
  when favorites has images it sticks back to the bottom-right. Now, when the text hides, an expanding spacer is pushed in front, and
  in all four states it is pinned to the caption row's right end.
* **The export favorites receipt moves to the bottom-left row, and no longer mentions "another N favorited images"** (T92):
  export success is a **message**, not a fault — previously it occupied the top red bar (that is the color for delete / move / write failure), and
  the sentence tail also reported an image count irrelevant to song export and inaccurate anyway (the favorites list by design is not auto-cleaned by `isfile()`).
  Now there is just one line "Exported N favorites to: …", auto-dismissed; only when it really cannot write the file does it keep the red bar + pinned.
* **"About → what it can do" adds favorites and export**: two ♥ (music at the playlist row end, images at the photo wall bottom),
  then use "Favorites only" / "Favorites only" to see only these, and favorited songs can be exported as M3U / M3U8 for
  Windows Media Player / VLC / foobar2000 (the English body got longer, body width lower bound raised from 560 to 640,
  a 768-high laptop screen can still reach "OK").
* **The text color and background of the "current item" row in the color dropdown popup no longer fight** (T96): the user reported the same
  "full-track waveform color" dropdown — in dark theme the first row "Random (default)" was **black text** on a purple bar, in
  light theme it became **light text on a light yellow bar** ("matching the background, so it is invisible").
  The root cause is the background used `accent_dark` (accent darkened one step); medium-lightness purple / amber sit right on the
  "white or black text is equally bright" boundary, and the text color was guessed by "comparing magnitude", so a different theme gives a different kind of wrong.
  Now the background becomes "accent lightly mixed into the panel color", calibrated to ≥4.5:1 against the text color (`theme.popup_select_color()`),
  the text always uses the theme text color, and the QSS adds `selection-color` too — normal dropdowns and color dropdowns follow the same rule.

* **"About" no longer says the exported list "can be heard once copied to a phone"** (T97): the list stores **local absolute paths**
  (`E:\Music\…`), not a single one plays on another device. The user named that sentence to be changed; now it only says "for
  Windows Media Player / VLC on this computer", and the `.m3u8` line in "Save As" becomes `VLC / foobar2000 / iTunes`;
  the Chinese-English catalog is updated in sync (the Chinese original is the key to look up English).
* **"中 / EN" merged into one button** (T93): previously two side by side, whichever in use highlighted, but the currently used one clicked
  **did nothing**, and to switch back you had to click the other one. Now it looks the same as "Dark / Light": the text states which set is now
  (Chinese "中", English `EN`), the tooltip says "which side clicking switches to", the same button toggles back and forth.
* **Un-favoriting the currently playing track in "My favorites" cuts the sound too** (T94): the user reported "I only play favorited tracks,
  un-favorite it, the favorites list is empty, yet the song is still sounding while the top-left says 'Not playing'".
  The root cause is switching views only swapped the set (`set_tracks(keep_current=True)` cleared `current_index` to `None`),
  the audio path was untouched. Now a song not in the list may not keep playing: if other songs remain in favorites it plays the next, if
  none remain it stops cleanly (title back to "Not playing", subtitle states "this song is no longer in 'My favorites'"
  and points to "Play all"), the receipt goes to the bottom-left row; and it is not recorded as "reinsert to continue after replug".
* **The playlist title's "Favorites only / Play all" lights a background when switched into the favorites view** (T94):
  draws only the background, no tick (`QToolButton#headerToggle:checked`), the text still says "what clicking turns it into".
* **Settings window defaults are marked on the option, the label only says "what it is"** (T94): "default play mode / default visualization"
  → "Play mode / Visualization", the default item carries a "(default)" suffix itself ("Shuffle (default)",
  "B · Spectrum bars (Winamp, default)"); also "Transition animation" is renamed "Transition mode",
  "Random (different each time)" is renamed "Random transition (default)", aligned with the "Random (default)" of the neighboring color dropdown.

* **Long track names no longer widen the left column and squeeze the photo wall to a sliver** (T87): the user reported "left the screensaver running
  for thirty-forty minutes, came back to find the left music area much bigger than the right, then it recovered by itself after a while". The root cause is the track-name row's `QLabel`
  `minimumSizeHint()` is the whole sentence width — shuffle hit a long title (a filename like
  `Artist - Title(Transcr. …)`) and pushed the left column's min width to 1700px+, leaving the right column only its minimum;
  switching to a shorter-titled next track, the two columns returned to 5:5 by themselves.
  Now the track name uses the new `ElidedLabel`: `sizeHint()` based on the full text (shows fully when there is room),
  horizontal min width reports 0 (does not widen the layout when squeezed), elides the end only when it truly does not fit, keeping the full text in the tooltip.
* **The "…favorites only" wording and look unified on both sides** (T87): Chinese becomes "Favorites only" (playlist) /
  "Favorites only" (photo wall), English both `Favorites only`; both add a tooltip
  ("click here to only hear/see songs/images in favorites") — previously there was not a hint at all,
  the user's exact words "only with this hint does the user know this feature exists".
* **The photo wall favorite becomes the same red heart as the row end** (T87): previously the two text states "♥ Favorite / ♥ Favorited",
  while the row end drew a heart; the user asked "make this left red heart the primary one". Now `ui/heart.py` is the single drawing
  (`heart_path()` / `paint_heart()` / `HeartButton`), hollow = not favorited, solid red = favorited,
  tooltip says "add to favorites / click to un-favorite" by state; the row-end one also calls the same drawing.
* **After clicking "Show all", "Next" immediately enters all images** (T88): the user reported "5 favorited images,
  viewing favorites one by one is fine, but click 'Show all' then 'Next' and it does not enter all images,
  it plays the remaining favorites first before other images". The root cause is the photo wall's pool only **subtracts** on view switch
  (`pool = [p for p in pool if 还在可见集合里]`) — narrowing is right, but when the view **widens** the pool still holds the remaining favorites,
  and "refill" only happens when the pool empties. Now when widening it adds "images not yet seen in this view" to the pool and reshuffles once,
  consistent with the music side "un-favoriting 'Favorites only' makes the next one come from the full set".

* **`Delete` key now deletes nothing** (T81): when viewing an image, clicking the photo put focus on the photo wall; now a stray press of
  `Delete` sent the image in front of you to the Recycle Bin. The user's conclusion is clear — "the Delete key will not delete any images,
  music or files, because there are dedicated delete buttons". Now deleting songs only via each row's "Delete", deleting images only via "Delete photo",
  and `Delete` is no longer listed in the F1 shortcut table.
* **A "Recycle Bin" button added to the title bar** (T80): the trash can to the right of ⚙, clicking opens **Windows' own Recycle Bin**,
  wrongly deleted music / images (including those deleted in Explorer) can all be restored there. The icon is our own drawing (not copying Microsoft's graphic asset),
  colors follow the theme. **Do not build our own Recycle Bin**: that would require keeping a separate ledger of "who, when, from where deleted, where the backup is",
  and would disagree with real disk state; the system Recycle Bin is already there, we only open it.
* **In English UI the "Playback" menu's "Play / Pause (Space)" is also translated** (T82): menu items go through `localize()`
  lookup; the catalog only had "Play / Pause" used by the shortcut table, missing the one with the "(Space)" suffix.
* **The "About" window adds a project homepage link**: `https://github.com/ScottYangTech/Symmix` (hard-coded in
  `symmix.PROJECT_URL`), clicking opens it in the default browser so a new version can be downloaded directly; `QMessageBox` is built by ourselves,
  `linkActivated` connects to `_open_project_page()` (the link in the static `QMessageBox.about()` does not respond when clicked).

* **In English UI the settings window is no longer pushed wide by long sentences** (1903px → 1186px, Chinese still 896px, not a pixel moved):
  hint text (`objectName=timeLabel`) decides wrapping by actual width after localization (wrap only when >560px);
  the waveform-color row's trailing "live #2e8b57 · full #c08081" previously was not allowed to wrap, pushing the whole row to 1308px and
  the page to 1340px — now it wraps along, leaving that row with only the real width of the two dropdowns; give it a 150px lower bound
  so the hint block is not squeezed to "one character per line" at the narrowest window.
  `tests/test_i18n.py` pins "English ≤ 1200px, Chinese ≤ 1000px".
* **The settings window's color-code hint moves to its own row** (T85): after all three color pickers gained "Random (default)",
  each dropdown grew to 222px and that row hit 1234px in English — now the color-code hint is on its own row **below** the color row,
  English **1059px**, Chinese 896px (a 1366 laptop screen fits).
* **A closed window no longer keeps changing color** (T85): after the three colors default to random, each window carries an 8-second timer;
  an already `close()`d old window still calling `_apply_theme()` would use the process-wide `theme.set_mode()` to
  reset "what theme is now" back to its own config value — showing as "clicking Dark / Light does nothing".
  `closeEvent` stops `_random_timer`.
* **"About" adds two functions you cannot discover without reading the docs**: moving a song **into** the favorites folder,
  and **dragging a folder into the window** to add a folder. Both live in Settings / triggered by gestures; without one sentence the user finds it hard to discover.
  The "Move" sentence **only says moving songs**, not "with lyrics / cover" — the parenthetical made people think extra setup was needed
  (the user named it to be deleted); companion files are actually same-name-file following, written in README.

### Added

* **Waveform color presets increased from 12 to 18, with the three dropdowns in identical order** (T95, the user clicked through each):
  the six added all "fill color-wheel gaps" — mint green `#69d3b5` (green→cyan), lake blue `#71b5d0`
  (cyan-blue 182° → mist blue 212°), magenta `#d47dcc` (lotus purple 283° → lotus pink 335°),
  rose red `#dd8899` (lotus pink 335° → terracotta 11°), olive green `#b0ca72` (pale yellow 49° → eye-care green 145°
  the 96° gap between them), sage green `#9dc8a3` (a low-saturation greyish green).
  None of the three old gates is relaxed: brightness 0.45\~0.75, saturation ≤0.80, any two hues at least 10° apart (the tightest measured
  is still amber 39° / pale yellow 49°). The order **goes around the color wheel**: eye-care green → mint green → cyan-blue → lake blue → mist blue →
  indigo → mist purple → lotus purple → magenta → lotus pink → rose red → terracotta → apricot orange → amber → pale yellow → olive green →
  sage green → off-white; live waveform / full-track waveform / UI accent **all three identical** (all filled per
  `theme.WAVE_PRESET_ORDER`, the tests compare item by item).
* **Image transition animations increased from 8 to 16 (T95, the user clicked through each)**: adds vertical slide, push, zoom cross,
  rotate in, vertical blinds, checkerboard, diagonal wipe, curtain, flash white, plus the original fade /
  left-right slide / zoom push / circular reveal / horizontal blinds / page flip. "Random" still picks one per image,
  all participate in random except Ken Burns (a continuous slow zoom, not a one-shot transition).
  Implementation uses only translation / clipping / opacity + translate-scale-rotate matrix, single-frame cost on the same order as before —
  changing images is main-thread synchronous decoding, the 40 ms budget cannot be eaten through.

* **Favorites (♥)** (T86): each playlist row adds a ♥ at the end (to the left of "Open folder"; click solid = favorite,
  click again hollow = un-favorite), and the photo wall bottom adds "♥ Favorite / ♥ Favorited" (favoriting the image shown right now).
  Favorites **copy / move no file**, just record the absolute path in `favorites.json` (same folder as `config.json`,
  atomic write, write failure is reported on the spot), entries case-insensitive; **never auto-cleaned when a drive is unplugged / NAS is off** —
  only when the user clicks ♥ themselves, or when **our own delete / move buttons** really touch that file are records changed.
* **"My favorites / Favorites only" two views**: the music side is the playlist title row's "Favorites only" (click to keep only favorites,
  title becomes "My favorites", then it re-labels "Play all", clicking returns to the full list); the image side is the caption row's right end
  "Favorites only / Show all". **Switching views does not rescan the disk**,
  recomputes directly from the in-memory full set; un-favoriting in the favorites view makes that row vanish on the spot.

* **The exported favorites list can pick its own suffix** (T89): the save box gives two, **default `.m3u`**,
  and **the suffix decides encoding** — `.m3u` written as UTF-8 **with BOM** (double-click opens in Windows "Media Player",
  Chinese song names not garbled), `.m3u8` written as UTF-8 **without BOM** (for VLC / foobar2000 / iTunes).
  A name already written `.m3u` / `.m3u8` is not quietly changed; only when no suffix is typed at all is the currently selected one appended.
  The old sentence "`.m3u` written as system ANSI gets garbled" was actually wrong: the suffix does not decide encoding, it is our own
  `open(..., encoding=…)` that does; the real cause of mojibake is the player guessing ANSI encoding when there is no BOM.
* **"File" menu → "Export favorite songs (M3U / M3U8)…"**: writes favorited songs into a playlist,
  also playable in other players on this computer (the list stores local absolute paths, T97). Songs only,
  the receipt also only says songs (on the bottom-left status line,
  auto-dismissed per dwell time, T92); when nothing is favorited it only hints and writes no empty file.
* **The default of all three colors (live waveform / full-track waveform / UI accent) is "Random (default)"**,
  and that item is placed at **the first item** of every dropdown (user: "by default the 3 colors all change randomly, that looks better").
  The UI accent can randomize too — each change reapplies QSS to the whole window (\~4 ms), so the default interval is 8 seconds,
  trying 1 second is allowed too (the lower bound is opened up). On a draw the three avoid each other, never colliding to the same color (T85).

### Changed

* **Four groups of defaults and ranges reset** (T85, given one by one by the user): compare waveform row count **2\~10 (default 6)**,
  random color interval **1\~60 s (default 8)**, status bar receipt dwell **6\~60 s (default 10)**,
  single-track duration cap **60\~600 minutes (default 180)**. Compare row count's **lower bound raised from 1 to 2**: with only 1 row
  there is no "second track to compare" on screen, yet the UI still uses the smaller compare-mode row height, looking like "compare is on but not working";
  labels and tooltips also become "2 rows = now playing + 1 to compare, 10 rows = now playing + 9 to compare".
* **The favorites switch text becomes "what clicking turns it into"** (T90): the playlist title's used to always say "Favorites only" and
  the tooltip always "click here to only hear songs in favorites (click again to restore all)" — but when already in the favorites view,
  this sentence describes exactly the opposite. Now it follows the image side's "Favorites only / Show all": when switched in it writes
  "Play all" + "click here to play all songs" (English `Play all` / `Click to play every track again`),
  and back to "Favorites only"; both **no longer carry a checkbox** (ticking "Play all" reads like "it is enabled",
  while the lit one is the favorites filter). The "last track not favorited" receipt also changes to naming "Play all".
* **Image transition interval default 8 s → 4 s** (user: "4 seconds feels great, 8 seconds is too long"). Config `version`
  rises to 5: only changing configs **still at the old default 8.0** to 4.0, anything adjusted is untouched.
  Later `version` rises to **6**: only changing configs **still at the old default** to the new colors and numbers
  (green / lotus purple / apricot orange → `random`, 10 rows → 6, 15 s → 8, 30 s → 8),
  and clamping out-of-range hand-edited values back to the new lower bound (duration < 60 → 60, dwell < 6 → 6).

### Tests

* New `tests/test_device_refresh.py` (5 cases), `tests/test_device_loss.py` (6 cases),
  `tests/test_recycle_bin.py` (7 cases), `tests/test_random_colors.py` (13 cases: sentinel value,
  timer, all three defaults are random, dropdown first item "Random (default)", draw does not repeat / does not collide colors,
  theme switch does not flush the random result, QSS really reapplied when accent is random, stops on window close, hand-edited interval clamped back to 1\~60,
  random swatch gradient, the two new notes in About), `test_core.py` one case (interval default migration),
  `test_shortcuts.py` one case (`Delete` is an empty key), `test_i18n.py` five cases (the project homepage in About is a clickable link,
  headless does not exec, no menu item may keep Chinese in English UI, About must not be taller than a laptop screen,
  English settings window must not be wider than a 1366 screen), `test_wave_colors.py` / `test_color_combo.py` /
  `test_settings_ranges.py` one each (the "Random" item and the 1\~60 range) + `test_move.py` one case;
  plus the new file `tests/test_favorites.py` (25 cases: list round-trip / broken file / write failure / rename keeps order /
  M3U with BOM and M3U8 without (Chinese titles verbatim) / suffix append pure function does not secretly change the suffix / save box two filters and default `.m3u` /
  row-end ♥ geometry / switching views does not rescan / un-favoriting in favorites view vanishes on the spot / reopened still recognized /
  exporting empty list and headless opens no dialog / songs only / no-suffix export lands on `.m3u` with BOM /
  the two favorites switches' text and tooltip follow state (really clicked, Chinese and English once each, T90) /
  photo wall filtered empty then back to having images / switching back to "Show all" refills the pool immediately / our deletion clears favorites too /
  the two favorites buttons in their places / "Show all" always sticks to the caption row's right end / "About" states favorites and export),
  and `test_open_dir.py`'s row-end geometry recalculated for that ♥. This round adds four more groups:
  `tests/test_favorite_scope.py` (15 cases: the three-way choice on folder removal, default "keep favorites",
  headless also takes default, "remove and un-favorite" only deletes records not files, validation failure loses not a heart, receipt recorded first into
  `_status_after_scan` and not pushed out by the subsequent rescan, both UI places refresh on the spot without rescanning), `tests/test_status_line.py`
  (5 cases: wraps to two lines when one does not fit, adds ellipsis only beyond two lines, `text()` is still
  the full original text, horizontally always 0 width, line-count change recalculates the height budget), `tests/test_audio_prefetch.py`
  (9 cases: `decode_audio()` called only once for the pre-decoded track, cache keeps only one track, failure silent and does not write
  `engine.error`, budget computed by PCM, `close()` clears cache, main window pre-decodes per `peek_next()`),
  `tests/test_dup_dialog.py` extended to 23 cases (recorded same-name order not asked again, new ones appended as `(3)`).
  **642 automated tests all green**.

## [1.0.0] — 2026-12-08

> **First public release.** Feature-complete and usable: listen to music on the left (live waveform / spectrum + full-track waveform +
> compare panel), view the photo wall on the right (8 transition animations + fullscreen + rotate), both sides can delete / move files in place.
> **471 automated tests all green**, plus screenshot smoke, drawing benchmark, 15000-track library benchmark and audible smoke script as a backstop.

### Playback

* 5 play modes (shuffle / sequential / repeat-all / repeat-one / single-play), no repetition within one shuffle round.
* Whole-track decoding into memory for precise seek and stable decoding; supports MP3 / FLAC / WAV / OGG / OPUS / AIFF / AU / CAF.
* Audio output device selectable (including Bluetooth / HDMI), auto-follows system default changes; a specified device falling off auto-falls back to default.
* **Long-audio gate**: the single-track cap is the smaller of "duration" and "memory budget" (default 180 minutes / 2048 MB);
  a track over half the cap hints "Long audio · about how many MB" beside the title, over the cap explains in red and **auto-skips to the next track**.
* **Reopening the program auto-continues playback** (remembers track + position): next launch continues from the breakpoint directly;
  if the breakpoint cannot be recalled (corrupted / is 0) it plays from the start of this track; if it stopped within 3 seconds of the end it also starts from the beginning and states the reason
  (otherwise it would jump to the next track on open). After the user picks a song themselves it is never grabbed back.

### Visualization and Compare

* A live waveform / B spectrum bars (Ctrl+V toggles), **default B spectrum** (a tribute to Winamp), single-frame drawing about 5 ms (regression threshold 40 ms).
* Full-track waveform progress bar: click / drag to seek to any position.
* "Compare" panel: 1\~10 whole-track static waveforms on screen, horizontal start/end points and amplitude scale exactly identical, easy to compare loudness;
  when there are not enough tracks it does not pad with repeated tracks (the same song appears only once per screen).

### Photo wall

* Random slideshow, 8 transition animations (including Ken Burns), fit / fill two display modes.
* "◀ Prev / Next ▶" paging, **after going back "Next" first walks back along the original path** (consistent with music).
* **"Next / Prev" pre-decoding**: after idling 120 ms it first decodes the next image into cache, pressing the button switches at once
  (measured 41 ms → 0.0x ms); the cache count (4\~24) and pre-decode setting are both adjustable in Settings.
* "↺ counterclockwise / ↻ clockwise" rotation applies only to the current image, writes no file, writes no config.
* "Fullscreen" views only the photo: left column / menu bar / status line collapse, music keeps playing, buttons auto-hide after 2.6 seconds, Esc exits.
* When the image folder is renamed / moved / deleted it is noticed and hinted on the spot (hinted once per folder).

### Cleanup and folders

* Track deletion via each row's "Delete" button, image deletion via "Delete photo"
  (`Delete` key deletes nothing since this change), all **sent to the system Recycle Bin** (restorable); on failure the original file is kept and stated honestly.
* "Move files" off by default; when on it moves row by row, target same-name not overwritten, failure keeps the original file.
  **Lyrics / covers follow**: same-name lyrics first, cover takes same name or `cover` / `folder` / `front`,
  if the target already has a same-name companion it is not overwritten and is named in the hint, and if the main file fails not a companion moves.
* Folder list **only adds, never deletes**: unreachable folders (external drive unplugged, NAS off, just renamed) are only named in the status bar,
  not a single one deleted from the list, and come back on F5 after reconnecting; folders you unchecked yourself do not participate in the health check.
* **An empty playlist states clearly why it is empty and where to click next** (no folders added / none checked / scanned but no tracks / search no match),
  drawn on the list, taking no extra height.
* **Drag a folder in to add it**: drop on the left half = music folder, right half = image folder, the settings folder list can also drag;
  duplicate / already-covered-by-a-parent folders are skipped with a reason, and after adding it auto-rescans (the currently playing track is unaffected).
* Folder nesting / duplication is decided uniformly by `dirs.plan_add()`; F5 rescans, unreachable folders are only reported, not cleared from the list.
* **The "Choose folder" box is only for picking folders** (T75): multi-select as before (Ctrl / Shift), but **no more drag-and-drop** —
  in the non-native file box dragging "AA" onto "BB" really moves the folder on disk; the top-right "New folder" is also hidden,
  creating an empty folder on the real disk on a click is not what this dialog should do (the `ReadOnly` option adds another layer).
* "Fix mojibake tags": really writes back GBK-as-latin-1 ID3 tags into the file (backup + triple check + auto rollback).

### UI and language

* Chinese / English one-click switch (including menu titles, spin-box units, sentences composed at runtime).
* **The second line of every playlist row is uniformly the folder path** (T76): previously `artist or folder`; rows that read tags "changed face",
  looking like "some rows omitted the path". Order: the list sorts by "folder + filename" (for finding songs, unchanged on restart),
  which is separate from play order — sequential / repeat-all matches it, the default shuffle decides the next track by the shuffle queue.
* Dark / light two themes (title bar "Dark / Light" one-click switch, the button text states **which set is now**);
  twelve eye-care color presets, color dropdowns carry real color swatches; in light theme waveforms are auto-darkened to keep contrast ≥3:1.
  **Switching themes only reapplies this window's QSS** (no whole-app re-polish, no re-decoding photos), clicking "Dark / Light" while listening does not stutter a creak.
* The status bar only holds "action receipts", auto-dismissed per `status_seconds` (default 15 seconds, adjustable 5\~60 seconds),
  error / failure kinds stay pinned; with no message the whole row collapses (that 13px goes back to the UI).
* `F1` pops "Shortcut list", every row in the table is really handled and every key the app understands is in the table (tests compare both ways);
  `Esc` exits fullscreen.
* Settings "Restore defaults" resets **all options** to factory values, **leaving the music / image folder list untouched**
  (T122 continued extended to all folder paths), and nothing is written to disk before clicking "Save".

### Robustness and packaging

* Dependency pre-check, crash log (`symmix_error.log`), graceful Ctrl+C exit, asking background threads to stop before closing the window (no more `0xC0000409`).
  **The crash log covers slots and background threads** (exceptions thrown in button callbacks / timers / `QThread.run` all land on disk, with timestamps,
  auto-truncated over the limit) — pythonw and exe have no console, so "crash with no log" will never appear again.
* **Only one instance per program folder**: the second window only hints "Already running" and exits with code 0 (T74);
  the mutex name carries the program folder hash, so portable copies copied elsewhere can open independently;
  mutex failure itself / non-Windows always passes — a convenience feature never turns into "the app cannot open"; `SYMMIX_ALLOW_MULTI=1` allows two.
* **If `config.json` cannot be written it is stated on the spot**: red bar + status bar pinned, reminded only once, auto-removed on the next successful save (T73).
  Previously a write failure was thrown as an internal error, while every place writing config is in a slot / timer — the user only saw "settings will not stick".
* **Typing in the search box does not trigger playback controls by mistake**: letters / space / arrow keys / Enter do not switch songs, pause, or move the playhead,
  filtering works as before; when not typing, space is still play / pause.
* Automated backstop: **471 unit tests** (including a **Chinese-English catalog static guard**: a missed translation or mismatched placeholder turns red on the spot),
  **high-DPI layout consistency** (the widget tree's logical geometry is item-by-item identical at 100% and 175%),
  **long-run "water level" regression** (image cache / paging stack / compare peak cache / list row count all have caps),
  drawing time benchmark, offscreen screenshot smoke, audible smoke.
* **Large-library measurement** (15673-track real library, `tests/perf_playlist.py` + `tests/smoke_big_library.py`):
  cold-cache startup to playable 6.8\~7.1 s (folder scan 0.1\~1.0 s + tag read 10.6 s), in-library search 9.5 ms (full table re-sort 30\~60 ms),
  building the 15673-row playlist 224 ms, switching 30 tracks in a row averaging 55\~57 ms each, working set 82 → 136 MB and not growing on track switch;
  the list is therefore **not made virtual** (row-end buttons / double-click / selection highlight all hang on real rows).
* `config.json` atomic write; config and cache both live in the program folder (the exe folder in exe mode).
* `run.bat` **first-run bootstrap**: auto-creates `.venv` and installs dependencies, pausing the window with the reason on failure.
* `build_exe.bat` one-click packages into the single-file `Symmix.exe`; `--selftest` self-check, new `--version` prints the version.
* New doc: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) (dependency licenses), README adds a disclaimer.

### Notes

* The packaged `Symmix.exe` is **not digitally signed**: Windows 11 "Smart App Control" may block it directly,
  Win10 only shows a SmartScreen prompt once.
* Not yet implemented (planned for later versions): sample-accurate gapless playback (the next track's PCM is pre-decoded, but changing tracks still switches / rebuilds the output stream),
  track cover art, playlist sorting, `m4a / aac / wma / ape` decoding, multi-select batch move (batch delete is implemented).

