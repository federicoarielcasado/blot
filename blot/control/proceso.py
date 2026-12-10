"""La configuración del servidor y su proceso.

El servidor corre como un proceso aparte del panel: si el panel se cierra,
el servidor sigue andando y la prueba no se corta. El panel guarda el número
de proceso en local/servidor.pid y lo reencuentra al abrirse de nuevo.

Todo lo de esta PC vive en local/ (fuera de git): la configuración con la
clave de administración, la base de desarrollo, el registro y los respaldos.

El túnel es otro proceso aparte: `cloudflared` publica el servidor en una
dirección https://….trycloudflare.com para que los testers entren desde
afuera, sin abrir puertos del router. La dirección cambia cada vez que se
abre el túnel.
"""

from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parents[2]
LOCAL = RAIZ / "local"
DIRECCION_TUNEL = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")
# Dónde lo deja el instalador de Windows si no quedó en el PATH.
CLOUDFLARED = [Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "cloudflared" / "cloudflared.exe",
               Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "cloudflared" / "cloudflared.exe"]


def _clave() -> str:
    return secrets.token_urlsafe(24)


@dataclass
class Configuracion:
    puerto: int = 8000
    host: str = "127.0.0.1"
    base: str = f"sqlite:///{(LOCAL / 'blot.db').as_posix()}"
    inicio: str | None = None             # ISO 8601 con zona: apertura del día 1
    respetar_horario: bool = True
    ia_al_iniciar: bool = True
    respaldos: str = str(LOCAL / "respaldos")
    admin_token: str = field(default_factory=_clave)

    def validar(self) -> None:
        if not 1024 <= self.puerto <= 65535:
            raise ValueError("el puerto va de 1024 a 65535")
        if self.inicio:
            fecha = datetime.fromisoformat(self.inicio)
            if fecha.tzinfo is None:
                raise ValueError("el inicio necesita la zona horaria, por ejemplo 2027-01-04T10:00-03:00")

    def entorno(self) -> dict[str, str]:
        """Las variables con las que arranca el servidor."""
        env = {**os.environ, "BLOT_DB": self.base, "BLOT_ADMIN_TOKEN": self.admin_token,
               "BLOT_HORARIO": "1" if self.respetar_horario else "0",
               "BLOT_IA": "1" if self.ia_al_iniciar else "0",
               "BLOT_RESPALDOS": self.respaldos, "PYTHONIOENCODING": "utf-8"}
        if self.inicio:
            env["BLOT_INICIO"] = self.inicio
        else:
            env.pop("BLOT_INICIO", None)
        return env


