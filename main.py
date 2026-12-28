"""Symmix 启动入口。

用法：
    python main.py          正常启动
"""
from __future__ import annotations

import os
import signal
import sys
import threading
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 依赖模块 -> 展示名称。import 顺序即启动顺序，缺失时给出可操作的中文提示。
_REQUIRED = (
    ("PySide6.QtWidgets", "PySide6 (Qt 界面库)"),
    ("numpy", "numpy (数值计算)"),
    ("sounddevice", "sounddevice (PortAudio 音频输出)"),
    ("miniaudio", "miniaudio (音频解码)"),
)

_FIX_HINT = """这是 Windows 11「智能应用控制（Smart App Control）」的代码完整性策略拦截了未数字签名的编译模块（.pyd / .dll），与 Symmix 本身无关。

解决办法（按顺序试）：

① 如果原因是 numpy：先换回信誉已积累的旧版（本仓库 requirements.txt 已钉住 <2.6；
   新发布的 numpy 小版本，例如 2.6.0，3.12 下也可能被拦）。在项目目录执行：
       .venv\\Scripts\\python.exe -m pip install "numpy<2.6"
   如果当前虚拟环境不是用 Python 3.12 建的，也建议改用 3.12 重建：
       py -3.12 -m venv .venv
       .venv\\Scripts\\python.exe -m pip install -r requirements.txt

② 关闭智能应用控制（最彻底，一劳永逸）
   开始菜单搜索「Windows 安全中心」→「应用和浏览器控制」→「智能应用控制」→ 选「关闭」
   （微软设定：一旦关闭便无法再开启，除非重装系统；个人开发者机器通常关掉即可）

③ 若文件是从别处拷贝/解压而来（带“网络标记”），可先尝试解除锁定：
       Get-ChildItem .venv -Recurse | Unblock-File

想看完整报错，可在命令行运行：.venv\\Scripts\\python.exe main.py"""


def _headless() -> bool:
    return (
        os.environ.get("QT_QPA_PLATFORM", "") == "offscreen"
        or os.environ.get("SYMMIX_HEADLESS") == "1"
    )


def _ensure_streams() -> None:
    """打包成 GUI exe（`--windowed`）后 `sys.stdout` / `sys.stderr` 是 `None`。

    本文件里所有 `print(..., file=sys.stderr)` 的路径（依赖检查、Ctrl+C 提示、
    offscreen 警告）在 exe 里都会撞上「None has no attribute write」——
    找个黑洞顶上去，宁可看不到日志也不能一进 main() 就崩。
    """
    for name in ("stdout", "stderr"):
        if getattr(sys, name, None) is None:
            try:
                setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
            except OSError:
                pass


def _show_fatal(title: str, text: str, *, icon: int = 0x10) -> None:
    """无依赖的致命错误提示：控制台 + 原生消息框（无控制台启动 / exe 下也能看到）。

    `icon` 是 MessageBoxW 的图标位：0x10 = 错误（红色叉）、0x40 = 信息（蓝色 i）。
    "程序已经在运行"用信息图标 —— 那不是故障，别把用户先吓一跳。
    """
    print(text, file=sys.stderr)
    if _headless():
        return
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, title, icon)
    except Exception:
        pass


def dep_error_text(failed: list) -> str:
    lines = ["Symmix 启动失败：必需的 Python 组件无法加载。", ""]
    for label, exc in failed:
        lines.append("  × %s" % label)
        lines.append("    原因：%s" % exc)
    lines.append("")
    lines.append(_FIX_HINT)
    return "\n".join(lines)


def preflight() -> bool:
    import importlib

    failed = []
    for module, label in _REQUIRED:
        try:
            importlib.import_module(module)
        except BaseException as exc:  # ImportError / OSError / 策略拦截
            failed.append((label, exc))
    if not failed:
        return True
    _show_fatal("Symmix 无法启动", dep_error_text(failed))
    return False


