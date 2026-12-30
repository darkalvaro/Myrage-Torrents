from integracao import Receiver, register, forward
import sys, os, winreg
from functools import lru_cache
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *
from PySide6.QtSvg import QSvgRenderer
from motor import VIDEO_TYPES, Motor, read_state, size, duration, home, lt, Path

finished = "#AB65F5"
palettes = {
    "Oceano": "071728 0B2135 112D46 091E32 09587B 08789C 25BCD9",
    "Floresta": "091914 0D231D 16332A 0C201A 155841 187250 48CF96",
    "Âmbar": "1A130D 251A10 352618 21170D 774116 995319 F9AD47",
    "Lavanda": "151126 1E1834 2A2145 1A1431 513B86 6948AB B596FF",
    "Grafite": "101112 17191B 24262A 191B1F 424953 535C68 B0C1D5",
    "Cerejeira": "200F1B 301529 411D36 291223 80335F A83E75 FA89B8",
}
red = "#C73760"
green = "#39D98A"
purple = "#9182F5"
amber = "#F5B942"
gray = "#929BAD"
paths = {
    "down": "M12 3v13m-6-6 6 6 6-6M3 16v3q0 2 2 2h14q2 0 2-2v-3",
    "up": "M12 16V3m-6 6 6-6 6 6M3 16v3q0 2 2 2h14q2 0 2-2v-3",
    "people": "M15 20v-2q0-4-6-4t-6 4v2M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M16 3q6 3 0 8m1 3q5 0 5 6",
    "plus": "M4 12h16M12 4v16",
    "pause": "M8 5v14M16 5v14",
    "play": "M6 4v16l13-8Z",
    "all": "M2 8l10-5 10 5-10 5Z M2 12l10 5 10-5M2 16l10 5 10-5",
    "check": "M4 12l5 5L20 6",
    "done": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M7 12l4 4 6-7",
    "gear": "M9 5l1-3h4l1 3 3 1 3 1-1 4 2 2-2 4-3 0-2 2-1 3h-4l-1-3-3-2H3l-1-4 2-2-1-4 3-1Z M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
    "info": "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6M12 7v.3",
    "link": "M10 13q3 3 6 0l4-4a4 4 0 0 0-6-6l-3 3M14 11q-3-3-6 0l-4 4a4 4 0 0 0 6 6l3-3",
    "file": "M5 2h9l5 5v15H5ZM14 2v6h5M9 13h6M9 17h4",
    "magnet": "M4 4h5v10a3 3 0 1 0 6 0V4h5v10a8 8 0 0 1-16 0ZM4 8h5M15 8h5",
    "paste": "M9 5H5v17h14V5h-4M9 3h6v4H9Z",
    "folder": "M2 6q0-2 2-2h6l3 3h7q2 0 2 2v10H2ZM2 10h20",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6",
    "cloud": "M7 17H6a5 5 0 0 1-1-10 7 7 0 0 1 14 1 4.5 4.5 0 0 1-1 9h-1M12 12v10m-4-4 4 4 4-4",
    "trash": "M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7M14 10v7",
    "resume": "M4 10a8 8 0 1 1 1 6M4 4v6h6",
    "menu": "M3 5h18M3 12h18M3 19h18",
    "more": "M5 12h1m6 0h1m6 0h1",
    "clean": "M11 12l9-10M4 13l5-3 6 5-3 6H2ZM8 17l-2 4",
    "panel": "M3 4h18v16H3ZM3 14h18",
    "close": "M5 5l14 14M5 19 19 5",
}


@lru_cache(None)
def icon(k, c="#C6CCDA"):
    pic = QPixmap(96, 96)
    pic.fill(Qt.transparent)
    p = QPainter(pic)
    QSvgRenderer(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{paths[k]}" fill="none" stroke="{c}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"/></svg>'.encode()
    ).render(p)
    p.end()
    return QIcon(pic)


def layout(parent=None, v=False, pad=0, gap=10):
    l = (QVBoxLayout if v else QHBoxLayout)(parent)
    l.setContentsMargins(pad, pad, pad, pad)
    l.setSpacing(gap)
    return l


def frame(l, role="", v=False, pad=0, gap=10, stretch=0):
    w = QFrame()
    w.setObjectName(role)
    l.addWidget(w, stretch)
    return layout(w, v, pad, gap)


def label(l, text, role="", stretch=0):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(role)
    l.addWidget(w, stretch)
    return w


def button(l, text, key, fn, role="", tip="", color=None):
    w = QPushButton(text)
    w.setObjectName(role)
    w.setCursor(Qt.PointingHandCursor)
    if key:
        w.setIcon(icon(key, color or ("#FFFFFF" if role == "primary" else "#B1B8CA")))
        w.setIconSize(QSize(19, 19))
    w.setToolTip(tip or text)
    w.clicked.connect(lambda: fn())
    l.addWidget(w)
    return w


def symbol(l, key, c, n):
    w = label(l, "")
    w.setPixmap(icon(key, c).pixmap(n, n))
    w.setToolTip(
        dict(
            down="Download",
            up="Upload",
            people="Pares",
            cloud="Adicionar torrent",
            all="Todos",
            check="Concluídos",
            pause="Pausados",
        ).get(key, "Myrage Torrents")
    )
    return w


