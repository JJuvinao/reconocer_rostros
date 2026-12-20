from types import SimpleNamespace

from PIL import Image

import config
from organizador.mapeo import detector


def test_detector_reduce_a_un_lado_maximo_y_reescala_cajas(monkeypatch):
    observados = {}

    def fake_face_locations(matriz, **kwargs):
        observados["forma"] = matriz.shape
        observados["contiguo"] = matriz.flags.c_contiguous
        observados["kwargs"] = kwargs
        return [(25, 50, 75, 10)]

    monkeypatch.setattr(config, "LADO_MAX_DETECCION", 1000)
    monkeypatch.setattr(
        detector,
        "_importar_face_recognition",
        lambda: SimpleNamespace(face_locations=fake_face_locations),
    )

    cajas = detector.detectar_rostros(Image.new("RGB", (4000, 2000)))

    assert observados["forma"] == (500, 1000, 3)
    assert observados["contiguo"] is True
    assert observados["kwargs"] == {
        "number_of_times_to_upsample": config.DETECCION_UPSAMPLE,
        "model": config.DETECCION_MODELO,
    }
    assert cajas == [(40, 100, 160, 200)]


def test_detector_recorta_cajas_y_descarta_cajas_pequenas(monkeypatch):
    ubicaciones = [(-5, 20, 20, -5), (0, 8, 8, 0)]
    monkeypatch.setattr(
        detector,
        "_importar_face_recognition",
        lambda: SimpleNamespace(face_locations=lambda *args, **kwargs: ubicaciones),
    )

    assert detector.detectar_rostros(Image.new("RGB", (100, 100))) == [(0, 0, 20, 20)]