def _install_quit_handlers(app, window):  # noqa: ANN001, ANN202
    """让 Ctrl+C / Ctrl+Break 能优雅退出。

    Qt 的事件循环跑在 C++ 里，Python 默认的 KeyboardInterrupt 只会在下一次执行
    字节码时抛出——落在 Qt 回调里就会被 PySide6 吞掉并打印
    “Error calling Python override ... KeyboardInterrupt”，于是程序既退不掉又刷屏。
    这里把 SIGINT/SIGTERM/SIGBREAK 换成一个只关窗口的处理器，并让解释器
    定期拿到一次控制权，从而把信号及时消费掉。
    """
    from PySide6.QtCore import QTimer

    state = {"hits": 0}

    def on_signal(signum, frame) -> None:  # noqa: ANN001
        state["hits"] += 1
        if state["hits"] == 1:
            sys.stderr.write("\n收到中断信号：正在保存状态并退出…（再按一次 Ctrl+C 可强制结束）\n")
            sys.stderr.flush()
            try:
                window.request_quit()
            except Exception:
                app.quit()
        else:
            sys.stderr.write("强制退出。\n")
            sys.stderr.flush()
            os._exit(130)          # 用户明确要求立刻结束，不再走 Qt 收尾

    for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        sig = getattr(signal, name, None)
        if sig is None:
            continue
        try:
            signal.signal(sig, on_signal)
        except (ValueError, OSError):   # 非主线程/平台不支持时忽略
            pass

    # 空转定时器：给解释器一个执行字节码的机会，信号处理器才会被及时调用
    heartbeat = QTimer()
    heartbeat.setInterval(200)
    heartbeat.timeout.connect(lambda: None)
    heartbeat.start()
    app._symmix_heartbeat = heartbeat   # 持有引用，别被回收
    return heartbeat


def _warn_offscreen() -> None:
    """误设 QT_QPA_PLATFORM=offscreen 时窗口根本不显示，用户会以为“启动没反应”。"""
    platform = os.environ.get("QT_QPA_PLATFORM", "")
    if platform in ("offscreen", "minimal") and os.environ.get("SYMMIX_HEADLESS") != "1":
        sys.stderr.write(
            "注意：环境变量 QT_QPA_PLATFORM=%s 让 Qt 进入了无界面模式，窗口不会显示。\n"
            "      想正常使用界面，请先清除该变量：Remove-Item Env:QT_QPA_PLATFORM\n" % platform
        )
        sys.stderr.flush()


ICON_SIZE = 64          # 设计稿尺寸：其它尺寸都按它等比缩放


def app_icon_pixmap(size: int = ICON_SIZE):  # noqa: ANN202
    """画应用图标（标题栏 / 任务栏 / exe 文件图标共用同一份画法）。

    抽成函数是为了打包时用**同一份代码**生成多尺寸 `assets/symmix.ico`
    （`tools/make_icon.py`）。别在别处再画一个"差不多"的图标：两处不一致，
    用户会以为装了两个不同的软件。

    **图形是「相框里五根竖条」**（T100，用户第二次点名改的）：相框 = 图片墙，
    框里五根高低不一的竖条 = 音乐 / 均衡器（也就是最早那五根竖线，现在装进方框里），
    一个图标同时说清"听歌 + 看图"。颜色只取 `theme.ACCENT`，换强调色时图标自己跟着走。

    为什么把上一版（相框 + 左上角太阳 + 一条心跳波形，T98）换掉：那颗太阳配下面那条
    折线，在 64 / 256 尺寸下会被读成"方框里站着一个小人"（用户原话"让人想起不雅的
    形象"），而 16px 下也分不清那点圆是太阳还是脑袋。横平竖直的竖条没有这种歧义。
    """
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QPainter, QPen, QPixmap

    from symmix import theme

    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(size / ICON_SIZE, size / ICON_SIZE)
    accent = QColor(theme.ACCENT)
    # 底板：圆角深色方块（浅色系统主题下也立得住）
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#10141a"))
    painter.drawRoundedRect(QRectF(0, 0, 64, 64), 14, 14)
    # 相框：代表图片墙
    painter.setPen(QPen(accent, 3.4))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(QRectF(9, 13, 46, 38), 5, 5)
    # 框里五根竖条：代表音乐。圆头 + 中间那根最高 = 均衡器，小尺寸下也不会扎成尖角。
    # 位置 / 长度都是相对 64 的设计稿，随 `painter.scale()` 一起缩。
    heights = (13.0, 20.0, 26.0, 17.0, 11.0)
    painter.setPen(QPen(accent, 4.4, Qt.SolidLine, Qt.RoundCap))
    middle = (len(heights) - 1) / 2
    for index, height in enumerate(heights):
        x = 32 + (index - middle) * 7.2
        painter.drawLine(QPointF(x, 32 - height / 2), QPointF(x, 32 + height / 2))
    painter.end()
    return pix


def _app_icon():  # noqa: ANN202
    from PySide6.QtGui import QIcon

    return QIcon(app_icon_pixmap(ICON_SIZE))


