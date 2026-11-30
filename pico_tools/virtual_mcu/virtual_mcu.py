"""Run the virtual PICO MCU and its local web panel."""

import argparse
import errno
import json
import os
import re
import select
import signal
import socket
import subprocess
import threading
from contextlib import contextmanager
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ipaddress import IPv4Address
from math import isfinite
from pathlib import Path
from time import monotonic

from encoder import GROUPS, defaults, encode_frame, encode_payload
from receiver import MitReceiver

_ROOT = Path(__file__).resolve().parent
_ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
           "/style.css": ("style.css", "text/css")}
_MAX_REQUEST = 64 * 1024


@contextmanager
def _lock_alias_directory(directory):
    import fcntl

    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _remove_stale_alias(alias):
    try:
        target = os.readlink(alias)
    except FileNotFoundError:
        return
    except OSError as error:
        if error.errno == errno.EINVAL:
            raise FileExistsError(alias) from error
        raise

    if not re.fullmatch(r"/dev/pts/[0-9]+", target):
        raise FileExistsError(alias)
    try:
        os.stat(target)
    except FileNotFoundError:
        alias.unlink(missing_ok=True)
    else:
        raise FileExistsError(alias)


class VirtualMcu:
    def __init__(self, preview):
        self.state = defaults()
        self.payload = encode_payload(self.state)
        self.condition = threading.Condition()
        self.active = False
        self.single = False
        self.closed = False
        self.frequency = 20.0
        self.count = 0
        self.error = None
        self.preview = preview
        self.serial_lock = threading.Lock()
        self.master = self.slave = self.port = self.pty_path = None
        self.workers = []
        self.rx_count = self.rx_rejected = 0
        self.rx_latest = self.rx_error = None

    def status(self):
        return dict(port=self.port, pty=self.pty_path, preview=self.preview,
                    active=self.active, pending=self.single, count=self.count, error=self.error,
                    rx=dict(count=self.rx_count, rejected=self.rx_rejected,
                            latest=self.rx_latest, error=self.rx_error))

    def open_serial(self, name):
        if self.preview:
            raise ValueError("预览模式不提供伪串口")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", name):
            raise ValueError("串口别名须为 1～64 个字符，以字母或数字开头，可包含下划线或连字符")

        import pty
        import tty

        alias = Path.home() / ".cache" / "pico" / name
        with self.serial_lock, _lock_alias_directory(alias.parent):
            if self.port is not None:
                raise ValueError("请先关闭当前串口")
            # A new PTY can reuse the number of a previously closed one.
            _remove_stale_alias(alias)
            master, slave = pty.openpty()
            linked = False
            workers = []
            try:
                tty.setraw(slave)
                os.set_blocking(master, False)
                pty_path = os.ttyname(slave)
                alias.symlink_to(pty_path)
                linked = True
                with self.condition:
                    self.closed = False
                    for target, name in ((self._send, "virtual-mcu-tx"), (self._receive, "virtual-mcu-rx")):
                        worker = threading.Thread(target=target, args=(master,), name=name, daemon=True)
                        worker.start()
                        workers.append(worker)
                    self.master, self.slave, self.workers = master, slave, workers
                    self.port, self.pty_path = str(alias), pty_path
                    self.count = self.rx_count = self.rx_rejected = 0
                    self.error = self.rx_latest = self.rx_error = None
            except BaseException:
                with self.condition:
                    self.closed = True
                    self.condition.notify_all()
                for worker in workers:
                    worker.join()
                try:
                    if linked:
                        self._remove_alias(alias, pty_path)
                finally:
                    os.close(slave)
                    os.close(master)
                raise

    @staticmethod
    def _remove_alias(alias, pty_path):
        try:
            if alias.readlink() == Path(pty_path):
                alias.unlink()
        except OSError as error:
            if error.errno not in (errno.ENOENT, errno.EINVAL):
                raise

    def update(self, request):
        state = request.get("state")
        payload = encode_payload(state)
        action = request.get("action")
        frequency = request.get("hz", 20)
        if action not in (None, "start", "stop", "once"):
            raise ValueError("unknown send action")
        if action == "start" and (
            type(frequency) not in (int, float) or not 1 <= frequency <= 100 or not isfinite(frequency)
        ):
            raise ValueError("send rate must be between 1 and 100 Hz")
        with self.condition:
            if action and self.port is None:
                raise ValueError("请先创建串口")
            if action == "once" and (self.active or self.single):
                raise ValueError("stop continuous sending before sending one frame")
            self.state = state
            self.payload = payload
            if action == "start":
                self.frequency = frequency
                self.active = True
                self.error = None
            elif action == "stop":
                self.active = self.single = False
            elif action == "once":
                self.single = True
                self.error = None
            self.condition.notify_all()
            return dict(payload=payload.hex(), status=self.status())

    def _send(self, master):
        next_send = 0.0
        while True:
            with self.condition:
                while not self.closed and not (self.active or self.single):
                    self.condition.wait()
                    next_send = 0.0
                if self.closed:
                    return
                remaining = next_send - monotonic()
                if self.active and remaining > 0:
                    self.condition.wait(timeout=remaining)
                    continue
                self.single = False
                frame = encode_frame(self.payload, 0x8000 | (self.count & 0x7FFF))
                next_send = monotonic() + 1 / self.frequency

            try:
                view = memoryview(frame)
                while view:
                    try:
                        view = view[os.write(master, view):]
                    except BlockingIOError:
                        with self.condition:
                            if self.closed:
                                return
                            if not self.active and len(view) == len(frame):
                                raise OSError(errno.EAGAIN, "PTY buffer full; open and read the serial port")
                        select.select([], [master], [], 0.05)
                with self.condition:
                    self.count += 1
            except OSError as error:
                with self.condition:
                    self.error = str(error)
                    self.active = False

    def _receive(self, master):
        receiver = MitReceiver()
        while True:
            with self.condition:
                if self.closed:
                    return
            try:
                readable, _, _ = select.select([master], [], [], 0.1)
                if not readable:
                    continue
                chunk = os.read(master, 4096)
                if not chunk:
                    raise OSError("PTY closed")
            except BlockingIOError:
                continue
            except OSError as error:
                with self.condition:
                    self.rx_error = str(error)
                return

            frames = receiver.feed(chunk)
            with self.condition:
                self.rx_rejected = receiver.rejected
                if frames:
                    self.rx_count += len(frames)
                    self.rx_latest = frames[-1]
                    self.rx_latest["received_at"] = datetime.now().astimezone().isoformat(
                        timespec="milliseconds"
                    )

    def close(self):
        with self.serial_lock:
            with self.condition:
                if not self.workers:
                    return
                alias, pty_path = Path(self.port), self.pty_path
                master, slave, workers = self.master, self.slave, self.workers
                self.closed = True
                self.active = self.single = False
                self.port = self.pty_path = None
                self.condition.notify_all()

            for worker in workers:
                worker.join()
            with self.condition:
                self.master = self.slave = None
                self.workers = []
                self.error = self.rx_error = None
            try:
                self._remove_alias(alias, pty_path)
            finally:
                os.close(slave)
                os.close(master)


