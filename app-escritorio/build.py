import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).parent
VENV_PYTHON = BASE / "venv" / "Scripts" / "python.exe"
SPEC = BASE / "tk.spec"

if not VENV_PYTHON.exists():
    print(f"ERROR: No se encuentra {VENV_PYTHON}")
    print("Asegúrate de que el venv existe y está en la carpeta correcta.")
    sys.exit(1)

print("=== Iniciando compilación con PyInstaller ===")
print(f"Python: {VENV_PYTHON}")
print(f"Spec:   {SPEC}")
print()

result = subprocess.run([str(VENV_PYTHON), "-m", "PyInstaller", "--noconfirm", "--clean", str(SPEC)], cwd=BASE)

if result.returncode == 0:
    print()
    print("=== Compilación exitosa ===")
    print(f"El ejecutable está en: {BASE / 'dist' / 'FichasADN-ConIllustrator' / 'FichasADN-ConIllustrator.exe'}")
    print("Copia toda la carpeta 'dist/FichasADN-ConIllustrator/' al PC destino.")
else:
    print()
    print(f"=== Error: código {result.returncode} ===")
    sys.exit(result.returncode)
