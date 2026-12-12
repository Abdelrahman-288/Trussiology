import subprocess
import sys


def test_core_does_not_import_tkinter():
    code = "import sys, trussiology.core.solver; sys.exit('tkinter' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
