# Copyright (C) 2026 Beka Gozalishvili <beqaprogger@gmail.com>
# This file is covered by the GNU General Public License.
# See the file COPYING for more details.

from base64 import b64encode
from contextlib import contextmanager, suppress
from http.client import HTTPConnection, HTTPSConnection
import json
import socket
import threading
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlencode, urlsplit, urlunsplit
from urllib.request import getproxies, proxy_bypass

USER_AGENT = "Mozilla/5.0"
TIMEOUT = 15
MAX_IDLE_CONNECTIONS = 2
CONNECTIONS = {"http": HTTPConnection, "https": HTTPSConnection}
STALE_ERRORS = (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)


class Cancelled(Exception):
    pass


def abort(connection):
    sock = connection.sock
    if sock is None:
        return
    with suppress(OSError):
        sock.shutdown(socket.SHUT_RDWR)
    with suppress(OSError):
        socket.close(sock.detach())


class Cancellation(threading.Event):
    def __init__(self):
        super().__init__()
        self._lock = threading.Lock()
        self._connections = set()

    def set(self):
        with self._lock:
            super().set()
            connections = list(self._connections)
        for connection in connections:
            abort(connection)

    @contextmanager
    def watching(self, connection):
        with self._lock:
            self._connections.add(connection)
        try:
            if not self.is_set() and connection.sock is None:
                connection.connect()
            if self.is_set():
                raise Cancelled
            yield
        finally:
            with self._lock:
                self._connections.discard(connection)


def proxyAuthorization(proxy):
    if proxy.username is None:
        return {}
    credentials = f"{unquote(proxy.username)}:{unquote(proxy.password or '')}"
    return {"Proxy-Authorization": f"Basic {b64encode(credentials.encode()).decode()}"}


def openConnection(scheme, host, port):
    connectionClass = CONNECTIONS[scheme]
    proxyUrl = None if proxy_bypass(host) else getproxies().get(scheme)
    if not proxyUrl:
        return connectionClass(host, port, timeout=TIMEOUT)
    proxy = urlsplit(proxyUrl if "://" in proxyUrl else f"http://{proxyUrl}")
    connection = connectionClass(proxy.hostname, proxy.port or 80, timeout=TIMEOUT)
    connection.set_tunnel(host, port, proxyAuthorization(proxy))
    return connection


class Session:
    def __init__(self):
        self._lock = threading.Lock()
        self._idle = {}

    def fetchJson(
        self, url, params=None, headers=None, body=None, form=None, cancellation=None
    ):
        if params:
            url = f"{url}?{urlencode(params)}"
        headers = {"User-Agent": USER_AGENT, **(headers or {})}
        data = None
        if form is not None:
            data = urlencode(form).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        response, answer = self._send(
            url, "GET" if data is None else "POST", data, headers, cancellation
        )
        if not 200 <= response.status < 300:
            raise HTTPError(
                url, response.status, response.reason, response.headers, None
            )
        return json.loads(answer)

    def _send(self, url, method, data, headers, cancellation):
        cancellation = cancellation or Cancellation()
        parts = urlsplit(url)
        origin = (parts.scheme, parts.hostname, parts.port)
        target = urlunsplit(("", "", parts.path or "/", parts.query, ""))
        while True:
            connection, isReused = self._take(origin)
            try:
                with cancellation.watching(connection):
                    connection.request(method, target, data, headers)
                    response = connection.getresponse()
                    answer = response.read()
            except BaseException as error:
                connection.close()
                if cancellation.is_set():
                    raise Cancelled from error
                if isReused and isinstance(error, STALE_ERRORS):
                    continue
                if isinstance(error, OSError):
                    raise URLError(error) from error
                raise
            self._keep(origin, connection, response)
            return response, answer

    def _take(self, origin):
        with self._lock:
            idle = self._idle.get(origin)
            if idle:
                return idle.pop(), True
        return openConnection(*origin), False

    def _keep(self, origin, connection, response):
        if not response.will_close:
            with self._lock:
                idle = self._idle.setdefault(origin, [])
                if len(idle) < MAX_IDLE_CONNECTIONS:
                    idle.append(connection)
                    return
        connection.close()

    def close(self):
        with self._lock:
            idle, self._idle = self._idle, {}
        for connections in idle.values():
            for connection in connections:
                connection.close()
