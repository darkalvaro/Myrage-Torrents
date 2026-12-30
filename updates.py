import base64
import hashlib
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QDialog, QLabel, QMessageBox, QProgressBar, QVBoxLayout

VERSION = "6.4.0"
REPO = "darkalvaro/Myrage-Torrents"
ASSET = "Myrage-Torrents.exe"

INSTALL = r"""
$ErrorActionPreference = 'Stop'
$target = $env:MYRAGE_UPDATE_TARGET
$staged = $env:MYRAGE_UPDATE_STAGED
$dir = [IO.Path]::GetDirectoryName($staged)
$backup = [IO.Path]::Combine($dir, 'anterior.exe')
try {
    Wait-Process -Id ([int]$env:MYRAGE_UPDATE_PID) -Timeout 120 -ErrorAction SilentlyContinue
    for ($attempt = 0; ; $attempt++) {
        try {
            [IO.File]::Replace($staged, $target, $backup)
            break
        } catch {
            if ($attempt -ge 40) { throw }
            Start-Sleep -Milliseconds 500
        }
    }
    try {
        Start-Process -FilePath $target
    } catch {
        [IO.File]::Replace($backup, $target, $null)
        throw
    }
    Remove-Item -LiteralPath $backup -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $dir -ErrorAction SilentlyContinue
} catch {
    Add-Type -AssemblyName System.Windows.Forms
    [void][Windows.Forms.MessageBox]::Show(
        'Não foi possível instalar a atualização. Abra o Myrage Torrents e tente novamente.',
        'Myrage Torrents')
}
"""


def version(tag):
    if isinstance(tag, str) and re.fullmatch(r"[vV]?\d{1,6}(?:\.\d{1,6}){1,3}", tag):
        parts = list(map(int, tag.lstrip("vV").split(".")))
        return tuple(parts + [0] * (4 - len(parts)))
    return (0,) * 4


def latest():
    request = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/releases/latest",
        headers={"User-Agent": "Myrage-Torrents"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        release = json.load(response)
    tag = release.get("tag_name")
    if version(tag) <= version(VERSION):
        return None
    expected_url = f"https://github.com/{REPO}/releases/download/{tag}/{ASSET}"
    for asset in release.get("assets", []):
        if (asset.get("browser_download_url") == expected_url
                and re.fullmatch(r"sha256:[0-9a-f]{64}", asset.get("digest") or "")
                and 0 < asset.get("size", 0) <= 256 * 1024**2):
            return asset | {"version": tag.lstrip("vV")}
    return None


def download(asset, target):
    directory = Path(tempfile.mkdtemp(prefix=".myrage-update-", dir=target.parent))
    staged = directory / ASSET
    digest = hashlib.sha256()
    received = 0
    try:
        with urllib.request.urlopen(asset["browser_download_url"], timeout=20) as response:
            with staged.open("wb") as output:
                while chunk := response.read(256 * 1024):
                    received += len(chunk)
                    if received > asset["size"]:
                        raise ValueError("Download maior que o esperado")
                    digest.update(chunk)
                    output.write(chunk)
        if received != asset["size"] or "sha256:" + digest.hexdigest() != asset["digest"]:
            raise ValueError("Download incompleto ou inválido")
        return staged
    except Exception:
        shutil.rmtree(directory, ignore_errors=True)
        raise


def install(target, staged):
    command = base64.b64encode(INSTALL.encode("utf-16le")).decode("ascii")
    env = dict(os.environ, MYRAGE_UPDATE_TARGET=str(target),
               MYRAGE_UPDATE_STAGED=str(staged), MYRAGE_UPDATE_PID=str(os.getpid()),
               PYINSTALLER_RESET_ENVIRONMENT="1")
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    return subprocess.Popen([str(shell), "-NoProfile", "-EncodedCommand", command], env=env,
                            creationflags=subprocess.CREATE_NO_WINDOW)


def background(window, operation, on_done):
    results = queue.Queue()

    def run():
        try:
            results.put((operation(), None))
        except Exception as error:
            results.put((None, error))

    timer = QTimer(window)

    def poll():
        try:
            value, error = results.get_nowait()
        except queue.Empty:
            return
        timer.stop()
        timer.deleteLater()
        on_done(value, error)

    timer.timeout.connect(poll)
    timer.start(150)
    threading.Thread(target=run, daemon=True).start()


def check(window):
    if not getattr(sys, "frozen", False):
        return

    def offer(asset, error):
        if error or not asset or window.closing:
            return
        box = QMessageBox(window)
        box.setWindowTitle("Atualização disponível")
        box.setText(f"A versão {asset['version']} está disponível. Deseja atualizar?")
        yes = box.addButton("Sim", QMessageBox.YesRole)
        no = box.addButton("Não", QMessageBox.NoRole)
        box.setDefaultButton(no)
        box.setEscapeButton(no)

        def answer(_):
            accepted = box.clickedButton() == yes
            box.deleteLater()
            if not accepted or window.closing:
                return
            target = Path(sys.executable).resolve()
            progress = QDialog(window)
            progress.setWindowTitle("Atualizando…")
            progress.setWindowFlag(Qt.WindowCloseButtonHint, False)
            progress.setWindowModality(Qt.WindowModal)
            progress.setMinimumWidth(320)
            content = QVBoxLayout(progress)
            status = QLabel(f"Baixando a versão {asset['version']}…")
            content.addWidget(status)
            bar = QProgressBar()
            bar.setRange(0, 0)
            content.addWidget(bar)
            progress.show()

            def ready(staged, error):
                if not error and not window.closing:
                    try:
                        install(target, staged)
                    except OSError as failure:
                        error = failure
                    else:
                        status.setText("Salvando a fila e reiniciando…")
                        window.close()
                        return
                progress.close()
                progress.deleteLater()
                if staged:
                    shutil.rmtree(staged.parent, ignore_errors=True)
                if error and not window.closing:
                    QMessageBox.warning(window, "Atualização", "Não foi possível atualizar. Tente novamente ao reabrir o aplicativo.")

            background(window, lambda: download(asset, target), ready)

        box.finished.connect(answer)
        box.open()

    background(window, latest, offer)