def theme(mode):
    light = (
        mode == 1
        or mode == 2
        and qApp.styleHints().colorScheme() == Qt.ColorScheme.Light
    )
    css = """
    QWidget {background:transparent;color:#F1F3F7;font: 10pt 'Segoe UI';outline:none}
    QMainWindow,QDialog,QMessageBox,#root,QTabWidget::pane {background:#0D1017}
    #side {background:#130D16;border-right:1px solid #292331}
    #box,#metric,#card,#toast {background:#171B25;border:1px solid #303543;border-radius:9px}
    #card:hover,QPushButton:hover,QMenu::item:selected {background:#262C3A}
    #card[on=true],#tab[on=true] {background:#351927;border:1px solid #A32B51}
    #tab[on=true]{border:0;border-bottom:2px solid #C73760;border-radius:4px}
    #title {font-size:19pt;font-weight:700}
    #brand {font-size:13pt;font-weight:700}
    #h {font-size:13pt;font-weight:650}
    #strong,QPushButton#primary {font-weight:650}
    #sub {color:#929BAD;font-size:9pt}
    #line {background:#303543;max-height:1px;min-height:1px}
    QPushButton,QLineEdit,QPlainTextEdit,QSpinBox,QDoubleSpinBox,QComboBox {background:#171B25;border:1px solid #383F50;border-radius:7px;padding:6px 10px;min-height:20px;selection-background-color:#881B3D}
    QLineEdit,QPlainTextEdit,QSpinBox,QDoubleSpinBox,QComboBox {background:#10141E}
    QPushButton:disabled {color:#727B8D;background:#131720;border-color:#252B37}
    QPushButton#primary {background:#881B3D;border-color:#C73760;color:white;padding:9px 16px}
    QPushButton#primary:hover {background:#AB2650}
    QPushButton#nav,QPushButton#tab,QPushButton#flat {background:transparent;border:none;padding:8px}
    QPushButton#nav {text-align:left;padding:11px 12px}
    QPushButton#nav:hover,QPushButton#flat:hover,QPushButton#tab:hover {background:#28202D}
    QPushButton#nav[on=true] {background:#59142D;color:white;font-weight:600}
    QLineEdit:focus,QPlainTextEdit:focus,QPushButton:focus {border-color:#C73760}
    QTableView {background:#0D1017;border:none;selection-background-color:#4C2036;selection-color:#F1F3F7}
    QTableView::item {padding:5px;border-bottom:1px solid #222937}
    QTableView::item:hover:!selected {background:#232938}
    QHeaderView::section {background:#361523;color:#F1F3F7;border:none;padding:2px 3px;font-weight:600;font-size:9pt}
    QMenu,QToolTip,QComboBox QAbstractItemView {background:#171B25;border:1px solid #383F50;padding:5px;color:#F1F3F7;selection-background-color:#881B3D}
    QMenu::item {padding:7px 18px}
    QMenu::item:disabled {color:#727B8D}
    QScrollBar {background:#10141E;border:0;width:10px;height:10px}
    QScrollBar::handle {background:#444C60;border-radius:4px;min-width:22px;min-height:22px}
    QScrollBar::add-line,QScrollBar::sub-line {width:0;height:0}
    QTabBar::tab {padding:8px 14px;background:#171B25;border-bottom:2px solid #303543}
    QTabBar::tab:selected {border-color:#C73760;background:#351927}
    QCheckBox::indicator {width:16px;height:16px;background:#10141E;border:1px solid #596277;border-radius:5px}
    QCheckBox::indicator:checked {background:#C73760;border:3px solid #881B3D;width:12px;height:12px}
    QPlainTextEdit#detail {border:none;padding:4px}
    """
    if light:
        for a, b in zip(
            "F1F3F7 0D1017 130D16 171B25 10141E 303543 292331 383F50 929BAD 351927 361523 4C2036 222937 232938 262C3A 28202D 131720 252B37".split(),
            "182135 F5F6FA F7F1F5 FFFFFF FAFAFD D8DFEA D8DFEA CBD3E0 57647B FBE5ED F5DBE5 FFDCEA E6EAF1 FFF0F4 EFF0F6 EEE2EA F1F2F4 D6DAE3".split(),
        ):
            css = css.replace("#" + a, "#" + b)
    if 3 <= mode < 3 + len(palettes):
        bg, side, panel, field, selected, primary, accent = list(palettes.values())[mode-3].split()
        for codes, color in [
            ("0D1017", bg), ("130D16", side), ("171B25 351927 361523 28202D", panel),
            ("10141E", field), ("59142D 4C2036", selected),
            ("881B3D A32B51 AB2650", primary), ("C73760", accent)
        ]:
            for code in codes.split():
                css = css.replace("#" + code, "#" + color)
    qApp.setStyleSheet(css)


def mark(w, value):
    if w.property("on") != value:
        w.setProperty("on", value)
        w.style().unpolish(w)
        w.style().polish(w)
        w.update()


names = ["Todos", "Baixando", "Na fila", "Pausados", "Concluídos"]
keys = ["all", "down", "file", "pause", "check"]
colors = ["#B9BFD2", green, purple, amber, finished]


def flags(r):
    return [
        True,
        r["active"] and not r["done"],
        r["status"] == "Aguardando",
        r["paused"],
        r["done"],
    ]


cols = [
    "Arquivo / Torrent",
    "Estado",
    "Progresso",
    "Tamanho",
    "Download ↓",
    "Upload ↑",
    "Seeds",
    "Pares",
    "Tempo restante",
    "Ações",
]
fields = [
    "name",
    "status",
    "progress",
    "total",
    "down",
    "up",
    "seeds",
    "peers",
    "eta",
    "id",
]


