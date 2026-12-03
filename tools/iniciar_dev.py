import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 5000
FRONTEND_HOST = "127.0.0.1"
FRONTEND_PORT = 5173


def _comando_npm():
    if os.name == "nt":
        return shutil.which("npm.cmd") or shutil.which("npm")
    return shutil.which("npm")


def _iniciar(comando, env):
    opcoes = {
        "cwd": RAIZ,
        "env": env,
        "stdin": subprocess.DEVNULL,
    }
    if os.name == "nt":
        opcoes["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        opcoes["start_new_session"] = True
    return subprocess.Popen(comando, **opcoes)


def _encerrar(processo):
    if processo is None or processo.poll() is not None:
        return
    try:
        if os.name == "nt":
            processo.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            processo.terminate()
        processo.wait(timeout=8)
    except (OSError, subprocess.TimeoutExpired):
        processo.kill()
        processo.wait(timeout=5)


def main():
    npm = _comando_npm()
    if not npm:
        print("ERRO: npm não encontrado no PATH.", flush=True)
        return 1

    env = os.environ.copy()
    env["PYTHONUNBUFFERED"] = "1"
    backend = None
    frontend = None

    try:
        backend = _iniciar(
            [sys.executable, str(RAIZ / "tools" / "boot_dev.py")], env
        )
        frontend = _iniciar(
            [
                npm,
                "--prefix",
                str(RAIZ / "frontend"),
                "run",
                "dev",
                "--",
                "--host",
                FRONTEND_HOST,
                "--port",
                str(FRONTEND_PORT),
                "--strictPort",
            ],
            env,
        )

        print("", flush=True)
        print(
            f"BACKEND:  http://{BACKEND_HOST}:{BACKEND_PORT} "
            f"(health: /api/healthz)",
            flush=True,
        )
        print(
            f"FRONTEND: http://{FRONTEND_HOST}:{FRONTEND_PORT}",
            flush=True,
        )
        print("Pressione Ctrl+C para encerrar os dois.", flush=True)

        while True:
            if backend.poll() is not None:
                print(
                    f"Backend encerrou com código {backend.returncode}.",
                    flush=True,
                )
                return backend.returncode or 1
            if frontend.poll() is not None:
                print(
                    f"Frontend encerrou com código {frontend.returncode}.",
                    flush=True,
                )
                return frontend.returncode or 1
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("Encerrando backend e frontend...", flush=True)
        return 0
    finally:
        _encerrar(frontend)
        _encerrar(backend)


if __name__ == "__main__":
    sys.exit(main())