def _selftest_requested(argv: list[str] | None = None) -> bool:
    """`Symmix.exe --selftest`：构建后自检用（跑满 1.2 秒事件循环就退）。"""
    args = sys.argv[1:] if argv is None else argv
    return "--selftest" in args


def _version_requested(argv: list[str] | None = None) -> bool:
    """`Symmix.exe --version`（或 `-V`）：只打印版本号就退出。

    打包后的 exe 没有控制台，正常双击看不到版本；在命令行里 `Symmix.exe --version`
    就能读到（顺便给发布脚本 / 问题反馈用）。**不需要**依赖检查：只有版本号。
    """
    args = sys.argv[1:] if argv is None else argv
    return "--version" in args or "-V" in args


def _single_instance_ok() -> bool:
    """同一份程序目录只允许跑一个 Symmix（`symmix.instance`）。

    为什么必须做：`config.json` 是整窗口内存快照写回去的，两个窗口抢着落盘时
    后写的那份会把另一份的改动整段盖掉（刚加的目录 / 刚换的配色凭空消失），
    而且两边列表还不一致 —— 在 A 里删掉的歌，B 里点下去就是"文件不见了"。
    用户不会想到"是我开了两个"。

    三条界限：
    ① `--selftest` 不占互斥体：打包自检经常在用户正开着 Symmix 的时候跑一遍，
       拿不到句柄就变成"打包验证失败"，那是误报；
    ② 拿不到也**不弹错误框里的技术细节**，只说"已经在运行"（这不是故障）；
    ③ 失败时的返回值是 0：双击第二次是正常操作，退出码不该像出错。
    """
    if _selftest_requested():
        return True
    from symmix import instance

    if instance.acquire():
        return True
    _show_fatal(
        "Symmix 已经在运行 / Symmix is already running",
        "Symmix 已经打开着了（同一份程序目录只允许开一个窗口，"
        "否则两个窗口会互相覆盖设置与播放列表）。\n\n"
        "请到任务栏把它切到前面来；如果想同时开两份，"
        "把整个程序文件夹复制一份到别处再启动。\n\n"
        "Symmix is already open — only one window per program folder, because two windows "
        "would overwrite each other's settings and playlist.\n\n"
        "Bring it to the front from the taskbar; to run two copies, duplicate the whole "
        "program folder and start the copy.",
        icon=0x40,
    )
    return False


def main() -> int:
    _ensure_streams()
    # 先装异常钩子：后面任何一步（依赖预检、界面装配、槽回调）出错都要留下证据，
    # 而不是在隐藏控制台启动 / exe 下悄无声息地闪退。
    _install_excepthooks()
    if _version_requested():
        from symmix import APP_NAME, __version__

        print(f"{APP_NAME} {__version__}")
        return 0
    if not preflight():
        return 2
    if not _single_instance_ok():
        return 0


    from PySide6.QtCore import Qt, QTimer
    from PySide6.QtWidgets import QApplication

    from symmix import APP_NAME, __version__, theme
    from symmix.config import Config
    from symmix.ui import threads as ui_threads
    from symmix.ui.main_window import MainWindow

    _warn_offscreen()
    QApplication.setAttribute(Qt.AA_DontCreateNativeWidgetSiblings, True)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setStyleSheet(theme.QSS)
    app.setWindowIcon(_app_icon())

    config = Config()
    window = MainWindow(config)
    _install_quit_handlers(app, window)
    window.show()
    if _selftest_requested():
        # 打包后验证用：依赖 / Qt 插件 / 音频后端缺一个都活不到这里。
        # 退出码 0 = 整套界面能装配起来能跑事件循环（见 README「打包成 exe」）。
        QTimer.singleShot(1200, window.close)
        QTimer.singleShot(1500, app.quit)
    try:
        code = app.exec()
    except KeyboardInterrupt:       # 信号处理器万一被绕过，也别留一堆回溯
        code = 130
    finally:
        try:
            window.close()          # 兜底：确保 closeEvent 跑过（保存状态/关音频）
        except Exception:
            pass
        # 放开单实例互斥体（进程退出时系统也会回收，这里只是为了"干净地交还"）
        try:
            from symmix import instance

            instance.release()
        except Exception:
            pass
    # 还有后台线程没停稳就直接 os._exit()：正常 return 之后解释器会去析构那些还在跑的
    # QThread，Qt 直接 abort（退出码 0xC0000409，用户看到的是"程序崩溃"）。此刻配置和
    # 曲库缓存都已经在 closeEvent / 扫描线程里落盘了，扫描只读不写，硬退出不丢数据（T44）。
    if ui_threads.running():
        sys.stderr.write("退出时仍有后台任务未结束，已直接结束进程（数据已保存）。\n")
        ui_threads.exit_hard(code)
    return code


