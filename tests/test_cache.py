import os
from pathlib import Path

import numpy as np
from PIL import Image
import pytest

import config
from organizador.instancia import ErrorInstancia, Instancia
from organizador.mapeo import mapeador
from organizador.modelos_datos import FotoRegistro


def _crear_foto(ruta: Path, color: int = 120) -> None:
    Image.new("RGB", (200, 200), color=(color, color, color)).save(ruta)


def _configurar_mapeo(monkeypatch, llamadas):
    monkeypatch.setattr(mapeador, "precargar_modelos_mapeo", lambda: None)
    monkeypatch.setattr(
        mapeador,
        "detectar_rostros",
        lambda _imagen: llamadas.append(1) or [(20, 20, 80, 80)],
    )
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda _recorte: None)
    monkeypatch.setattr(mapeador, "detectar_puntos", lambda *_args: [])
    monkeypatch.setattr(config, "NUM_PROCESOS", 1)


def test_foto_sin_cambios_reutiliza_el_registro(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    _crear_foto(originales / "a.jpg")
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    llamadas = []
    _configurar_mapeo(monkeypatch, llamadas)

    primera = mapeador.mapear_instancia(instancia)[0]
    segunda = mapeador.mapear_instancia(instancia)[0]

    assert len(llamadas) == 1
    assert segunda.tamano == primera.tamano
    assert segunda.mtime == primera.mtime


def test_foto_modificada_se_reprocesa_y_borra_sus_artefactos(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    ruta = originales / "a.jpg"
    _crear_foto(ruta)
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    llamadas = []
    _configurar_mapeo(monkeypatch, llamadas)

    anterior = mapeador.mapear_instancia(instancia)[0]
    rostro_id = (anterior.foto_id, 0)
    instancia.almacen.guardar_huella(rostro_id, np.ones((config.DIM_HUELLA,), dtype=np.float32))
    stat = ruta.stat()
    _crear_foto(ruta, color=200)
    ruta.touch()
    os.utime(ruta, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))

    nueva = mapeador.mapear_instancia(instancia)[0]

    assert len(llamadas) == 2
    assert nueva.mtime != anterior.mtime
    assert not instancia.almacen.tiene_huella(rostro_id)


def test_foto_en_error_se_reintenta_en_siguiente_mapeo(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    ruta = originales / "danada.jpg"
    ruta.write_bytes(b"archivo corrupto")
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    llamadas = []
    _configurar_mapeo(monkeypatch, llamadas)

    assert mapeador.mapear_instancia(instancia)[0].estado == "error"
    _crear_foto(ruta)
    registro = mapeador.mapear_instancia(instancia)[0]

    assert registro.estado == "mapeada"
    assert len(llamadas) == 1


def test_foto_eliminada_de_originales_se_quita_de_la_cache(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    ruta = originales / "a.jpg"
    _crear_foto(ruta)
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    llamadas = []
    _configurar_mapeo(monkeypatch, llamadas)
    registro = mapeador.mapear_instancia(instancia)[0]
    instancia.almacen.guardar_huella(
        (registro.foto_id, 0),
        np.ones((config.DIM_HUELLA,), dtype=np.float32),
    )

    ruta.unlink()
    assert mapeador.mapear_instancia(instancia) == []
    assert not instancia.almacen.listar_fotos()
    assert not instancia.almacen.tiene_huella((registro.foto_id, 0))


def test_reiniciar_mapeo_limpia_cache_y_modelo_pero_conserva_marcador(tmp_path):
    originales = tmp_path / "originales"
    originales.mkdir()
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    registro = FotoRegistro(
        foto_id="a" * 40,
        ruta_relativa="a.jpg",
        estado="error",
        motivo="error",
        rostros=[],
        huellas_calculadas=True,
    )
    instancia.almacen.guardar_foto(registro)
    instancia.almacen.guardar_huella(
        (registro.foto_id, 0),
        np.ones((config.DIM_HUELLA,), dtype=np.float32),
    )
    instancia.almacen.guardar_miniatura((registro.foto_id, 0), Image.new("RGB", (8, 8)))
    instancia.guardar_modelo_huellas("dlib-large-j3")
    instancia.guardar_informe({"resultado": "viejo"})

    instancia.reiniciar_mapeo()

    assert instancia.estado() == "creada"
    assert instancia.datos_disponibles()
    assert not instancia.almacen.listar_fotos()
    assert not instancia.almacen.tiene_huella((registro.foto_id, 0))
    assert not instancia.almacen.ruta_miniatura((registro.foto_id, 0)).exists()
    assert instancia.modelo_huellas() is None
    assert instancia.leer_informe() is None


@pytest.mark.parametrize("estado", ["organizada", "terminada"])
def test_no_reinicia_mapeo_en_instancias_cerradas(tmp_path, estado):
    originales = tmp_path / "originales"
    originales.mkdir()
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    instancia.establecer_estado(estado)

    with pytest.raises(ErrorInstancia):
        instancia.reiniciar_mapeo()
