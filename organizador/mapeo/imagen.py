"""Utilidades de apertura, listado y recorte de imágenes."""

import importlib
from importlib.util import find_spec
from pathlib import Path
from PIL import Image, ImageOps

import config

if find_spec("pillow_heif") is not None:
    getattr(importlib.import_module("pillow_heif"), "register_heif_opener")()


def abrir_imagen(ruta: Path) -> Image.Image:
    """Abre una imagen, corrige su orientación EXIF y la convierte a RGB."""
    with Image.open(ruta) as img:
        corregida = ImageOps.exif_transpose(img)
        return corregida.convert("RGB")


def listar_fotos(carpeta: Path) -> list[Path]:
    """Lista recursivamente las fotos válidas en una carpeta, ordenadas."""
    if not carpeta.exists():
        raise FileNotFoundError(f"La carpeta {carpeta} no existe.")
    fotos = [
        p for p in carpeta.rglob("*")
        if p.is_file() and p.suffix.lower() in config.EXTENSIONES_VALIDAS
    ]
    return sorted(fotos)


def recortar_rostro(imagen: Image.Image, caja: tuple[int, int, int, int]) -> Image.Image:
    """Devuelve una copia del recorte de rostro dado por (x, y, ancho, alto)."""
    x, y, ancho, alto = caja
    return imagen.crop((x, y, x + ancho, y + alto)).copy()


def ampliar_caja(
    caja: tuple[int, int, int, int],
    tamano: tuple[int, int],
    margen: float | None = None,
) -> tuple[int, int, int, int]:
    """Amplía cada lado de `caja` un `margen` y recorta a los límites de `tamano` (ancho, alto)."""
    if margen is None:
        margen = config.DETECCION_MARGEN
    x, y, w, h = caja
    img_w, img_h = tamano
    mx = int(round(w * margen))
    my = int(round(h * margen))
    nx = max(0, x - mx)
    ny = max(0, y - my)
    nx2 = min(img_w, x + w + mx)
    ny2 = min(img_h, y + h + my)
    return (nx, ny, max(0, nx2 - nx), max(0, ny2 - ny))
