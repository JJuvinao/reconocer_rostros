"""Detección de cajas de rostros con face_recognition/dlib."""

import numpy as np
from PIL import Image as PILImage

import config
from organizador.mapeo.cajas import desde_dlib, recortar_caja
from organizador.mapeo.modelos import _importar_face_recognition


def _calcular_iou(caja_a: tuple[int, int, int, int], caja_b: tuple[int, int, int, int]) -> float:
    x1, y1, w1, h1 = caja_a
    x2, y2, w2, h2 = caja_b
    xi = max(x1, x2)
    yi = max(y1, y2)
    wi = min(x1 + w1, x2 + w2) - xi
    hi = min(y1 + h1, y2 + h2) - yi
    if wi <= 0 or hi <= 0:
        return 0.0
    inter = wi * hi
    union = w1 * h1 + w2 * h2 - inter
    return inter / union if union > 0 else 0.0


def detectar_rostros(imagen: PILImage.Image) -> list[tuple[int, int, int, int]]:
    """Detecta rostros y devuelve cajas en píxeles de la imagen original."""
    original = imagen.convert("RGB")
    original_w, original_h = original.size
    escala = min(1.0, config.LADO_MAX_DETECCION / max(original.size))
    if escala < 1.0:
        ancho = max(1, round(original_w * escala))
        alto = max(1, round(original_h * escala))
        imagen_busqueda = original.resize((ancho, alto), PILImage.Resampling.LANCZOS)
    else:
        imagen_busqueda = original

    matriz = np.ascontiguousarray(np.asarray(imagen_busqueda, dtype=np.uint8))
    face_recognition = _importar_face_recognition()
    ubicaciones = face_recognition.face_locations(
        matriz,
        number_of_times_to_upsample=config.DETECCION_UPSAMPLE,
        model=config.DETECCION_MODELO,
    )

    escala_x = original_w / imagen_busqueda.width
    escala_y = original_h / imagen_busqueda.height
    cajas: list[tuple[int, int, int, int]] = []
    for ubicacion in ubicaciones:
        x, y, ancho, alto = desde_dlib(ubicacion)
        caja = recortar_caja(
            (
                round(x * escala_x),
                round(y * escala_y),
                round(ancho * escala_x),
                round(alto * escala_y),
            ),
            original.size,
        )
        if caja[2] < 10 or caja[3] < 10:
            continue
        if not any(
            _calcular_iou(caja, previa) > config.DETECCION_IOU_DUPLICADOS
            for previa in cajas
        ):
            cajas.append(caja)
    return cajas
