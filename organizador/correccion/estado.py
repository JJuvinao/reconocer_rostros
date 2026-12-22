"""Estado persistente de revisión y corrección manual en _datos/ubicaciones.json."""

from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path


class SinDatosDeCorreccion(Exception):
    """La instancia no tiene _datos/ubicaciones.json (organizada antes de esta función)."""


@dataclass
class Ubicacion:
    foto_id: str
    carpeta: str
    archivo: str
    rostro: int | None
    origen: str | None = None


@dataclass
class EstadoCorreccion:
    version: int
    siguiente_persona: int
    ubicaciones: dict[str, Ubicacion]
    distintas: list[tuple[str, str]]
    historial: list[dict]
    carpetas_persona: set[str] = field(default_factory=set)


def es_carpeta_persona(estado: EstadoCorreccion, carpeta: str) -> bool:
    return carpeta.startswith("persona_") or carpeta in estado.carpetas_persona


def _ruta_estado(datos_dir: Path) -> Path:
    return Path(datos_dir) / "ubicaciones.json"


def cargar(datos_dir: Path) -> EstadoCorreccion:
    """Carga EstadoCorreccion desde _datos/ubicaciones.json."""
    ruta = _ruta_estado(datos_dir)
    if not ruta.is_file():
        raise SinDatosDeCorreccion(
            "Esta instancia no tiene datos de ubicación para revisión manual."
        )
    bruto = json.loads(ruta.read_text(encoding="utf-8"))
    ubicaciones = {
        fid: Ubicacion(
            foto_id=u["foto_id"],
            carpeta=u["carpeta"],
            archivo=u["archivo"],
            rostro=u.get("rostro"),
            origen=u.get("origen"),
        )
        for fid, u in bruto.get("ubicaciones", {}).items()
    }
    distintas = [(par[0], par[1]) for par in bruto.get("distintas", [])]
    return EstadoCorreccion(
        version=int(bruto["version"]),
        siguiente_persona=int(bruto["siguiente_persona"]),
        ubicaciones=ubicaciones,
        distintas=distintas,
        historial=list(bruto.get("historial", [])),
        carpetas_persona=set(bruto.get("carpetas_persona", [])),
    )


def guardar(datos_dir: Path, estado: EstadoCorreccion) -> None:
    """Guarda EstadoCorreccion de forma atómica en _datos/ubicaciones.json."""
    datos_path = Path(datos_dir)
    datos_path.mkdir(parents=True, exist_ok=True)
    ruta = _ruta_estado(datos_path)
    tmp = datos_path / "ubicaciones.json.tmp"
    payload = {
        "version": estado.version,
        "siguiente_persona": estado.siguiente_persona,
        "ubicaciones": {fid: asdict(u) for fid, u in estado.ubicaciones.items()},
        "distintas": [list(par) for par in estado.distintas],
        "historial": estado.historial,
        "carpetas_persona": sorted(estado.carpetas_persona),
    }
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, ruta)
