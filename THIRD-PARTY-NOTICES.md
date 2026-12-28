# Third-Party Notices

Symmix's own code is **MIT** (see [LICENSE](LICENSE)). However, the packaged/run-time application
**redistributes libraries written by other people**, and each of those libraries has its own
license. When you distribute the binary (`Symmix.exe`), those licenses must be declared alongside it.

> One-line rule: **do not strip other people's copyright notices**. No application, no fee, no
> registration is required. This file is that "not stripped" declaration.

中文版：[THIRD-PARTY-NOTICES.zh-CN.md](THIRD-PARTY-NOTICES.zh-CN.md)

## 1. Runtime dependencies (`requirements.txt`)

| Component | Version (at verification) | License | Project home | Bundled into exe |
|---|---|---|---|---|
| [PySide6 / Qt for Python](https://pypi.org/project/PySide6/) | 6.12.1 | **LGPL-3.0** (also GPL-3.0 / commercial dual licensing) | https://www.qt.io/qt-for-python | Yes |
| [shiboken6](https://pypi.org/project/shiboken6/) | 6.12.1 | **LGPL-3.0** | https://www.qt.io/qt-for-python | Yes |
| [numpy](https://pypi.org/project/numpy/) | 2.5.5 | **BSD-3-Clause** | https://numpy.org | Yes |
| [sounddevice](https://pypi.org/project/sounddevice/) | 0.5.6 | **MIT** | https://python-sounddevice.readthedocs.io | Yes |
| [PortAudio](https://www.portaudio.com/) (distributed inside the sounddevice wheel) | 19.x | **MIT** | https://www.portaudio.com | Yes |
| [miniaudio](https://pypi.org/project/miniaudio/) (Python binding + embedded C library / stb_vorbis) | 1.73 | **MIT** (the C library itself is public domain / MIT-0) | https://github.com/irmen/pyminiaudio | Yes |
| [soundfile](https://pypi.org/project/soundfile/) | 0.14.0 | **BSD-3-Clause** | https://python-soundfile.readthedocs.io | Yes |
| [libsndfile](https://libsndfile.github.io/libsndfile/) (distributed inside the soundfile wheel) | 1.2.x | **LGPL-2.1** | https://libsndfile.github.io/libsndfile | Yes |
| [mutagen](https://pypi.org/project/mutagen/) | 1.48.1 | **GPL-2.0-or-later** | https://mutagen.readthedocs.io | Yes |
| [Pillow](https://pypi.org/project/Pillow/) | 13.0.0 | **MIT-CMU (HPND)** | https://python-pillow.org | Yes |

## 2. The two that need special explanation (LGPL / GPL)

### 2.1 Qt / PySide6 — LGPL-3.0

- Qt (including PySide6 and shiboken6) is licensed under **LGPL-3.0**, which allows closed-source
  or MIT programs to link against it, provided that: (1) this notice and the full LGPL text are
  kept; and (2) users are able to **replace** this copy of Qt.
- How Symmix satisfies this: **the complete source code is public**
  (https://github.com/ScottYangTech/Symmix ). Anyone can install their own PySide6 and repackage
  the program; `symmix.spec` and `build_exe.bat` are also in the repository, so the packaging is
  fully reproducible.
- Full LGPL text: https://www.gnu.org/licenses/lgpl-3.0.html

### 2.2 mutagen — GPL-2.0-or-later (the project's only copyleft dependency)

- mutagen reads/writes audio tags (title, artist, and the "fix mojibake tags" write-back path).
  **MIT code + a GPL-2.0 component = the distributed binary as a whole**, which must be treated
  under GPL-2.0 terms (MIT is compatible with GPL, so you do not need to change your own license,
  but when distributing you must be able to satisfy GPL by "providing corresponding source").
- How Symmix satisfies this: **the complete source is provided together with the binary**
  (GitHub repository + tags for every release), and release notes state that "this binary includes
  the GPL-2.0 component mutagen; source is in this repository".
- Full GPL-2.0 text: https://www.gnu.org/licenses/old-licenses/gpl-2.0.html

> If you want to avoid GPL entirely, the only way is to stop depending on mutagen (parse ID3 / FLAC
> tags yourself, or switch to a permissively licensed tag library). This project evaluated that
> and decided to keep mutagen — tag reading has too many pitfalls and mutagen is the only reliable
> choice.

## 3. Optional components downloaded on demand (**not distributed with the exe**, downloaded only after "Enable lyrics")

| Component | License | Purpose |
|---|---|---|
| [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (official Windows x64 build v1.7.6) | **MIT** | Local offline speech-recognition runtime (`whisper-bin-x64.zip`; only `whisper-cli.exe` + `whisper.dll` + three `ggml*.dll` are extracted to `<program dir>\extras\whisper`, T118) |
| [ggml](https://github.com/ggml-org/ggml) (dependency of whisper.cpp, distributed inside the same zip) | **MIT** | The `ggml*.dll` files above |
| [ggml-large-v3-q5_0.bin](https://huggingface.co/ggerganov/whisper.cpp) (GGML quantized OpenAI Whisper large-v3) | **MIT** (model weights released by OpenAI under MIT) | Acoustic model used for Chinese lyric recognition (about 1.03 GB, stored in `<program dir>\models\`) |

None of these three is listed in `requirements.txt` or bundled into `Symmix.exe`: the program
fetches them from the official locations only after the user turns on Settings → Lyrics → Enable
lyrics (runtime + model together about 1040 MB), and the download can be cancelled at any time.
Because they are installed as separate components on the user's own machine and are not
distributed with our binary, we only need to document here what they are, their licenses, and
where they come from; if you redistribute them, include `extras\whisper` and `models\` together,
and see each project's home page for the full license text.

## 4. Data tables built into the source (distributed with the exe)

| Data | License | Purpose |
|---|---|---|
| [OpenCC](https://github.com/BYVoid/OpenCC) `STCharacters.txt` / `TSCharacters.txt` (only the first "single character → common form" candidate) | **Apache-2.0** | Simplified ⇄ traditional character table in `symmix/zhconv.py`: renders locally generated lyrics in the user's preferred script (T119). The two tables are **data copied into source under the Apache-2.0 terms**, not a runtime dependency; the polyphonic word table (公里 / 头发 / 干净 …) was chosen by this project itself and does not come from OpenCC's phrase table. |

Apache-2.0 has only three requirements: keep the copyright and license notice (this section),
state what was modified (we kept only the single-character column and wrote the polyphonic table
ourselves), and do not use its trademarks. Full license: https://www.apache.org/licenses/LICENSE-2.0

## 5. Development-only components (not distributed with the program)

| Component | License | Purpose |
|---|---|---|
| [pytest](https://pytest.org) | MIT | Automated tests |
| [PyInstaller](https://pyinstaller.org) (`requirements-build.txt`) | GPL-2.0 **with bootloader exception** | Builds `Symmix.exe`; the bootloader exception explicitly allows packaging non-GPL programs |

## 6. Icons

`symmix.ico` is drawn locally by `tools/make_icon.py` using Qt and contains no third-party assets.
The symbols used by the program (▶ ⏸ ⏮ ⏭ ⏹ ⟳ ⚙ ◀ ▶ ↺ ↻) are Unicode characters, not font-icon files.

## 7. If you redistribute Symmix

Include these three together: `Symmix.exe` + `LICENSE` + this file (`THIRD-PARTY-NOTICES.md`).
You may modify the code and redistribute it under MIT, but keep the original author attribution.
