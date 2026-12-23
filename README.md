# Symmix · Local Music Player + Live Photo Wall

[中文](README.zh-CN.md) ｜ **English**

> **Initial preview · Coming soon**  
> This page currently shows the app's interface and feature screenshots. Download links, release notes and usage documentation will be added when the first public build is available.

Symmix is a local Windows desktop app that brings music and photos scattered across folders into one window: listen to music on the left and watch a live photo wall on the right, with lyrics, playlists, favorites, whole-track waveform comparison, photo notes and file organization in the same interface. Playback and photo viewing run entirely on your PC; only when lyrics are enabled does the app go online as needed to download the recognition runtime or query LRCLIB — audio is never uploaded.

## Highlights

- **Music playback & visualization**: Winamp-style live spectrum / waveform, transport bar, whole-track waveform seek bar and 5 play modes; restores the last track and position on restart.
- **Photo wall**: automatic random slideshow with 18 real transitions; pause, step forward / back, rotate, mouse-wheel zoom (1×–8×), drag to pan and fullscreen viewing.
- **Photo notes & filters**: add up to 500 characters of notes to each photo, shown outside the picture in a fixed three-line viewport (auto-scrolling when longer), with mutually exclusive Notes only / Favorites only / Show all filters.
- **Lyrics**: embedded lyrics, matching sidecar files, a read-only reference lyrics folder, LRCLIB lookup and on-PC whisper.cpp recognition; manual editing, simplified / traditional Chinese conversion and instrumental marking.
- **Favorites & playlists**: favorite music and photos, create and manage playlists, export M3U / M3U8 playlists, and "materialize" favorites by copying them into chosen folders.
- **Whole-track waveform comparison**: compare 2–5 whole-track waveforms side by side to get a quick visual sense of shape and loudness.
- **Safe file organization**: deleted files go to the Windows Recycle Bin (restorable); open the containing folder, move files to a configured folder, and batch delete or mark multiple tracks as instrumental.
- **Local, portable & bilingual**: runs fully offline by default, writes no registry entries and needs no VLC — the whole app is a single portable folder. Only lyrics features go online when enabled, and audio is never uploaded. Includes one-click Chinese / English switching, dark / light themes and 18 waveform color presets with optional random rotation.

## Screenshots

The screenshots below follow the order: About → main window → Settings pages.

### 00 · About

![About Symmix](screenshots/00-about-en.png)

A quick summary of the version, license, project page, what the app does, tech stack and keyboard shortcuts.

### 01 · Main window

![Main window](screenshots/01-main-en.png)

The left side is the player (live spectrum, transport controls, whole-track waveform, lyrics card and playlist); the right side is the automatic photo wall. The bottom bar handles photo filters, notes, favorites and fullscreen.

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

![Settings - Playback & display](screenshots/06-settings-playback-en.png)

Choose the audio output device, play mode, visualization, comparison row count, three color presets with random-change interval, UI theme and status-line message duration.

## Release status

- **Stage**: initial preview; the first public build is coming soon.
- **Platform**: Windows 10 / 11; a ready-to-run `Symmix.exe` will be provided at release.
- **Author**: Scott Yang
- **License**: MIT License
- **Project page**: https://github.com/ScottYangTech/Symmix

> Paths such as `D:\Symmix\Music` and `D:\Symmix\Photos` in the screenshots are demo data only.
