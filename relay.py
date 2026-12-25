"""The only way out of an agent's enclosure: chosen addresses, one by one, without giving it the network.

Outside, the application holds a named pipe, reads the address asked for, refuses or connects, and keeps the list.
What flows is not read: the encryption goes from the tool to its provider. Inside, ``bridge`` offers the tool an
ordinary local proxy and passes each connection to the pipe. Run as a program, this file is that bridge: it only
needs Python's own library.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
from multiprocessing.connection import PipeClient, PipeConnection
from urllib.parse import urlsplit
from uuid import uuid4

KEY = 'AIC_CANAL_CLE'
UNREADABLE = 97       # exit code of the bridge when the tool could not have worked in its folder
CHUNK = 65536


class Relay:
    """Reaches ``hosts`` ("example.com", or "*.example.com") on port 443 and nothing else.

    The identity of an MXC container is only known once it runs: any container may open the pipe, so each
    connection first shows a key known to one enclosure alone. ``routes`` sends a made-up name to a given
    address: trials with a provider that does not exist.
    """

    def __init__(self, hosts, routes=None):
        import _winapi
        import ctypes
        self.hosts, self.routes = tuple(h.lower() for h in hosts), routes or {}
        self.seen, self.refused, self.intruders, self.over = [], [], 0, False
        self.key, self.name = uuid4().hex, r'\\.\pipe\aicoordinator-' + uuid4().hex

        class Attributes(ctypes.Structure):
            _fields_ = [('length', ctypes.c_ulong), ('descriptor', ctypes.c_void_p), ('inherit', ctypes.c_int)]
        descriptor = ctypes.c_void_p()
        # The user, and containers; writable from the lowest integrity level.
        if not ctypes.WinDLL('advapi32').ConvertStringSecurityDescriptorToSecurityDescriptorW(
                ctypes.c_wchar_p('D:P(A;;GA;;;OW)(A;;GRGW;;;AC)S:(ML;;NW;;;LW)'), 1, ctypes.byref(descriptor), None):
            raise OSError('droits du canal refusés')
        self._rights = Attributes(ctypes.sizeof(Attributes), descriptor, 0)
        self._win, self._address = _winapi, ctypes.addressof
        self._next = self._end(first=True)
        threading.Thread(target=self._listen, daemon=True).start()

    def _end(self, first=False):
        w = self._win
        return w.CreateNamedPipe(
            self.name, w.PIPE_ACCESS_DUPLEX | w.FILE_FLAG_OVERLAPPED | (w.FILE_FLAG_FIRST_PIPE_INSTANCE if first else 0),
            w.PIPE_TYPE_MESSAGE | w.PIPE_READMODE_MESSAGE | w.PIPE_WAIT | 8,      # 8: never from another computer
            w.PIPE_UNLIMITED_INSTANCES, CHUNK, CHUNK, 0, self._address(self._rights))

    def _listen(self):
        while True:
            try:
                self._win.ConnectNamedPipe(self._next, overlapped=True).GetOverlappedResult(True)
            except OSError:       # the client left at once
                self._win.CloseHandle(self._next)
                self._next = self._end()
                continue
            mine, self._next = self._next, None
            if self.over:
                self._win.CloseHandle(mine)
                return
            self._next = self._end()
            threading.Thread(target=self._serve, args=(PipeConnection(mine),), daemon=True).start()

    def close(self):
        if not self.over:
            self.over = True
            try:
                PipeClient(self.name).close()        # wakes the listener, which ends
            except OSError:
                pass

    def allowed(self, host, port):
        host = host.lower().rstrip('.')
        return port == 443 and any(host == h or (h.startswith('*.') and host.endswith(h[1:])) for h in self.hosts)

    def _serve(self, pipe):
        other = back = None
        try:
            if not pipe.poll(5) or pipe.recv_bytes(99) != self.key.encode():
                self.intruders += 1
                return
            head = b''
            while b'\r\n\r\n' not in head and len(head) < CHUNK:
                if not (more := pipe.recv_bytes()):
                    return
                head += more
            line, _, rest = head.partition(b'\r\n')
            verb, target, _ = line.decode('latin-1').split(' ', 2)
            parts = urlsplit(target if verb != 'CONNECT' else '//' + target)
            host, port = parts.hostname or '', parts.port or 80
            route = self.routes.get(host)
            if route is None and not self.allowed(host, port):
                self.refused.append(f'{host}:{port}')
                pipe.send_bytes(b'HTTP/1.1 403 Adresse non autorisee par AI Coordinator\r\nContent-Length: 0\r\nConnection: close\r\n\r\n')
                pipe.send_bytes(b'')
                pipe.poll(2)
                return
            self.seen.append(f'{host}:{port}')
            other = self._reach(route or (host, port), trusted=route is not None)
            if verb == 'CONNECT':
                pipe.send_bytes(b'HTTP/1.1 200 OK\r\n\r\n')
                if body := head.partition(b'\r\n\r\n')[2]:
                    other.sendall(body)
            else:       # one request, then closed: the next one names its address again
                path = (parts.path or '/') + ('?' + parts.query if parts.query else '')
                fields, _, body = rest.partition(b'\r\n\r\n')
                kept = [f for f in fields.split(b'\r\n') if not f.lower().startswith((b'proxy-', b'connection:'))]
                other.sendall(f'{verb} {path} HTTP/1.1\r\n'.encode() + b'\r\n'.join([*kept, b'Connection: close', b'', b'']) + body)
            back = threading.Thread(target=self._pump, args=(other, pipe), daemon=True)
            back.start()
            while data := pipe.recv_bytes():
                other.sendall(data)
        except (OSError, EOFError, ValueError):
            pass
        finally:
            if other is not None:
                try:
                    other.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            if back is not None:
                back.join()        # never close a pipe another thread is using
            if other is not None:
                other.close()
            pipe.close()

    @staticmethod
    def _reach(where, trusted=False):
        """An allowed name must lead to the Internet, not back to this computer or its network."""
        import ipaddress
        problem = OSError('adresse interne refusée')
        for *_, address in socket.getaddrinfo(*where, type=socket.SOCK_STREAM):
            if trusted or ipaddress.ip_address(address[0]).is_global:
                try:
                    found = socket.create_connection(address[:2], timeout=15)
                    found.settimeout(None)
                    return found
                except OSError as exc:
                    problem = exc
        raise problem

    @staticmethod
    def _pump(other, pipe):
        try:
            while data := other.recv(CHUNK):
                pipe.send_bytes(data)
            pipe.send_bytes(b'')
        except OSError:
            pass


# ------------------------------------------------------------------ inside

def _pass(client, name, key):
    try:
        pipe = PipeClient(name)
        pipe.send_bytes(key)
    except OSError:
        client.close()
        return

    def send():
        try:
            while data := client.recv(CHUNK):
                pipe.send_bytes(data)
            pipe.send_bytes(b'')
        except OSError:
            pass
    sender = threading.Thread(target=send, daemon=True)
    sender.start()
    try:
        while data := pipe.recv_bytes():
            client.sendall(data)
    except (OSError, EOFError):
        pass
    try:
        client.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    sender.join()
    client.close()
    pipe.close()


def unreadable(folder):
    """The first folder on the way that cannot be examined from here, or ''. Tools rightly refuse to work there."""
    folder = os.path.abspath(folder)
    while True:
        try:
            os.lstat(folder)
        except OSError:
            return folder
        above = os.path.dirname(folder)
        if above == folder:
            return ''
        folder = above


def bridge(name, folder, command):
    """Offer the proxy, run the tool with this program's own inputs and outputs, return its exit code."""
    key = os.environ.pop(KEY, '-').encode()
    if blocked := unreadable(folder):
        print('ENCEINTE dossier non examinable : ' + blocked, file=sys.stderr)
        return UNREADABLE
    server = socket.create_server(('127.0.0.1', 0))

    def listen():
        while True:
            client = server.accept()[0]
            threading.Thread(target=_pass, args=(client, name, key), daemon=True).start()
    threading.Thread(target=listen, daemon=True).start()
    proxy = f'http://127.0.0.1:{server.getsockname()[1]}'
    names = ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY')
    return subprocess.run(command, cwd=folder, env={**os.environ, **dict.fromkeys(names, proxy),
                                                   'NO_PROXY': '127.0.0.1,localhost'},
                          stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr,      # else lost when no window is made
                          creationflags=subprocess.CREATE_NO_WINDOW).returncode


if __name__ == '__main__':
    sys.exit(bridge(sys.argv[1], sys.argv[2], sys.argv[3:]))
