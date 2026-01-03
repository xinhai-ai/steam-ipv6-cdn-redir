# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

# 数据文件（证书等）
datas = [
    ('ca.crt', '.'),
    ('ca.key', '.'),
    ('ca.cnf', '.'),
]

# 二进制文件（Go 代理程序）
binaries = [
    ('steam-proxy.exe', '.'),
]

# 隐藏导入（确保所有依赖都被包含）
hiddenimports = [
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
    'requests',
    'cryptography',
    'cryptography.hazmat.primitives.serialization',
    'queue',
    'asyncio',
    'socket',
    'ssl',
    'dataclasses',
    'threading',
    'subprocess',
    'platform',
    'tempfile',
]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='SteamIPv6CDNRedir',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # 不显示控制台窗口
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,  # 如果有图标文件，可以添加：icon='icon.ico'
)
