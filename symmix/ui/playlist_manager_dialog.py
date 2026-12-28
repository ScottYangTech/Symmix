"""维护歌单窗口：左边新建 / 重命名 / 删除歌单，右边排序 / 移除曲目。

三条规矩：
* 改的是**内存副本**（`UserPlaylists.from_playlists()`）：点「保存」才把整份清单交回
  主窗口落盘，点「取消」/ 关窗口一个字节都不动；
* 曲目可以拖动排序，也可以用按钮上移 / 下移 / 置顶 / 置底 / 从歌单移除 —— 其余曲目
  相对顺序不变；
* 硬盘上暂时找不到的文件**不删**（拔盘 / 改名的文件只是暂时不在），列表里写明
  「（文件不存在）」，用户自己决定要不要移除。
"""
from __future__ import annotations

import os

from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from .. import user_playlists as up
from ..favorites import path_key
from ..util import headless
from .i18n import tr, trf
from .playlist_name_dialog import PlaylistNameDialog

FAVORITES_ID = "__favorites__"


def _safe_export_stem(text: str) -> str:
    """把歌单名整理成 Windows 文件名能用的主干（非法字符换成下划线）。"""
    safe = "".join("_" if ch in '\\/:*?"<>|' else ch for ch in str(text or "")).strip()
    return safe or "播放列表"


