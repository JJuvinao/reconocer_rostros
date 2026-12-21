import errno
from pathlib import Path

import numpy as np
from PIL import Image
import pytest

import config
from organizador.instancia import Instancia
from organizador.mapeo import mapeador
from organizador.mapeo.modelos import ErrorModelo


def _crear_foto(ruta: Path, tamano=(200, 200), color=120):
    Image.new("RGB", tamano, color=(color, color, color)).save(ruta)


def _usar_fake_rostros(monkeypatch, cajas=None, puntos=None):
    monkeypatch.setattr(mapeador, "precargar_modelos_mapeo", lambda: None)
    monkeypatch.setattr(mapeador, "detectar_rostros", lambda imagen: cajas or [])
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda recorte: None)
    monkeypatch.setattr(
        mapeador,
        "detectar_puntos",
        lambda imagen, ampliada, caja: puntos,
    )
    monkeypatch.setattr(config, "NUM_PROCESOS", 1)


def test_mapea_cajas_y_guarda_miniaturas_sin_codificar(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    _crear_foto(originales / "grupo.jpg", tamano=(400, 300))
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    _usar_fake_rostros(
        monkeypatch,
        cajas=[(100, 100, 80, 80), (240, 40, 60, 90)],
        puntos=[(10.0, 20.0)],
    )

    registros = mapeador.mapear_instancia(instancia)

    assert len(registros) == 1
    registro = registros[0]
    assert registro.estado == "mapeada"
    assert registro.huellas_calculadas is False
    assert registro.tamano == (originales / "grupo.jpg").stat().st_size
    assert registro.mtime == (originales / "grupo.jpg").stat().st_mtime
    assert [rostro.caja for rostro in registro.rostros] == [
        (100, 100, 80, 80),
        (240, 40, 60, 90),
    ]
    assert all(rostro.puntos == [(10.0, 20.0)] for rostro in registro.rostros)
    tamanos_esperados = [(120, 120), (90, 134)]
    for rostro, tamano_esperado in zip(registro.rostros, tamanos_esperados):
        with Image.open(instancia.almacen.ruta_miniatura((registro.foto_id, rostro.indice))) as mini:
            assert mini.size == tamano_esperado


def test_rostro_sin_puntos_se_mapea_y_puntos_son_opcionales(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    _crear_foto(originales / "a.jpg")
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    _usar_fake_rostros(monkeypatch, cajas=[(10, 10, 80, 80)], puntos=None)

    registro = mapeador.mapear_instancia(instancia)[0]

    assert registro.estado == "mapeada"
    assert registro.rostros[0].estado == "mapeado"
    assert registro.rostros[0].aviso == "sin_puntos"


def test_no_calcula_puntos_si_se_desactivan(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    _crear_foto(originales / "a.jpg")
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    _usar_fake_rostros(monkeypatch, cajas=[(10, 10, 80, 80)])
    monkeypatch.setattr(config, "CALCULAR_PUNTOS", False)
    llamadas = []
    monkeypatch.setattr(
        mapeador,
        "detectar_puntos",
        lambda *args: llamadas.append(args),
    )

    registro = mapeador.mapear_instancia(instancia)[0]

    assert llamadas == []
    assert registro.rostros[0].puntos is None


def test_foto_corrupta_se_registra_y_no_aborta_el_lote(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    (originales / "danada.jpg").write_bytes(b"esto no es una imagen")
    _crear_foto(originales / "buena.jpg")
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    _usar_fake_rostros(monkeypatch, cajas=[])

    registros = mapeador.mapear_instancia(instancia)
    por_ruta = {registro.ruta_relativa: registro for registro in registros}

    assert por_ruta["danada.jpg"].estado == "error"
    assert por_ruta["danada.jpg"].motivo
    assert por_ruta["buena.jpg"].estado == "sin_rostro"
    assert "Traceback" in (instancia.datos_dir / "organizador.log").read_text()


def test_error_de_un_worker_se_guarda_y_continua(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    for nombre in ("a.jpg", "b.jpg", "c.jpg"):
        _crear_foto(originales / nombre)
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    _usar_fake_rostros(monkeypatch)
    llamadas = 0

    def detectar(imagen):
        nonlocal llamadas
        llamadas += 1
        if llamadas == 2:
            raise RuntimeError("fallo del detector")
        return []

    monkeypatch.setattr(mapeador, "detectar_rostros", detectar)
    registros = mapeador.mapear_instancia(instancia)

    assert [registro.estado for registro in registros] == [
        "sin_rostro",
        "error",
        "sin_rostro",
    ]
    assert "RuntimeError: fallo del detector" in registros[1].motivo


def test_error_de_modelo_aborta_antes_de_escribir_fotos(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    _crear_foto(originales / "a.jpg")
    instancia = Instancia.crear(originales, tmp_path / "instancia")

    def fallar():
        raise ErrorModelo("motor ausente")

    monkeypatch.setattr(mapeador, "precargar_modelos_mapeo", fallar)

    with pytest.raises(ErrorModelo, match="motor ausente"):
        mapeador.mapear_instancia(instancia)
    assert instancia.almacen.listar_fotos() == []
    assert instancia.estado() == "creada"


def test_error_de_escritura_se_propaga(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    _crear_foto(originales / "a.jpg")
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    _usar_fake_rostros(monkeypatch)

    def fallar(registro):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(instancia.almacen, "guardar_foto", fallar)
    with pytest.raises(OSError, match="No space left on device"):
        mapeador.mapear_instancia(instancia)
    assert instancia.estado() == "creada"


def test_workers_spawn_procesan_fotos_en_paralelo(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    _crear_foto(originales / "a.jpg", tamano=(100, 100))
    _crear_foto(originales / "b.jpg", tamano=(100, 100))
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    monkeypatch.setattr(config, "NUM_PROCESOS", 2)
    monkeypatch.setattr(config, "CALCULAR_PUNTOS", False)

    registros = mapeador.mapear_instancia(instancia)

    assert len(registros) == 2
    assert all(registro.estado == "sin_rostro" for registro in registros)
