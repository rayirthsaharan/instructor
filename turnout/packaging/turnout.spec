# PyInstaller recipe for Turnout: one folder, no console window.
# Build with packaging/build.bat (Windows) or packaging/build.command (Mac).
# PyInstaller runs this file as Python, so SPECPATH is the folder that holds it.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

here = Path(SPECPATH)  # noqa: F821 - SPECPATH is provided by PyInstaller
root = here.parent
package = root / "turnout"

# Screens and help articles are loaded by name at run time, so PyInstaller cannot see them
# by reading imports. Listing every file makes sure none is left out, whatever folder the
# build is started from.
hidden = [
    ".".join(path.relative_to(root).with_suffix("").parts).removesuffix(".__init__")
    for path in sorted(package.rglob("*.py"))
]

# Files that are not Python: the fonts (with their license) and the database layout.
datas = [
    (str(package / "assets" / "fonts"), "turnout/assets/fonts"),
    (str(package / "assets" / "icon.png"), "turnout/assets"),
    (str(package / "storage" / "schema.sql"), "turnout/storage"),
    (str(root / "CREDITS.md"), "."),
    (str(root / "AI_USE.md"), "."),
]
# Package metadata of Qt's Python bindings; it carries their license files.
for name in ("PySide6-Essentials", "shiboken6"):
    try:
        datas += copy_metadata(name)
    except Exception:  # the package may be installed under another name
        pass

# Qt modules and Python libraries Turnout never uses. Leaving them out keeps the folder small.
unused = [
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
    "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtSvg", "PySide6.QtSvgWidgets", "PySide6.QtDBus", "PySide6.QtXml",
    "PySide6.QtPrintSupport", "PySide6.QtConcurrent", "PySide6.QtDesigner",
    "PySide6.QtHelp", "PySide6.QtUiTools", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore", "PySide6.QtCharts",
    "tkinter", "matplotlib", "numpy", "pytest", "unittest", "pydoc", "test",
]

icon = None
if sys.platform == "win32":
    icon = str(here / "icon.ico")
elif sys.platform == "darwin":
    icon = str(here / "icon.icns")

a = Analysis(  # noqa: F821
    [str(here / "entry.py")],
    pathex=[str(root)],
    datas=datas,
    hiddenimports=hidden,
    excludes=unused,
)
# Qt libraries and plugins that nothing in Turnout loads (QML, Quick, PDF viewer, network, SVG).
skip = ("Qt6Quick", "Qt6Qml", "Qt6Pdf", "Qt6Network", "Qt6Svg", "Qt6OpenGL", "Qt6VirtualKeyboard")
a.binaries = [b for b in a.binaries if not any(word in b[0] for word in skip)]

pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Turnout",
    console=False,  # windowed: no black console window behind the app
    icon=icon,
)
coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Turnout",
)
if sys.platform == "darwin":
    app = BUNDLE(  # noqa: F821
        coll,
        name="Turnout.app",
        icon=icon,
        bundle_identifier="org.example.turnout",
    )
