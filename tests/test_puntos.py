from types import SimpleNamespace

from PIL import Image

from organizador.mapeo import puntos


def test_puntos_se_devuelven_en_coordenadas_del_recorte(monkeypatch):
    observados = {}

    def fake_face_landmarks(matriz, **kwargs):
        observados["forma"] = matriz.shape
        observados["kwargs"] = kwargs
        return [{"ojo": [(1, 2), (3, 4)], "nariz": [(5, 6)]}]

    monkeypatch.setattr(
        puntos,
        "_importar_face_recognition",
        lambda: SimpleNamespace(face_landmarks=fake_face_landmarks),
    )
    imagen = Image.new("RGB", (200, 150))

    resultado = puntos.detectar_puntos(
        imagen,
        caja_ampliada=(20, 30, 100, 100),
        caja_rostro=(40, 50, 40, 40),
    )

    assert observados["forma"] == (100, 100, 3)
    assert observados["kwargs"]["face_locations"] == [(20, 60, 60, 20)]
    assert resultado == [(1.0, 2.0), (3.0, 4.0), (5.0, 6.0)]


def test_puntos_sin_rostro_devuelven_none(monkeypatch):
    monkeypatch.setattr(
        puntos,
        "_importar_face_recognition",
        lambda: SimpleNamespace(face_landmarks=lambda *_args, **_kwargs: []),
    )
    assert puntos.detectar_puntos(
        Image.new("RGB", (100, 100)),
        (0, 0, 100, 100),
        (10, 10, 80, 80),
    ) is None
