"""Detección y dibujo de puntos faciales con face_recognition/dlib."""

import numpy as np
from PIL import Image, ImageDraw

from organizador.mapeo.cajas import a_dlib
from organizador.mapeo.modelos import _importar_face_recognition


def detectar_puntos(
    imagen: Image.Image,
    caja_ampliada: tuple[int, int, int, int],
    caja_rostro: tuple[int, int, int, int],
) -> list[tuple[float, float]] | None:
    """Devuelve puntos en coordenadas del recorte ampliado."""
    ax, ay, aw, ah = caja_ampliada
    x, y, ancho, alto = caja_rostro
    recorte = imagen.crop((ax, ay, ax + aw, ay + ah)).convert("RGB")
    if recorte.width == 0 or recorte.height == 0:
        return None

    caja_relativa = (x - ax, y - ay, ancho, alto)
    matriz = np.ascontiguousarray(np.asarray(recorte, dtype=np.uint8))
    face_recognition = _importar_face_recognition()
    resultados = face_recognition.face_landmarks(
        matriz,
        face_locations=[a_dlib(caja_relativa)],
    )
    if not resultados:
        return None
    return [
        (float(px), float(py))
        for puntos in resultados[0].values()
        for px, py in puntos
    ]


def dibujar_puntos(
    recorte: Image.Image,
    puntos: list[tuple[float, float]] | None,
) -> Image.Image:
    """Devuelve una copia de `recorte` con los puntos faciales dibujados."""
    copia = recorte.convert("RGB").copy()
    if not puntos:
        return copia

    draw = ImageDraw.Draw(copia)
    radio = max(1, min(copia.size) // 64)
    for px, py in puntos:
        draw.ellipse(
            (px - radio, py - radio, px + radio, py + radio),
            fill=(0, 255, 128),
        )
    return copia