class PlaylistManagerDialog(QDialog):
    """歌单维护框（模态；`playlists()` / `favorites()` 返回改好的副本，由主窗口保存）。

    `favorites` 不为 None 时，左侧最前面多一条固定的「我的收藏」：不能重命名 / 删除，
    可以排序、批量移除、右键添加或取消收藏；保存后由主窗口写回 `favorites.json`。
    不传 favorites 时保持旧行为（只维护自建歌单）。
    """

    # 英文按钮（Remove from Favorites 与四颗排序按钮同排）和最长歌单名（NAME_MAX）都要完整放得下。
    DEFAULT_WIDTH = 1200
    DEFAULT_HEIGHT = 640
    MIN_WIDTH = 1200
    MIN_HEIGHT = 560
    LEFT_MIN_WIDTH = 460

    def __init__(self, playlists, parent=None, *, favorites=None, titles=None,
                 export_callback=None, export_many_callback=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("维护歌单"))
        self.setModal(True)
        # 左栏列出歌单名、右栏改歌曲：默认窗口要放下英文按钮行（Remove from playlist 等）
        # 和 20 个汉字的最长歌单名，两块各自装进带边框的面板里。
        self.resize(self.DEFAULT_WIDTH, self.DEFAULT_HEIGHT)
        self.setMinimumSize(self.MIN_WIDTH, self.MIN_HEIGHT)
        self._store = up.UserPlaylists.from_playlists(playlists)
        self._favorites = None if favorites is None else up.clean_tracks(list(favorites))
        self._initial_favorites = list(self._favorites or [])
        self._titles = {path_key(k): str(v or "") for k, v in (titles or {}).items()}
        self._export_callback = export_callback
        # 多选导出：传进来的是 [(paths, 显示名, 默认文件名主干), ...]；主窗口负责选目录并写多个 .m3u。
        self._export_many_callback = export_many_callback
        self._loading = False

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 12)
        root.setSpacing(8)
        body = QHBoxLayout()
        body.setSpacing(12)

        # -------- 左：歌单清单（带边框面板，和右侧曲目区分开）
        left = QFrame()
        left.setObjectName("panel")
        left.setMinimumWidth(self.LEFT_MIN_WIDTH)
        left_box = QVBoxLayout(left)
        left_box.setContentsMargins(12, 10, 12, 10)
        left_box.setSpacing(8)
        left_box.addWidget(QLabel(tr("歌单")))
        self._playlists = QListWidget()
        self._playlists.setObjectName("dirList")
        # Ctrl / Shift + 单击多选：多选后可以一起导出（各写一个 .m3u）或一起删除
        # （「我的收藏」可被选中，但删除时永远跳过它）。
        self._playlists.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._playlists.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._playlists.currentRowChanged.connect(self._on_playlist_changed)
        self._playlists.itemSelectionChanged.connect(self._on_playlist_selection_changed)
        self._playlists.setContextMenuPolicy(Qt.CustomContextMenu)
        self._playlists.customContextMenuRequested.connect(self._on_playlist_context_menu)
        left_box.addWidget(self._playlists, 1)
        left_buttons = QHBoxLayout()
        left_buttons.setSpacing(6)
        self.btn_new = QPushButton(tr("新建"))
        self.btn_new.clicked.connect(self._on_new)
        self.btn_rename = QPushButton(tr("重命名"))
        self.btn_rename.clicked.connect(self._on_rename)
        # 「导出」属于左栏选中的歌单：放在删除前面，不和右侧排序按钮混排。
        self.btn_export = QPushButton(tr("导出"))
        self.btn_export.setToolTip(tr(
            "导出所选歌单：一张时另存为一个 M3U / M3U8；多选时选一个目录，"
            "每张各写一个 .m3u（不会改动已保存的歌单）"
        ))
        # clicked 会带一个 checked(bool)；直接接 _on_export(ids=None) 会把 False 当成"选中列表"，
        # 于是按钮点了没有任何反应（用户实测的"导出按钮不生效"）。
        self.btn_export.clicked.connect(lambda _checked=False: self._on_export())
        self.btn_delete = QPushButton(tr("删除"))
        self.btn_delete.setToolTip(tr("删除所选歌单（「我的收藏」不会被删除）"))
        self.btn_delete.clicked.connect(self._on_delete)
        for btn in (self.btn_new, self.btn_rename, self.btn_export, self.btn_delete):
            # QHBoxLayout 会在空间不足时静默压窄按钮、把英文文字裁掉；锁住各按钮的最小宽度。
            btn.setMinimumWidth(btn.sizeHint().width())
            left_buttons.addWidget(btn)
        left_box.addLayout(left_buttons)
        body.addWidget(left, 3)

        # -------- 右：歌单里的曲目（同样一块独立面板）
        right = QFrame()
        right.setObjectName("panel")
        right_box = QVBoxLayout(right)
        right_box.setContentsMargins(12, 10, 12, 10)
        right_box.setSpacing(8)
        self._tracks_title = QLabel(tr("歌单里的歌曲（可拖动排序）"))
        right_box.addWidget(self._tracks_title)
        self._tracks = QListWidget()
        self._tracks.setObjectName("dirList")
        # Ctrl / Shift + 单击多选：多个选中项一起上移 / 下移 / 置顶 / 置底 / 移除。
        self._tracks.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._tracks.setDragDropMode(QAbstractItemView.InternalMove)
        self._tracks.setDefaultDropAction(Qt.MoveAction)
        self._tracks.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._tracks.setTextElideMode(Qt.ElideMiddle)
        self._tracks.model().rowsMoved.connect(self._on_rows_moved)
        self._tracks.itemSelectionChanged.connect(self._update_track_buttons)
        self._tracks.setContextMenuPolicy(Qt.CustomContextMenu)
        self._tracks.customContextMenuRequested.connect(self._on_track_context_menu)
        right_box.addWidget(self._tracks, 1)
        # 五颗曲目按钮必须同一条水平线：排序四颗在左、从歌单移除靠右。
        # 英文四颗排序按钮用短词（Up / Down / Top / Bottom，完整说明放 tooltip），
        # 这样和 Remove from Favorites 同排也不会把右栏顶宽。
        track_buttons = QHBoxLayout()
        track_buttons.setSpacing(4)
        self.btn_up = QPushButton(tr("上移"))
        self.btn_up.setToolTip(tr("把选中的歌曲上移一行"))
        self.btn_up.clicked.connect(lambda: self._move_selected_relative(-1))
        self.btn_down = QPushButton(tr("下移"))
        self.btn_down.setToolTip(tr("把选中的歌曲下移一行"))
        self.btn_down.clicked.connect(lambda: self._move_selected_relative(1))
        self.btn_top = QPushButton(tr("置顶"))
        self.btn_top.setToolTip(tr("把选中的歌曲移到最前面"))
        self.btn_top.clicked.connect(lambda: self._move_selected_edge(True))
        self.btn_bottom = QPushButton(tr("置底"))
        self.btn_bottom.setToolTip(tr("把选中的歌曲移到最后面"))
        self.btn_bottom.clicked.connect(lambda: self._move_selected_edge(False))
        for btn in (self.btn_up, self.btn_down, self.btn_top, self.btn_bottom):
            btn.setMinimumWidth(btn.sizeHint().width())
            track_buttons.addWidget(btn)
        track_buttons.addStretch(1)
        self.btn_remove = QPushButton(tr("从歌单移除"))
        self.btn_remove.clicked.connect(self._on_remove_track)
        self.btn_remove.setMinimumWidth(self.btn_remove.sizeHint().width())
        track_buttons.addWidget(self.btn_remove)
        right_box.addLayout(track_buttons)
        body.addWidget(right, 5)
        root.addLayout(body, 1)

        hint = QLabel(tr("上方左右两个列表里的任何修改，点右下角的「保存」才会生效；歌单里的歌曲和硬盘上的文件互不影响。"))
        hint.setObjectName("timeLabel")
        hint.setWordWrap(True)
        root.addWidget(hint)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        self.btn_cancel = QPushButton(tr("取消"))
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_save = QPushButton(tr("保存"))
        self.btn_save.setObjectName("accent")
        self.btn_save.setDefault(True)
        self.btn_save.clicked.connect(self.accept)
        for btn in (self.btn_cancel, self.btn_save):
            btn.setMinimumWidth(btn.sizeHint().width())
            bottom.addWidget(btn)
        root.addLayout(bottom)

        self._refresh_playlists()

    # ------------------------------------------------------------ 对外（测试 / 主窗口）
    def playlists(self) -> list[dict]:
        return self._store.playlists()

    def favorites(self) -> list[str]:
        """维护窗口里的歌曲收藏副本（没传 favorites 时返回空列表）。"""
        return list(self._favorites or [])

    def favorites_changed(self) -> bool:
        return list(self._favorites or []) != self._initial_favorites

    def current_id(self) -> str:
        item = self._playlists.currentItem()
        value = item.data(Qt.UserRole) if item is not None else ""
        return str(value or "")

    def _selected_playlist_rows(self) -> list[int]:
        """左栏当前选中的行号（升序）；没有显式选择时退回当前行。"""
        rows = sorted({
            self._playlists.row(item)
            for item in self._playlists.selectedItems()
            if self._playlists.row(item) >= 0
        })
        if rows:
            return rows
        row = self._playlists.currentRow()
        return [row] if 0 <= row < self._playlists.count() else []

    def selected_ids(self) -> list[str]:
        """左栏选中的歌单 id（按列表顺序）；可同时包含 `FAVORITES_ID`。"""
        ids: list[str] = []
        for row in self._selected_playlist_rows():
            item = self._playlists.item(row)
            if item is None:
                continue
            pid = str(item.data(Qt.UserRole) or "")
            if pid:
                ids.append(pid)
        return ids

    def _select_playlist_rows(self, rows, current_row: int | None = None) -> None:
        count = self._playlists.count()
        valid = sorted({int(r) for r in rows if 0 <= int(r) < count})
        self._loading = True
        self._playlists.clearSelection()
        for row in valid:
            self._playlists.item(row).setSelected(True)
        target = -1
        if current_row in valid:
            target = int(current_row)
        elif valid:
            target = valid[0]
        if target >= 0:
            self._playlists.setCurrentItem(
                self._playlists.item(target), QItemSelectionModel.NoUpdate
            )
        self._loading = False
        self._on_playlist_changed()

    def select_playlists(self, ids) -> None:
        """按 id 选中左栏条目（测试 / 右键菜单用）；当前项落在第一个选中的 id 上。"""
        wanted = [str(x) for x in (ids or [])]
        rows: list[int] = []
        current_row = -1
        for i in range(self._playlists.count()):
            item = self._playlists.item(i)
            pid = str(item.data(Qt.UserRole) or "") if item is not None else ""
            if pid in wanted:
                rows.append(i)
                if current_row < 0 and pid == wanted[0]:
                    current_row = i
        if current_row < 0 and rows:
            current_row = rows[0]
        self._select_playlist_rows(rows, current_row=current_row)

    def _is_favorites(self, pid: str | None = None) -> bool:
        return (self.current_id() if pid is None else pid) == FAVORITES_ID

    def _tracks_for(self, pid: str) -> list[str]:
        if self._is_favorites(pid):
            return list(self._favorites or [])
        return self._store.tracks(pid)

    def _set_tracks_for(self, pid: str, paths) -> None:
        if self._is_favorites(pid):
            self._favorites = up.clean_tracks(list(paths or []))
            return
        self._store.replace_tracks(pid, paths)

    def _favorites_label(self) -> str:
        return trf("我的收藏（{count} 首）", count=len(self._favorites or []))

    # ------------------------------------------------------------ 左侧歌单
    def _refresh_playlists(self, select_id: str = "", select_row: int = -1) -> None:
        previous_row = self._playlists.currentRow()
        self._loading = True
        self._playlists.clear()
        target_row = -1
        row = 0
        if self._favorites is not None:
            entry = QListWidgetItem(self._favorites_label())
            entry.setData(Qt.UserRole, FAVORITES_ID)
            self._playlists.addItem(entry)
            if FAVORITES_ID == select_id:
                target_row = 0
            row = 1
        for item in self._store.playlists():
            label = trf("{name}（{count} 首）", name=item["name"], count=len(item["tracks"]))
            entry = QListWidgetItem(label)
            entry.setData(Qt.UserRole, item["id"])
            self._playlists.addItem(entry)
            if item["id"] == select_id:
                target_row = row
            row += 1
        self._loading = False
        if self._playlists.count():
            if target_row < 0 and select_row >= 0:
                target_row = min(max(int(select_row), 0), self._playlists.count() - 1)
            if target_row < 0:
                target_row = min(max(previous_row, 0), self._playlists.count() - 1)
            self._playlists.setCurrentRow(target_row)
        self._refresh_tracks()

    def _on_playlist_changed(self, _row: int = -1) -> None:
        if self._loading:
            return
        self._update_playlist_buttons()
        self._refresh_tracks()

    def _on_playlist_selection_changed(self) -> None:
        if self._loading:
            return
        self._update_playlist_buttons()

    def create_playlist(self, name: str) -> str:
        """新建（不弹框，供测试 / 对话框内部用），返回错误码；成功时自动选中新歌单。"""
        item, code = self._store.create(name)
        if code == up.NAME_OK and item is not None:
            self._refresh_playlists(item["id"])
        return code

    def rename_current(self, name: str) -> str:
        pid = self.current_id()
        if not pid:
            return up.ERR_NOT_FOUND
        code = self._store.rename(pid, name)
        if code == up.NAME_OK:
            self._refresh_playlists(pid)
        return code

    def _delete_confirm_text(self, ids: list[str], deletable: list[str]) -> str:
        names = [self._store.name(pid) for pid in deletable]
        has_favorites = FAVORITES_ID in ids
        if len(deletable) == 1:
            name = names[0] if names else ""
            if has_favorites:
                return trf(
                    "删除歌单「{name}」？「我的收藏」不会被删除；歌单里的歌曲和硬盘上的文件都不会被删除。",
                    name=name,
                )
            return trf("删除歌单「{name}」？歌单里的歌曲和硬盘上的文件都不会被删除。", name=name)
        count = len(deletable)
        if has_favorites:
            return trf(
                "删除所选 {count} 张歌单？「我的收藏」不会被删除；歌单里的歌曲和硬盘上的文件都不会被删除。",
                count=count,
            )
        return trf(
            "删除所选 {count} 张歌单？歌单里的歌曲和硬盘上的文件都不会被删除。",
            count=count,
        )

    def delete_selected(self, confirm: bool = True, ids=None) -> bool:
        """删除选中的自建歌单（可含「我的收藏」——它本身永远跳过），返回是否删除了至少一张。"""
        chosen = self.selected_ids() if ids is None else [str(x) for x in (ids or [])]
        deletable = [
            pid for pid in chosen
            if pid and pid != FAVORITES_ID and self._store.exists(pid)
        ]
        if not deletable:
            return False
        if confirm and not headless():
            answer = QMessageBox.question(
                self,
                tr("删除歌单"),
                self._delete_confirm_text(chosen, deletable),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return False
        row_by_id: dict[str, int] = {}
        for i in range(self._playlists.count()):
            item = self._playlists.item(i)
            pid = str(item.data(Qt.UserRole) or "") if item is not None else ""
            if pid:
                row_by_id[pid] = i
        target_row = min((row_by_id.get(pid, 0) for pid in deletable), default=0)
        for pid in deletable:
            self._store.delete(pid)
        remaining = self._playlists.count() - len(deletable)
        self._refresh_playlists(select_row=target_row if remaining > 0 else -1)
        return True

    def delete_current(self, confirm: bool = True) -> bool:
        """兼容旧调用：删除左栏当前选中的自建歌单（多选时一起删，收藏跳过）。"""
        return self.delete_selected(confirm=confirm)

    def _on_new(self) -> None:
        if headless():
            return
        dlg = PlaylistNameDialog(
            self,
            title=tr("新建歌单"),
            validate=lambda value: up.validate_name(value, self._store.names()),
        )
        if dlg.exec() == QDialog.Accepted:
            self.create_playlist(dlg.name())

    def _on_rename(self) -> None:
        pid = self.current_id()
        if not pid or headless():
            return
        taken = [n for n in self._store.names() if n != self._store.name(pid)]
        dlg = PlaylistNameDialog(
            self,
            title=tr("重命名歌单"),
            initial=self._store.name(pid),
            validate=lambda value: up.validate_name(value, taken),
        )
        if dlg.exec() == QDialog.Accepted:
            self.rename_current(dlg.name())

    def _on_delete(self) -> None:
        self.delete_selected(confirm=True)

    def playlist_context_menu(self, ids=None) -> QMenu:  # noqa: ANN001
        """左栏右键菜单：只在多选（≥2 项）时出现；删除还要求至少两张可删歌单。

        「我的收藏」不计入可删对象：只选收藏、或收藏 + 一张歌单时，菜单里没有删除项；
        只选中一项时整个右键菜单为空（导出 / 删除都在按钮上做）。
        """
        chosen = self.selected_ids() if ids is None else [str(x) for x in (ids or [])]
        menu = QMenu(self)
        menu.setProperty("ids", chosen)
        if len(chosen) < 2:
            return menu
        items = self.export_items(chosen)
        deletable = [
            pid for pid in chosen
            if pid and pid != FAVORITES_ID and self._store.exists(pid)
        ]
        if any(paths for paths, _label, _stem in items):
            act = menu.addAction(tr("导出所选…"))
            act.triggered.connect(
                lambda _checked=False, picked_ids=list(chosen): self._on_export(picked_ids)
            )
        # 批量删除至少要有两张自建歌单：收藏 + 一张歌单等于只选中了一张可删对象，不给删除。
        if len(deletable) >= 2:
            label = trf("删除所选 {count} 张歌单…", count=len(deletable))
            act = menu.addAction(label)
            act.triggered.connect(
                lambda _checked=False, picked_ids=list(chosen):
                    self.delete_selected(confirm=True, ids=picked_ids)
            )
        return menu

    def _on_playlist_context_menu(self, pos) -> None:  # noqa: ANN001
        if headless():
            return
        item = self._playlists.itemAt(pos)
        if item is None:
            return
        row = self._playlists.row(item)
        rows = self._selected_playlist_rows()
        if row not in rows:
            self._select_playlist_rows([row])
        menu = self.playlist_context_menu()
        if menu.actions():
            menu.exec(self._playlists.viewport().mapToGlobal(pos))
        menu.deleteLater()

    # ------------------------------------------------------------ 右侧曲目
    def _refresh_tracks(self, select_row: int = 0, select_rows=None) -> None:
        self._tracks.clear()
        pid = self.current_id()
        self._update_playlist_buttons()
        if not pid:
            self._tracks_title.setText(tr("歌单里的歌曲（可拖动排序）"))
            self._update_track_buttons()
            return
        self._tracks_title.setText(
            tr("我的收藏里的歌曲（可拖动排序）")
            if self._is_favorites(pid)
            else tr("歌单里的歌曲（可拖动排序）")
        )
        for path in self._tracks_for(pid):
            label = self._titles.get(path_key(path)) or os.path.basename(path) or path
            if not os.path.isfile(path):
                label = trf("{name}（文件不存在）", name=label)
            entry = QListWidgetItem(label)
            entry.setData(Qt.UserRole, path)
            entry.setToolTip(path)
            self._tracks.addItem(entry)
        if self._tracks.count():
            if select_rows:
                self._select_rows(select_rows)
            else:
                row = max(0, min(int(select_row), self._tracks.count() - 1))
                self._tracks.setCurrentRow(row)
        self._update_track_buttons()

    def _selected_rows(self) -> list[int]:
        """当前选中的行号（升序）；控件没有显式选择时退回当前行。"""
        rows = sorted({
            self._tracks.row(item)
            for item in self._tracks.selectedItems()
            if self._tracks.row(item) >= 0
        })
        if rows:
            return rows
        row = self._tracks.currentRow()
        return [row] if 0 <= row < self._tracks.count() else []

    def _select_rows(self, rows) -> None:
        count = self._tracks.count()
        valid = sorted({int(r) for r in rows if 0 <= int(r) < count})
        if not valid:
            self._tracks.clearSelection()
            self._update_track_buttons()
            return
        self._tracks.clearSelection()
        for row in valid:
            self._tracks.item(row).setSelected(True)
        # 让「当前行」落在第一个选中项上，但不把多选清掉。
        self._tracks.setCurrentItem(
            self._tracks.item(valid[0]), QItemSelectionModel.NoUpdate
        )
        self._update_track_buttons()

    def _update_playlist_buttons(self) -> None:
        """左栏可多选：重命名只在单选自建歌单时可用；删除至少含一张自建歌单时可用（收藏跳过）。"""
        selected = self.selected_ids()
        current = self.current_id()
        favorites_current = self._is_favorites(current)
        self.btn_rename.setEnabled(
            len(selected) == 1 and bool(current) and not favorites_current
        )
        deletable = [
            pid for pid in selected
            if pid and pid != FAVORITES_ID and self._store.exists(pid)
        ]
        self.btn_delete.setEnabled(bool(deletable))
        if hasattr(self, "btn_export"):
            self.btn_export.setEnabled(any(paths for paths, _label, _stem in self.export_items()))
        self.btn_remove.setText(tr("从收藏移除") if favorites_current else tr("从歌单移除"))
        # 两句话长短不同（Remove from Favorites 比 Remove from playlist 宽），换字后重新锁最小宽度。
        self.btn_remove.setMinimumWidth(self.btn_remove.sizeHint().width())

    def _update_track_buttons(self) -> None:
        has_selection = bool(self._selected_rows()) and self._tracks.count() > 0
        for btn in (self.btn_up, self.btn_down, self.btn_top, self.btn_bottom, self.btn_remove):
            btn.setEnabled(has_selection)
        if hasattr(self, "btn_export"):
            self.btn_export.setEnabled(any(paths for paths, _label, _stem in self.export_items()))

    def visible_tracks(self) -> list[str]:
        """右侧列表此刻看到的顺序（含尚未保存的拖拽 / 增删，导出用它）。"""
        return [
            str(self._tracks.item(i).data(Qt.UserRole) or "")
            for i in range(self._tracks.count())
            if self._tracks.item(i) is not None
        ]

    def export_default_name(self, pid: str | None = None) -> str:
        pid = self.current_id() if pid is None else pid
        if self._is_favorites(pid):
            return tr("Symmix 收藏")
        return self._store.name(pid) or tr("播放列表")

    def _export_item_for(self, pid: str):
        """一张歌单的导出数据：(paths, 显示名, 默认文件名主干)。当前显示的那张用右侧 WYSIWYG 顺序。"""
        if pid == self.current_id():
            raw_paths = self.visible_tracks()
        else:
            raw_paths = self._tracks_for(pid)
        paths = [str(p) for p in raw_paths if str(p or "").strip()]
        if pid == FAVORITES_ID:
            label = tr("Symmix 收藏")
            return paths, label, label
        name = self._store.name(pid) or tr("播放列表")
        return paths, name, f"Symmix {_safe_export_stem(name)}"

    def export_items(self, ids=None):
        """选中歌单的导出数据；`ids` 省略时用左栏当前选中集合。"""
        chosen = self.selected_ids() if ids is None else [str(x) for x in (ids or [])]
        items = []
        for pid in chosen:
            if not pid:
                continue
            if pid != FAVORITES_ID and not self._store.exists(pid):
                continue
            if pid == FAVORITES_ID and self._favorites is None:
                continue
            items.append(self._export_item_for(pid))
        return items

    def _write_many_m3u_fallback(self, items, folder: str) -> None:
        """没接主窗口回调时（独立弹窗 / 测试）的多选导出：每张歌单各写一个 .m3u。"""
        from .. import favorites as fav_store

        used: set[str] = set()
        for paths, _label, stem in items:
            values = [p for p in paths if p]
            if not values:
                continue
            base = str(stem or "").strip() or tr("播放列表")
            candidate = base
            n = 2
            while candidate.casefold() in used:
                candidate = f"{base} ({n})"
                n += 1
            used.add(candidate.casefold())
            target = os.path.join(folder, candidate + fav_store.M3U_SUFFIX)
            entries = [(p, self._titles.get(path_key(p), ""), 0.0) for p in values]
            fav_store.write_m3u(target, entries)

    def _on_export(self, ids=None) -> None:
        if isinstance(ids, bool):      # QPushButton.clicked 的 checked 参数不是歌单 id
            ids = None
        items = self.export_items(ids)
        if not any(paths for paths, _label, _stem in items):
            return
        if len(items) == 1:
            paths, name, _stem = items[0]
            if not paths:
                return
            if self._export_callback is not None:
                self._export_callback(paths, name)
                return
            if headless():
                return
            # 没接主窗口回调时（独立弹窗 / 测试）也走同一条导出逻辑，仅写文件不改记录。
            from PySide6.QtWidgets import QFileDialog
            from .. import favorites as fav_store

            filter_m3u = tr("M3U 播放清单（Windows 媒体播放器）(*.m3u)")
            filter_m3u8 = tr("M3U8 播放清单（UTF-8 无 BOM，VLC / foobar2000 / iTunes）(*.m3u8)")
            path, chosen = QFileDialog.getSaveFileName(
                self, tr("导出播放列表"), os.path.join(os.path.expanduser("~"), f"{name}.m3u"),
                filter_m3u + ";;" + filter_m3u8, filter_m3u,
            )
            if not path:
                return
            suffix = fav_store.M3U8_SUFFIX if fav_store.M3U8_SUFFIX in chosen.lower() else ""
            path = fav_store.with_playlist_suffix(path, suffix or fav_store.M3U_SUFFIX)
            titles = self._titles
            entries = [
                (p, titles.get(path_key(p), ""), 0.0) for p in paths
            ]
            fav_store.write_m3u(path, entries)
            return
        if self._export_many_callback is not None:
            self._export_many_callback(items)
            return
        if headless():
            return
        from PySide6.QtWidgets import QFileDialog

        folder = QFileDialog.getExistingDirectory(self, tr("选择导出目录"))
        if folder:
            self._write_many_m3u_fallback(items, folder)

    def _update_playlist_count(self, pid: str) -> None:
        """左侧歌单名后面的「N 首」跟着变（不改变当前选中的歌单）。"""
        self._loading = True
        for i in range(self._playlists.count()):
            entry = self._playlists.item(i)
            if str(entry.data(Qt.UserRole) or "") == pid:
                if self._is_favorites(pid):
                    entry.setText(self._favorites_label())
                else:
                    name = self._store.name(pid)
                    entry.setText(
                        trf("{name}（{count} 首）", name=name,
                            count=len(self._store.tracks(pid)))
                    )
                break
        self._loading = False

    # ------------------------------------------------------------ 收藏（右键 / 批量移除）
    def _favorite_keys(self) -> set[str]:
        return {path_key(p) for p in (self._favorites or [])}

    def is_favorite(self, path: str) -> bool:
        return path_key(path) in self._favorite_keys()

    def add_to_favorites(self, paths) -> int:
        """把路径加入窗口内的收藏副本（不落盘），返回新增条数。"""
        if self._favorites is None:
            return 0
        keys = self._favorite_keys()
        added = 0
        for raw in paths or []:
            path = str(raw or "")
            key = path_key(path)
            if not key or key in keys:
                continue
            self._favorites.append(path)
            keys.add(key)
            added += 1
        if added:
            self._after_favorites_changed()
        return added

    def remove_from_favorites(self, paths) -> int:
        """从窗口内的收藏副本移除（硬盘文件不动），返回移除条数。"""
        if self._favorites is None:
            return 0
        keys = {path_key(p) for p in (paths or [])}
        keys.discard("")
        before = len(self._favorites)
        self._favorites = [p for p in self._favorites if path_key(p) not in keys]
        removed = before - len(self._favorites)
        if removed:
            self._after_favorites_changed()
        return removed

    def _after_favorites_changed(self) -> None:
        self._loading = True
        for i in range(self._playlists.count()):
            entry = self._playlists.item(i)
            if str(entry.data(Qt.UserRole) or "") == FAVORITES_ID:
                entry.setText(self._favorites_label())
                break
        self._loading = False
        if self._is_favorites():
            rows = self._selected_rows()
            self._refresh_tracks(select_rows=rows[-1:] if rows else None)
        else:
            self._update_playlist_buttons()

    def add_selected_to_favorites(self) -> int:
        pid = self.current_id()
        if not pid or self._is_favorites(pid):
            return 0
        values = self._tracks_for(pid)
        return self.add_to_favorites([values[i] for i in self._selected_rows() if 0 <= i < len(values)])

    def remove_selected_from_favorites(self) -> int:
        pid = self.current_id()
        values = self._tracks_for(pid) if pid else []
        return self.remove_from_favorites(
            [values[i] for i in self._selected_rows() if 0 <= i < len(values)]
        )

    def track_context_menu(self, rows=None) -> QMenu:  # noqa: ANN001
        """右侧曲目右键菜单：添加到收藏 / 取消收藏（+ 从歌单移除）。"""
        pid = self.current_id()
        values = self._tracks_for(pid) if pid else []
        picked = self._selected_rows() if rows is None else sorted({
            int(r) for r in rows if 0 <= int(r) < len(values)
        })
        paths = [values[i] for i in picked]
        menu = QMenu(self)
        menu.setProperty("rows", picked)
        if self._favorites is not None and paths:
            all_fav = all(self.is_favorite(p) for p in paths)
            if all_fav:
                act = menu.addAction(tr("取消收藏"))
                act.triggered.connect(
                    lambda _checked=False, picked_paths=list(paths):
                        self.remove_from_favorites(picked_paths)
                )
            else:
                act = menu.addAction(tr("添加到收藏"))
                act.triggered.connect(
                    lambda _checked=False, picked_paths=list(paths):
                        self.add_to_favorites(picked_paths)
                )
            menu.addSeparator()
        if pid and paths:
            label = tr("从收藏移除") if self._is_favorites(pid) else tr("从歌单移除")
            act = menu.addAction(label)
            act.triggered.connect(
                lambda _checked=False, picked_rows=list(picked):
                    self._remove_rows(picked_rows)
            )
        return menu

    def _on_track_context_menu(self, pos) -> None:  # noqa: ANN001
        if headless():
            return
        item = self._tracks.itemAt(pos)
        rows = self._selected_rows()
        if item is not None:
            row = self._tracks.row(item)
            if row not in rows:
                rows = [row]
        else:
            rows = []
        menu = self.track_context_menu(rows)
        if menu.actions():
            menu.exec(self._tracks.viewport().mapToGlobal(pos))
        menu.deleteLater()

    def set_favorite_paths(self, paths) -> None:
        """测试 / 外部直接替换收藏副本（按传入顺序）。"""
        if self._favorites is None:
            return
        self._favorites = up.clean_tracks(list(paths or []))
        self._after_favorites_changed()

    def _on_rows_moved(self, *_args) -> None:  # noqa: ANN002 - Qt rowsMoved 的可变参数
        """拖动排序之后把当前顺序写回内存副本（点「保存」才落盘）。"""
        pid = self.current_id()
        if not pid:
            return
        paths = [
            self._tracks.item(i).data(Qt.UserRole)
            for i in range(self._tracks.count())
        ]
        self._set_tracks_for(pid, [str(p) for p in paths if p])
        if self._is_favorites(pid):
            self._update_playlist_count(pid)
        # 多选拖动时不要用 setCurrentRow 把整批选择清掉；单选才沿用原来的定位。
        if len(self._tracks.selectedItems()) <= 1:
            dest = _args[-1] if _args and isinstance(_args[-1], int) else -1
            if 0 <= dest < self._tracks.count():
                self._tracks.setCurrentRow(dest)
        self._update_track_buttons()

    def move_current_track(self, new_index: int) -> bool:
        """把当前选中的曲目移到 `new_index`（越界夹到首尾），返回是否移动了。"""
        pid = self.current_id()
        row = self._tracks.currentRow()
        count = self._tracks.count()
        if not pid or not (0 <= row < count):
            return False
        new_index = max(0, min(int(new_index), count - 1))
        values = self._tracks_for(pid)
        if not (0 <= row < len(values)):
            return False
        if row != new_index:
            value = values.pop(row)
            values.insert(new_index, value)
            self._set_tracks_for(pid, values)
        self._refresh_tracks(new_index)
        return True

    def _apply_reordered(self, pid: str, tracks: list[str], selected_rows) -> None:
        self._set_tracks_for(pid, tracks)
        self._update_playlist_count(pid)
        self._refresh_tracks(select_rows=selected_rows)

    def _move_selected_relative(self, delta: int) -> bool:
        """多选上移 / 下移：每个选中项各挪一格，相对次序不变。"""
        pid = self.current_id()
        rows = self._selected_rows()
        tracks = self._tracks_for(pid) if pid else []
        n = len(tracks)
        if not pid or not rows or n == 0:
            return False
        if delta < 0:
            targets: list[int] = []
            prev = -1
            for idx in rows:
                target = max(0, idx - 1, prev + 1)
                targets.append(target)
                prev = target
        else:
            targets_rev: list[int] = []
            prev = n
            for idx in reversed(rows):
                target = min(n - 1, idx + 1, prev - 1)
                targets_rev.append(target)
                prev = target
            targets = list(reversed(targets_rev))
        if targets == rows:
            return False
        selected_set = set(rows)
        selected_values = [tracks[i] for i in rows]
        others = [value for i, value in enumerate(tracks) if i not in selected_set]
        new_tracks: list[str] = [""] * n
        for pos, value in zip(targets, selected_values):
            new_tracks[pos] = value
        fill = iter(others)
        for i in range(n):
            if not new_tracks[i]:
                new_tracks[i] = next(fill)
        self._apply_reordered(pid, new_tracks, targets)
        return True

    def _move_selected_edge(self, to_top: bool) -> bool:
        """多选置顶 / 置底：选中项按原顺序整体摆到最前 / 最后。"""
        pid = self.current_id()
        rows = self._selected_rows()
        tracks = self._tracks_for(pid) if pid else []
        n = len(tracks)
        if not pid or not rows or n == 0:
            return False
        selected_set = set(rows)
        selected_values = [tracks[i] for i in rows]
        others = [value for i, value in enumerate(tracks) if i not in selected_set]
        if to_top:
            new_tracks = selected_values + others
            new_rows = list(range(len(selected_values)))
        else:
            new_tracks = others + selected_values
            start = n - len(selected_values)
            new_rows = list(range(start, n))
        if new_rows == rows:
            return False
        self._apply_reordered(pid, new_tracks, new_rows)
        return True

    def _move_relative(self, delta: int) -> None:
        self._move_selected_relative(delta)

    def _move_to_edge(self, where: int) -> None:
        self._move_selected_edge(where == 0)

    def _remove_rows(self, rows: list[int]) -> bool:
        pid = self.current_id()
        tracks = self._tracks_for(pid) if pid else []
        valid = sorted({int(r) for r in rows if 0 <= int(r) < len(tracks)})
        if not pid or not valid:
            return False
        drop = set(valid)
        new_tracks = [value for i, value in enumerate(tracks) if i not in drop]
        if len(new_tracks) == len(tracks):
            return False
        self._set_tracks_for(pid, new_tracks)
        if new_tracks:
            self._refresh_tracks(select_rows=[min(valid[0], len(new_tracks) - 1)])
        else:
            self._refresh_tracks()
        self._update_playlist_count(pid)
        return True

    def remove_current_track(self) -> bool:
        """从当前歌单移除选中的那一首（硬盘上的文件不动），返回是否真的移除了。"""
        row = self._tracks.currentRow()
        if row < 0:
            return False
        return self._remove_rows([row])

    def remove_selected_tracks(self) -> bool:
        """从当前歌单移除所有选中的曲目（硬盘上的文件不动），返回是否真的移除了。"""
        return self._remove_rows(self._selected_rows())

    def _on_remove_track(self) -> None:
        self.remove_selected_tracks()
