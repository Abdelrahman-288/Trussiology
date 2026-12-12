# PyInstaller spec: onedir, windowed. Output: dist\Trussiology\Trussiology.exe
# Run from the project folder: pyinstaller --noconfirm packaging/trussiology.spec
import os

ROOT = os.path.dirname(SPECPATH)  # noqa: F821 (SPECPATH is set by PyInstaller)

a = Analysis(  # noqa: F821
    [os.path.join(ROOT, "packaging", "launch.py")],
    pathex=[os.path.join(ROOT, "src")],
    datas=[(os.path.join(ROOT, "examples"), "examples"),
           (os.path.join(ROOT, "assets", "icon"), os.path.join("assets", "icon")),
           (os.path.join(ROOT, "src", "trussiology", "data"),
            os.path.join("src", "trussiology", "data"))],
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
    icon=os.path.join(ROOT, "assets", "icon", "trussiology.ico"),
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Trussiology", upx=False)  # noqa: F821
