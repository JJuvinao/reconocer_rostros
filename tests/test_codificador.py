import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
import multiprocessing

import numpy as np
from PIL import Image
import pytest

import config
from organizador.almacen import crear_foto_id
from organizador.comparacion.personas import comparar_instancia
from organizador.instancia import ErrorInstancia, Instancia
from organizador.mapeo import codificador, mapeador
from organizador.mapeo.huellas import nombre_modelo
from organizador.modelos_datos import FotoRegistro, RostroRegistro


def _crear_foto(ruta, tamano=(200, 200), color=120):
    Image.new("RGB", tamano, color=(color, color, color)).save(ruta)


def _mapear(instancia, monkeypatch, cajas_por_ancho=None):
    monkeypatch.setattr(mapeador, "precargar_modelos_mapeo", lambda: None)
    monkeypatch.setattr(
        mapeador,
        "detectar_rostros",
        lambda imagen: (cajas_por_ancho or {}).get(imagen.width, [(10, 10, 80, 80)]),
    )
    monkeypatch.setattr(mapeador, "evaluar_calidad", lambda recorte: None)
    monkeypatch.setattr(mapeador, "detectar_puntos", lambda *args: [])
    monkeypatch.setattr(config, "CALCULAR_PUNTOS", False)
    monkeypatch.setattr(config, "NUM_PROCESOS", 1)
    return mapeador.mapear_instancia(instancia)


def _vector(valor: float) -> np.ndarray:
    vector = np.zeros((config.DIM_HUELLA,), dtype=np.float32)
    vector[0] = valor
    return vector


def test_codifica_una_huella_por_rostro_y_excluye_duplicado_de_comparacion(
    tmp_path,
    monkeypatch,
):
    originales = tmp_path / "originales"
    originales.mkdir()
    _crear_foto(originales / "dup.jpg", tamano=(400, 400))
    _crear_foto(originales / "otra.jpg")
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    _mapear(
        instancia,
        monkeypatch,
        {
            400: [(100, 100, 100, 100), (110, 110, 50, 50)],
        },
    )
    monkeypatch.setattr(codificador, "precargar_modelo_codificacion", lambda: None)
    monkeypatch.setattr(
        codificador,
        "calcular_huellas",
        lambda imagen, cajas: [_vector(0.1) for _ in cajas],
    )

    registros = {
        registro.ruta_relativa: registro
        for registro in codificador.codificar_instancia(instancia)
    }

    duplicados = registros["dup.jpg"]
    assert duplicados.huellas_calculadas is True
    assert duplicados.rostros[0].aviso is None
    assert duplicados.rostros[1].aviso == "duplicado"
    assert instancia.modelo_huellas() == nombre_modelo()
    resultado = comparar_instancia(instancia)
    assert len(resultado.por_persona) == 1
    assert len(resultado.por_persona[1]) == 2


def test_reanuda_sin_recalcular_fotos_codificadas(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    _crear_foto(originales / "a.jpg", color=60)
    _crear_foto(originales / "b.jpg", color=180)
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    _mapear(instancia, monkeypatch)
    monkeypatch.setattr(codificador, "precargar_modelo_codificacion", lambda: None)
    llamadas = []

    def interrumpir_en_segunda(imagen, cajas):
        llamadas.append(imagen.getpixel((0, 0))[0])
        if len(llamadas) == 2:
            raise KeyboardInterrupt("interrupción de prueba")
        return [_vector(0.1) for _ in cajas]

    monkeypatch.setattr(codificador, "calcular_huellas", interrumpir_en_segunda)
    with pytest.raises(KeyboardInterrupt, match="interrupción de prueba"):
        codificador.codificar_instancia(instancia)
    assert sum(r.huellas_calculadas for r in instancia.almacen.listar_fotos()) == 1

    reanudadas = []
    monkeypatch.setattr(
        codificador,
        "calcular_huellas",
        lambda imagen, cajas: reanudadas.append(imagen.getpixel((0, 0))[0])
        or [_vector(0.2) for _ in cajas],
    )
    reabierta = Instancia.abrir(tmp_path / "instancia")
    codificador.codificar_instancia(reabierta)

    assert len(reanudadas) == 1
    assert all(r.huellas_calculadas for r in reabierta.almacen.listar_fotos())
    assert reabierta.estado() == "codificada"


def test_error_por_foto_se_registra_y_se_puede_reintentar(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    _crear_foto(originales / "a.jpg")
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    _mapear(instancia, monkeypatch)
    monkeypatch.setattr(codificador, "precargar_modelo_codificacion", lambda: None)
    monkeypatch.setattr(
        codificador,
        "calcular_huellas",
        lambda imagen, cajas: (_ for _ in ()).throw(RuntimeError("fallo temporal")),
    )

    registro = codificador.codificar_instancia(instancia)[0]
    assert registro.estado == "error"
    assert registro.huellas_calculadas is False
    assert "RuntimeError: fallo temporal" in registro.motivo
    assert registro.foto_id in comparar_instancia(instancia).errores

    monkeypatch.setattr(
        codificador,
        "calcular_huellas",
        lambda imagen, cajas: [_vector(0.2) for _ in cajas],
    )
    recuperado = codificador.codificar_instancia(instancia)[0]
    assert recuperado.estado == "mapeada"
    assert recuperado.huellas_calculadas is True


def test_rechaza_otro_modelo_de_huellas(tmp_path):
    originales = tmp_path / "originales"
    originales.mkdir()
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    instancia.guardar_modelo_huellas("modelo-antiguo")

    with pytest.raises(ErrorInstancia, match="modelo-antiguo"):
        codificador.codificar_instancia(instancia)


def test_huella_nula_marca_rostro_fallido(tmp_path, monkeypatch):
    originales = tmp_path / "originales"
    originales.mkdir()
    _crear_foto(originales / "a.jpg")
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    _mapear(instancia, monkeypatch)
    monkeypatch.setattr(codificador, "precargar_modelo_codificacion", lambda: None)
    monkeypatch.setattr(codificador, "calcular_huellas", lambda imagen, cajas: [None])

    registro = codificador.codificar_instancia(instancia)[0]

    assert registro.estado == "con_fallos"
    assert registro.huellas_calculadas is True
    assert registro.rostros[0].estado == "fallido"
    assert registro.rostros[0].motivo == "sin_huella"


def test_importar_mapeador_no_carga_modelos_de_otro_motor():
    resultado = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; import organizador.mapeo.mapeador; "
                "assert 'torch' not in sys.modules; "
                "assert 'mediapipe' not in sys.modules"
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert resultado.returncode == 0, resultado.stderr


def test_worker_de_codificacion_es_importable_con_spawn(tmp_path):
    ruta = tmp_path / "a.jpg"
    _crear_foto(ruta)

    with ProcessPoolExecutor(
        max_workers=1,
        mp_context=multiprocessing.get_context("spawn"),
    ) as executor:
        resultado = executor.submit(codificador._codificar_foto_worker, str(ruta), []).result()

    assert resultado == []
