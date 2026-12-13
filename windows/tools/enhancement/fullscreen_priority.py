"""Temporarily adjust Windows scheduling for the current SceneHub process."""
import ctypes as c
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import subprocess
import sys


kernel = c.WinDLL('kernel32', use_last_error=True)
user = c.WinDLL('user32', use_last_error=True)
kernel.OpenProcess.restype = w.HANDLE
kernel.CreateEventW.restype = w.HANDLE
kernel.OpenEventW.restype = w.HANDLE
kernel.CloseHandle.argtypes = [w.HANDLE]
kernel.SetEvent.argtypes = [w.HANDLE]
kernel.GetPriorityClass.argtypes = [w.HANDLE]
kernel.SetPriorityClass.argtypes = [w.HANDLE, w.DWORD]
kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]
kernel.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
user.GetForegroundWindow.restype = w.HWND
user.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
user.IsZoomed.argtypes = [w.HWND]
user.IsWindowVisible.argtypes = [w.HWND]
user.ShowWindowAsync.argtypes = [w.HWND, c.c_int]
user.GetWindowRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
user.MonitorFromWindow.argtypes = [w.HWND, w.DWORD]
user.MonitorFromWindow.restype = w.HANDLE
user.GetMonitorInfoW.argtypes = [w.HANDLE, c.c_void_p]
SYNCHRONIZE = 0x100000
QUERY_LIMITED = 0x1000
SET_INFORMATION = 0x200
NORMAL, ABOVE_NORMAL, BELOW_NORMAL = 0x20, 0x8000, 0x4000
ROOT = Path(__file__).resolve().parents[2]
BACKGROUND_APPS = {
    'chrome.exe', 'msedge.exe', 'firefox.exe', 'brave.exe', 'opera.exe',
    'discord.exe', 'slack.exe', 'steam.exe', 'steamwebhelper.exe',
    'epicgameslauncher.exe', 'spotify.exe', 'ms-teams.exe', 'onedrive.exe',
}


def image_path(handle):
    size = w.DWORD(32768)
    name = c.create_unicode_buffer(size.value)
    if handle and kernel.QueryFullProcessImageNameW(handle, 0, name, c.byref(size)):
        return Path(name.value)


def session(pid):
    result = w.DWORD()
    if kernel.ProcessIdToSessionId(pid, c.byref(result)):
        return result.value


def process_ids():
    capacity = 1024
    while True:
        ids = (w.DWORD * capacity)()
        used = w.DWORD()
        if not kernel.K32EnumProcesses(ids, c.sizeof(ids), c.byref(used)):
            raise c.WinError(c.get_last_error())
        if used.value < c.sizeof(ids):
            return ids[:used.value // c.sizeof(w.DWORD)]
        capacity *= 2


class MonitorInfo(c.Structure):
    _fields_ = [('size', w.DWORD), ('monitor', w.RECT), ('work', w.RECT), ('flags', w.DWORD)]


def main_window(pid):
    windows = []
    @c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def inspect(hwnd, _):
        owner = w.DWORD()
        user.GetWindowThreadProcessId(hwnd, c.byref(owner))
        if owner.value == pid and user.IsWindowVisible(hwnd):
            rect = w.RECT()
            user.GetWindowRect(hwnd, c.byref(rect))
            windows.append(((rect.right - rect.left) * (rect.bottom - rect.top), hwnd))
        return True
    user.EnumWindows(inspect, 0)
    return max(windows)[1] if windows else None


def is_fullscreen(hwnd):
    info = MonitorInfo()
    info.size = c.sizeof(info)
    rect = w.RECT()
    monitor = user.MonitorFromWindow(hwnd, 2)
    return (user.GetWindowRect(hwnd, c.byref(rect)) and user.GetMonitorInfoW(monitor, c.byref(info))
            and bytes(rect) == bytes(info.monitor))


def task_priority(path, foreground, is_host):
    if is_host or path in (ROOT / 'QtWebEngineProcess.exe',
                ROOT / 'scenehub_backend/SceneHubBackend.exe'):
        return ABOVE_NORMAL
    if path.name.lower() in BACKGROUND_APPS and path != foreground:
        return BELOW_NORMAL


def monitor(pid, signal_name):
    user.SetProcessDPIAware()
    owner = kernel.OpenProcess(QUERY_LIMITED | SYNCHRONIZE, False, pid)
    if image_path(owner) != ROOT / 'PortableMediaCenter.exe':
        raise RuntimeError('SceneHub is no longer running.')
    stop = kernel.CreateEventW(None, True, False, signal_name)
    if not stop or c.get_last_error() == 183:
        raise RuntimeError('A performance session is already running.')
    changed = []
    try:
        hwnd = main_window(pid)
        if not hwnd or not is_fullscreen(hwnd):
            raise RuntimeError('The fullscreen window is no longer active.')
        owner_session = session(pid)
        foreground_id = w.DWORD()
        user.GetWindowThreadProcessId(user.GetForegroundWindow(), c.byref(foreground_id))
        active = kernel.OpenProcess(QUERY_LIMITED, False, foreground_id.value)
        foreground = image_path(active)
        if active:
            kernel.CloseHandle(active)
        for candidate in process_ids():
            if owner_session is None or session(candidate) != owner_session:
                continue
            handle = kernel.OpenProcess(QUERY_LIMITED | SET_INFORMATION, False, candidate)
            if not handle:
                continue
            path = image_path(handle)
            target = task_priority(path, foreground, candidate == pid) if path else None
            prior = kernel.GetPriorityClass(handle)
            if target and prior == NORMAL and kernel.SetPriorityClass(handle, target):
                # The handle stays tied to the same process even if Windows reuses its PID.
                changed.append((handle, prior, target))
            else:
                kernel.CloseHandle(handle)
        print(json.dumps({'boosted': sum(t == ABOVE_NORMAL for _, _, t in changed),
                          'lowered': sum(t == BELOW_NORMAL for _, _, t in changed)}), flush=True)
        handles = (w.HANDLE * 2)(owner, stop)
        while kernel.WaitForMultipleObjects(2, handles, False, 750) == 258:
            if not is_fullscreen(hwnd):
                break
    finally:
        for handle, prior, target in changed:
            if kernel.GetPriorityClass(handle) == target:
                kernel.SetPriorityClass(handle, prior)
            kernel.CloseHandle(handle)
        kernel.CloseHandle(stop)
        kernel.CloseHandle(owner)


def switch(request):
    pid = os.getppid()
    if request.get('capture'):
        return {'maximized': bool(user.IsZoomed(main_window(pid)))}
    enabled = request.get('enabled') is True
    if not enabled and request.get('maximize') is True:
        user.ShowWindowAsync(main_window(pid), 3)
    signal_name = 'Local\\SceneHubFullscreen-' + str(pid)
    stop = kernel.OpenEventW(2, False, signal_name)
    if stop:
        try:
            if not enabled:
                kernel.SetEvent(stop)
        finally:
            kernel.CloseHandle(stop)
        return {'active': enabled}
    if not enabled:
        return {'active': False}
    child = subprocess.Popen([sys.executable, '-I', __file__, str(pid), signal_name],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    with child.stdout as output:
        reply = output.readline()
    if not reply:
        return {'error': 'Windows could not start performance mode.'}
    return {'active': True, **json.loads(reply)}


if __name__ == '__main__':
    monitor(int(sys.argv[1]), sys.argv[2])
