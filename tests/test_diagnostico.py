import json

import numpy as np
from PIL import Image
import pytest

import config
from herramientas.diagnostico import (
    _cargar_etiquetas,
    barrido_con_y_sin_regla,
    calcular_distribuciones_y_auc,
    generar_plantilla,
)
from organizador.almacen import crear_foto_id
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro, RostroRegistro


def _vector(valor: float) -> np.ndarray:
    vector = np.zeros((config.DIM_HUELLA,), dtype=np.float32)
    vector[0] = valor
    return vector


def _registro(ruta: str) -> FotoRegistro:
    foto_id = crear_foto_id(ruta)
    return FotoRegistro(
        foto_id=foto_id,
        ruta_relativa=ruta,
        estado="mapeada",
        motivo=None,
        rostros=[RostroRegistro(0, (10, 10, 80, 80), [], "mapeado", None)],
        huellas_calculadas=True,
    )


def test_auc_distingue_distancias_de_una_y_diferentes_personas():
    huellas = {
        ("a1", 0): _vector(0.0),
        ("a2", 0): _vector(0.1),
        ("b1", 0): _vector(1.0),
        ("b2", 0): _vector(1.1),
    }
    etiquetas = {
        ("a1", 0): "persona_a",
        ("a2", 0): "persona_a",
        ("b1", 0): "persona_b",
        ("b2", 0): "persona_b",
    }

    resultado = calcular_distribuciones_y_auc(huellas, etiquetas)

    assert resultado["mismo"]["count"] == 2
    assert resultado["mismo"]["p50"] == pytest.approx(0.1)
    assert resultado["distinto"]["count"] == 4
    assert resultado["auc"] == 1.0


def test_auc_no_se_presenta_como_cero_si_falta_una_clase_de_pares():
    huellas = {
        ("a1", 0): _vector(0.0),
        ("a2", 0): _vector(0.1),
    }

    resultado = calcular_distribuciones_y_auc(
        huellas,
        {("a1", 0): "persona_a", ("a2", 0): "persona_a"},
    )

    assert resultado["auc"] is None
    assert resultado["mismo"]["count"] == 1
    assert resultado["distinto"]["count"] == 0


def test_barrido_cubre_rango_dlib_y_mide_regla_de_misma_foto():
    huellas = {
        ("grupo", 0): _vector(0.0),
        ("grupo", 1): _vector(0.1),
        ("sola", 0): _vector(0.02),
    }
    etiquetas = {
        ("grupo", 0): "persona_a",
        ("grupo", 1): "persona_b",
        ("sola", 0): "persona_a",
    }

    filas = barrido_con_y_sin_regla(huellas, etiquetas)

    assert len(filas) == 13
    assert filas[0]["umbral"] == 0.4
    assert filas[-1]["umbral"] == 0.7
    assert filas[0]["con_regla"]["mezcladas"] == 0
    assert filas[0]["sin_regla"]["mezcladas"] == 1


def test_cargar_etiquetas_acepta_clave_por_ruta_y_rechaza_desconocidas(tmp_path):
    registro = _registro("sub/foto.jpg")
    ruta = tmp_path / "etiquetas.json"
    ruta.write_text(
        json.dumps({"sub/foto.jpg/0": " persona_a "}),
        encoding="utf-8",
    )

    assert _cargar_etiquetas([registro], ruta) == {
        (registro.foto_id, 0): "persona_a",
    }

    ruta.write_text(json.dumps({"otra.jpg/0": "persona_a"}), encoding="utf-8")
    with pytest.raises(ValueError, match="rostro inexistente"):
        _cargar_etiquetas([registro], ruta)


def test_generar_plantilla_muestra_solo_rostros_codificados(tmp_path):
    originales = tmp_path / "originales"
    originales.mkdir()
    instancia = Instancia.crear(originales, tmp_path / "instancia")
    registros = [_registro("a.jpg"), _registro("b.jpg")]
    for registro in registros:
        instancia.almacen.guardar_foto(registro)
        instancia.almacen.guardar_huella(
            (registro.foto_id, 0),
            _vector(0.01),
        )
        instancia.almacen.guardar_miniatura(
            (registro.foto_id, 0),
            Image.new("RGB", (20, 20), color=(100, 120, 140)),
        )
    instancia.establecer_estado("codificada")

    hoja, plantilla = generar_plantilla(instancia, tmp_path / "salida")

    datos = json.loads(plantilla.read_text(encoding="utf-8"))
    assert set(datos) == {"a.jpg/0", "b.jpg/0"}
    assert "data:image/jpeg;base64," in hoja.read_text(encoding="utf-8")
    assert instancia.estado() == "codificada"
