import numpy as np

import config
from organizador.correccion.estado import EstadoCorreccion, Ubicacion
from organizador.correccion.sugerencias import (
    ordenar_por_sospecha,
    pares_para_juntar,
)
from organizador.instancia import Instancia


def _vec(val: float) -> np.ndarray:
    v = np.zeros((config.DIM_HUELLA,), dtype=np.float32)
    v[0] = val
    return v


def _preparar(tmp_path, ubicaciones: dict[str, Ubicacion], huellas: dict[tuple[str, int], np.ndarray], distintas=None):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    for rid, vec in huellas.items():
        inst.almacen.guardar_huella(rid, vec)
    estado = EstadoCorreccion(
        version=0,
        siguiente_persona=10,
        ubicaciones=ubicaciones,
        distintas=distintas or [],
        historial=[],
    )
    return inst, estado


def test_intruso_sale_primero(tmp_path):
    ubicaciones = {
        "a1": Ubicacion("a1", "persona_1", "a1.jpg", 0, None),
        "a2": Ubicacion("a2", "persona_1", "a2.jpg", 0, None),
        "intruso": Ubicacion("intruso", "persona_1", "in.jpg", 0, None),
    }
    huellas = {
        ("a1", 0): _vec(0.0),
        ("a2", 0): _vec(0.1),
        ("intruso", 0): _vec(3.0),
    }
    inst, estado = _preparar(tmp_path, ubicaciones, huellas)
    orden = ordenar_por_sospecha(inst, estado, "persona_1")
    assert orden[0][0] == "intruso"
    assert orden[0][1] > orden[1][1]


def test_carpeta_de_una_foto_devuelve_none(tmp_path):
    ubicaciones = {"a1": Ubicacion("a1", "persona_1", "a1.jpg", 0, None)}
    huellas = {("a1", 0): _vec(0.0)}
    inst, estado = _preparar(tmp_path, ubicaciones, huellas)
    assert ordenar_por_sospecha(inst, estado, "persona_1") == [("a1", None)]


def test_pares_del_mas_parecido_al_menos(tmp_path):
    ubicaciones = {
        "p1": Ubicacion("p1", "persona_1", "1.jpg", 0, None),
        "p2": Ubicacion("p2", "persona_2", "2.jpg", 0, None),
        "p3": Ubicacion("p3", "persona_3", "3.jpg", 0, None),
    }
    huellas = {
        ("p1", 0): _vec(0.0),
        ("p2", 0): _vec(0.2),   # dist(p1, p2) = 0.2
        ("p3", 0): _vec(0.59),  # dist(p2, p3) = 0.39, dist(p1, p3) = 0.59
    }
    inst, estado = _preparar(tmp_path, ubicaciones, huellas)
    pares = pares_para_juntar(inst, estado)
    assert [(p.a, p.b) for p in pares] == [
        ("persona_1", "persona_2"),
        ("persona_2", "persona_3"),
        ("persona_1", "persona_3"),
    ]


def test_par_descartado_no_vuelve(tmp_path):
    ubicaciones = {
        "p1": Ubicacion("p1", "persona_1", "1.jpg", 0, None),
        "p2": Ubicacion("p2", "persona_2", "2.jpg", 0, None),
    }
    huellas = {("p1", 0): _vec(0.0), ("p2", 0): _vec(0.2)}
    inst, estado = _preparar(
        tmp_path, ubicaciones, huellas, distintas=[("persona_1", "persona_2")]
    )
    assert pares_para_juntar(inst, estado) == []


def test_par_lejano_no_se_sugiere(tmp_path):
    ubicaciones = {
        "p1": Ubicacion("p1", "persona_1", "1.jpg", 0, None),
        "p2": Ubicacion("p2", "persona_2", "2.jpg", 0, None),
    }
    huellas = {("p1", 0): _vec(0.0), ("p2", 0): _vec(2.0)}  # >= UMBRAL_UNION (1.25)
    inst, estado = _preparar(tmp_path, ubicaciones, huellas)
    assert pares_para_juntar(inst, estado) == []
