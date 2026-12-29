import os, sys, winreg, ctypes, json, uuid, time
from pathlib import Path
from PySide6.QtCore import QTimer, QFileSystemWatcher, QStandardPaths, QObject
from motor import home, normalize

NAME = "Myrage Torrents"


def register():
    exe = sys.executable
    launch = '"' + exe + '"'
    if not getattr(sys, "frozen", False):
        launch += ' "' + str(Path(__file__).with_name("myrage.py")) + '"'

    def put(path, key, value):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as k:
            winreg.SetValueEx(k, key, 0, winreg.REG_SZ, value)

    cap = r"Software\Myrage Torrents\Capabilities"
    put(cap, "ApplicationName", NAME)
    put(cap, "ApplicationDescription", "Gerenciador de downloads BitTorrent")
    put(cap + r"\FileAssociations", ".torrent", "MyrageTorrents.File")
    put(cap + r"\URLAssociations", "magnet", "MyrageTorrents.Magnet")
    put(r"Software\RegisteredApplications", NAME, cap)
    classes = "Software\\Classes\\"
    for tag in ("MyrageTorrents.File", "MyrageTorrents.Magnet", "magnet"):
        k = classes + tag
        if tag == "magnet":
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CLASSES_ROOT, r"magnet\shell\open\command"
                ) as old:
                    if (
                        "myrage torrents.exe"
                        not in winreg.QueryValueEx(old, "")[0].lower()
                    ):
                        continue
            except FileNotFoundError:
                pass
        put(k, "", "Arquivo BitTorrent" if tag.endswith("File") else "URL:Magnet")
        if not tag.endswith("File"):
            put(k, "URL Protocol", "")
        put(k + r"\DefaultIcon", "", f'"{exe}",0')
        put(k + r"\shell\open\command", "", launch + ' "%1"')
    k = classes + ".torrent"
    try:
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, ".torrent") as old:
            existing = winreg.QueryValueEx(old, "")[0]
    except FileNotFoundError:
        existing = ""
    if not existing:
        put(k, "", "MyrageTorrents.File")
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, k + r"\OpenWithProgids") as key:
        winreg.SetValueEx(key, "MyrageTorrents.File", 0, winreg.REG_NONE, b"")
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)


def accepted(link):
    try:
        if not isinstance(link, str) or len(link) > 32768:
            return False
        if link.lower().startswith("magnet:?"):
            normalize(link)
            return True
        p = Path(link)
        return (
            len(p.drive) == 2
            and p.is_absolute()
            and p.suffix.lower() == ".torrent"
            and p.is_file()
        )
    except Exception:
        return False


def forward(links):
    inbox = home / "entradas"
    inbox.mkdir(exist_ok=True)
    f = inbox / (uuid.uuid4().hex + ".tmp")
    f.write_text(json.dumps(links), encoding="utf8")
    f.replace(f.with_suffix(".json"))


class Receiver(QObject):
    def __init__(self, w, folder=None):
        super().__init__(w)
        self.w = w
        self.folder = folder or Path(
            QStandardPaths.writableLocation(QStandardPaths.DownloadLocation)
        )
        self.inbox = home / "entradas"
        self.inbox.mkdir(exist_ok=True)
        self.watcher = QFileSystemWatcher(self)
        self.watcher.addPath(str(self.inbox))
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.scan)
        self.watcher.directoryChanged.connect(self.changed)
        self.configure()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.receive)
        self.timer.start(1500)
        QTimer.singleShot(0, self.receive)

    def files(self):
        try:
            return {
                p
                for p in self.folder.glob("*.torrent")
                if not p.is_symlink() and p.is_file()
            }
        except OSError:
            return set()

    def configure(self):
        self.debounce.stop()
        if str(self.folder) in self.watcher.directories():
            self.watcher.removePath(str(self.folder))
        self.seen = set()
        if self.w.c["watch"]:
            self.seen = self.files()
            self.watcher.addPath(str(self.folder))

    def changed(self, path):
        if Path(path) == self.inbox:
            self.receive()
        else:
            self.debounce.start(950)

    def scan(self):
        if self.w.closing or not self.w.c["watch"]:
            return
        current = self.files()
        new = current - self.seen
        self.seen = current
        ready = []
        for p in sorted(new):
            try:
                if (
                    p.stat().st_size == 0
                    or p.with_suffix(".torrent.crdownload").exists()
                    or p.with_suffix(".torrent.part").exists()
                ):
                    self.seen.discard(p)
                    continue
                ready.append(str(p))
            except OSError:
                pass
        if ready:
            self.w.submit(ready)

    def receive(self):
        if self.w.closing:
            return
        for path in self.inbox.glob("*.json"):
            try:
                links = json.loads(path.read_text(encoding="utf8"))
                path.unlink()
                good = [s for s in links if accepted(s)]
                if links and not good:
                    self.w.notify("Link Magnet ou arquivo .torrent inválido.")
                if good:
                    self.w.submit(good)
                if self.w.isMinimized() or self.w.isHidden():
                    self.w.restore()
                else:
                    self.w.raise_()
                    self.w.activateWindow()
            except (ValueError, OSError, TypeError):
                pass
