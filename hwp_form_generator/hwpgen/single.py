# -*- coding: utf-8 -*-
"""프로그램을 하나만 실행: 이미 떠 있으면 새로 띄우지 않고 기존 창을 앞으로 불러온다.
127.0.0.1 의 작은 포트를 '자리 표시'로 쓴다(첫 실행이 포트를 잡고, 두 번째 실행은 거기에 '열어 줘'라고 알리고 끝낸다).
창을 닫아도 트레이에 남아 있으므로, 새로 받은 버전을 실행했는데 켜져 있던 예전 버전 창만 뜨지 않게 버전을 서로 견준다."""
import os
import queue
import socket
import sys
import threading
import time

PORT = 47831
NAME = b"hwpforms "


class SingleInstance:
    """other: 자리를 못 잡았을 때 무엇이 그 자리에 있는지
    'same' 같은 버전 · 'other' 다른 버전(version_running 이 None 이면 버전을 말할 줄 모르는 예전 버전) · 'foreign' 이 프로그램이 아님"""

    def __init__(self, port=PORT, version=""):
        self.port, self.version = port, version
        self.q = queue.Queue()
        self.sock = None
        self.other = self.version_running = None

    def _bind(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if sys.platform != "win32":              # 리눅스: 방금 닫은 연결의 대기 상태 때문에 바로 다시 못 잡는 일 방지(윈도우에선 켜면 중복 실행이 가능해져 쓰지 않음)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", self.port))
            s.listen(4)
        except OSError:
            s.close()
            return False
        self.sock = s
        threading.Thread(target=self._serve, daemon=True).start()
        return True

    def acquire(self):
        """첫 실행이면 True(이후 다른 실행의 신호를 q 로 받음). 이미 실행 중이면 False — 같은 버전이면 그 창을 불러오고, 아니면 other 를 보고 정한다"""
        if self._bind():
            return True
        got = self._talk(b"hello")
        if got is None:                          # 아무도 듣고 있지 않다: 윈도우가 막아 둔 번호일 뿐
            self.other = "foreign"
        elif got.startswith(NAME):
            self.version_running = got[len(NAME):].decode("utf-8", "replace")
            self.other = "same" if self.version_running == self.version else "other"
        else:                                    # 말이 안 통한다: 예전 버전이거나 다른 프로그램
            path = self.owner()[1]
            self.other = "foreign" if path and not self.ours(path) else "other"
        if self.other == "same":
            self.show()
        return False

    def show(self):
        """켜져 있는 창을 앞으로 불러오기"""
        self._talk(b"show")

    def replace(self, wait=10.0):
        """켜져 있는 것을 끝내고 그 자리를 이어받는다 → 되면 True"""
        if self.version_running is not None:
            self._talk(b"quit")                  # 말이 통하는 버전: 설정을 저장하고 스스로 끝내게
        else:
            pid, path = self.owner()
            if pid and self.ours(path):
                terminate(pid)
        end = time.time() + wait
        while time.time() < end:
            if self._bind():
                return True
            time.sleep(0.2)
        return self._talk(b"hello") is None      # 끝나긴 했는데 자리만 아직 안 비었다

    def _talk(self, msg):
        """실행 중인 것에 말을 걸고 답을 받는다 / 아무도 없으면 None"""
        try:
            with socket.create_connection(("127.0.0.1", self.port), timeout=1.5) as c:
                c.sendall(msg)
                try:
                    return c.recv(200)
                except OSError:
                    return b""
        except OSError:
            return None

    def _serve(self):
        sock = self.sock
        while True:
            try:
                conn, _ = sock.accept()
            except OSError:
                return
            try:
                conn.settimeout(1.0)
                data = conn.recv(16)
                if data.startswith(b"hello"):
                    conn.sendall(NAME + self.version.encode("utf-8"))
                for word in ("show", "quit"):
                    if data.startswith(word.encode()):
                        self.q.put(word)
            except OSError:
                pass
            finally:
                conn.close()

    def owner(self):
        """그 자리(포트)를 잡고 있는 프로그램 → (번호, 실행 파일 경로) / 알 수 없으면 (0, "")"""
        try:
            return port_owner(self.port)
        except Exception:                                  # noqa: BLE001
            return 0, ""

    @staticmethod
    def ours(path):
        name = os.path.basename(path).lower()
        return name.startswith("hwpformgenerator") or (getattr(sys, "frozen", False) and name == os.path.basename(sys.executable).lower())

    def close(self):
        s, self.sock = self.sock, None
        if s is not None:
            try:
                s.shutdown(socket.SHUT_RDWR)               # 기다리고 있던 accept 를 깨워 자리를 바로 비운다(리눅스)
            except OSError:
                pass
            s.close()


def port_owner(port):
    if sys.platform != "win32":
        return 0, ""
    import ctypes
    from ctypes import wintypes as W

    class Row(ctypes.Structure):
        _fields_ = [(k, W.DWORD) for k in ("state", "addr", "port", "raddr", "rport", "pid")]
    table = ctypes.WinDLL("iphlpapi").GetExtendedTcpTable
    size, buf = W.DWORD(0), None
    for _ in range(5):                                     # 크기를 묻고 받는 사이 연결이 늘면 다시
        if table(buf, ctypes.byref(size), False, socket.AF_INET, 3, 0) == 0 and buf is not None:      # 3: 듣고 있는 것만, 프로그램 번호와 함께
            break
        buf = ctypes.create_string_buffer(size.value + 240)
        size.value += 240
    else:
        return 0, ""
    n = W.DWORD.from_buffer(buf).value
    for r in (Row * n).from_buffer(buf, 4):
        if socket.ntohs(r.port & 0xFFFF) == port:
            return r.pid, _exe_of(r.pid)
    return 0, ""


def _kernel():
    import ctypes
    from ctypes import wintypes as W
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype, k.OpenProcess.argtypes = W.HANDLE, (W.DWORD, W.BOOL, W.DWORD)
    k.TerminateProcess.argtypes = (W.HANDLE, W.UINT)
    k.CloseHandle.argtypes = (W.HANDLE,)
    k.QueryFullProcessImageNameW.argtypes = (W.HANDLE, W.DWORD, W.LPWSTR, ctypes.POINTER(W.DWORD))
    return k


def _exe_of(pid):
    import ctypes
    k = _kernel()
    h = k.OpenProcess(0x1000, False, pid)                  # 이름만 볼 권한
    if not h:
        return ""
    try:
        buf, n = ctypes.create_unicode_buffer(1024), ctypes.c_ulong(1024)
        return buf.value if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ""
    finally:
        k.CloseHandle(h)


def terminate(pid):
    """프로그램 하나 끝내기(버전을 말할 줄 모르는 예전 양식 도우미에만, 사용자가 '예'를 누른 뒤에 쓴다)"""
    k = _kernel()
    h = k.OpenProcess(0x0001, False, pid)
    if h:
        try:
            k.TerminateProcess(h, 0)
        finally:
            k.CloseHandle(h)