class Control:
    def __init__(self, carpeta: Path = LOCAL, tunel: list[str] | None = None):
        self.carpeta = carpeta
        self.archivo_config = carpeta / "control.json"
        self.archivo_pid = carpeta / "servidor.pid"
        self.archivo_log = carpeta / "servidor.log"
        self.pid_tunel = carpeta / "tunel.pid"
        self.log_tunel = carpeta / "tunel.log"
        self._comando_tunel = tunel  # para las pruebas; si no, cloudflared
        carpeta.mkdir(parents=True, exist_ok=True)

    # --- Configuración -------------------------------------------------

    def config(self) -> Configuracion:
        if not self.archivo_config.exists():
            c = Configuracion()
            self.guardar(c)
            return c
        datos = json.loads(self.archivo_config.read_text(encoding="utf-8"))
        return Configuracion(**{k: v for k, v in datos.items() if k in Configuracion.__dataclass_fields__})

    def guardar(self, c: Configuracion) -> None:
        c.validar()
        self.archivo_config.write_text(json.dumps(asdict(c), indent=2), encoding="utf-8")

    def cambiar(self, cambios: dict) -> Configuracion:
        if self.pid() is not None:
            raise RuntimeError("apagá el servidor antes de cambiar la configuración")
        actual = asdict(self.config())
        desconocidas = set(cambios) - set(actual) - {"admin_token"}
        if desconocidas:
            raise ValueError(f"no existe: {', '.join(sorted(desconocidas))}")
        actual.update({k: v for k, v in cambios.items() if k != "admin_token"})
        c = Configuracion(**actual)
        self.guardar(c)
        return c

    # --- Proceso -------------------------------------------------------

    def pid(self) -> int | None:
        """El proceso del servidor, si sigue vivo."""
        return _pid_vivo(self.archivo_pid)

    def url(self) -> str:
        c = self.config()
        return f"http://{c.host}:{c.puerto}"

    def responde(self) -> bool:
        try:
            return httpx.get(f"{self.url()}/salud", timeout=1).status_code == 200
        except httpx.HTTPError:
            return False

    def estado(self) -> dict:
        pid = self.pid()
        if pid is None:
            return {"estado": "apagado", "pid": None}
        return {"estado": "encendido" if self.responde() else "arrancando", "pid": pid,
                "url": self.url()}

    def iniciar(self) -> dict:
        if self.pid() is not None:
            raise RuntimeError("el servidor ya está encendido")
        c = self.config()
        Path(c.respaldos).mkdir(parents=True, exist_ok=True)
        with open(self.archivo_log, "ab") as log:
            log.write(f"\n=== encendido {datetime.now().isoformat(timespec='seconds')} ===\n".encode())
            log.flush()
            proceso = _lanzar([sys.executable, "-m", "blot.servidor", "correr", "--host", c.host,
                               "--puerto", str(c.puerto)], log, c.entorno())
        self.archivo_pid.write_text(str(proceso.pid))
        return self.estado()

    def detener(self, espera: float = 15) -> dict:
        """Le pide al servidor que se apague solo; si no lo hace a tiempo, lo corta."""
        pid = self.pid()
        if pid is None:
            raise RuntimeError("el servidor ya está apagado")
        try:
            self.admin("POST", "apagar")
        except httpx.HTTPError:
            pass
        limite = time.monotonic() + espera
        while time.monotonic() < limite and _vivo(pid):
            time.sleep(0.3)
        if _vivo(pid):
            _matar(pid)
        self.archivo_pid.unlink(missing_ok=True)
        return self.estado()

    # --- Túnel ----------------------------------------------------------

    def comando_tunel(self) -> list[str] | None:
        if self._comando_tunel is not None:
            return self._comando_tunel
        exe = shutil.which("cloudflared") or next((str(r) for r in CLOUDFLARED if r.exists()), None)
        if exe is None:
            return None
        return [exe, "tunnel", "--no-autoupdate", "--url", self.url()]

    def tunel(self) -> dict:
        """Si el túnel está abierto y en qué dirección lo ven los testers."""
        if self.comando_tunel() is None:
            return {"estado": "sin_instalar", "url": None}
        if _pid_vivo(self.pid_tunel) is None:
            return {"estado": "cerrado", "url": None}
        url = None
        if self.log_tunel.exists():
            hallado = DIRECCION_TUNEL.findall(self.log_tunel.read_text(encoding="utf-8", errors="replace"))
            url = hallado[-1] if hallado else None
        return {"estado": "abierto" if url else "conectando", "url": url}

    def abrir_tunel(self) -> dict:
        comando = self.comando_tunel()
        if comando is None:
            raise RuntimeError("falta instalar cloudflared")
        if _pid_vivo(self.pid_tunel) is not None:
            raise RuntimeError("el túnel ya está abierto")
        if self.pid() is None:
            raise RuntimeError("encendé el servidor antes de abrir el túnel")
        with open(self.log_tunel, "wb") as log:  # de cero: la dirección es nueva cada vez
            proceso = _lanzar(comando, log, dict(os.environ))
        self.pid_tunel.write_text(str(proceso.pid))
        return self.tunel()

    def cerrar_tunel(self) -> dict:
        pid = _pid_vivo(self.pid_tunel)
        if pid is None:
            raise RuntimeError("el túnel ya está cerrado")
        _matar(pid)
        self.pid_tunel.unlink(missing_ok=True)
        return self.tunel()

    def poblar(self, cantidad: int) -> str:
        """Crea rivales de la IA en la base, esté o no encendido el servidor."""
        c = self.config()
        r = subprocess.run([sys.executable, "-m", "blot.servidor", "poblar", str(cantidad)],
                           cwd=RAIZ, env=c.entorno(), capture_output=True, text=True,
                           encoding="utf-8", timeout=120)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip().splitlines()[-1] if r.stderr else "falló")
        return r.stdout

    def log(self, lineas: int = 200) -> list[str]:
        if not self.archivo_log.exists():
            return []
        with open(self.archivo_log, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 200_000))
            texto = f.read().decode("utf-8", errors="replace")
        return texto.splitlines()[-lineas:]

    def admin(self, metodo: str, ruta: str, **kwargs) -> httpx.Response:
        c = self.config()
        cabeceras = {"X-Admin": c.admin_token}
        if kwargs.get("content"):
            cabeceras["Content-Type"] = "application/json"
        return httpx.request(metodo, f"{self.url()}/admin/{ruta}", headers=cabeceras,
                             timeout=30, **kwargs)


def _lanzar(comando: list[str], log, entorno: dict[str, str]) -> subprocess.Popen:
    """Arranca un proceso que sigue vivo aunque se cierre el panel."""
    opciones: dict = {}
    if sys.platform == "win32":
        opciones["creationflags"] = (subprocess.CREATE_NEW_PROCESS_GROUP
                                     | subprocess.DETACHED_PROCESS
                                     | subprocess.CREATE_NO_WINDOW)
    else:
        opciones["start_new_session"] = True
    return subprocess.Popen(comando, cwd=RAIZ, env=entorno, stdout=log, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, **opciones)


def _pid_vivo(archivo: Path) -> int | None:
    """El proceso anotado en el archivo, si sigue vivo; si murió, borra la anotación."""
    if not archivo.exists():
        return None
    try:
        pid = int(archivo.read_text())
    except ValueError:
        return None
    if _vivo(pid):
        return pid
    archivo.unlink(missing_ok=True)
    return None


def _vivo(pid: int) -> bool:
    if sys.platform == "win32":
        import ctypes

        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        codigo = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(codigo))
        k.CloseHandle(h)
        return bool(ok) and codigo.value == 259  # STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _matar(pid: int) -> None:
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        import signal

        os.kill(pid, signal.SIGTERM)
