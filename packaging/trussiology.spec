# PyInstaller spec: onedir, windowed. Output: dist\Trussiology\Trussiology.exe
# Run from the project folder: pyinstaller --noconfirm packaging/trussiology.spec
import os

ROOT = os.path.dirname(SPECPATH)  # noqa: F821 (SPECPATH is set by PyInstaller)

a = Analysis(  # noqa: F821
    [os.path.join(ROOT, "packaging", "launch.py")],
    pathex=[os.path.join(ROOT, "src")],
    datas=[(os.path.join(ROOT, "examples"), "examples")],
    excludes=["pytest", "mypy", "ruff", "PyInstaller"],
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Trussiology",
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Trussiology", upx=False)  # noqa: F821
