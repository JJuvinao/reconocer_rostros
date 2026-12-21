"""Exploración segura de carpetas locales para el selector de la interfaz."""

import os
from pathlib import Path
import re
import string

import config

_NOMBRE_CARPETA_RE = re.compile(r"^[\w .-]{1,100}$")


class ErrorExploracion(Exception):
    """Error controlado al explorar o crear carpetas."""

    def __init__(self, codigo: int, mensaje: str):
        super().__init__(mensaje)
        self.codigo = codigo
        self.mensaje = mensaje


def _obtener_raices() -> list[str]:
    if os.name == "nt":
        return [
            f"{letra}:\\"
            for letra in string.ascii_uppercase
            if os.path.exists(f"{letra}:\\")
        ]
    return ["/"]


def listar_carpeta(ruta: str | None) -> dict:
    """Lista subcarpetas directas y cuenta fotos válidas en la carpeta indicada."""
    objetivo = Path.home() if not ruta or not ruta.strip() else Path(ruta.strip())
    objetivo = objetivo.resolve()

    if not objetivo.exists():
        raise ErrorExploracion(404, "La carpeta indicada no existe.")
    if not objetivo.is_dir():
        raise ErrorExploracion(400, "La ruta indicada no es una carpeta.")

    try:
        entradas = list(os.scandir(objetivo))
    except PermissionError as exc:
        raise ErrorExploracion(403, "No tienes permiso para abrir esta carpeta.") from exc
    except OSError as exc:
        raise ErrorExploracion(400, f"No se pudo leer la carpeta: {exc}") from exc

    carpetas: list[dict[str, str]] = []
    fotos_directas = 0

    for entrada in entradas:
        nombre = entrada.name
        try:
            if entrada.is_dir():
                if nombre.startswith("."):
                    continue
                carpetas.append({"nombre": nombre, "ruta": str(Path(entrada.path).resolve())})
            elif entrada.is_file():
                if Path(nombre).suffix.lower() in config.EXTENSIONES_VALIDAS:
                    fotos_directas += 1
        except (PermissionError, OSError):
            continue

    carpetas.sort(key=lambda c: c["nombre"].casefold())
    padre = str(objetivo.parent) if objetivo.parent != objetivo else None

    return {
        "ruta": str(objetivo),
        "padre": padre,
        "raices": _obtener_raices(),
        "carpetas": carpetas,
        "fotos_directas": fotos_directas,
        "es_instancia": (objetivo / "instancia.json").is_file(),
    }


def crear_carpeta(ruta_padre: str, nombre: str) -> str:
    """Crea una subcarpeta validando el nombre y devuelve su ruta absoluta."""
    if not isinstance(nombre, str):
        raise ErrorExploracion(400, "Nombre de carpeta inválido.")
    if nombre in ("", ".", "..") or "/" in nombre or "\\" in nombre or not _NOMBRE_CARPETA_RE.fullmatch(nombre):
        raise ErrorExploracion(
            400,
            "Nombre inválido: usa solo letras, dígitos, espacios y . _ - (máximo 100 caracteres).",
        )
    if not nombre.strip():
        raise ErrorExploracion(400, "El nombre de la carpeta no puede estar vacío.")

    padre = Path(ruta_padre).resolve()
    if not padre.exists():
        raise ErrorExploracion(404, "La carpeta padre no existe.")
    if not padre.is_dir():
        raise ErrorExploracion(400, "La ruta padre no es una carpeta.")

    nueva = padre / nombre
    if nueva.exists():
        raise ErrorExploracion(409, "Ya existe una carpeta o archivo con ese nombre.")

    try:
        nueva.mkdir(parents=False, exist_ok=False)
    except PermissionError as exc:
        raise ErrorExploracion(403, "No tienes permiso para crear una carpeta aquí.") from exc
    except FileExistsError as exc:
        raise ErrorExploracion(409, "Ya existe una carpeta con ese nombre.") from exc
    except OSError as exc:
        raise ErrorExploracion(400, f"No se pudo crear la carpeta: {exc}") from exc

    return str(nueva.resolve())
