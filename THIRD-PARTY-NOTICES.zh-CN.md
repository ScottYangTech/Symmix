# 第三方组件与许可（Third-Party Notices）

> English: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md)

Symmix 自己的代码是 **MIT**（见 [LICENSE](LICENSE)）。但它**打包/运行时会一并分发别人的库**，
这些库各有各的许可，分发二进制（`Symmix.exe`）时必须把它们一起声明出来。

> 一句话规矩：**别把别人的版权声明抹掉**。不需要申请、不需要付费、不需要注册。
> 本文件就是那份"没被抹掉"的声明。

## 1. 运行期依赖（`requirements.txt`）

| 组件 | 版本（验证时） | 许可 | 项目主页 | 打包进 exe |
|---|---|---|---|---|
| [PySide6 / Qt for Python](https://pypi.org/project/PySide6/) | 6.12.1 | **LGPL-3.0**（另有 GPL-3.0 / 商业双授权） | https://www.qt.io/qt-for-python | 是 |
| [shiboken6](https://pypi.org/project/shiboken6/) | 6.12.1 | **LGPL-3.0** | https://www.qt.io/qt-for-python | 是 |
| [numpy](https://pypi.org/project/numpy/) | 2.5.5 | **BSD-3-Clause** | https://numpy.org | 是 |
| [sounddevice](https://pypi.org/project/sounddevice/) | 0.5.6 | **MIT** | https://python-sounddevice.readthedocs.io | 是 |
| [PortAudio](https://www.portaudio.com/)（随 sounddevice 的 wheel 一起分发） | 19.x | **MIT** | https://www.portaudio.com | 是 |
| [miniaudio](https://pypi.org/project/miniaudio/)（Python 绑定 + 内置 C 库 / stb_vorbis） | 1.73 | **MIT**（C 库本体为 public domain / MIT-0） | https://github.com/irmen/pyminiaudio | 是 |
| [soundfile](https://pypi.org/project/soundfile/) | 0.14.0 | **BSD-3-Clause** | https://python-soundfile.readthedocs.io | 是 |
| [libsndfile](https://libsndfile.github.io/libsndfile/)（随 soundfile 的 wheel 一起分发） | 1.2.x | **LGPL-2.1** | https://libsndfile.github.io/libsndfile | 是 |
| [mutagen](https://pypi.org/project/mutagen/) | 1.48.1 | **GPL-2.0-or-later** | https://mutagen.readthedocs.io | 是 |
| [Pillow](https://pypi.org/project/Pillow/) | 13.0.0 | **MIT-CMU (HPND)** | https://python-pillow.org | 是 |

## 2. 需要特别说明的两个（LGPL / GPL）

### 2.1 Qt / PySide6 —— LGPL-3.0

- Qt（含 PySide6、shiboken6）以 **LGPL-3.0** 授权，允许闭源或 MIT 程序链接使用，
  条件是：① 保留本声明与 LGPL 全文；② 用户能够**替换**这份 Qt。
- Symmix 的满足方式：**源码完整公开**（https://github.com/ScottYangTech/Symmix ），
  任何人都可以自己装一份 PySide6 / 自己重新打包；`symmix.spec` 与 `build_exe.bat`
  也在仓库里，打包方式完全可复现。
- LGPL 全文：https://www.gnu.org/licenses/lgpl-3.0.html

### 2.2 mutagen —— GPL-2.0-or-later（这是本项目唯一的 copyleft 依赖）

- mutagen 负责读 / 写音频标签（曲名、艺术家，以及「修复乱码标签」写回文件）。
  **MIT 代码 + GPL-2.0 组件 = 打在一起分发的那份二进制**，要按 GPL-2.0 的口径对待
  （MIT 与 GPL 相容，所以不需要改你自己的许可，但分发时要能用"提供对应源码"来满足 GPL）。
- Symmix 的满足方式：**分发二进制的同时提供完整源码**（GitHub 仓库 + 每个版本的 tag），
  并在 release 说明里写明"本二进制包含 GPL-2.0 组件 mutagen，源码见本仓库"。
- GPL-2.0 全文：https://www.gnu.org/licenses/old-licenses/gpl-2.0.html

> 如果你想彻底避开 GPL：唯一办法是不再依赖 mutagen（自己解析 ID3 / FLAC 标签，或换一个
> 宽松许可的标签库）。本项目评估后决定保留 —— 读标签的坑太多，mutagen 是唯一稳的选择。

## 3. 按需下载的可选组件（**不随 exe 分发**，打开「开启歌词功能」时才下）

| 组件 | 许可 | 用途 |
|---|---|---|
| [whisper.cpp](https://github.com/ggml-org/whisper.cpp)（官方 Windows x64 构建 v1.7.6） | **MIT** | 本机离线语音识别运行时（`whisper-bin-x64.zip` 只解出 `whisper-cli.exe` + `whisper.dll` + 三个 `ggml*.dll`，放在 `<程序目录>\extras\whisper`，T118） |
| [ggml](https://github.com/ggml-org/ggml)（whisper.cpp 的依赖，随上面的 zip 一起分发） | **MIT** | 上面那几个 `ggml*.dll` 就是它 |
| [ggml-large-v3-q5_0.bin](https://huggingface.co/ggerganov/whisper.cpp)（OpenAI Whisper large-v3 的 GGML 量化版） | **MIT**（模型权重由 OpenAI 以 MIT 发布） | 中文歌词识别用的声学模型（约 1.03 GB，放在 `<程序目录>\models\`） |

这三件都**不在** `requirements.txt` 里、也**不会被打进** `Symmix.exe`：程序只在用户打开了一次
设置 →「歌词」→「开启歌词功能」之后，才从官方地址取（运行时 + 模型合计约 1040 MB），
且下载过程随时可以取消。
因为它们是用户自己那台机器上装的独立组件、不随我们的二进制分发，所以我们只需要在这里
写清"它是什么、什么许可、从哪儿来"；要再分发时把 `extras\whisper` 与 `models\` 一起带上即可，
许可全文见各自主页。

## 4. 内置在源码里的数据表（随 exe 一起分发）

| 数据 | 许可 | 用途 |
|---|---|---|
| [OpenCC](https://github.com/BYVoid/OpenCC) 的 `STCharacters.txt` / `TSCharacters.txt`（只取"单字 → 常用字形"的第一候选） | **Apache-2.0** | `symmix/zhconv.py` 里的简 ⇄ 繁对照表：把本机识别出来的歌词按用户的习惯落成一种字形（T119）。两张表是**按 Apache-2.0 的条款抄进源码的数据**，不是运行期依赖；多音词（公里 / 头发 / 干净 …）那张小词表由本项目自己挑，不来自 OpenCC 的短语表。 |

Apache-2.0 的要求只有三条：保留版权与许可声明（就是这一节）、标明改过哪里
（我们只截取了单字对照那一列，多音词表另写）、不借用它的商标。许可全文：
https://www.apache.org/licenses/LICENSE-2.0

## 5. 只用于开发的组件（不随程序分发）

| 组件 | 许可 | 用途 |
|---|---|---|
| [pytest](https://pytest.org) | MIT | 自动化测试 |
| [PyInstaller](https://pyinstaller.org)（`requirements-build.txt`） | GPL-2.0 **with bootloader exception** | 把程序打成 `Symmix.exe`；bootloader 例外明确允许打包非 GPL 程序 |

## 6. 图标

`symmix.ico` 由 `tools/make_icon.py` 用 Qt 在本地绘制生成，不含任何第三方素材。
程序里用到的符号（▶ ⏸ ⏮ ⏭ ⏹ ⟳ ⚙ ◀ ▶ ↺ ↻）都是 Unicode 字符，不是字体图标文件。

## 7. 如果你要再分发 Symmix

请把这三样一起带上：`Symmix.exe` + `LICENSE` + 本文件（`THIRD-PARTY-NOTICES.zh-CN.md`，或英文默认版 `THIRD-PARTY-NOTICES.md`）。
改了代码再分发也可以，MIT 允许，但请保留原作者署名。
