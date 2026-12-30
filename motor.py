import hashlib, json, os, queue, threading, time, urllib.request, urllib.parse, re
import shutil
from pathlib import Path
from collections import deque
from types import SimpleNamespace
import libtorrent as lt
from PySide6.QtCore import QThread, Signal

root = Path(os.environ["LOCALAPPDATA"])
home = root / "Myrage Torrents"
state = home / "gerenciador.json"
downloads = Path.home() / "Downloads"
defaults = dict(
    folder=str(downloads / "Myrage Torrents"),
    watch=True,
    limit=10,
    down=0,
    port=0,
    connections=400,
    dht=True,
    pex=True,
    nat=False,
    fifo=True,
    skip_enabled=True,
    idle_seconds=60,
    slow_seconds=90,
    slow_kib=64,
    theme=0,
    tray=False,
    notify=True,
    start=False,
    open=False,
)


def size(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return (f"{n:.1f}" if n % 1 else str(int(n))).replace(".", ",") + " " + unit
        n /= 1024


def duration(n):
    if n < 0:
        return "—"
    h, r = divmod(int(n), 3600)
    return f"{h:02}:{r // 60:02}:{r % 60:02}"


def atomic(path, data):
    tmp = path.with_suffix(".tmp")
    with tmp.open("wb") as output:
        output.write(data)
        output.flush()
        os.fsync(output.fileno())
    tmp.replace(path)


def backup_path(path):
    return path.with_suffix(path.suffix + ".bak")


def read_saved(path, decode):
    for candidate in (path, backup_path(path)):
        try:
            return decode(candidate.read_bytes())
        except Exception:
            if candidate == backup_path(path):
                raise


def save_durable(path, data, decode):
    try:
        previous = path.read_bytes()
        decode(previous)
    except Exception:
        if not backup_path(path).exists():
            atomic(backup_path(path), data)
    else:
        atomic(backup_path(path), previous)
    atomic(path, data)


def cache(link):
    return home / (hashlib.sha256(link.encode()).hexdigest() + ".resume")


def read_state():
    home.mkdir(parents=True, exist_ok=True)
    for path in [
        state,
        root / "FluxoTorrent" / "gerenciador.json",
        root / "Myrage Torrent" / "fila.json",
        root / "FluxoTorrent" / "fila.json",
    ]:
        if path.exists() or backup_path(path).exists():
            d = read_saved(path, json.loads)
            if path.name == state.name:
                prefs = {k: d["prefs"].get(k, v) for k, v in defaults.items()}
                if path != state:
                    if prefs["folder"] == str(downloads / "FluxoTorrent"):
                        prefs["folder"] = defaults["folder"]
                    if prefs["connections"] == 200:
                        prefs["connections"] = 400
                    prefs["down"] = 0
                return prefs, d["jobs"]
            return defaults | dict(
                limit=d["limit"],
                folder=str(downloads / path.parent.name)
                if d["jobs"]
                else defaults["folder"],
            ), [dict(link=l, paused=p) for l, p in d["jobs"]]
    return defaults.copy(), []


def normalize(link):
    link = link.strip().strip('"')
    if re.fullmatch("[a-fA-F0-9]{40}", link):
        link = "magnet:?xt=urn:btih:" + link
    if link.lower().startswith("magnet:?"):
        p = lt.parse_magnet_uri(link)
        return link, p.name or "Magnet · " + str(p.info_hashes.get_best())[:12]
    u = urllib.parse.urlsplit(link)
    if (
        u.scheme in ("https", "http")
        and u.hostname
        and not any(x.isspace() for x in link)
    ):
        _ = u.port
        return link, urllib.parse.unquote(u.path.split("/")[-1]) or u.hostname
    if Path(link).is_absolute() and link.lower().endswith(".torrent"):
        return link, Path(link).name
    raise ValueError()


def download_folder(folder, name, key, done=False):
    parent = Path(folder) / ("CONCLUIDOS" if done else "BAIXANDO")
    title = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")[:65].rstrip(" .")
    if not title or Path(title).is_reserved():
        title = "Torrent"
    return parent / f"{title} ({key[:16]})"


def recovered_path(folder, dest):
    return Path(dest).resolve().parent == (Path(folder) / "BAIXANDO" / "RECUPERADOS").resolve()


def remove_download_folder(job, jobs):
    folder = Path(job.dest)
    key = job.key[:16]
    parents = (Path(job.folder) / "BAIXANDO", Path(job.folder) / "CONCLUIDOS")
    if (
        folder.parent in parents
        and key and (folder.name == key or folder.name.endswith(f" ({key})"))
        and not folder.is_symlink() and not folder.is_junction()
        and folder.resolve() == folder.parent.resolve() / folder.name
        and not any(other is not job and other.dest
                    and Path(other.dest).resolve().is_relative_to(folder.resolve())
                    for other in jobs)
    ):
        # Win32's extended path prefix also covers deeply nested files.
        if folder.exists():
            absolute = str(folder.resolve())
            extended = "\\\\?\\UNC\\" + absolute[2:] if absolute.startswith("\\\\") else "\\\\?\\" + absolute
            shutil.rmtree(extended)
        return True
    return False


def prepare(link, folder, dest):
    recovering = bool(dest and recovered_path(folder, dest))
    p = None
    for path in (
        (
            cache(link),
            root / "FluxoTorrent" / cache(link).name,
            root / "Myrage Torrent" / cache(link).name,
        )
        if dest or not Path(link[:2]).drive
        else ()
    ):
        try:
            p = read_saved(path, lt.read_resume_data)
            if recovering and Path(p.save_path) != Path(dest):
                p = None
                continue
            break
        except Exception:
            pass
    if p is None:
        if link.lower().startswith("magnet:?"):
            p = lt.parse_magnet_uri(link)
            p.url_seeds = []
            p.http_seeds = []
            p.file_priorities = []
        else:
            with (
                urllib.request.urlopen(link, timeout=18)
                if link.lower().startswith(("http:", "https:"))
                else open(link, "rb")
            ) as r:
                data = r.read(8388609)
            if len(data) > 8388608:
                raise ValueError("Arquivo maior que 8 MB")
            p = lt.add_torrent_params()
            p.ti = lt.torrent_info(data)
    key = str((p.ti.info_hashes() if p.ti else p.info_hashes).get_best())
    path = Path(dest) if dest else download_folder(folder, p.ti.name() if p.ti else p.name, key)
    if recovering and re.fullmatch("[0-9a-f]{16}", path.name) and path.name != key[:16]:
        raise ValueError("O magnet ou .torrent não corresponde à pasta escolhida.")
    if dest and (recovering or path.parent.name == "BAIXANDO"):
        completed = Path(folder) / "CONCLUIDOS" / path.name
        if completed.is_dir() and (not path.exists() or not any(path.iterdir())):
            path = completed
    if (
        not dest
        and Path(folder) == downloads / "Myrage Torrent"
        and (downloads / "FluxoTorrent" / key[:16]).is_dir()
    ):
        path = downloads / "FluxoTorrent" / key[:16]
    path.mkdir(parents=True, exist_ok=True)
    p.save_path = str(path)
    p.flags &= ~lt.torrent_flags.auto_managed
    p.flags |= lt.torrent_flags.paused
    return p, key


def settings(c):
    return dict(
        connection_speed=50,
        max_out_request_queue=1500,
        enable_outgoing_tcp=True,
        enable_outgoing_utp=True,
        listen_interfaces=f"0.0.0.0:{c['port']},[::]:{c['port']}",
        download_rate_limit=c["down"] * 1024,
        choking_algorithm=int(lt.choking_algorithm_t.fixed_slots_choker),
        unchoke_slots_limit=0,
        allowed_fast_set_size=0,
        seeding_outgoing_connections=False,
        connections_limit=c["connections"],
        enable_dht=c["dht"],
        enable_upnp=c["nat"],
        enable_natpmp=c["nat"],
        ssrf_mitigation=True,
    )


VIDEO_TYPES = set(
    ".mp4 .mkv .avi .webm .mov .m4v .mpeg .mpg .wmv .flv .ts .mts .m2ts .vob .ogv .3gp .divx .rmvb .asf .mxf .m2v .f4v".split()
)


def video_list(handle):
    ti = handle.torrent_file()
    files = ti.files()
    items = []
    for i in range(files.num_files()):
        path = files.file_path(i)
        if Path(path).suffix.lower() not in VIDEO_TYPES or files.file_flags(i) & (
            lt.file_storage.flag_pad_file | lt.file_storage.flag_symlink
        ):
            continue
        length = files.file_size(i)
        if length > 0:
            items.append((length, path))
    return tuple(
        sorted(
            items,
            key=lambda item: (
                bool(
                    re.search(
                        r"(?i)(?:^|[\/\W_])(sample|trailer|amostra|preview)(?:$|[\/\W_])",
                        item[1],
                    )
                ),
                -item[0],
                item[1].lower(),
            ),
        )
    )


def health(j, a, now, prefs=defaults):
    window = prefs["slow_seconds"]
    n = a.total_payload_download
    q = j.samples
    if q and (n < q[-1][1] or now - q[-1][0] > 15):
        q.clear()
    if not q or q[-1][1] != n:
        j.last_data = now
    if not q or now - q[-1][0] >= 0.5 or q[-1][1] != n:
        q.append((now, n))
    while len(q) > 1 and q[1][0] <= now - window:
        q.popleft()
    idle = now - j.last_data
    if idle >= prefs["idle_seconds"]:
        reason = (
            "Nenhum par conectado."
            if not a.num_peers
            else f"{a.num_peers} par(es) conectado(s), sem envio de dados."
        )
        return (
            "Sem pares" if not a.num_peers else "Sem progresso",
            f"{reason} Sem receber dados há {duration(idle)}. O programa continua tentando.",
        )
    span = now - q[0][0]
    if span >= window:
        rate = (n - q[0][1]) / span
        if 0 < rate < prefs["slow_kib"] * 1024:
            return (
                "Muito lento",
                f"Média de {size(int(rate))}/s nos últimos {window} segundos. Limites de velocidade também podem afetar a taxa.",
            )
    return (
        "Baixando"
        if a.download_payload_rate
        else "Buscando pares"
        if not a.num_peers
        else "Aguardando dados"
    ), ""


def content_ids(ti):
    """Compare the complete payload without relying on names or trackers."""
    ids = set()
    fs = ti.files()
    if ti.info_hashes().has_v2():
        roots = sorted(
            (fs.file_size(i), str(fs.root(i)))
            for i in range(fs.num_files())
            if fs.file_size(i) and not fs.file_flags(i) & lt.file_storage.flag_pad_file
        )
        if roots and all(root.strip("0") for _, root in roots):
            ids.add(("v2", hashlib.sha256(repr(roots).encode()).digest()))
    if ti.info_hashes().has_v1():
        pieces = lt.bdecode(ti.info_section()).get(b"pieces")
        if pieces:
            ids.add(
                (
                    "v1",
                    fs.total_size(),
                    min(fs.piece_length(), fs.total_size()),
                    hashlib.sha256(pieces).digest(),
                )
            )
    return ids


def remaining_time(j, a, down):
    left = a.total_wanted - a.total_wanted_done
    if left <= 0 or not down or not j.samples:
        return -1
    now, n = j.samples[-1]
    start, base = next((t, b) for t, b in j.samples if t >= now - 20)
    speed = (n - base) / (now - start) if now - start >= 4 else down
    return max(1, round(left / speed)) if speed > 0 else -1


class Motor(QThread):
    snapshot = Signal(object)
    notice = Signal(str)
    completed = Signal(str, str)

    def __init__(self, c, items):
        super().__init__()
        self.c = c.copy()
        self.items = items
        self.jobs = {}
        self.deferred = {}
        self.commands = queue.Queue()
        self.results = queue.Queue()
        self.busy = self.seq = 0
        self.pending = {}
        self.deleting = {}
        self.focus = (0, 0)
        self.stop = False

    def send(self, *args):
        self.commands.put(args)

    def save(self):
        try:
            save_durable(
                state,
                json.dumps(
                    dict(
                        prefs=self.c,
                        jobs=[
                            dict(
                                link=j.link,
                                paused=j.paused,
                                dest=j.dest,
                                done=j.done,
                                name=j.name,
                                folder=j.folder,
                                attempts=j.attempts,
                            )
                            for j in self.jobs.values()
                        ],
                    )
                ).encode(),
                json.loads,
            )
        except OSError:
            self.notice.emit(
                "Falha ao salvar a fila. Verifique o espaço e as permissões."
            )

    def add(self, link, paused=False, dest="", done=False, name="", folder="", attempts=0):
        link, title = normalize(link)
        if any(j.link == link for j in self.jobs.values()):
            return False
        self.seq += 1
        self.jobs[self.seq] = SimpleNamespace(
            id=self.seq,
            link=link,
            name=name or title,
            dest=dest,
            folder=folder or self.c["folder"],
            paused=paused,
            done=done,
            loading=False,
            h=None,
            key="",
            error="",
            active=False,
            read_since=None,
            samples=deque(),
            content=None,
            videos=None,
            moving=False,
            deleting=False,
            attempts=attempts,
        )
        return True

    def configure(self, j):
        flag = lt.torrent_flags.disable_pex
        j.h.set_flags(0 if self.c["pex"] else flag, flag)

    def set_order(self, ids):
        self.jobs = {i: self.jobs[i] for i in (ids if self.c["fifo"] else reversed(ids))}
        self.deferred.clear()

    def command(self, op, arg=None):
        if op == "quit":
            self.stop = True
            return
        if op == "focus":
            self.focus = arg
            return
        if op == "add":
            ok = bad = dup = 0
            for link in arg:
                try:
                    if self.add(link):
                        ok += 1
                        self.save()
                    else:
                        dup += 1
                except Exception:
                    bad += 1
            self.notice.emit(
                f"Adicionados: {ok}   •   Repetidos: {dup}   •   Inválidos: {bad}"
            )
        elif op == "move":
            source, target, below = arg
            if source == target or source not in self.jobs or target not in self.jobs:
                return
            ids = list(self.jobs)
            if not self.c["fifo"]:
                ids.reverse()
            ids.remove(source)
            ids.insert(ids.index(target) + int(below), source)
            self.set_order(ids)
        elif op == "prefs":
            new = settings(arg)
            old = settings(self.c)
            delta = {k: v for k, v in new.items() if old[k] != v}
            if delta:
                self.s.apply_settings(delta)
            if any(self.c[k] != arg[k] for k in (
                "skip_enabled", "idle_seconds", "slow_seconds", "slow_kib"
            )):
                self.deferred.clear()
                for job in self.jobs.values():
                    job.samples.clear()
                    job.read_since = None
            self.c = arg.copy()
            for j in self.jobs.values():
                if j.h:
                    self.configure(j)
        else:
            for i in arg:
                j = self.jobs.get(i)
                if not j:
                    continue
                if op in ("remove", "delete"):
                    if j.moving or j.deleting:
                        self.notice.emit("Aguarde o fim da movimentação dos arquivos.")
                        continue
                    if op == "delete" and (not j.h or not j.h.status().has_metadata):
                        self.notice.emit(
                            "Aguarde os metadados antes de excluir os arquivos."
                        )
                        continue
                    if j.h:
                        self.pending.pop(j.h, None)
                        if op == "delete":
                            self.deleting[j.key] = j
                        self.s.remove_torrent(
                            j.h, lt.options_t.delete_files if op == "delete" else 0
                        )
                        if op == "delete":
                            j.h = None
                            j.deleting = True
                            j.paused = True
                            j.active = False
                            continue
                    cache(j.link).unlink(missing_ok=True)
                    backup_path(cache(j.link)).unlink(missing_ok=True)
                    del self.jobs[i]
                elif op in ("start", "resume", "pause"):
                    self.deferred.pop(i, None)
                    j.paused = op == "pause"
                    if not j.paused and j.error:
                        if j.h:
                            j.h.clear_error()
                        j.error = ""
                    if op == "start":
                        self.jobs = (
                            {i: j, **self.jobs}
                            if self.c["fifo"]
                            else {
                                **{k: v for k, v in self.jobs.items() if k != i},
                                i: j,
                            }
                        )
        self.save()

    def load(self, j):
        try:
            r = prepare(j.link, j.folder, j.dest)
        except Exception as e:
            r = str(e)
        self.results.put((j.id, r))

    def collect(self):
        while not self.results.empty():
            i, r = self.results.get()
            self.busy -= 1
            j = self.jobs.get(i)
            if not j:
                continue
            j.loading = False
            if isinstance(r, str):
                if r.startswith("O magnet ou .torrent não corresponde"):
                    del self.jobs[i]
                    self.save()
                    self.notice.emit(r)
                    continue
                j.error = "Não foi possível ler o torrent. Confira o link, arquivo e pasta de destino."
                self.notice.emit(j.error)
                continue
            p, key = r
            if any(o.key == key for o in self.jobs.values()):
                del self.jobs[i]
                self.save()
                self.notice.emit("Torrent repetido. A cópia foi ignorada.")
                continue
            try:
                p.flags |= lt.torrent_flags.upload_mode
                j.h = self.s.add_torrent(p)
                j.dest = p.save_path
                j.key = key
                self.configure(j)
                self.save()
                self.checkpoint()
            except Exception as e:
                j.error = "Falha ao iniciar o torrent. " + str(e)

    def checkpoint(self):
        for j in self.jobs.values():
            if (
                j.h
                and j.h not in self.pending
                and (
                    self.stop
                    or j.h.need_save_resume_data()
                    or not cache(j.link).exists()
                )
            ):
                j.h.save_resume_data(
                    lt.save_resume_flags_t.save_info_dict
                    | lt.save_resume_flags_t.flush_disk_cache
                )
                self.pending[j.h] = j.link

    def alerts(self):
        for a in self.s.pop_alerts():
            if isinstance(a, (lt.storage_moved_alert, lt.storage_moved_failed_alert)):
                job = next((j for j in self.jobs.values() if j.h == a.handle), None)
                if job:
                    job.moving = False
                    if isinstance(a, lt.storage_moved_alert):
                        old = Path(job.dest)
                        job.dest = job.h.status().save_path
                        if old != Path(job.dest):
                            try:
                                old.rmdir()
                            except OSError:
                                pass
                    else:
                        self.notice.emit("Não foi possível mover o download concluído.")
                    self.save()
                    self.completed.emit(job.name, job.dest)
                continue
            if isinstance(a, (lt.torrent_deleted_alert, lt.torrent_delete_failed_alert)):
                key = str(a.info_hashes.get_best())
                job = self.deleting.pop(key, None)
                if not job:
                    continue
                job.deleting = False
                try:
                    removed_folder = remove_download_folder(job, self.jobs.values())
                    if not removed_folder and isinstance(a, lt.torrent_delete_failed_alert):
                        raise OSError("Falha ao excluir arquivos do torrent")
                    cache(job.link).unlink(missing_ok=True)
                    backup_path(cache(job.link)).unlink(missing_ok=True)
                except OSError:
                    job.key = ""
                    self.notice.emit("A exclusão ficou incompleta. O item foi mantido na fila.")
                else:
                    del self.jobs[job.id]
                    self.notice.emit("Arquivos excluídos permanentemente.")
                self.save()
            if isinstance(
                a, (lt.save_resume_data_alert, lt.save_resume_data_failed_alert)
            ):
                link = self.pending.pop(a.handle, None)
                if not link:
                    continue
                if isinstance(a, lt.save_resume_data_alert):
                    try:
                        save_durable(cache(link), lt.write_resume_data_buf(a.params), lt.read_resume_data)
                    except OSError:
                        self.notice.emit("Não foi possível gravar o progresso.")
                else:
                    self.notice.emit("O progresso precisará ser verificado ao reabrir.")

    def details(self, j, a):
        tab = self.focus[1]
        if not a:
            return j.error or "Aguardando informações do torrent."
        if tab == 1 and a.has_metadata:
            files = j.h.torrent_file().files()
            prog = j.h.file_progress()
            return "\n".join(
                f"{size(n)} / {size(files.file_size(i))}    {files.file_path(i)}"
                for i, n in enumerate(prog)
            )
        if tab == 2:
            return (
                "\n".join(
                    ("Verificado   " if t.get("verified") else "Sem confirmação   ")
                    + t["url"]
                    for t in j.h.trackers()
                )
                or "Nenhum tracker informado."
            )
        if tab == 3:
            return (
                "\n".join(
                    f"{p.ip[0]}    ↓ {size(p.down_speed)}/s    ↑ {size(p.up_speed)}/s    {p.client.decode(errors='replace') if isinstance(p.client, bytes) else p.client}"
                    for p in j.h.get_peer_info()
                )
                or "Sem pares conectados."
            )
        if tab == 4:
            return f"Baixado   {size(a.all_time_download)}       Tempo ativo   {duration(a.active_duration.total_seconds())}\nSomente download • Envio de arquivos bloqueado"
        return (
            (j.error + "\n" if j.error else "")
            + f"{j.name}\nDestino   {j.dest}\nDisponível   {size(a.total_wanted_done)} de {size(a.total_wanted)}      Hash   {j.key}"
        )

    def update(self):
        rows = []
        used = 0
        detail = ""
        order = list(self.jobs.values())
        if not self.c["fifo"]:
            order.reverse()
        priorities = {job.id: index for index, job in enumerate(order)}
        self.deferred = {
            i: None for i in self.deferred
            if i in self.jobs and not self.jobs[i].done and not self.jobs[i].paused
        }
        running_order = [job for job in order if job.id not in self.deferred]
        running_order.extend(self.jobs[i] for i in self.deferred)
        slow = []
        waiting = 0
        for j in running_order:
            a = j.h.status() if j.h else None
            if a:
                if a.has_metadata:
                    j.name = a.name
                    if j.content is None:
                        ti = j.h.torrent_file()
                        if ti is None:
                            continue
                        ids = content_ids(ti)
                        other = next(
                            (
                                o
                                for o in self.jobs.values()
                                if o is not j
                                and o.content
                                and ids.intersection(o.content)
                            ),
                            None,
                        )
                        if other and not j.done and not a.total_wanted_done:
                            self.pending.pop(j.h, None)
                            self.s.remove_torrent(j.h)
                            del self.jobs[j.id]
                            self.save()
                            self.notice.emit(
                                "Conteúdo repetido. Já está na fila: " + other.name
                            )
                            continue
                        j.h.unset_flags(lt.torrent_flags.upload_mode)
                        j.content = ids
                if a.errc.value():
                    j.error = "Erro de transferência. " + a.errc.message()
                if a.is_seeding and not j.done:
                    j.h.pause()
                    j.active = False
                    j.done = True
                    self.save()
                    current = Path(j.dest)
                    if current.parent == Path(j.folder) / "BAIXANDO" or recovered_path(j.folder, current):
                        target = Path(j.folder) / "CONCLUIDOS" / current.name
                        target.parent.mkdir(parents=True, exist_ok=True)
                        j.h.move_storage(str(target), lt.move_flags_t.fail_if_exist)
                        j.moving = True
                    else:
                        self.completed.emit(j.name, j.dest)
                if (
                    j.done
                    and not a.is_seeding
                    and a.has_metadata
                    and a.state == lt.torrent_status.downloading
                ):
                    j.done = False
                    self.save()
            run = not (j.done or j.paused or j.error) and used < self.c["limit"]
            if not run and not (j.done or j.paused or j.error):
                waiting += 1
            if run and not j.done:
                used += 1
            if not a and not j.loading and not j.deleting and not j.error and self.busy < 12:
                self.busy += 1
                j.loading = True
                threading.Thread(target=self.load, args=(j,), daemon=True).start()
            if a and j.active != run:
                if run:
                    j.h.resume()
                else:
                    j.h.pause()
                j.active = run
            down = a.download_payload_rate if a and run else 0
            up = a.upload_payload_rate if a and run else 0
            status = "Aguardando"
            hint = ""
            checking = a and a.state in (
                lt.torrent_status.checking_files,
                lt.torrent_status.checking_resume_data,
            )
            if not run or not a or j.done or checking:
                j.samples.clear()
            if j.deleting:
                status = "Excluindo"
            elif j.error:
                status = "Erro"
            elif j.paused:
                status = "Pausado"
            elif checking and (run or j.done):
                status = "Verificando"
            elif j.done:
                status = "Concluído"
            elif run:
                if a:
                    status, hint = health(j, a, time.monotonic(), self.c)
                else:
                    status = "Lendo link"
            if run and not a:
                if j.read_since is None:
                    j.read_since = time.monotonic()
                if time.monotonic() - j.read_since >= self.c["idle_seconds"]:
                    slow.append(j)
            else:
                j.read_since = None
            if status in ("Sem pares", "Sem progresso", "Muito lento"):
                slow.append(j)
            if a and a.is_seeding and j.done and not j.error and not j.moving:
                if j.videos is None:
                    try:
                        j.videos = video_list(j.h)
                    except Exception:
                        j.videos = ()
            else:
                j.videos = None
            valid = bool(a and a.has_metadata)
            eta = (
                remaining_time(j, a, down)
                if valid and run and not j.done and not checking
                else -1
            )
            rows.append(
                dict(
                    id=j.id,
                    priority=priorities[j.id],
                    attempts=j.attempts,
                    name=j.name,
                    status=status,
                    hint=hint,
                    videos=j.videos or (),
                    progress=a.progress if valid else 0,
                    total=a.total_wanted if valid else 0,
                    down=down,
                    up=up,
                    seeds=a.num_seeds if a else 0,
                    peers=a.num_peers if a else 0,
                    eta=eta,
                    done=j.done,
                    paused=j.paused,
                    dest=j.dest,
                    error=j.error,
                    valid=valid,
                    active=bool(run),
                )
            )
            if j.id == self.focus[0]:
                try:
                    detail = self.details(j, a)
                    if hint and self.focus[1] == 0:
                        detail = hint + "\n" + detail
                except Exception:
                    detail = "Detalhes temporariamente indisponíveis."
        if self.c["skip_enabled"] and slow and waiting:
            skipped = slow[:waiting]
            for j in skipped:
                j.attempts += 1
                j.samples.clear()
                j.read_since = None
                self.deferred.pop(j.id, None)
                self.deferred[j.id] = None
            for row in rows:
                row["attempts"] = self.jobs[row["id"]].attempts
            self.save()
            self.notice.emit("Fim da fila por lentidão ou falta de dados: " + ", ".join(j.name for j in skipped))
        st = self.s.status()
        self.snapshot.emit(
            (
                sorted(rows, key=lambda row: row["priority"]),
                st.payload_download_rate,
                st.payload_upload_rate,
                st.num_peers,
                self.s.is_dht_running(),
                st.dht_nodes,
                self.s.is_listening(),
                self.focus,
                detail,
            )
        )

    def run(self):
        self.s = lt.session(settings(self.c))
        local = lt.session.local_peer_class_id
        policy = self.s.get_peer_class(local)
        policy["ignore_unchoke_slots"] = False
        self.s.set_peer_class(local, policy)
        if (
            self.s.get_settings()["unchoke_slots_limit"] != 0
            or self.s.get_peer_class(local)["ignore_unchoke_slots"]
        ):
            self.notice.emit("Falha ao bloquear o envio. Transferências interrompidas.")
            return
        self.s.apply_settings(
            dict(
                alert_mask=self.s.get_settings()["alert_mask"]
                | lt.alert.category_t.storage_notification
            )
        )
        for item in self.items:
            try:
                self.add(**item)
            except Exception:
                self.notice.emit("Não foi possível restaurar um item da fila.")
        check = time.monotonic() + 30
        while not self.stop:
            try:
                self.collect()
                self.alerts()
                self.update()
                if time.monotonic() > check:
                    self.checkpoint()
                    check = time.monotonic() + 30
                try:
                    cmd = self.commands.get(timeout=0.65)
                except queue.Empty:
                    continue
                self.command(*cmd)
                while not self.commands.empty():
                    self.command(*self.commands.get())
            except Exception as e:
                self.notice.emit("Falha na operação: " + str(e))
                time.sleep(0.5)
        self.save()
        self.s.pause()
        for final in (False, True):
            if final:
                self.checkpoint()
            end = time.monotonic() + 8
            while self.pending and time.monotonic() < end:
                self.alerts()
                time.sleep(0.04)
        deadline = time.monotonic() + 6
        while self.deleting and time.monotonic() < deadline:
            self.alerts()
            time.sleep(0.05)
        self.jobs.clear()
        del self.s
