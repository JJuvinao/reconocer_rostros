from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest

import config
from organizador.mapeo import huellas
from organizador.mapeo.modelos import ErrorModelo, _importar_face_recognition


def test_huellas_usa_imagen_original_y_alinea_resultados(monkeypatch):
    llamadas = []

    def fake_face_encodings(matriz, **kwargs):
        llamadas.append((matriz.shape, matriz.flags.c_contiguous, kwargs))
        if len(llamadas) == 1:
            return [np.arange(config.DIM_HUELLA, dtype=np.float64)]
        return []

    monkeypatch.setattr(
        huellas,
        "_importar_face_recognition",
        lambda: SimpleNamespace(face_encodings=fake_face_encodings),
    )
    imagen = Image.new("RGB", (2400, 1200))
    cajas = [(10, 20, 100, 120), (200, 300, 80, 90)]

    resultado = huellas.calcular_huellas(imagen, cajas)

    assert len(resultado) == 2
    assert resultado[0].shape == (config.DIM_HUELLA,)
    assert resultado[0].dtype == np.float32
    assert resultado[1] is None
    assert all(forma == (1200, 2400, 3) and contiguo for forma, contiguo, _ in llamadas)
    assert llamadas[0][2] == {
        "known_face_locations": [(20, 110, 140, 10)],
        "num_jitters": config.NUM_JITTERS,
        "model": config.MODELO_CODIFICACION,
    }


@pytest.mark.parametrize(
    "vector",
    [
        np.zeros((config.DIM_HUELLA + 1,), dtype=np.float32),
        np.full((config.DIM_HUELLA,), np.nan, dtype=np.float32),
    ],
)
def test_validar_huella_rechaza_formas_invalidas_y_no_finitos(vector):
    with pytest.raises(ValueError):
        huellas.validar_huella(vector)


def test_error_de_importacion_incluye_pista_de_setuptools(monkeypatch):
    import builtins

    importar_original = builtins.__import__

    def importar_con_error(nombre, *args, **kwargs):
        if nombre == "face_recognition":
            raise ImportError("sin face_recognition")
        return importar_original(nombre, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", importar_con_error)
    with pytest.raises(ErrorModelo, match=r'pip install "setuptools<81"'):
        _importar_face_recognition()
