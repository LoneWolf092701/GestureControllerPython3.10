# -*- mode: python ; coding: utf-8 -*-

import sys
import os
from PyInstaller.utils.hooks import collect_all, collect_data_files
from PyInstaller.utils.hooks import copy_metadata

# Collect everything aggressively
packages = ['mediapipe', 'cv2', 'numpy', 'vlc', 'protobuf', 'speech_recognition', 'pyaudio', 'pocketsphinx']
datas = []
binaries = []
hiddenimports = []

for pkg in packages:
    tmp_datas, tmp_binaries, tmp_hidden = collect_all(pkg)
    datas += tmp_datas
    binaries += tmp_binaries
    hiddenimports += tmp_hidden

# Extra MediaPipe data files (models etc.)
datas += collect_data_files('mediapipe')

# Protobuf metadata (for runtime compatibility)
datas += copy_metadata('protobuf')

# Include Tcl/Tk data for tkinter (themes, fonts, etc.) - critical for UI rendering
tcl_dir = os.path.join(sys.base_prefix, 'tcl')
datas += [(os.path.join(tcl_dir, 'tcl8.6'), 'tcl8.6')]
datas += [(os.path.join(tcl_dir, 'tk8.6'), 'tk8.6')]

# Common hidden imports for MediaPipe/OpenCV/Protobuf/Speech
hiddenimports += [
    'mediapipe.python.solutions.hands',
    'mediapipe.python.solutions.drawing_utils',
    'mediapipe.framework.formats.landmark_pb2',
    'sklearn.utils._cython_blas',
    'sklearn.neighbors.typedefs',
    'google.protobuf',
    'google.protobuf.internal',
    'google.protobuf.internal.builder',
    'speech_recognition',
    'pyaudio',
    'pocketsphinx',
    'pocketsphinx.pocketsphinx'  # Extra for Sphinx
]

a = Analysis(
    ['gesture_controller_gui.py'],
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
    cipher=None,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=None)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    name='GestureController',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,  # Keep console=True for debugging runtime errors
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)