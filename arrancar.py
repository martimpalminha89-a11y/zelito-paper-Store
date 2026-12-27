"""Abre a app; se algo falhar, grava o erro e mostra-o no Bloco de Notas."""
import os, sys, runpy, traceback, datetime, ctypes

ERRO = os.path.join(os.environ.get("APPDATA", "."), "ZulitoStore", "erro.txt")

def registar(*e):
    os.makedirs(os.path.dirname(ERRO), exist_ok=True)
    primeiro = not getattr(registar, "aberto", False)
    with open(ERRO, "w" if primeiro else "a", encoding="utf-8") as f:
        f.write(f"{datetime.datetime.now()}\n{''.join(traceback.format_exception(*e))}\n")
    if primeiro:
        registar.aberto = True
        os.startfile(ERRO)

# Impede duas instâncias da Zulito Store no mesmo utilizador.
_mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\ZulitoStore_SingleInstance")
if ctypes.windll.kernel32.GetLastError() == 183:
    raise SystemExit(0)
sys.excepthook = registar
try:
    pasta = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, pasta)
    runpy.run_path(os.path.join(pasta, "zulito.py"), run_name="__main__")
except SystemExit:
    raise
except BaseException:
    registar(*sys.exc_info())
