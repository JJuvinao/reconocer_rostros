import numpy as np
from PIL import Image

import config

from organizador.comparacion.personas import comparar_instancia
from organizador.instancia import Instancia
from organizador.mapeo import codificador, mapeador
from organizador.salida import organizar_salida


def _vec(val: float) -> np.ndarray:
    v = np.zeros((config.DIM_HUELLA,), dtype=np.float32)
    v[0] = val
    return v


def _guardar_imagen_marcada(ruta, ancho: int, alto: int, color_r: int):
    arr = np.full((alto, ancho, 3), 120, dtype=np.uint8)
    arr[:, :, 0] = color_r
    Image.fromarray(arr).save(ruta)


def test_recorrido_completo(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "NUM_PROCESOS", 1)
    monkeypatch.setattr(config, "CALCULAR_PUNTOS", False)
    orig = tmp_path / "originales"
    orig.mkdir()

    # 6 fotos sintéticas: 3 individuales (Ana x2, Luis x1), 1 grupal, 1 sin rostro, 1 dañada
    _guardar_imagen_marcada(orig / "ana_1.jpg", 200, 200, 10)
    _guardar_imagen_marcada(orig / "ana_2.jpg", 200, 200, 11)
    _guardar_imagen_marcada(orig / "luis_1.jpg", 200, 200, 200)
    _guardar_imagen_marcada(orig / "grupo_ana_luis.jpg", 400, 200, 100)
    _guardar_imagen_marcada(orig / "paisaje.jpg", 250, 250, 50)
    (orig / "danada.jpg").write_bytes(b"no-es-una-imagen")

    def fake_detectar_rostros(img: Image.Image):
        w, _ = img.size
        if w == 250:
            return []
        if w == 400:
            return [(10, 10, 80, 80), (210, 10, 80, 80)]
        return [(10, 10, 80, 80)]

    def fake_huellas(imagen: Image.Image, cajas):
        resultado = []
        rojo = float(np.asarray(imagen)[:, :, 0].mean())
        for x, _, _, _ in cajas:
            if imagen.width == 400:
                resultado.append(_vec(0.05 if x < 200 else 1.05))
            elif rojo < 40:
                resultado.append(_vec(0.0))
            else:
                resultado.append(_vec(1.0))
        return resultado

    monkeypatch.setattr(mapeador, "precargar_modelos_mapeo", lambda: None)
    monkeypatch.setattr(mapeador, "detectar_rostros", fake_detectar_rostros)
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda rec: None)
    monkeypatch.setattr(
        mapeador,
        "detectar_puntos",
        lambda img, caja_ampliada, caja: [(10.0, 10.0)],
    )

    monkeypatch.setattr(codificador, "precargar_modelo_codificacion", lambda: None)
    monkeypatch.setattr(
        codificador,
        "calcular_huellas",
        fake_huellas,
    )

    inst_dir = tmp_path / "instancia"
    inst = Instancia.crear(orig, inst_dir)

    registros = mapeador.mapear_instancia(inst)
    assert len(registros) == 6
    assert inst.estado() == "mapeada"

    codificador.codificar_instancia(inst)
    assert inst.estado() == "codificada"

    resultado = comparar_instancia(inst)
    assert inst.estado() == "comparada"

    informe = organizar_salida(inst, resultado)
    assert informe.total_entrada == 6
    assert informe.total_salida == 6
    assert inst.estado() == "organizada"

    assert sorted(p.name for p in (inst.fotos_dir / "persona_1").iterdir()) == [
        "ana_1.jpg",
        "ana_2.jpg",
        "grupo_ana_luis.jpg",
    ]
    assert [p.name for p in (inst.fotos_dir / "persona_2").iterdir()] == ["luis_1.jpg"]
    assert [p.name for p in (inst.fotos_dir / "sin_rostro").iterdir()] == ["paisaje.jpg"]
    assert [p.name for p in (inst.fotos_dir / "errores").iterdir()] == ["danada.jpg"]

    inst.terminar(confirmado=True)
    assert not inst.datos_dir.exists()
    assert inst.estado() == "terminada"
    assert len(list(orig.iterdir())) == 6
