"""Extracción y validación de huellas faciales con face_recognition/dlib."""

import numpy as np
from PIL import Image

import config
from organizador.mapeo.cajas import a_dlib
from organizador.mapeo.modelos import _importar_face_recognition


def nombre_modelo() -> str:
    return f"{config.MOTOR_HUELLAS}-{config.MODELO_CODIFICACION}-j{config.NUM_JITTERS}"


def validar_huella(vector: np.ndarray) -> None:
    vector = np.asarray(vector)
    if vector.shape != (config.DIM_HUELLA,):
        raise ValueError(f"La huella debe tener forma ({config.DIM_HUELLA},).")
    if not np.isfinite(vector).all():
        raise ValueError("La huella contiene valores no finitos.")


def calcular_huellas(
    imagen: Image.Image,
    cajas: list[tuple[int, int, int, int]],
) -> list[np.ndarray | None]:
    """Calcula una huella por caja, conservando el orden y las posiciones vacías."""
    if not cajas:
        return []

    face_recognition = _importar_face_recognition()
    matriz = np.ascontiguousarray(np.asarray(imagen.convert("RGB"), dtype=np.uint8))
    huellas: list[np.ndarray | None] = []
    for caja in cajas:
        codigos = face_recognition.face_encodings(
            matriz,
            known_face_locations=[a_dlib(caja)],
            num_jitters=config.NUM_JITTERS,
            model=config.MODELO_CODIFICACION,
        )
        if not codigos:
            huellas.append(None)
            continue
        vector = np.asarray(codigos[0], dtype=np.float32)
        validar_huella(vector)
        huellas.append(vector)
    return huellas


def calcular_huella(
    imagen: Image.Image,
    caja: tuple[int, int, int, int],
) -> np.ndarray | None:
    """Calcula la huella de una caja individual."""
    return calcular_huellas(imagen, [caja])[0]