_CRASH_LOG_NAME = "symmix_error.log"
_CRASH_LOG_MAX = 256 * 1024        # 超过就只留最近一半：老日志对排查没用
_CRASH_HEADER = "=" * 64


def _crash_log_path() -> str:
    """日志位置问 `config.APP_DIR`（exe 模式 = exe 同目录，见不变量 24）。"""
    from symmix.config import APP_DIR

    return os.path.join(APP_DIR, _CRASH_LOG_NAME)


def _read_text(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError:
        return ""


def _append_crash_log(title: str, text: str) -> str:
    """把一段错误**追加**进 `symmix_error.log`，返回日志路径。

    为什么是追加而不是覆盖：一次会话里可能连着踩两次（比如解码出错后又撞上
    保存失败），覆盖掉的那一次就再也查不到了；同时给每段加时间戳，
    用户反馈时"哪一次、什么时候"一目了然。

    为什么要自己截断：这文件会跟着用户目录跑上几年，扫描 / 解码失败的堆栈
    可能很长，不设上限迟早占满磁盘。超过 `_CRASH_LOG_MAX` 就丢掉老的前半段，
    保留最近的记录（截断点对齐到行首，别留半行）。
    """
    path = _crash_log_path()
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    block = "%s\n%s  %s\n%s\n" % (_CRASH_HEADER, stamp, title, text.rstrip())
    try:
        merged = _read_text(path) + block
        if len(merged.encode("utf-8")) > _CRASH_LOG_MAX:
            tail = merged.encode("utf-8")[-(_CRASH_LOG_MAX // 2) :].decode("utf-8", "replace")
            cut = tail.find("\n")
            merged = tail[cut + 1 :] if cut >= 0 else tail
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(merged)
    except OSError:
        pass
    return path


def _install_excepthooks() -> None:
    """把**主线程 / Qt 槽 / QThread / 普通线程**里的未处理异常都落进 `symmix_error.log`。

    为什么非要有这一步（这是"发版前的必备件"，不是锦上添花）：
    原来只有本文件底部那个 `try/except` 能写日志，它只包住 `main()` 这一层。
    而真正会出事的地方全在回调里 —— 按钮的槽、`QTimer` 的 timeout、`QThread.run`。
    PySide6 对这些异常的处理是"打印到 stderr 然后继续"，可 `Symmix.bat` 隐藏了
    控制台、打包后的 exe 更是连控制台都没有（`sys.stderr` 被顶上 os.devnull），
    于是用户看到的是"点了按钮没反应 / 程序自己闪退"，而 `symmix_error.log`
    里一个字都没有 —— 反馈全靠猜。

    实测（PySide6 6.7）：槽里抛的 `RuntimeError`、`QThread.run` 里抛的
    `ValueError` 都会经过 `sys.excepthook`；普通 `threading.Thread`
    （对比面板的解码线程、引擎里那条）走 `threading.excepthook`。两条都装上才不漏。
    """
    if getattr(sys, "_symmix_excepthooks", False):
        return                    # 幂等：同一进程里装一次就够，别把钩子套成洋葱
    sys._symmix_excepthooks = True

    def report(exc_type, exc, tb, where: str = "") -> None:
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        _append_crash_log("未处理异常" + ("（%s）" % where if where else ""), text)
        # 源码运行时还能看到控制台：照样打一份，开发时不必回头翻文件
        try:
            sys.stderr.write(text)
            sys.stderr.flush()
        except Exception:
            pass

    def on_main(exc_type, exc, tb) -> None:      # noqa: ANN001
        report(exc_type, exc, tb)

    def on_thread(args) -> None:                 # noqa: ANN001
        name = getattr(getattr(args, "thread", None), "name", "") or "后台线程"
        report(args.exc_type, args.exc_value, args.exc_traceback, name)

    sys.excepthook = on_main
    threading.excepthook = on_thread


def _log_crash() -> str:
    """无可见控制台启动（`Symmix.bat` 隐藏控制台 / exe）时，把崩溃堆栈落到文件里方便排查。"""
    return _append_crash_log("启动 / 退出阶段的未处理异常", traceback.format_exc())


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except BaseException:
        log_path = _log_crash()
        _show_fatal(
            "Symmix 运行时出错",
            "程序遇到未处理的异常，已退出。\n\n详细信息见：\n%s\n\n%s"
            % (log_path, traceback.format_exc(limit=6)),
        )
        raise SystemExit(1)