class PanelHandler(BaseHTTPRequestHandler):
    def _reply(self, body, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, data, status=200):
        self._reply(json.dumps(data, ensure_ascii=False).encode("utf-8"), "application/json", status)

    def _allow_panel_host(self):
        bind = self.server.server_address[0]
        allowed = (bind, "localhost") if bind == "127.0.0.1" else (bind,)
        host = self.headers.get("Host", "").lower().split(":", 1)[0]
        if host not in allowed:
            self._json({"error": f"open the panel at {bind}"}, 403)
            return False
        return True

    def do_GET(self):
        if not self._allow_panel_host():
            return
        simulator = self.server.simulator
        if self.path == "/api/init":
            with simulator.condition:
                data = dict(groups=GROUPS, state=simulator.state,
                            payload=simulator.payload.hex(), status=simulator.status())
            self._json(data)
        elif self.path == "/api/status":
            with simulator.condition:
                status = simulator.status()
            self._json(status)
        elif self.path in _ASSETS:
            name, content_type = _ASSETS[self.path]
            self._reply((_ROOT / name).read_bytes(), content_type)
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self):
        if not self._allow_panel_host():
            return
        if self.path not in ("/api/update", "/api/serial/open", "/api/serial/close"):
            self._json({"error": "not found"}, 404)
            return
        if self.headers.get_content_type() != "application/json":
            self._json({"error": "expected application/json"}, 415)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= _MAX_REQUEST:
                raise ValueError("invalid request length")
            request = json.loads(self.rfile.read(size))
            if not isinstance(request, dict):
                raise ValueError("expected a request object")
            simulator = self.server.simulator
            if self.path == "/api/update":
                response = simulator.update(request)
            else:
                if self.path == "/api/serial/open":
                    simulator.open_serial(request.get("name"))
                else:
                    simulator.close()
                with simulator.condition:
                    response = simulator.status()
        except ValueError as error:
            self._json({"error": str(error)}, 400)
        except FileExistsError:
            self._json({"error": "同名串口仍在使用或路径已被占用，请关闭原串口或更换别名"}, 409)
        except OSError as error:
            self._json({"error": str(error)}, 500)
        else:
            self._json(response)

    def log_message(self, format, *args):
        if args[1] != "200":
            super().log_message(format, *args)


