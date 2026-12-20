import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

from PIL import Image, ImageOps
from PySide6.QtCore import Qt, QThread, Signal, QSettings
from PySide6.QtGui import QColor, QIcon
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox, QSlider, QSpinBox, QTableWidget,
    QTableWidgetItem, QFileDialog, QProgressBar, QTextEdit, QHeaderView,
    QMessageBox, QLineEdit, QCheckBox, QAbstractItemView, QMenu,
)

INPUT_EXTS = {'.bmp', '.png', '.jpg', '.jpeg', '.tif', '.tiff', '.webp', '.gif'}
FMT_EXT = {'webp': '.webp', 'jpg': '.jpg', 'png': '.png'}
ORG_NAME = 'LiMing'
APP_NAME = 'ImageConverter'
ACTION_COL = 6


def resource_path(rel):
    if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
        return Path(sys._MEIPASS) / rel
    return Path(__file__).parent / rel


def human_size(n):
    if n < 1024:
        return f'{n} B'
    for u in ('KB', 'MB', 'GB', 'TB'):
        n /= 1024
        if n < 1024:
            return f'{n:.1f} {u}'
    return f'{n:.1f} PB'


def to_rgb(im):
    if im.mode == 'RGB':
        return im
    if im.mode in ('RGBA', 'LA'):
        bg = Image.new('RGB', im.size, (255, 255, 255))
        bg.paste(im, mask=im.getchannel('A'))
        return bg
    if im.mode == 'P':
        rgba = im.convert('RGBA')
        bg = Image.new('RGB', rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.getchannel('A'))
        return bg
    return im.convert('RGB')


def convert_one(src, out_dir, out_fmt, quality, keep_exif):
    res = {
        'src': str(src), 'ok': False, 'error': None, 'out': None,
        'src_size': src.stat().st_size if src.exists() else 0, 'out_size': 0,
    }
    try:
        with Image.open(src) as im:
            if getattr(im, 'n_frames', 1) > 1:
                raise ValueError('多帧动图暂不支持')

            im = ImageOps.exif_transpose(im)
            exif = im.info.get('exif') if keep_exif else None

            if im.mode in ('CMYK', 'YCbCr', 'LAB', 'HSV'):
                im = im.convert('RGB')

            ext = FMT_EXT[out_fmt]
            target_dir = Path(out_dir) if out_dir else src.parent
            target_dir.mkdir(parents=True, exist_ok=True)

            out_path = target_dir / (src.stem + ext)
            if out_path.resolve() == src.resolve():
                out_path = target_dir / f'{src.stem}_converted{ext}'

            i = 1
            base = out_path
            while out_path.exists():
                out_path = base.with_name(f'{base.stem}_{i}{base.suffix}')
                i += 1

            if out_fmt == 'jpg':
                im = to_rgb(im)
                kw = dict(format='JPEG', quality=quality, optimize=True, progressive=True)
            elif out_fmt == 'webp':
                if im.mode == 'P':
                    im = im.convert('RGBA')
                kw = dict(format='WEBP', quality=quality, method=6)
            else:
                kw = dict(format='PNG', optimize=True, compress_level=9)

            if exif and out_fmt in ('jpg', 'webp'):
                kw['exif'] = exif

            im.save(out_path, **kw)
            res['ok'] = True
            res['out'] = str(out_path)
            res['out_size'] = out_path.stat().st_size
    except Exception as e:
        res['error'] = f'{type(e).__name__}: {e}'
    return res


