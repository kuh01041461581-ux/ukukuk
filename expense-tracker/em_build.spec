# -*- mode: python ; coding: utf-8 -*-
# 용량을 줄이기 위한 빌드 설정 (EM_ONEDIR=1 이면 폴더형, 아니면 파일 하나짜리)
import os
from PyInstaller.utils.hooks import collect_all

ONEDIR = os.environ.get('EM_ONEDIR') == '1'
d, b, h = collect_all('webview')

EXCL = ['tkinter', '_tkinter', 'numpy', 'pandas', 'PIL', 'matplotlib', 'scipy', 'setuptools', 'pkg_resources',
        'pydoc', 'doctest', 'lib2to3', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6', 'gi', 'cefpython3', 'lxml',
        'ssl', '_ssl', 'lzma', '_lzma', 'bz2', '_bz2', 'unittest', 'test', 'distutils',
        'webview.platforms.cocoa', 'webview.platforms.qt', 'webview.platforms.gtk', 'webview.platforms.android', 'webview.platforms.cef']


def keep(name):
    n = name.replace('\\', '/').lower()
    base = n.rsplit('/', 1)[-1]
    if base.startswith('api-ms-win-') or base == 'ucrtbase.dll':      # 윈도우 10 이상에는 기본으로 들어 있음
        return False
    if '/win-arm64/' in n or '/win-x86/' in n or base.endswith('.x86.dll') or base.endswith('.arm64.dll'):   # 64비트 윈도우 전용
        return False
    if base.endswith('.xml') and 'pythonnet' in n:                    # 설명 파일
        return False
    return True


a = Analysis(['app.py'], pathex=[], binaries=b, datas=d + [('app/ui.html', 'app')], hiddenimports=h + ['seedlib'],
             hookspath=[], runtime_hooks=[], excludes=EXCL, noarchive=False, optimize=2)
a.binaries = [x for x in a.binaries if keep(x[0])]
a.datas = [x for x in a.datas if keep(x[0])]
pyz = PYZ(a.pure)

if ONEDIR:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='ExpenseManager', console=False, icon='assets/icon.ico', upx=False)
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='ExpenseManager')
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='ExpenseManager', console=False, icon='assets/icon.ico',
              upx=True, upx_exclude=['vcruntime140.dll', 'vcruntime140_1.dll'], runtime_tmpdir=None)