def _default_bind_address():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            # Select the local address for an outbound route without sending a packet.
            sock.connect(("192.0.2.1", 9))
            address = IPv4Address(sock.getsockname()[0])
            if not address.is_unspecified and not address.is_loopback:
                return address
    except OSError:
        pass

    if os.name == "posix":
        # A Linux interface can still reach its own subnet without a default route.
        try:
            interfaces = json.loads(subprocess.check_output(
                ["ip", "-j", "-4", "address", "show", "up", "scope", "global"],
                stderr=subprocess.DEVNULL, timeout=1,
            ))
        except (OSError, subprocess.SubprocessError, ValueError):
            interfaces = []
        for interface in interfaces:
            if "LOWER_UP" in interface["flags"]:
                for address in interface.get("addr_info", []):
                    if address["scope"] == "global":
                        return IPv4Address(address["local"])

    return IPv4Address("127.0.0.1")


def _terminate(_signum, _frame):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", type=IPv4Address,
                        help="listen IPv4 address (default: auto-detect, else 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="HTTP port")
    parser.add_argument("--preview", action="store_true", help="run the panel without a Linux PTY")
    args = parser.parse_args()
    if args.bind is not None and (args.bind.is_unspecified or args.bind.is_multicast):
        parser.error("--bind must be a specific unicast IPv4 address")
    if not 0 < args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if not args.preview and os.name != "posix":
        parser.error("use --preview on systems without POSIX PTYs")

    bind = args.bind if args.bind is not None else _default_bind_address()
    url = f"http://{bind}:{args.port}"
    try:
        server = ThreadingHTTPServer((str(bind), args.port), PanelHandler)
    except OSError as error:
        if error.errno == errno.EADDRINUSE or getattr(error, "winerror", None) == 10048:
            parser.exit(
                1,
                f"Address already in use: {url}\n"
                f"If the virtual MCU is already running, open {url} in a browser. "
                "Otherwise, stop the service using this address or choose another --port.\n",
            )
        parser.exit(1, f"Unable to start the virtual MCU at {url}: {error}\n")

    with server:
        simulator = VirtualMcu(args.preview)
        server.simulator = simulator
        signal.signal(signal.SIGTERM, _terminate)
        try:
            print(f"Panel: {url}", flush=True)
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            simulator.close()


if __name__ == "__main__":
    main()
