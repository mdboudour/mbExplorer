#!/usr/bin/env python3
import sys
import os
import shutil
import subprocess
import time
import json
from pathlib import Path
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QFileDialog, QTreeWidget, QTreeWidgetItem,
    QMessageBox, QLabel, QSpinBox, QSplitter, QTabWidget,
    QMenu, QAction, QFrame, QInputDialog, QSplashScreen
)
from PyQt5.QtGui import (
    QIcon, QBrush, QColor, QFont, QDrag, QPixmap,
    QPainter, QLinearGradient
)
from PyQt5.QtCore import (
    Qt, QThread, pyqtSignal, QObject, QSize, QPoint, QMimeData, QTimer, QRectF
)

# ---------------- HELPER: resource_path (for PyInstaller) ----------------
def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and PyInstaller """
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# ---------------- MODERN SPLASH SCREEN ----------------
class ModernSplashScreen(QSplashScreen):
    def __init__(self):
        pixmap = QPixmap(500, 300)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        
        # Background gradient
        gradient = QLinearGradient(0, 0, 0, 300)
        gradient.setColorAt(0, QColor("#1e3c72"))
        gradient.setColorAt(1, QColor("#2a5298"))
        painter.setBrush(gradient)
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(0, 0, 500, 300, 15, 15)
        
        # Logo
        logo_path = resource_path("morroco.png")
        logo = QPixmap(logo_path)
        if not logo.isNull():
            logo = logo.scaledToHeight(120, Qt.SmoothTransformation)
            painter.drawPixmap(30, 90, logo)
        
        # Title
        painter.setPen(Qt.white)
        painter.setFont(QFont("Segoe UI", 24, QFont.Bold))
        painter.drawText(QRectF(160, 60, 320, 50), Qt.AlignCenter, "Explorer Pro")
        
        # Subtitle
        painter.setFont(QFont("Segoe UI", 12))
        painter.drawText(QRectF(160, 130, 320, 30), Qt.AlignCenter, "Mohamed Boudour, Eng, MA")
        painter.end()
        super().__init__(pixmap)

# ---------------- CORE CLASSES ----------------
class TreeBuilder(QObject):
    item_found = pyqtSignal(str, str, bool)
    finished = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, root_path: str, max_depth: int):
        super().__init__()
        self.root_path = Path(root_path).resolve()
        self.max_depth = max_depth
        self._stop_requested = False

    def request_stop(self): 
        self._stop_requested = True

    def build(self):
        try:
            self._recurse(self.root_path, str(self.root_path), 1)
            self.finished.emit()
        except Exception as e: 
            self.error.emit(str(e))

    def _recurse(self, path, parent_path, depth):
        if self._stop_requested or depth > self.max_depth: 
            return
        try:
            entries = sorted(path.iterdir(), key=lambda p: p.name.lower())
            for entry in entries:
                is_dir = entry.is_dir()
                self.item_found.emit(parent_path, str(entry), is_dir)
                if is_dir:
                    self._recurse(entry, str(entry), depth + 1)
        except:
            pass

class ZoomableTreeWidget(QTreeWidget):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setContextMenuPolicy(Qt.CustomContextMenu)

class TreeContainer(QFrame):
    def __init__(self, tree, path, main_win, remove_callback, color=None):
        super().__init__()
        self.tree = tree
        self.path = path
        self.main_win = main_win
        self.remove_callback = remove_callback
        self.color = color
        self.setFrameStyle(QFrame.StyledPanel | QFrame.Plain)
        self.setAcceptDrops(True)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.header = QWidget()
        self.header.setFixedHeight(28)
        header_bg = color.darker(120).name() if color else "#dcdcdc"
        self.header.setStyleSheet(f"background-color: {header_bg}; border-bottom: 1px solid #aaa;")
        
        h_layout = QHBoxLayout(self.header)
        h_layout.setContentsMargins(5, 0, 5, 0)
        
        self.title_lbl = QLabel(Path(path).name if path else "Root")
        self.title_lbl.setStyleSheet("font-weight: bold; font-size: 11px; color: white;" if color else "font-weight: bold;")
        h_layout.addWidget(self.title_lbl)
        h_layout.addStretch()
        
        close_btn = QPushButton("✖")
        close_btn.setFixedSize(20, 20)
        close_btn.setStyleSheet("QPushButton{border:none; color: white;} QPushButton:hover{background-color: red;}")
        close_btn.clicked.connect(lambda: self.remove_callback(self))
        h_layout.addWidget(close_btn)
        
        layout.addWidget(self.header)
        layout.addWidget(self.tree)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.header.underMouse():
            drag = QDrag(self)
            mime = QMimeData()
            mime.setText("MOVE_TREE")
            drag.setMimeData(mime)
            pixmap = self.grab().scaled(150, 100, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            drag.setPixmap(pixmap)
            self.setWindowOpacity(0.6)
            drag.exec_(Qt.MoveAction)
            self.setWindowOpacity(1.0)

    def dragEnterEvent(self, event):
        if event.mimeData().text() == "MOVE_TREE":
            event.acceptProposedAction()

    def dropEvent(self, event):
        source = event.source()
        if source == self: 
            return
        w, h = self.width(), self.height()
        pos = event.pos()
        if pos.x() < w * 0.15: 
            self.main_win.move_tree(source, self, "left")
        elif pos.x() > w * 0.85: 
            self.main_win.move_tree(source, self, "right")
        elif pos.y() < h * 0.5: 
            self.main_win.move_tree(source, self, "above")
        else: 
            self.main_win.move_tree(source, self, "below")
        event.acceptProposedAction()


        self.favorites_file = Path.home() / ".sandwich_explorer" / "favorites.json"
        self.favorites_file.parent.mkdir(exist_ok=True)
        self.favorites = self.load_favorites()

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)

        top_bar = QHBoxLayout()
        self.btn_root = QPushButton("Open Root Folder")
        self.btn_root.clicked.connect(self.choose_root)
        top_bar.addWidget(self.btn_root)
        
        self.btn_new_tab = QPushButton("New TAB")
        self.btn_new_tab.clicked.connect(lambda: self.add_new_explorer_tab())
        top_bar.addWidget(self.btn_new_tab)

        top_bar.addSpacing(20)
        
        self.btn_save = QPushButton("SAVE SESSION")
        self.btn_save.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold;")
        self.btn_save.clicked.connect(self.save_session)
        top_bar.addWidget(self.btn_save)

        self.btn_open = QPushButton("OPEN SESSION")
        self.btn_open.setStyleSheet("background-color: #2196F3; color: white; font-weight: bold;")
        self.btn_open.clicked.connect(self.load_session)
        top_bar.addWidget(self.btn_open)

        top_bar.addStretch()

        self.depth_spin = QSpinBox()
        self.depth_spin.setRange(1, 10)
        self.depth_spin.setValue(1)
        top_bar.addWidget(QLabel("Scan Depth:"))
        top_bar.addWidget(self.depth_spin)
        
        main_layout.addLayout(top_bar)

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        main_layout.addWidget(self.tabs)

        self._containers = []
        self._load_icons()
        self.add_new_explorer_tab()

    def load_favorites(self):
        if self.favorites_file.exists():
            try:
                with open(self.favorites_file, 'r') as f:
                    paths = json.load(f)
                    return [p for p in paths if Path(p).exists()]
            except:
                return []
        return []

    def save_favorites(self):
        self.favorites = [p for p in self.favorites if Path(p).exists()]
        with open(self.favorites_file, 'w') as f:
            json.dump(self.favorites, f, indent=2)

    def add_to_favorites(self, path):
        path = str(Path(path).resolve())
        if path not in self.favorites:
            self.favorites.append(path)
            self.save_favorites()
            self.refresh_favorites_panel()

    def remove_from_favorites(self, path):
        if path in self.favorites:
            self.favorites.remove(path)
            self.save_favorites()
            self.refresh_favorites_panel()

    def refresh_favorites_panel(self):
        for entry in self._containers[:]:
            container = entry["container"]
            if getattr(container, 'is_favorites', False):
                container.tree.clear()
                self._populate_favorites_tree(container.tree)

    def _populate_favorites_tree(self, tree):
        for path_str in self.favorites:
            p = Path(path_str)
            if not p.exists():
                continue
            name = p.name
            file_type = "Folder" if p.is_dir() else p.suffix.upper() or "File"
            try:
                mtime = p.stat().st_mtime
                date_str = time.strftime('%Y-%m-%d %H:%M', time.localtime(mtime))
            except:
                date_str = "---"
            itm = QTreeWidgetItem([name, file_type, date_str])
            itm.setIcon(0, self.icon_folder if p.is_dir() else self.icon_file)
            itm.setData(0, Qt.UserRole, str(p))
            tree.addTopLevelItem(itm)
        tree.sortByColumn(0, Qt.AscendingOrder)

    def create_favorites_container(self):
        tree = ZoomableTreeWidget()
        tree.setColumnCount(3)
        tree.setHeaderLabels(["Name", "Type", "Date Modified"])
        tree.setSortingEnabled(True)
        tree.header().resizeSection(0, 200)
        tree.setStyleSheet("QTreeWidget { background-color: #FFF8E1; border: 1px solid #FFD54F; }")
        tree.itemDoubleClicked.connect(self.on_double_click)
        tree.customContextMenuRequested.connect(self.show_favorites_context_menu)

        container = TreeContainer(tree, "Favorites", self, lambda x: None, QColor("#FFD54F"))
        container.is_favorites = True
        container.title_lbl.setText("★ Favorites")
        for btn in container.header.findChildren(QPushButton):
            btn.hide()

        self._populate_favorites_tree(tree)
        return container

    def show_favorites_context_menu(self, pos):
        tree = self.sender()
        item = tree.itemAt(pos)
        if not item:
            return
        path = item.data(0, Qt.UserRole)
        if not path:
            return

        menu = QMenu()
        menu.addAction("Start").triggered.connect(lambda: self._open_item(path))
        menu.addAction("Open in Explorer").triggered.connect(lambda: self._spawn_tree(path))
        menu.addAction("Remove from Favorites").triggered.connect(lambda: self.remove_from_favorites(path))
        menu.exec_(tree.viewport().mapToGlobal(pos))

    def add_new_explorer_tab(self, name=None):
        new_page = QWidget()
        page_layout = QVBoxLayout(new_page)
        main_splitter = QSplitter(Qt.Horizontal)
        page_layout.addWidget(main_splitter)

        fav_v_split = QSplitter(Qt.Vertical)
        fav_container = self.create_favorites_container()
        fav_v_split.addWidget(fav_container)
        main_splitter.addWidget(fav_v_split)

        initial_v_split = QSplitter(Qt.Vertical)
        main_splitter.addWidget(initial_v_split)

        title = name if name else f"Explorer {self.tabs.count() + 1}"
        tab_index = self.tabs.addTab(new_page, title)
        self.tabs.setCurrentIndex(tab_index)
        new_page.main_splitter = main_splitter

        self._containers.append({"container": fav_container, "thread": None, "builder": None})

    def close_tab(self, index):
        if self.tabs.count() > 1:
            self.tabs.removeTab(index)

    def _load_icons(self):
        self.icon_folder = QApplication.style().standardIcon(QApplication.style().SP_DirIcon)
        self.icon_file = QApplication.style().standardIcon(QApplication.style().SP_FileIcon)

    def choose_root(self):
        path = QFileDialog.getExistingDirectory(self, "Select Root")
        if path:
            self._spawn_tree(path)

    def _spawn_tree(self, path, target_v_splitter=None, color=None):
        if target_v_splitter is None:
            active_tab = self.tabs.currentWidget()
            if not active_tab:
                return

            if hasattr(active_tab, 'main_splitter'):
                main_splitter = active_tab.main_splitter
            else:
                main_splitter = active_tab.findChild(QSplitter)
                if not main_splitter:
                    return

            target_v_splitter = None
            for i in range(1, main_splitter.count()):
                widget = main_splitter.widget(i)
                if isinstance(widget, QSplitter) and widget.orientation() == Qt.Vertical:
                    target_v_splitter = widget
                    break

            if target_v_splitter is None:
                target_v_splitter = QSplitter(Qt.Vertical)
                main_splitter.addWidget(target_v_splitter)

        tree = ZoomableTreeWidget()
        tree.setColumnCount(3)
        tree.setHeaderLabels(["Name", "Type", "Date Modified"])
        tree.setSortingEnabled(True)
        tree.header().resizeSection(0, 250)
        
        if color:
            bg = f"rgba({color.red()}, {color.green()}, {color.blue()}, 40)"
            tree.setStyleSheet(f"QTreeWidget {{ background-color: {bg}; border: none; }}")
        
        tree.itemDoubleClicked.connect(self.on_double_click)
        tree.customContextMenuRequested.connect(self.show_context_menu)
        
        container = TreeContainer(tree, path, self, self._remove_container, color)
        target_v_splitter.addWidget(container)
        self._start_scan(path, tree, container)

    def _start_scan(self, path, tree, container):
        tree.setSortingEnabled(False)
        tree.clear()
        self.path_to_item = {}
        thread = QThread()
        builder = TreeBuilder(path, self.depth_spin.value())
        builder.moveToThread(thread)
        
        def add_item(p_path, i_path, is_f):
            p_obj = Path(i_path)
            name = p_obj.name
            ext = p_obj.suffix.upper() if p_obj.suffix else "File"
            file_type = "Folder" if is_f else ext
            try:
                mtime = os.path.getmtime(i_path)
                date_str = time.strftime('%Y-%m-%d %H:%M', time.localtime(mtime))
            except:
                date_str = "---"

            itm = QTreeWidgetItem([name, file_type, date_str])
            itm.setIcon(0, self.icon_folder if is_f else self.icon_file)
            itm.setData(0, Qt.UserRole, i_path)
            
            if p_path == path:
                tree.addTopLevelItem(itm)
            else:
                parent = self.path_to_item.get(p_path)
                if parent:
                    parent.addChild(itm)
                else:
                    tree.addTopLevelItem(itm)
            self.path_to_item[i_path] = itm

        def on_finished():
            tree.setSortingEnabled(True)
            tree.sortByColumn(0, Qt.AscendingOrder)
            thread.quit()

        builder.item_found.connect(add_item)
        builder.finished.connect(on_finished)
        thread.started.connect(builder.build)
        self._containers.append({"container": container, "thread": thread, "builder": builder})
        thread.start()

    def save_session(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Save Session", "", "JSON Files (*.json)")
        if not file_path:
            return

        session_data = {"tabs": []}

        for i in range(self.tabs.count()):
            tab_widget = self.tabs.widget(i)
            if not hasattr(tab_widget, 'main_splitter'):
                continue
            main_splitter = tab_widget.main_splitter
            tab_name = self.tabs.tabText(i)
            h_sizes = main_splitter.sizes()[1:] if main_splitter.count() > 1 else []

            columns = []
            for col_idx in range(1, main_splitter.count()):
                v_split = main_splitter.widget(col_idx)
                if isinstance(v_split, QSplitter):
                    v_sizes = v_split.sizes()
                    panels = []
                    for row_idx in range(v_split.count()):
                        container = v_split.widget(row_idx)
                        if isinstance(container, TreeContainer):
                            panels.append({
                                "path": container.path,
                                "color": container.color.name() if container.color else None
                            })
                    columns.append({
                        "panels": panels,
                        "v_sizes": v_sizes
                    })
                else:
                    columns.append({"panels": [], "v_sizes": []})

            session_data["tabs"].append({
                "name": tab_name,
                "h_sizes": h_sizes,
                "columns": columns
            })

        with open(file_path, 'w') as f:
            json.dump(session_data, f, indent=4)
        QMessageBox.information(self, "Success", "Session saved successfully!")

    def load_session(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Open Session", "", "JSON Files (*.json)")
        if not file_path:
            return

        try:
            with open(file_path, 'r') as f:
                session_data = json.load(f)

            while self.tabs.count() > 0:
                self.tabs.removeTab(0)
            self._containers = [e for e in self._containers if getattr(e["container"], 'is_favorites', False)]

            for tab_info in session_data.get("tabs", []):
                new_page = QWidget()
                page_layout = QVBoxLayout(new_page)
                main_splitter = QSplitter(Qt.Horizontal)
                page_layout.addWidget(main_splitter)

                fav_v_split = QSplitter(Qt.Vertical)
                fav_container = self.create_favorites_container()
                fav_v_split.addWidget(fav_container)
                main_splitter.addWidget(fav_v_split)
                self._containers.append({"container": fav_container, "thread": None, "builder": None})

                tab_name = tab_info.get("name", "Explorer")
                self.tabs.addTab(new_page, tab_name)
                new_page.main_splitter = main_splitter

                h_sizes = tab_info.get("h_sizes", [])
                columns = tab_info.get("columns", [])

                for col_data in columns:
                    v_splitter = QSplitter(Qt.Vertical)
                    main_splitter.addWidget(v_splitter)

                    for panel in col_data.get("panels", []):
                        color = QColor(panel["color"]) if panel.get("color") else None
                        self._spawn_tree(panel["path"], target_v_splitter=v_splitter, color=color)

                    v_sizes = col_data.get("v_sizes", [])
                    if v_sizes and len(v_sizes) == v_splitter.count():
                        v_splitter.setSizes(v_sizes)

                if h_sizes:
                    all_sizes = [fav_v_split.size().width()] + h_sizes
                    if len(all_sizes) == main_splitter.count():
                        main_splitter.setSizes(all_sizes)

        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Error", f"Failed to load session: {str(e)}")

    def move_tree(self, source, target, position):
        old_v = source.parent()
        source.setParent(None)
        if position in ["left", "right"]:
            new_v = QSplitter(Qt.Vertical)
            tab_widget = self.tabs.currentWidget()
            main_split = tab_widget.main_splitter
            idx = main_split.indexOf(target.parent())
            insert_idx = idx if position == "left" else idx + 1
            if insert_idx == 0:
                insert_idx = 1
            main_split.insertWidget(insert_idx, new_v)
            new_v.addWidget(source)
        else:
            t_v = target.parent()
            idx = t_v.indexOf(target)
            t_v.insertWidget(idx if position == "above" else idx + 1, source)
        if old_v and old_v.count() == 0:
            old_v.hide()
            old_v.deleteLater()
        source.show()

    def show_context_menu(self, pos):
        tree = self.sender()
        item = tree.itemAt(pos)
        
        container = tree.parent()
        if not isinstance(container, TreeContainer):
            return
        
        if getattr(container, 'is_favorites', False):
            return

        folder_path = Path(container.path)

        menu = QMenu()
        menu.addAction("New Folder").triggered.connect(lambda: self.file_new(str(folder_path), tree, True))
        menu.addAction("New File").triggered.connect(lambda: self.file_new(str(folder_path), tree, False))
        menu.addSeparator()

        if item:
            item_path = item.data(0, Qt.UserRole)
            if item_path:
                menu.addAction("Copy").triggered.connect(lambda: self.file_copy(item_path))
                menu.addAction("Cut").triggered.connect(lambda: self.file_cut(item_path))
                menu.addAction("Add to Favorites").triggered.connect(lambda: self.add_to_favorites(item_path))
                menu.addAction("Move To…").triggered.connect(lambda: self.file_move_to(item_path))
                menu.addSeparator()
                menu.addAction("Rename").triggered.connect(lambda: self.file_rename(item_path, tree))
                menu.addAction("Delete").triggered.connect(lambda: self.file_delete(item_path, tree))
                menu.addSeparator()

        valid_clipboard = (
            self.clipboard_path is not None and
            Path(self.clipboard_path).exists()
        )
        paste_action = menu.addAction("Paste")
        paste_action.setEnabled(valid_clipboard)
        paste_action.triggered.connect(lambda: self.file_paste(folder_path))

        menu.exec_(tree.viewport().mapToGlobal(pos))

    def file_new(self, parent_path, tree, is_folder):
        target = parent_path if Path(parent_path).is_dir() else str(Path(parent_path).parent)
        name, ok = QInputDialog.getText(self, "Create", "Name:")
        if ok and name:
            p = Path(target) / name
            try:
                if is_folder:
                    p.mkdir(exist_ok=True)
                else:
                    p.touch(exist_ok=True)
                self.refresh_container(tree)
            except OSError as e:
                QMessageBox.critical(self, "Error", f"Failed to create: {e}")

    def file_rename(self, old_p, tree):
        name, ok = QInputDialog.getText(self, "Rename", "New Name:", text=Path(old_p).name)
        if ok and name:
            new_path = Path(old_p).parent / name
            if new_path.exists():
                QMessageBox.warning(self, "Rename", "A file/folder with that name already exists.")
                return
            try:
                shutil.move(old_p, str(new_path))
                self.refresh_container(tree)
            except OSError as e:
                QMessageBox.critical(self, "Error", f"Rename failed: {e}")

    def file_delete(self, path, tree):
        if QMessageBox.question(self, "Delete", f"Delete '{Path(path).name}'?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            try:
                if Path(path).is_dir():
                    shutil.rmtree(path)
                else:
                    os.remove(path)
                self.refresh_container(tree)
            except OSError as e:
                QMessageBox.critical(self, "Error", f"Delete failed: {e}")

    def file_copy(self, src_path):
        self.clipboard_path = src_path
        self.is_cut_operation = False

    def file_cut(self, src_path):
        self.clipboard_path = src_path
        self.is_cut_operation = True

    def file_paste(self, dest_dir):
        if not self.clipboard_path or not Path(self.clipboard_path).exists():
            self.clipboard_path = None
            self.is_cut_operation = False
            return

        src = Path(self.clipboard_path)
        dest = dest_dir / src.name

        if src.resolve() == dest.resolve():
            return

        try:
            if self.is_cut_operation:
                shutil.move(str(src), str(dest))
                self.clipboard_path = None
                self.is_cut_operation = False
            else:
                if src.is_dir():
                    shutil.copytree(str(src), str(dest))
                else:
                    shutil.copy2(str(src), str(dest))
            self.refresh_container_by_path(dest_dir)
        except OSError as e:
            QMessageBox.critical(self, "Error", f"Operation failed:\n{e}")

    def file_move_to(self, src_path):
        src = Path(src_path)
        dest_dir = QFileDialog.getExistingDirectory(self, "Select Destination Folder")
        if not dest_dir:
            return
        dest = Path(dest_dir) / src.name

        if src.resolve() == dest.resolve():
            return

        try:
            shutil.move(str(src), str(dest))
            self.refresh_container_by_path(src.parent)
            self.refresh_container_by_path(Path(dest_dir))
        except OSError as e:
            QMessageBox.critical(self, "Error", f"Move failed:\n{e}")

    def refresh_container_by_path(self, folder_path):
        folder_path = Path(folder_path).resolve()
        for entry in self._containers:
            container = entry["container"]
            if Path(container.path).resolve() == folder_path:
                self.refresh_container(container.tree)
                break

    def refresh_container(self, tree):
        container = tree.parent()
        self._start_scan(container.path, tree, container)

    def on_double_click(self, item, col):
        path = item.data(0, Qt.UserRole)
        if path and Path(path).is_dir():
            if path not in self.path_to_color:
                self.hue_counter = (self.hue_counter + 137) % 360
                self.path_to_color[path] = QColor.fromHsv(self.hue_counter, 150, 200)
            color = self.path_to_color[path]
            item.setBackground(0, QBrush(color))
            self._spawn_tree(path, color=color)
        elif path:
            self._open_item(path)

    def _open_item(self, path):
        try:
            if sys.platform.startswith("win"):
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.run(["open", path])
            else:
                subprocess.run(["xdg-open", path])
        except Exception as e:
            QMessageBox.warning(self, "Open Failed", f"Could not open: {e}")

    def _remove_container(self, container):
        entry = next((e for e in self._containers if e["container"] is container), None)
        if entry:
            entry["builder"].request_stop()
            entry["thread"].quit()
            v = container.parent()
            container.setParent(None)
            if v and v.count() == 0:
                v.deleteLater()
            if not getattr(container, 'is_favorites', False):
                self._containers.remove(entry)

# ---------------- MAIN ----------------
def main():
    app = QApplication(sys.argv)
    
    # Show splash screen
    splash = ModernSplashScreen()
    splash.show()
    app.processEvents()  # Ensure immediate display

    # Create main window (hidden until splash finishes)
    win = MainWindow()

    # After 5 seconds: close splash and show main window
    def show_main():
        splash.close()
        win.show()
        win.raise_()
        win.activateWindow()

    QTimer.singleShot(5000, show_main)  # 5000 ms = 5 seconds
    
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()