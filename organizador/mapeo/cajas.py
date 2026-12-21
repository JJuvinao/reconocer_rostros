"""Conversiones entre cajas del organizador y ubicaciones dlib."""

from typing import TypeAlias

Caja: TypeAlias = tuple[int, int, int, int]
UbicacionDlib: TypeAlias = tuple[int, int, int, int]


def a_dlib(caja: Caja) -> UbicacionDlib:
    """Convierte (x, y, ancho, alto) a (arriba, derecha, abajo, izquierda)."""
    x, y, ancho, alto = caja
    return (y, x + ancho, y + alto, x)


def desde_dlib(ubicacion: UbicacionDlib) -> Caja:
    """Convierte (arriba, derecha, abajo, izquierda) a (x, y, ancho, alto)."""
    arriba, derecha, abajo, izquierda = ubicacion
    return (izquierda, arriba, derecha - izquierda, abajo - arriba)


def recortar_caja(caja: Caja, tamano: tuple[int, int]) -> Caja:
    """Recorta (x, y, ancho, alto) a los límites de una imagen."""
    x, y, ancho, alto = caja
    img_ancho, img_alto = tamano
    x1 = min(max(x, 0), img_ancho)
    y1 = min(max(y, 0), img_alto)
    x2 = min(max(x + ancho, 0), img_ancho)
    y2 = min(max(y + alto, 0), img_alto)
    return (x1, y1, max(0, x2 - x1), max(0, y2 - y1))
