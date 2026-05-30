# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec — 단일 exe 빌드 (GitHub Actions의 Windows 러너에서 실행)
import os
from PyInstaller.utils.hooks import collect_submodules

datas = [
    ('templates', 'templates'),
]
# 한글 폰트가 assets에 있으면 포함
if os.path.isdir('assets'):
    datas.append(('assets', 'assets'))

hiddenimports = (collect_submodules('reportlab')
                 + ['docx', 'openpyxl', 'pptx', 'pypdf', 'cv2', 'PIL'])

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='보고서AI',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,         # 콘솔창 숨김 (요청사항). 디버그 시 True로
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=('assets/icon.ico' if os.path.exists('assets/icon.ico') else None),
)
