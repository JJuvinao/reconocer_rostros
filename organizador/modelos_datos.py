"""Tipos de datos compartidos entre las etapas del organizador."""

from dataclasses import dataclass
from typing import Literal

RostroId = tuple[str, int]  # (foto_id, indice_de_rostro)


@dataclass
class RostroRegistro:
    indice: int
    caja: tuple[int, int, int, int]  # x, y, ancho, alto en píxeles de la imagen ya orientada
    puntos: list[tuple[float, float]] | None
    estado: Literal["mapeado", "fallido"]
    motivo: str | None  # "muy_pequeno" | "borroso" | "oscuro" | "sobreexpuesto" | "sin_huella"
    aviso: str | None = None  # "sin_puntos" cuando el rostro es válido pero no se obtuvieron puntos


@dataclass
class FotoRegistro:
    foto_id: str  # sha1 de la ruta relativa
    ruta_relativa: str
    estado: Literal["mapeada", "con_fallos", "sin_rostro", "error"]
    motivo: str | None  # solo para "error"
    rostros: list[RostroRegistro]
    huellas_calculadas: bool = False
    tamano: int | None = None
    mtime: float | None = None
