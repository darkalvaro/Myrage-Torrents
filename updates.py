import json
import re
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
from PySide6.QtWidgets import QMessageBox

VERSION = "6.1.0"
REPO = "darkalvaro/Myrage-Torrents"


def version(tag):
    if isinstance(tag, str) and re.fullmatch(r"[vV]?\d{1,6}(?:\.\d{1,6}){1,3}", tag):
        parts = list(map(int, tag.lstrip("vV").split(".")))
        return tuple(parts + [0] * (4 - len(parts)))
    return (0,) * 4


def check(window):
    manager = QNetworkAccessManager(window)
    request = QNetworkRequest(QUrl(f"https://api.github.com/repos/{REPO}/releases/latest"))
    request.setRawHeader(b"User-Agent", b"Myrage-Torrents")
    request.setTransferTimeout(10000)
    reply = manager.get(request)

    def finished():
        manager.deleteLater()
        if reply.attribute(QNetworkRequest.HttpStatusCodeAttribute) != 200:
            return
        try:
            tag = json.loads(bytes(reply.readAll())).get("tag_name")
        except (ValueError, AttributeError):
            return
        if version(tag) > version(VERSION) and not window.closing:
            box = QMessageBox(window)
            box.setWindowTitle("Atualização disponível")
            box.setText(f"Myrage Torrents {tag} disponível. Você usa a versão {VERSION}.")
            button = box.addButton("Ver no GitHub", QMessageBox.AcceptRole)
            box.addButton("Depois", QMessageBox.RejectRole)
            button.clicked.connect(lambda: QDesktopServices.openUrl(
                QUrl(f"https://github.com/{REPO}/releases/tag/{tag}")))
            box.open()
    reply.finished.connect(finished)