class Table(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.rows = []

    def rowCount(self, p=QModelIndex()):
        return 0 if p.isValid() else len(self.rows)

    def columnCount(self, p=QModelIndex()):
        return len(cols)

    def headerData(self, i, o, role):
        if role == Qt.DisplayRole and o == Qt.Horizontal:
            return cols[i]

    def data(self, i, role=Qt.DisplayRole):
        if not i.isValid():
            return
        r = self.rows[i.row()]
        c = i.column()
        v = r[fields[c]]
        if role == Qt.UserRole:
            return v
        if role == Qt.ToolTipRole:
            if c == 8:
                return (
                    "Estimativa pela velocidade recente: " + duration(v)
                    if v >= 0
                    else "Sem previsão até haver transferência de dados."
                    if not r["done"]
                    else "Concluído"
                )
            if c == 1 and r["hint"]:
                return r["hint"]
            if c == 0 and r["videos"]:
                return r["name"] + "\nDuplo clique para abrir o vídeo."
            return "Opções do torrent" if c == 9 else r["error"] or r["name"]
        if role == Qt.TextAlignmentRole and c:
            return Qt.AlignCenter
        if role == Qt.ForegroundRole and c == 1:
            return QColor(
                {
                    "Baixando": green,
                    "Sem pares": "#F76B79",
                    "Sem progresso": "#F76B79",
                    "Muito lento": amber,
                    "Pausado": amber,
                    "Concluído": finished,
                    "Erro": "#F76B79",
                }.get(v, gray)
            )
        if role == Qt.DisplayRole:
            if c == 2:
                return f"{v:.1%}".replace(".", ",")
            if c == 3:
                return size(v) if r["valid"] else "—"
            if c in (4, 5):
                return size(v) + "/s"
            if c == 8:
                if v < 0:
                    return (
                        "Calculando…"
                        if r["active"]
                        and not r["done"]
                        and not r["hint"]
                        and r["valid"]
                        else "—"
                    )
                h, rem = divmod(v, 3600)
                m, sec = divmod(rem, 60)
                if h >= 24:
                    return f"≈ {h // 24} d {h % 24} h"
                if h:
                    return f"≈ {h} h {m:02} min"
                if m:
                    return f"≈ {m} min {sec:02} s"
                return f"≈ {sec} s"
            if c == 9:
                return "•••"
            return str(v)

    def sync(self, rows):
        ids = {r["id"] for r in rows}
        for i in range(len(self.rows) - 1, -1, -1):
            if self.rows[i]["id"] not in ids:
                self.beginRemoveRows(QModelIndex(), i, i)
                self.rows.pop(i)
                self.endRemoveRows()
        idx = {r["id"]: i for i, r in enumerate(self.rows)}
        for r in rows:
            i = idx.get(r["id"])
            if i is None:
                n = len(self.rows)
                self.beginInsertRows(QModelIndex(), n, n)
                self.rows.append(r)
                self.endInsertRows()
            elif self.rows[i] != r:
                self.rows[i] = r
                self.dataChanged.emit(self.index(i, 0), self.index(i, 9))
        if any(a["id"] != b["id"] for a, b in zip(self.rows, rows)):
            for dst, r in enumerate(rows):
                if self.rows[dst]["id"] == r["id"]:
                    continue
                src = next(i for i, x in enumerate(self.rows) if x["id"] == r["id"])
                self.beginMoveRows(QModelIndex(), src, src, QModelIndex(), dst)
                self.rows.insert(dst, self.rows.pop(src))
                self.endMoveRows()


class Filter(QSortFilterProxyModel):
    mode = 0
    query = ""

    def filterAcceptsRow(self, i, p):
        r = self.sourceModel().rows[i]
        return flags(r)[self.mode] and self.query in r["name"].casefold()


class Draw(QStyledItemDelegate):
    hover = -1

    def paint(self, p, o, i):
        if i.row() == self.hover:
            p.fillRect(o.rect, QColor(145, 130, 245, 24))
        super().paint(p, o, i)
        if i.column() == 2:
            rect = QRectF(o.rect.adjusted(9, o.rect.height() - 8, -9, -4))
            p.save()
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#394256"))
            p.drawRoundedRect(rect, 2, 2)
            rect.setWidth(rect.width() * i.data(Qt.UserRole))
            p.setBrush(
                QColor({"Pausado": amber, "Concluído": finished}.get(i.siblingAtColumn(1).data(), green))
            )
            p.drawRoundedRect(rect, 2, 2)
            p.restore()


class QueueView(QTableView):
    moved = Signal(object)
    origin = None
    dragging = False

    def job_id(self, index):
        proxy = self.model()
        return proxy.sourceModel().rows[proxy.mapToSource(index).row()]["id"]

    def mousePressEvent(self, e):
        self.origin = None
        pos = e.position().toPoint()
        index = self.indexAt(pos)
        if (e.button() == Qt.LeftButton and not e.modifiers()
                and index.isValid() and index.column() != 9):
            self.origin = (pos, self.job_id(index))
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self.origin and e.buttons() & Qt.LeftButton:
            pos = e.position().toPoint()
            if abs(pos.y() - self.origin[0].y()) >= QApplication.startDragDistance():
                self.dragging = True
                self.viewport().setCursor(Qt.ClosedHandCursor)
                bar = self.verticalScrollBar()
                if pos.y() < 12 or pos.y() > self.viewport().height()-12:
                    bar.setValue(bar.value() + (-1 if pos.y() < 12 else 1))
                self.clearSelection()
                row = self.rowAt(pos.y())
                if row >= 0:
                    self.selectRow(row)
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        origin, self.origin = self.origin, None
        if self.dragging:
            self.dragging = False
            self.viewport().unsetCursor()
            self.setState(QAbstractItemView.NoState)
            pos = e.position().toPoint()
            row = self.rowAt(pos.y())
            if row < 0 and pos.y() >= 0:
                row = self.model().rowCount()-1
            if origin and row >= 0:
                target = self.job_id(self.model().index(row, 0))
                if target != origin[1]:
                    self.sortByColumn(-1, Qt.AscendingOrder)
                    self.moved.emit((origin[1], target, pos.y() > origin[0].y()))
            return
        super().mouseReleaseEvent(e)


class Card(QFrame):
    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.action()


class Entry(QPlainTextEdit):
    submit = Signal()

    def keyPressEvent(self, e):
        if (
            e.key() in (Qt.Key_Enter, Qt.Key_Return)
            and e.modifiers() & Qt.ControlModifier
        ):
            self.submit.emit()
        else:
            super().keyPressEvent(e)

    def canInsertFromMimeData(self, m):
        return (
            not m.hasUrls() and super().canInsertFromMimeData(m)
            if not m.hasText()
            else True
        )

    def insertFromMimeData(self, m):
        if m.hasUrls() and any(u.isLocalFile() for u in m.urls()):
            self.insertPlainText("\n".join(u.toLocalFile() for u in m.urls()))
        else:
            super().insertFromMimeData(m)


def number(value, low=0, high=2147483647):
    w = QSpinBox()
    w.setRange(low, high)
    w.setValue(value)
    w.setButtonSymbols(QAbstractSpinBox.NoButtons)
    w.setKeyboardTracking(False)
    w.setGroupSeparatorShown(False)
    return w


class Window(QMainWindow):
    def __init__(self, c, items):
        super().__init__()
        self.c = c
        self.worker = Motor(c, items)
        self.rows = []
        self.compact = None
        self.manual = False
        self.closing = False
        self.setWindowTitle("Myrage Torrents")
        self.setWindowIcon(icon("down", red))
        self.setAcceptDrops(True)
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        main = layout(root, gap=0)
        side = frame(main, "side", True, 10, 5)
        self.side = side.parentWidget()
        h = frame(side, pad=2, gap=4)
        self.logo = button(
            h, "", "down", self.collapse, "flat", "Recolher ou expandir menu", red
        )
        self.logo.setIconSize(QSize(29, 29))
        self.brand = label(h, "Myrage Torrents", "brand")
        side.addSpacing(16)
        self.nav = []
        self.navChoice = 0
        for i, (name, k) in enumerate(
            zip(
                ["Downloads", "Adicionar Torrent"] + names + ["Configurações"],
                ["down", "plus"] + keys + ["gear"],
            )
        ):
            if i == 7:
                side.addSpacing(8)
                label(side, "", "line")
                side.addSpacing(8)
            b = button(side, "  " + name, k, lambda n=i: self.navigate(n), "nav", name)
            self.nav.append(b)
        side.addStretch()
        self.connection = frame(side, "box", True, 10, 2)
        self.conn = label(self.connection, "Iniciando…", "strong")
        self.dht = label(self.connection, "", "sub")
        l = frame(main, "", True, 18, 13, 1)
        self.body = l
        h = frame(l)
        title = frame(h, "", True, 0, 1, 1)
        label(title, "Downloads", "title")
        self.subtitle = label(title, "Gerencie seus torrents em um só lugar", "sub")
        self.metrics = []
        for name, k, color in zip(
            ["Download", "Na fila", "Pares"],
            ["down", "file", "people"],
            [green, purple, "#BBC2D0"],
        ):
            a = frame(h, "metric", False, 8, 10)
            symbol(a, k, color, 24)
            b = frame(a, "", True, 0, 0)
            label(b, name, "sub")
            m = label(b, "—", "h")
            m.setMinimumWidth(87 if k != "people" else 49)
            self.metrics.append(m)
        box = frame(l, "box", True, 0, 0)
        tabs = frame(box, pad=3, gap=4)
        self.tabs = [
            button(tabs, "  " + t, k, lambda n=i: self.tab(n), "tab")
            for i, (t, k) in enumerate(
                zip(
                    ["Adicionar links", "Arquivo .torrent", "Magnet"],
                    ["link", "file", "magnet"],
                )
            )
        ]
        tabs.addStretch()
        label(box, "", "line")
        h = frame(box, pad=10, gap=8)
        self.entry = Entry()
        self.entry.setAcceptDrops(False)
        self.entry.setFixedHeight(42)
        self.entry.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.entry.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.entry.submit.connect(self.add)
        self.entry.textChanged.connect(
            lambda: self.entry.setFixedHeight(68 if self.entry.blockCount() > 1 else 42)
        )
        self.entry.setToolTip("Um link por linha. Ctrl + Enter adiciona à fila.")
        h.addWidget(self.entry, 1)
        self.paste = button(
            h, "", "paste", self.clip, "flat", "Colar da área de transferência"
        )
        button(h, " Adicionar à fila", "plus", self.add, "primary")
        self.tab(0)
        recovery = layout()
        l.addLayout(recovery)
        button(recovery, "Retomar de RECUPERADOS", "folder", self.recover)
        recovery.addStretch()
        h = frame(l, gap=10)
        self.cards = []
        self.totals = []
        for i, name in enumerate(names):
            w = Card()
            w.setObjectName("card")
            w.setCursor(Qt.PointingHandCursor)
            w.action = lambda n=i: self.filter(n)
            w.setToolTip(
                [
                    "Mostrar todos",
                    "Downloads ativos, inclusive em busca de pares",
                    "Aguardando uma vaga para baixar",
                    "Mostrar pausados",
                    "Mostrar concluídos",
                ][i]
            )
            self.cards.append(w)
            h.addWidget(w, 1)
            a = layout(w, pad=9, gap=9)
            s = symbol(a, keys[i], colors[i], 22)
            s.setFixedSize(36, 36)
            s.setAlignment(Qt.AlignCenter)
            s.setStyleSheet(
                "background:" + "#22" + colors[i][1:] + ";border-radius:10px"
            )
            t = frame(a, "", True, 0, 1, 1)
            label(t, name, "strong")
            self.totals.append(label(t, "0 torrents", "sub"))
        h = frame(l, gap=9)
        self.count = label(h, "Fila de downloads (0)", "h", 1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filtrar fila…")
        self.search.addAction(icon("search"), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.setMaximumWidth(265)
        self.search.setMinimumWidth(148)
        h.addWidget(self.search, 1)
        label(h, "Simultâneos", "strong")
        self.limit = number(c["limit"], 1)
        self.limit.setFixedWidth(76)
        self.limit.setToolTip(
            "Máximo de downloads ativos. Use 1 para baixar em sequência."
        )
        h.addWidget(self.limit)
        self.limit.valueChanged.connect(self.setlimit)
        button(
            h,
            "",
            "folder",
            lambda: self.folder(self.c["folder"]),
            "",
            "Abrir pasta padrão",
        )
        box = frame(l, "box", True, 1, 0, 1)
        self.table = t = QueueView()
        t.moved.connect(lambda move: self.worker.send("move", move))
        self.delete_shortcut = QShortcut(QKeySequence("Shift+Del"), t)
        self.delete_shortcut.setContext(Qt.WidgetShortcut)
        self.delete_shortcut.activated.connect(self.permanent)
        self.remove_shortcut = QShortcut(QKeySequence("Del"), t)
        self.remove_shortcut.setContext(Qt.WidgetShortcut)
        self.remove_shortcut.activated.connect(lambda: self.act(3))
        t.setAcceptDrops(False)
        box.addWidget(t)
        self.model = Table()
        self.proxy = Filter()
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(Qt.UserRole)
        self.proxy.setSortCaseSensitivity(Qt.CaseInsensitive)
        t.setModel(self.proxy)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.ExtendedSelection)
        t.setShowGrid(False)
        t.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        t.verticalHeader().hide()
        t.verticalHeader().setDefaultSectionSize(43)
        header = t.horizontalHeader()
        header.setMinimumSectionSize(50)
        header.setDefaultAlignment(Qt.AlignCenter)
        header.setFixedHeight(36)
        header.setSortIndicatorClearable(True)
        for i, width in enumerate([230, 149, 100, 92, 105, 98, 68, 66, 136, 70]):
            t.setColumnWidth(i, width)
        t.hideColumn(5)
        header.moveSection(8, 3)
        t.setSortingEnabled(True)
        t.sortByColumn(-1, Qt.AscendingOrder)
        self.draw = Draw(t)
        t.setItemDelegate(self.draw)
        t.setMouseTracking(True)
        t.entered.connect(self.hover)
        t.viewportEntered.connect(lambda: self.hover(QModelIndex()))
        t.selectionModel().selectionChanged.connect(self.selection)
        t.setContextMenuPolicy(Qt.CustomContextMenu)
        t.customContextMenuRequested.connect(self.menu)
        t.clicked.connect(
            lambda idx: (
                self.menu(t.visualRect(idx).center()) if idx.column() == 9 else None
            )
        )
        t.doubleClicked.connect(
            lambda idx: self.open_media() if idx.column() != 9 else None
        )
        self.empty = QWidget(t.viewport())
        v = layout(self.empty, True, 0, 12)
        v.addStretch()
        self.cloud = symbol(v, "cloud", red, 64)
        self.cloud.setAlignment(Qt.AlignCenter)
        self.emptytitle = label(v, "Nenhum download na fila", "h")
        self.emptytitle.setAlignment(Qt.AlignCenter)
        self.hint = label(
            v,
            "Adicione um link Magnet, escolha um arquivo .torrent\nou arraste e solte aqui para começar.",
            "sub",
        )
        self.hint.setAlignment(Qt.AlignCenter)
        a = frame(v)
        a.addStretch()
        self.emptybtn = button(a, "  Adicionar Torrent", "plus", self.choose, "primary")
        self.emptybtn.setStyleSheet(
            "QPushButton#primary {background:#46172A;border-color:#DB5179;padding:8px 26px} QPushButton#primary:hover {background:#881B3D}"
        )
        a.addStretch()
        v.addStretch()
        t.viewport().installEventFilter(self)
        self.detailbox = frame(l, "box", True, 5, 2)
        self.details = self.detailbox.parentWidget()
        h = frame(self.detailbox)
        self.bar = QTabBar()
        for x in ["Geral", "Arquivos", "Trackers", "Pares", "Transferência"]:
            self.bar.addTab(x)
        h.addWidget(self.bar)
        h.addStretch()
        button(h, "", "close", self.toggle, "flat", "Recolher detalhes")
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setObjectName("detail")
        self.text.setFixedHeight(85)
        self.detailbox.addWidget(self.text)
        self.details.hide()
        self.bar.currentChanged.connect(self.focus_job)
        self.expanded = True
        h = frame(l, gap=7)
        self.video = button(
            h,
            " Abrir vídeo",
            "play",
            self.open_media,
            "primary",
            "Abrir vídeo no reprodutor padrão",
        )
        self.video.hide()
        self.actions = []
        for i, (name, k) in enumerate(
            zip(
                [
                    "Iniciar",
                    "Pausar",
                    "Retomar",
                    "Remover da fila",
                    "Abrir pasta",
                    "Detalhes",
                    "Limpar concluídos",
                ],
                ["play", "pause", "resume", "close", "folder", "panel", "clean"],
            )
        ):
            if i == 6:
                h.addStretch()
            b = button(
                h,
                " " + name,
                k,
                lambda n=i: self.act(n),
                "",
                name if i else "Iniciar com prioridade",
                None,
            )
            self.actions.append(b)
        h.removeWidget(self.actions[3])
        h.addWidget(self.actions[3])
        self.erase = button(
            h,
            " Excluir permanentemente",
            "trash",
            self.permanent,
            "",
            "Excluir permanentemente (Shift + Delete)",
            "#F47282",
        )
        self.erase.setStyleSheet(
            "QPushButton:enabled{color:#F47282;border-color:#843D50}"
        )
        self.actions[3].setToolTip("Remover da fila e manter os arquivos (Delete)")
        self.search.textChanged.connect(lambda: self.filter(self.proxy.mode))
        self.filter(0)
        self.selection()
        self.toast = QLabel(self)
        self.toast.setObjectName("toast")
        self.toast.setTextFormat(Qt.PlainText)
        self.toast.setMargin(12)
        self.toast.hide()
        self.hideToast = QTimer(self)
        self.hideToast.setSingleShot(True)
        self.hideToast.timeout.connect(self.toast.hide)
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        self.tray.setToolTip("Myrage Torrents")
        menu = QMenu(self)
        menu.addAction("Abrir", self.restore)
        menu.addAction("Sair", self.close)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda r: self.restore() if r == QSystemTrayIcon.Trigger else None
        )
        self.tray.setVisible(c["tray"])
        self.worker.snapshot.connect(self.render)
        self.worker.notice.connect(self.notify)
        self.worker.completed.connect(self.completed)
        self.worker.finished.connect(self.close)
        self.setMinimumSize(810, 555)
        area = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1480, area.width() - 30), min(850, area.height() - 48))
        self.receiver = Receiver(self)
        self.worker.start()
        QTimer.singleShot(0, self.titlebar)

    def titlebar(self):
        import ctypes

        dark = (
            self.c["theme"] not in (1, 2)
            or self.c["theme"] == 2
            and qApp.styleHints().colorScheme() != Qt.ColorScheme.Light
        )
        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(int(self.winId())),
                20,
                ctypes.byref(ctypes.c_int(int(dark))),
                4,
            )
        except OSError:
            pass

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Resize and obj == self.table.viewport():
            self.empty.setGeometry(obj.rect())
            short = obj.height() < 205
            self.cloud.setVisible(not short)
            self.emptybtn.setVisible(obj.height() > 99)
            self.hint.setVisible(obj.height() > 135)
        return super().eventFilter(obj, e)

    def collapse(self):
        self.manual = True
        self.sidebar(not self.compact)

    def sidebar(self, compact):
        self.compact = compact
        self.side.setFixedWidth(73 if compact else 227)
        self.brand.setVisible(not compact)
        self.connection.parentWidget().setVisible(not compact)
        self.table.setColumnWidth(0, max(190, self.width() - self.side.width() - 841))
        for b in self.nav:
            b.setText("" if compact else "  " + b.toolTip())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if not self.manual or self.width() < 980:
            self.sidebar(self.width() < 1200)
        self.subtitle.setVisible(self.width() > 960)
        self.body.setSpacing(7 if self.height() < 730 else 14)
        self.video.setText(" Abrir vídeo" if self.width() >= 1000 else "")
        self.erase.setText(
            " Excluir permanentemente" if self.width() >= 1030 else " Excluir…"
        )
        for b in self.actions:
            if b == self.actions[3]:
                b.setText(" Remover da fila" if self.width() >= 1030 else " Remover")
                continue
            b.setText(
                ""
                if self.width() < 1420
                else " " + ("Iniciar" if b == self.actions[0] else b.toolTip())
            )
        self.table.setColumnWidth(0, max(190, self.width() - self.side.width() - 841))
        self.text.setFixedHeight(53 if self.height() < 710 else 90)

    def restore(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def changeEvent(self, e):
        super().changeEvent(e)
        if (
            e.type() == QEvent.WindowStateChange
            and self.isMinimized()
            and self.c["tray"]
            and QSystemTrayIcon.isSystemTrayAvailable()
        ):
            QTimer.singleShot(0, self.hide)

    def notify(self, msg):
        self.toast.setText(msg[:110])
        self.toast.adjustSize()
        self.toast.move(
            max(8, self.width() - self.toast.width() - 22),
            self.height() - self.toast.height() - 67,
        )
        self.toast.show()
        self.toast.raise_()
        self.hideToast.start(4300)

    def completed(self, name, path):
        if self.c["notify"]:
            self.notify("Concluído • " + name)
            if self.isHidden():
                self.tray.showMessage("Download concluído", name)
        if self.c["open"]:
            self.folder(path)

    def folder(self, path):
        try:
            Path(path).mkdir(parents=True, exist_ok=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(path)):
                raise OSError()
        except OSError:
            self.notify("Não foi possível abrir a pasta.")

    def navigate(self, i):
        if i == 0:
            self.navChoice = 0
            self.search.clear()
            self.filter(0)
        elif i == 1:
            self.tab(0)
            self.entry.setFocus()
            self.notify("Cole os links ou selecione a aba Arquivo .torrent.")
        elif i <= 6:
            self.navChoice = i
            self.filter(i - 2)
        elif i == 7:
            self.settings()

    def tab(self, n):
        for i, b in enumerate(self.tabs):
            mark(b, n == i)
        self.entry.setPlaceholderText(
            [
                "Cole links Magnet, HTTP(S) ou hashes, um por linha…",
                "Selecione ou arraste arquivos .torrent…",
                "Cole links Magnet ou hashes, um por linha…",
            ][n]
        )
        self.entry.setFocus()
        if n == 1:
            self.choose()

    def choose(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Adicionar torrents",
            str(Path.home() / "Downloads"),
            "Torrents (*.torrent)",
            options=QFileDialog.DontUseNativeDialog,
        )
        if files:
            self.submit(files)

    def clip(self):
        m = QApplication.clipboard().mimeData()
        if m and (m.hasText() or m.hasUrls()):
            self.entry.moveCursor(QTextCursor.End)
            if self.entry.toPlainText():
                self.entry.insertPlainText("\n")
            self.entry.insertFromMimeData(m)
        else:
            self.notify("A área de transferência está vazia.")

    def add(self):
        links = []
        for line in self.entry.toPlainText().splitlines():
            if line.strip():
                links.extend(
                    [line.strip()]
                    if line.strip().strip('"').lower().endswith(".torrent")
                    and not line.startswith("http")
                    else line.split()
                )
        if links:
            self.submit(links)
            self.entry.clear()
        else:
            self.notify("Cole um link ou escolha um arquivo .torrent.")

    def recover(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Retomar de RECUPERADOS")
        dialog.setMinimumWidth(570)
        content = layout(dialog, True, 16, 12)
        form = QFormLayout()
        content.addLayout(form)
        source = QLineEdit()
        source.setPlaceholderText("Cole o magnet ou escolha o arquivo .torrent")
        row = layout()
        row.addWidget(source)

        def choose_torrent():
            filename, _ = QFileDialog.getOpenFileName(dialog, "Escolher torrent", "", "Torrent (*.torrent)")
            if filename:
                source.setText(filename)

        button(row, "Escolher", "folder", choose_torrent)
        form.addRow("Magnet ou .torrent", row)
        root = Path(self.c["folder"]) / "BAIXANDO" / "RECUPERADOS"
        destination = QLineEdit()
        destination.setReadOnly(True)
        row = layout()
        row.addWidget(destination)

        def choose_destination():
            chosen = QFileDialog.getExistingDirectory(dialog, "Escolher pasta recuperada", str(root))
            if chosen:
                if Path(chosen).resolve().parent != root.resolve():
                    QMessageBox.warning(dialog, "Pasta recuperada", "Selecione uma das pastas dentro de RECUPERADOS.")
                    return
                destination.setText(chosen)

        button(row, "Escolher", "folder", choose_destination)
        form.addRow("Pasta recuperada", row)
        row = layout()
        content.addLayout(row)
        row.addStretch()
        button(row, "Cancelar", "close", dialog.reject)
        confirm = button(row, "Verificar e retomar", "check", dialog.accept, "primary")

        def update_button():
            confirm.setEnabled(bool(source.text().strip() and destination.text()))

        source.textChanged.connect(update_button)
        destination.textChanged.connect(update_button)
        update_button()
        if dialog.exec():
            self.search.clear()
            self.filter(0)
            self.worker.send("recover", (source.text().strip(), destination.text(), self.c["folder"]))
        dialog.deleteLater()

    def submit(self, links):
        self.search.clear()
        self.filter(0)
        self.worker.send("add", links)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.submit(
            [
                u.toLocalFile() if u.isLocalFile() else u.toString()
                for u in e.mimeData().urls()
            ]
        )
        e.acceptProposedAction()

    def setlimit(self, n):
        self.c["limit"] = n
        self.worker.send("prefs", self.c.copy())

    def filter(self, n):
        for i, w in enumerate(self.cards):
            mark(w, i == n)
        for i, w in enumerate(self.nav):
            mark(
                w,
                i == (n + 2 if n or self.navChoice == 2 else 0),
            )
        self.proxy.mode = n
        self.proxy.query = self.search.text().casefold().strip()
        self.proxy.invalidateFilter()
        self.counter()

    def counter(self):
        n = self.proxy.rowCount()
        self.count.setText(f"Fila de downloads ({n})")
        self.empty.setVisible(n == 0)
        self.emptytitle.setText(
            "Nenhum download na fila" if not self.rows else "Nenhum resultado"
        )
        self.hint.setText(
            "Adicione um link Magnet, escolha um arquivo .torrent\nou arraste e solte aqui para começar."
            if not self.rows
            else "Altere a busca ou selecione outro filtro."
        )

    def hover(self, i):
        self.draw.hover = i.row()
        self.table.viewport().update()

    def selected(self):
        return [
            self.model.rows[self.proxy.mapToSource(i).row()]
            for i in self.table.selectionModel().selectedRows()
            if i.isValid()
        ]

    def selection(self, *args):
        self.enable()
        self.focus_job()

    def focus_job(self, *args):
        rows = self.selected()
        visible = len(rows) == 1 and self.expanded
        self.details.setVisible(visible)
        self.target = (rows[0]["id"] if visible else 0, self.bar.currentIndex())
        self.text.clear()
        self.worker.send("focus", self.target)

    def enable(self):
        r = self.selected()
        ok = [
            any(not x["done"] and not x["active"] for x in r),
            any(
                not x["paused"] and not x["error"] and (not x["done"] or x["active"])
                for x in r
            ),
            any(x["paused"] or x["error"] for x in r),
            bool(r),
            len(r) == 1 and bool(r[0]["dest"]),
            len(r) == 1,
            any(x["done"] for x in self.rows),
        ]
        self.erase.setEnabled(bool(r) and all(x["valid"] and x["dest"] for x in r))
        self.video.setVisible(len(r) == 1 and bool(r[0]["videos"]))
        for b, v in zip(self.actions, ok):
            b.setEnabled(v)

    def toggle(self):
        self.expanded = not self.expanded
        self.focus_job()

    def open_media(self):
        rows = self.selected()
        if len(rows) != 1:
            return
        row = rows[0]
        videos = row["videos"]
        if not videos:
            return self.open_selected()
        index = 0
        if len(videos) > 1:
            dlg = QDialog(self)
            dlg.setWindowTitle("Escolher vídeo")
            dlg.resize(620, 360)
            l = layout(dlg, True, 16, 12)
            label(l, "Qual vídeo você quer assistir?", "h")
            lst = QListWidget()
            lst.setStyleSheet(
                "QListWidget::item{padding:8px} QListWidget::item:selected{background:#881B3D;color:white}"
            )
            l.addWidget(lst)
            for length, rel in videos:
                item = QListWidgetItem(size(length) + "    " + rel)
                item.setToolTip(rel)
                lst.addItem(item)
            lst.setCurrentRow(0)
            lst.itemDoubleClicked.connect(lambda *_: dlg.accept())
            h = frame(l)
            h.addStretch()
            button(h, "Cancelar", "close", dlg.reject)
            button(h, "Abrir vídeo", "play", dlg.accept, "primary").setDefault(True)
            accepted = dlg.exec()
            index = lst.currentRow()
            dlg.deleteLater()
            if not accepted or index < 0:
                return
        try:
            length, rel = videos[index]
            path = video_path(row["dest"], rel, length)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                self.notify(
                    "Escolha um reprodutor padrão no Windows para esse formato."
                )
        except (OSError, RuntimeError, ValueError):
            self.notify(
                "Vídeo indisponível. Confira se o arquivo foi movido ou alterado."
            )

    def open_selected(self):
        r = self.selected()
        if r and r[0]["dest"]:
            self.folder(r[0]["dest"])

    def menu(self, p):
        idx = self.table.indexAt(p)
        if not idx.isValid():
            return
        if not self.table.selectionModel().isSelected(idx):
            self.table.selectRow(idx.row())
        m = QMenu(self)
        if len(self.selected()) == 1 and self.selected()[0]["videos"]:
            m.addAction(icon("play", green), "Abrir vídeo", self.open_media)
            m.addSeparator()
        for i in (0, 1, 2, 4, 5):
            b = self.actions[i]
            a = m.addAction(b.icon(), b.toolTip())
            a.setEnabled(b.isEnabled())
            a.triggered.connect(lambda checked=False, n=i: self.act(n))
        m.addSeparator()
        remove = m.addAction(icon("close"), "Remover da fila    Del")
        remove.triggered.connect(lambda: self.act(3))
        delete = m.addAction(
            icon("trash", "#F47282"), "Excluir permanentemente…    Shift+Del"
        )
        delete.setEnabled(self.erase.isEnabled())
        delete.triggered.connect(lambda: self.permanent())
        m.exec(self.table.viewport().mapToGlobal(p))
        m.deleteLater()

    def act(self, n):
        rows = self.selected()
        ids = [r["id"] for r in rows]
        if n < 3:
            self.worker.send(["start", "pause", "resume"][n], ids)
        elif n == 4:
            self.open_selected()
        elif n == 5:
            self.toggle()
        elif n == 6:
            self.worker.send("remove", [r["id"] for r in self.rows if r["done"]])
        elif ids:
            m = QMessageBox(self)
            m.setWindowTitle("Remover torrents")
            m.setText(
                f"Remover {len(ids)} item(ns) da fila? Os arquivos ficarão no disco."
            )
            keep = m.addButton("Remover da fila", QMessageBox.AcceptRole)
            cancel = m.addButton("Cancelar", QMessageBox.RejectRole)
            m.setDefaultButton(cancel)
            m.exec()
            if m.clickedButton() == keep:
                self.worker.send("remove", ids)
            m.deleteLater()

    def permanent(self, rows=None):
        if rows is None:
            rows = self.selected()
        if not rows:
            return
        if not all(x["valid"] and x["dest"] for x in rows):
            self.notify("Aguarde os dados dos arquivos ou use Remover da fila.")
            return
        confirm = QMessageBox(self)
        confirm.setWindowTitle("Excluir permanentemente")
        confirm.setTextFormat(Qt.PlainText)
        confirm.setText("Excluir os arquivos do disco e remover da fila?")
        preview = "\n".join(x["name"][:75] for x in rows[:4])
        if len(rows) > 4:
            preview += f"\n… e mais {len(rows) - 4}"
        if len(rows) == 1:
            preview += "\n" + rows[0]["dest"]
        confirm.setInformativeText(
            preview
            + "\n\nOs arquivos completos e parciais serão apagados sem passar pela Lixeira. Esta ação não pode ser desfeita."
        )
        confirm.setDetailedText("\n\n".join(x["name"] + "\n" + x["dest"] for x in rows))
        yes = confirm.addButton("Excluir permanentemente", QMessageBox.DestructiveRole)
        cancel = confirm.addButton("Cancelar", QMessageBox.RejectRole)
        confirm.setDefaultButton(cancel)
        confirm.setEscapeButton(cancel)
        confirm.exec()
        if confirm.clickedButton() == yes:
            self.worker.send("delete", [x["id"] for x in rows])
        confirm.deleteLater()

    def render(self, s):
        rows, d, u, peers, dht, nodes, listening, target, detail = s
        self.rows = rows
        self.model.sync(rows)
        self.counter()
        self.enable()
        for lab, value in zip(
            self.metrics,
            [
                size(d) + "/s",
                str(sum(r["status"] == "Aguardando" for r in rows)),
                str(peers),
            ],
        ):
            lab.setText(value)
        self.conn.setText(
            "●  "
            + (
                "Conectado"
                if peers or nodes
                else "Em escuta"
                if listening
                else "Sem conexão"
            )
        )
        self.conn.setStyleSheet("color:" + (green if peers or nodes else gray))
        self.dht.setText(
            ("DHT ativo" if dht else "DHT inativo")
            + f"  ·  {peers} "
            + ("par" if peers == 1 else "pares")
        )
        for i, w in enumerate(self.totals):
            n = sum(flags(r)[i] for r in rows)
            w.setText(str(n) + (" torrent" if n == 1 else " torrents"))
        if target == self.target and detail != self.text.toPlainText():
            pos = self.text.verticalScrollBar().value()
            self.text.setPlainText(detail)
            self.text.verticalScrollBar().setValue(pos)

    def closeEvent(self, e):
        if self.worker.isRunning():
            e.ignore()
            if not self.closing:
                self.closing = True
                self.setEnabled(False)
                self.notify("Salvando a fila e o progresso…")
                self.worker.send("quit")
        else:
            self.tray.hide()
            e.accept()
            QApplication.quit()

    def settings(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Configurações")
        dlg.resize(650, 425)
        outer = layout(dlg, True, 16, 14)
        pages = QTabWidget()
        outer.addWidget(pages)
        controls = {}

        def page(name):
            w = QWidget()
            pages.addTab(w, name)
            form = QFormLayout(w)
            form.setSpacing(15)
            form.setContentsMargins(20, 20, 20, 20)
            return form

        def add(key, name, low=0, high=2097151):
            value = self.c[key]
            if isinstance(value, bool):
                w = QCheckBox(name)
                w.setChecked(value)
                form.addRow(w)
            elif key == "theme":
                w = QComboBox()
                w.addItems(["Escuro", "Claro", "Do sistema", *palettes])
                w.setCurrentIndex(value)
                form.addRow(name, w)
            else:
                w = number(value, low, high)
                form.addRow(name, w)
            controls[key] = w

        form = page("Geral")
        add("theme", "Tema")
        add("start", "Iniciar com o Windows")
        add("tray", "Minimizar para a bandeja do sistema")
        add("notify", "Notificar ao concluir um download")
        add(
            "watch",
            "Adicionar novos arquivos .torrent de Downloads com o programa aberto",
        )
        assoc = QPushButton("Configurar links Magnet e arquivos .torrent no Windows")

        def associate():
            try:
                register()
                os.startfile(
                    "ms-settings:defaultapps?registeredAppUser=Myrage%20Torrents"
                )
            except OSError:
                QMessageBox.warning(
                    dlg,
                    "Myrage Torrents",
                    "Não foi possível abrir os aplicativos padrão do Windows.",
                )

        assoc.clicked.connect(associate)
        form.addRow(assoc)
        form = page("Downloads")
        h = layout()
        path = QLineEdit(self.c["folder"])
        h.addWidget(path)
        button(
            h,
            "",
            "folder",
            lambda: path.setText(
                QFileDialog.getExistingDirectory(
                    dlg, "Pasta padrão", path.text(), QFileDialog.DontUseNativeDialog
                )
                or path.text()
            ),
            "",
            "Escolher pasta",
        )
        form.addRow("Pasta para novos torrents", h)
        add("limit", "Downloads simultâneos", 1, 2147483647)
        add("down", "Download em KB/s (0 = sem limite)")
        add("open", "Abrir pasta ao concluir")
        form = page("Fila")
        add("skip_enabled", "Pular downloads lentos ou sem dados")
        toggle = controls["skip_enabled"]
        for key, title, unit, maximum in (
            ("idle_seconds", "Tempo sem receber dados", " s", 3600),
            ("slow_seconds", "Período para medir a velocidade média", " s", 3600),
            ("slow_kib", "Velocidade média mínima", " KiB/s", 1048576),
        ):
            add(key, title, 1, maximum)
            field = controls[key]
            field.setSuffix(unit)
            field.setButtonSymbols(QAbstractSpinBox.UpDownArrows)
            field.setEnabled(toggle.isChecked())
            toggle.toggled.connect(field.setEnabled)
        note = QLabel(
            "Se houver outro download aguardando, o item vai para o fim da fila "
            "quando ficar sem dados pelo tempo escolhido ou quando a média ficar "
            "abaixo do mínimo. O progresso é mantido."
        )
        note.setWordWrap(True)
        form.addRow(note)
        form = page("Conexão")
        add("port", "Porta (0 = automática)", 0, 65535)
        add("connections", "Máximo de conexões", 2, 100000)
        add("dht", "Descoberta de pares por DHT")
        add("pex", "Troca de pares (PEX)")
        add("nat", "Mapeamento de portas via UPnP e NAT-PMP")
        form = page("BitTorrent")
        add("fifo", "Priorizar os mais antigos (desmarque para priorizar os novos)")
        form.addRow(QLabel("Somente download • Envio de arquivos bloqueado"))
        h = frame(outer)
        h.addStretch()
        button(h, "Cancelar", "close", dlg.reject)
        button(h, "Salvar", "check", dlg.accept, "primary")
        if not dlg.exec():
            dlg.deleteLater()
            return
        dlg.deleteLater()
        new = {
            k: w.isChecked()
            if isinstance(w, QCheckBox)
            else w.currentIndex()
            if isinstance(w, QComboBox)
            else w.value()
            for k, w in controls.items()
        }
        try:
            folder = Path(path.text())
            if not folder.is_absolute():
                raise ValueError()
            folder.mkdir(parents=True, exist_ok=True)
            new["folder"] = str(folder)
            if new["start"] != self.c["start"]:
                with winreg.CreateKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run",
                ) as k:
                    if new["start"]:
                        cmd = '"' + sys.executable + '"'
                        if not getattr(sys, "frozen", False):
                            cmd += ' "' + str(Path(__file__).resolve()) + '"'
                        winreg.SetValueEx(k, "Myrage Torrents", 0, winreg.REG_SZ, cmd)
                    else:
                        try:
                            winreg.DeleteValue(k, "Myrage Torrents")
                        except FileNotFoundError:
                            pass
        except (OSError, ValueError):
            self.notify("Confira a pasta e as permissões do Windows.")
            return

        self.c = new
        self.receiver.configure()
        self.tray.setVisible(new["tray"])
        theme(new["theme"])
        self.titlebar()
        self.limit.blockSignals(True)
        self.limit.setValue(new["limit"])
        self.limit.blockSignals(False)
        self.worker.send("prefs", new.copy())
        self.notify("Configurações salvas.")


def video_path(dest, rel, length):
    import ctypes

    base = Path(dest)
    if not base.is_absolute() or Path(rel).anchor:
        raise ValueError("Caminho inválido")
    raw = os.path.normpath(str(base / rel))
    prefix = "\\\\?\\"

    def extended(path):
        if path.startswith(prefix):
            return path
        if path.startswith("\\\\"):
            return prefix + "UNC\\" + path[2:]
        return prefix + path

    root = Path(extended(str(base))).resolve(strict=True)
    path = Path(extended(raw)).resolve(strict=True)
    if (not path.is_relative_to(root) or path.suffix.lower() not in VIDEO_TYPES
            or not path.is_file() or path.stat().st_size != length):
        raise OSError("Vídeo inválido")

    # Players without long-path support need a shorter Windows alias.
    buffer = ctypes.create_unicode_buffer(32768)
    if raw.startswith(prefix) or len(raw) >= 248:
        count = ctypes.windll.kernel32.GetShortPathNameW(str(path), buffer, len(buffer))
        if 0 < count < len(buffer):
            short = buffer.value
            if short.startswith(prefix + "UNC\\"):
                short = "\\\\" + short[len(prefix + "UNC\\"):]
            elif short.startswith(prefix):
                short = short[len(prefix):]
            if len(short) < 260:
                return Path(short)
        return path
    return Path(raw)


def setup(app):
    app.setStyle("Fusion")
    app.setApplicationName("Myrage Torrents")
    QLocale.setDefault(QLocale(QLocale.Portuguese, QLocale.Brazil))
    trans = QTranslator(app)
    if trans.load("qtbase_pt_BR", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(trans)


if __name__ == "__main__":
    incoming = sys.argv[1:]
    app = QApplication([sys.argv[0]])
    setup(app)
    home.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(home / "app.lock"))
    if not lock.tryLock(150):
        forward(incoming)
        sys.exit()
    if incoming:
        forward(incoming)
    try:
        c, items = read_state()
    except Exception:
        QMessageBox.warning(
            None,
            "Myrage Torrents",
            "Não foi possível ler a fila salva. O arquivo foi preservado.",
        )
        sys.exit()
    theme(c["theme"])
    w = Window(c, items)
    w.show()
    from updates import check
    check(w)
    app.styleHints().colorSchemeChanged.connect(lambda _: theme(w.c["theme"]))
    sys.exit(app.exec())