class ConvertWorker(QThread):
    progress = Signal(int, int)
    file_done = Signal(int, dict)
    finished_all = Signal(int, int)

    def __init__(self, items, out_dir, out_fmt, quality, keep_exif, max_workers=4):
        super().__init__()
        self.items = items
        self.out_dir = out_dir
        self.out_fmt = out_fmt
        self.quality = quality
        self.keep_exif = keep_exif
        self.max_workers = max_workers

    def run(self):
        total = len(self.items)
        success = fail = done = 0
        with ThreadPoolExecutor(max_workers=self.max_workers) as ex:
            futs = {
                ex.submit(convert_one, p, self.out_dir, self.out_fmt,
                          self.quality, self.keep_exif): (row, p)
                for row, p in self.items
            }
            for fut in as_completed(futs):
                row, p = futs[fut]
                try:
                    res = fut.result()
                except Exception as e:
                    res = {
                        'src': str(p), 'ok': False,
                        'error': f'{type(e).__name__}: {e}',
                        'out': None, 'src_size': 0, 'out_size': 0,
                    }
                done += 1
                if res['ok']:
                    success += 1
                else:
                    fail += 1
                self.file_done.emit(row, res)
                self.progress.emit(done, total)
        self.finished_all.emit(success, fail)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('图片格式转换器')
        self.resize(1040, 700)
        self.setAcceptDrops(True)
        self.files = []
        self.worker = None
        self.settings = QSettings(ORG_NAME, APP_NAME)
        self._build_ui()
        self._load_settings()
        self._update_controls()

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        top = QHBoxLayout()
        self.btn_add = QPushButton('添加图片…')
        self.btn_add_dir = QPushButton('添加文件夹…')
        self.btn_clear = QPushButton('清空列表')
        self.btn_about = QPushButton('关于')
        self.btn_add.clicked.connect(self.add_files)
        self.btn_add_dir.clicked.connect(self.add_folder)
        self.btn_clear.clicked.connect(self.clear_files)
        self.btn_about.clicked.connect(self.show_about)
        top.addWidget(self.btn_add)
        top.addWidget(self.btn_add_dir)
        top.addWidget(self.btn_clear)
        top.addWidget(self.btn_about)
        top.addStretch()
        self.lbl_count = QLabel('共 0 个文件')
        top.addWidget(self.lbl_count)
        root.addLayout(top)

        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ['文件名', '原格式', '原大小', '新大小', '变化', '状态', '操作'])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._table_menu)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in range(1, 7):
            h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        root.addWidget(self.table, 1)

        settings = QHBoxLayout()
        settings.addWidget(QLabel('输出格式'))
        self.cmb_fmt = QComboBox()
        self.cmb_fmt.addItem('WebP（推荐，体积最小）', 'webp')
        self.cmb_fmt.addItem('JPG（兼容性好）', 'jpg')
        self.cmb_fmt.addItem('PNG（无损，质量参数无效）', 'png')
        self.cmb_fmt.currentIndexChanged.connect(self._update_controls)
        settings.addWidget(self.cmb_fmt)

        settings.addSpacing(16)
        settings.addWidget(QLabel('质量'))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(1, 100)
        self.slider.setValue(95)
        self.slider.setFixedWidth(160)
        self.spin = QSpinBox()
        self.spin.setRange(1, 100)
        self.spin.setValue(95)
        self.slider.valueChanged.connect(self.spin.setValue)
        self.spin.valueChanged.connect(self.slider.setValue)
        settings.addWidget(self.slider)
        settings.addWidget(self.spin)
        self.lbl_q_hint = QLabel('')
        settings.addWidget(self.lbl_q_hint)

        settings.addSpacing(16)
        self.chk_exif = QCheckBox('保留 EXIF')
        settings.addWidget(self.chk_exif)
        settings.addStretch()
        root.addLayout(settings)

        outrow = QHBoxLayout()
        outrow.addWidget(QLabel('输出目录'))
        self.edit_out = QLineEdit()
        self.edit_out.setPlaceholderText('留空 = 输出到原图所在目录（下次启动会自动回填上次设置）')
        self.edit_out.editingFinished.connect(self._save_settings)
        outrow.addWidget(self.edit_out, 1)
        btn_browse = QPushButton('浏览…')
        btn_browse.clicked.connect(self.choose_out_dir)
        outrow.addWidget(btn_browse)
        root.addLayout(outrow)

        runrow = QHBoxLayout()
        self.btn_start = QPushButton('开始转换')
        self.btn_start.setMinimumHeight(36)
        self.btn_start.clicked.connect(self.start_convert)
        runrow.addWidget(self.btn_start)
        self.progress = QProgressBar()
        self.progress.setValue(0)
        runrow.addWidget(self.progress, 1)
        root.addLayout(runrow)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(140)
        self.log.setPlaceholderText('日志…')
        root.addWidget(self.log)

    def dragEnterEvent(self, event):
        if self.worker is not None:
            event.ignore()
            return
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event):
        if self.worker is not None:
            event.ignore()
            return
        paths = []
        for url in event.mimeData().urls():
            if not url.isLocalFile():
                continue
            p = Path(url.toLocalFile())
            try:
                if p.is_file():
                    if p.suffix.lower() in INPUT_EXTS:
                        paths.append(p)
                elif p.is_dir():
                    for f in p.rglob('*'):
                        if f.is_file() and f.suffix.lower() in INPUT_EXTS:
                            paths.append(f)
            except OSError:
                continue
        if paths:
            self._add_paths(paths)
        event.acceptProposedAction()

    def _load_settings(self):
        out_dir = self.settings.value('out_dir', '', str) or ''
        if out_dir:
            self.edit_out.setText(out_dir)

    def _save_settings(self):
        self.settings.setValue('out_dir', self.edit_out.text().strip())

    def show_about(self):
        QMessageBox.about(
            self, '关于',
            '<h3>图片格式转换器</h3>'
            '<p>批量将 BMP / PNG / JPG / TIFF / GIF / WebP 等图片转换为体积更小的 WebP、JPG 或 PNG。</p>'
            '<p>支持自定义质量、批量处理、保留 EXIF、自动处理透明通道。</p>'
            '<p style="margin-top:12px">作者：李 明<br>日期：2026年12月19日</p>'
        )

    def add_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, '选择图片', '',
            '图片文件 (*.bmp *.png *.jpg *.jpeg *.tif *.tiff *.webp *.gif)')
        if files:
            self._add_paths([Path(f) for f in files])

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, '选择文件夹')
        if not d:
            return
        paths = [p for p in Path(d).rglob('*')
                 if p.is_file() and p.suffix.lower() in INPUT_EXTS]
        if paths:
            self._add_paths(paths)
        else:
            self._log(f'文件夹内没有可识别的图片：{d}')

    def _add_paths(self, paths):
        existing = {str(p.resolve()) for p in self.files}
        added = 0
        for p in paths:
            try:
                rp = str(p.resolve())
            except OSError:
                continue
            if rp in existing or p.suffix.lower() not in INPUT_EXTS:
                continue
            existing.add(rp)
            self.files.append(p)
            row = self.table.rowCount()
            self.table.insertRow(row)
            self._set_row(row, p)
            added += 1
        if added:
            self._log(f'已添加 {added} 个文件')
        self._update_controls()

    def _set_row(self, row, p):
        try:
            size = p.stat().st_size
        except OSError:
            size = 0
        item0 = QTableWidgetItem(p.name)
        item0.setData(Qt.UserRole, str(p))
        item0.setToolTip(str(p))
        self.table.setItem(row, 0, item0)
        self.table.setItem(row, 1, QTableWidgetItem(p.suffix.lower().lstrip('.').upper()))
        self.table.setItem(row, 2, QTableWidgetItem(human_size(size)))
        self.table.setItem(row, 3, QTableWidgetItem('—'))
        self.table.setItem(row, 4, QTableWidgetItem('—'))
        self.table.setItem(row, 5, QTableWidgetItem('等待'))

        btn = QPushButton('移除')
        btn.setFixedSize(56, 24)
        btn.setStyleSheet(
            'QPushButton { padding: 2px 6px; font-size: 11px;'
            '  border: 1px solid #ccc; border-radius: 3px; background: #f6f6f6; }'
            'QPushButton:hover { background: #fdecea; color: #b00020; border-color: #f5c2c0; }'
            'QPushButton:disabled { color: #aaa; }'
        )
        btn.clicked.connect(lambda checked=False, path_str=str(p): self.remove_by_path(path_str))
        self.table.setCellWidget(row, ACTION_COL, btn)

    def _table_menu(self, pos):
        if self.worker is not None:
            return
        row = self.table.rowAt(pos.y())
        if row < 0:
            return
        menu = QMenu(self)
        act = menu.addAction('移除')
        act.triggered.connect(lambda: self.remove_row(row))
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def remove_by_path(self, path_str):
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item and item.data(Qt.UserRole) == path_str:
                self.remove_row(row)
                return

    def remove_row(self, row):
        item = self.table.item(row, 0)
        if not item:
            return
        path_str = item.data(Qt.UserRole)
        self.table.removeRow(row)
        self.files = [f for f in self.files if str(f) != path_str]
        self._update_controls()

    def clear_files(self):
        if self.worker is not None:
            return
        self.files.clear()
        self.table.setRowCount(0)
        self.progress.setValue(0)
        self._update_controls()

    def choose_out_dir(self):
        d = QFileDialog.getExistingDirectory(self, '选择输出目录')
        if d:
            self.edit_out.setText(d)
            self._save_settings()

    def start_convert(self):
        if not self.files:
            QMessageBox.information(self, '提示', '请先添加图片文件')
            return
        self._save_settings()

        out_dir = self.edit_out.text().strip() or None
        out_fmt = self.cmb_fmt.currentData()
        quality = self.spin.value()
        keep_exif = self.chk_exif.isChecked()

        for row in range(self.table.rowCount()):
            self.table.setItem(row, 3, QTableWidgetItem('—'))
            self.table.setItem(row, 4, QTableWidgetItem('—'))
            self.table.setItem(row, 5, QTableWidgetItem('等待'))

        self.progress.setValue(0)
        self.progress.setMaximum(len(self.files))
        self.log.clear()

        items = [(row, self.files[row]) for row in range(len(self.files))]
        self.worker = ConvertWorker(items, out_dir, out_fmt, quality, keep_exif)
        self.worker.file_done.connect(self.on_file_done)
        self.worker.progress.connect(self.on_progress)
        self.worker.finished_all.connect(self.on_all_done)
        self.worker.start()
        self._update_controls()

    def on_file_done(self, row, res):
        if row < 0 or row >= self.table.rowCount():
            return
        if res['ok']:
            src_sz = res['src_size']
            out_sz = res['out_size']
            self.table.setItem(row, 3, QTableWidgetItem(human_size(out_sz)))
            if src_sz > 0:
                delta = (out_sz - src_sz) / src_sz * 100
                sign = '+' if delta > 0 else ''
                item = QTableWidgetItem(f'{sign}{delta:.1f}%')
                item.setForeground(QColor('#0a7d00') if delta <= 0 else QColor('#b00020'))
                self.table.setItem(row, 4, item)
            self.table.setItem(row, 5, QTableWidgetItem('完成'))
            if res['out']:
                self._log(f"完成: {Path(res['src']).name} -> {Path(res['out']).name} "
                          f"({human_size(src_sz)} -> {human_size(out_sz)})")
        else:
            self.table.setItem(row, 5, QTableWidgetItem('失败'))
            item = self.table.item(row, 0)
            if item:
                item.setToolTip(f"{res['src']}\n错误: {res['error']}")
            self._log(f"失败: {Path(res['src']).name} — {res['error']}")

    def on_progress(self, done, total):
        self.progress.setValue(done)

    def on_all_done(self, success, fail):
        self._log(f'全部完成：成功 {success}，失败 {fail}')
        worker = self.worker
        self.worker = None
        if worker is not None:
            worker.wait(3000)
            worker.deleteLater()
        self._update_controls()
        QMessageBox.information(self, '完成', f'转换完成！\n成功 {success} 个，失败 {fail} 个')

    def _update_controls(self):
        running = self.worker is not None
        for w in (self.btn_add, self.btn_add_dir, self.btn_clear, self.btn_about,
                  self.cmb_fmt, self.slider, self.spin, self.chk_exif, self.edit_out):
            w.setEnabled(not running)
        self.btn_start.setEnabled(not running and len(self.files) > 0)
        self.lbl_count.setText(f'共 {len(self.files)} 个文件')
        fmt = self.cmb_fmt.currentData()
        self.lbl_q_hint.setText('（PNG 无损，质量参数无效）' if fmt == 'png' else '')
        for row in range(self.table.rowCount()):
            btn = self.table.cellWidget(row, ACTION_COL)
            if btn:
                btn.setEnabled(not running)

    def _log(self, msg):
        self.log.append(msg)

    def closeEvent(self, e):
        if self.worker is not None:
            ret = QMessageBox.question(self, '正在转换', '转换尚未完成，确定退出？')
            if ret != QMessageBox.StandardButton.Yes:
                e.ignore()
                return
        self._save_settings()
        e.accept()


def main():
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    icon_file = resource_path('icon.ico')
    if icon_file.exists():
        app.setWindowIcon(QIcon(str(icon_file)))
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
