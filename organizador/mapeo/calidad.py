"""Evaluación de calidad independiente por criterio de un recorte facial."""

import numpy as np
from PIL import Image
from scipy.ndimage import laplace

import config


def compute_sharpness(gray: np.ndarray) -> float:
    """Calcula nitidez normalizada a NITIDEZ_LADO x NITIDEZ_LADO usando varianza del Laplaciano."""
    lado = config.NITIDEZ_LADO
    redim = np.asarray(
        Image.fromarray(np.asarray(gray, dtype=np.uint8)).resize(
            (lado, lado),
            Image.Resampling.BOX,
        ),
        dtype=np.float64,
    )
    return float(laplace(redim).var())


def compute_brightness(gray: np.ndarray) -> float:
    """Calcula brillo promedio [0, 255]."""
    return float(np.mean(gray))


def evaluar_calidad(recorte: np.ndarray) -> str | None:
    """Evalúa tamaño, brillo y nitidez de forma independiente; devuelve motivo o None."""
    if recorte is None or recorte.size == 0:
        return "muy_pequeno"
    h, w = recorte.shape[:2]
    if min(h, w) < config.ROSTRO_TAMANO_MIN:
        return "muy_pequeno"

    gray = (
        np.asarray(Image.fromarray(recorte, mode="RGB").convert("L"))
        if recorte.ndim == 3
        else recorte
    )
    brightness = compute_brightness(gray)
    if brightness < config.BRILLO_MIN:
        return "oscuro"
    if brightness > config.BRILLO_MAX:
        return "sobreexpuesto"

    sharpness = compute_sharpness(gray)
    if sharpness < config.NITIDEZ_MIN:
        return "borroso"

    return None
