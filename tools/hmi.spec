# -*- mode: python ; coding: utf-8 -*-
"""Cu–Cu 하이브리드 TC 본더 HMI 배포본 (작업 19번)

빌드 (저장소 최상위 폴더, Windows):
    pip install pyinstaller
    pyinstaller tools/hmi.spec --noconfirm
결과:
    dist/CuHybridBonder_HMI/CuHybridBonder_HMI.exe   (폴더째 zip 으로 묶어 Release 에 첨부)
"""
import os

from PyInstaller.utils.hooks import collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

datas = [
    # 플랜트 · HW 인터록이 읽는 HW 파라미터 (고민수 원본)
    (os.path.join(ROOT, "hardware", "specs", "hw_params.json"), os.path.join("hardware", "specs")),
    # SilBackend 가 sys.path 로 불러오는 HW 인터록 모델 — 원래 위치 그대로 두어야 ../../specs 경로가 맞는다
    (os.path.join(ROOT, "hardware", "wiring", "sim", "hw_interlock.py"), os.path.join("hardware", "wiring", "sim")),
]

hidden = [m for m in collect_submodules("software", filter=lambda n: ".tests" not in n)]
hidden += collect_submodules("simulation.digital_twin")

a = Analysis(
    [os.path.join(ROOT, "tools", "hmi_launcher.py")],
    pathex=[ROOT],
    datas=datas,
    hiddenimports=hidden,
    excludes=["tkinter", "pytest", "IPython", "pandas", "software.tests"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="CuHybridBonder_HMI",
    console=False,          # 검은 콘솔 창 없이 HMI 만
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="CuHybridBonder_HMI", upx=False)
