import numpy as np

import config
from organizador.correccion.estado import EstadoCorreccion, Ubicacion
from organizador.correccion.sugerencias import proponer
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro, RostroRegistro


def _vec(val: float) -> np.ndarray:
    v = np.zeros((config.DIM_HUELLA,), dtype=np.float32)
    v[0] = val
    return v


def _preparar(tmp_path, ubicaciones: dict[str, Ubicacion], huellas: dict[tuple[str, int], np.ndarray]):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    for fid, u in ubicaciones.items():
        rostros = (
            [RostroRegistro(u.rostro, (0, 0, 80, 80), None, "mapeado", None)]
            if u.rostro is not None
            else []
        )
        inst.almacen.guardar_foto(FotoRegistro(fid, f"{fid}.jpg", "mapeada" if rostros else "sin_rostro", None, rostros))
    for rid, vec in huellas.items():
        inst.almacen.guardar_huella(rid, vec)
    estado = EstadoCorreccion(
        version=0,
        siguiente_persona=10,
        ubicaciones=ubicaciones,
        distintas=[],
        historial=[],
    )
    return inst, estado


def test_nunca_propone_el_origen(tmp_path):
    ubicaciones = {
        "p1_a": Ubicacion("p1_a", "persona_1", "a.jpg", 0, None),
        "p2_a": Ubicacion("p2_a", "persona_2", "b.jpg", 0, None),
        "sacada": Ubicacion("sacada", "por_organizar", "c.jpg", 0, "persona_1"),
    }
    huellas = {
        ("p1_a", 0): _vec(0.0),
        ("p2_a", 0): _vec(0.5),
        ("sacada", 0): _vec(0.0),  # idéntica a persona_1, pero vino de persona_1
    }
    inst, estado = _preparar(tmp_path, ubicaciones, huellas)
    props = proponer(inst, estado)
    assert len(props) == 1
    assert [c.carpeta for c in props[0].candidatas] == ["persona_2"]


def test_por_organizar_no_cuenta_como_ejemplo(tmp_path):
    ubicaciones = {
        "p1_a": Ubicacion("p1_a", "persona_1", "a.jpg", 0, None),
        "po_1": Ubicacion("po_1", "por_organizar", "b.jpg", 0, "persona_2"),
        "po_2": Ubicacion("po_2", "por_organizar", "c.jpg", 0, "persona_3"),
    }
    huellas = {
        ("p1_a", 0): _vec(2.0),
        ("po_1", 0): _vec(0.0),
        ("po_2", 0): _vec(0.0),
    }
    inst, estado = _preparar(tmp_path, ubicaciones, huellas)
    props = {p.foto_id: p for p in proponer(inst, estado)}
    assert [c.carpeta for c in props["po_1"].candidatas] == ["persona_1"]
    assert props["po_1"].candidatas[0].distancia == 2.0


def test_segura_con_umbral_y_margen(tmp_path):
    ubicaciones = {
        "p1_a": Ubicacion("p1_a", "persona_1", "a.jpg", 0, None),
        "p2_a": Ubicacion("p2_a", "persona_2", "b.jpg", 0, None),
        "po": Ubicacion("po", "por_organizar", "c.jpg", 0, "persona_3"),
    }
    huellas = {
        ("p1_a", 0): _vec(0.2),   # dist = 0.1 < UMBRAL_SEGURA
        ("p2_a", 0): _vec(0.8),   # dist = 0.7; supera el margen de seguridad
        ("po", 0): _vec(0.1),
    }
    inst, estado = _preparar(tmp_path, ubicaciones, huellas)
    props = proponer(inst, estado)
    assert props[0].segura is True


def test_dos_candidatas_casi_iguales_no_es_segura(tmp_path):
    ubicaciones = {
        "p1_a": Ubicacion("p1_a", "persona_1", "a.jpg", 0, None),
        "p2_a": Ubicacion("p2_a", "persona_2", "b.jpg", 0, None),
        "po": Ubicacion("po", "por_organizar", "c.jpg", 0, "persona_3"),
    }
    huellas = {
        ("p1_a", 0): _vec(0.80),
        ("p2_a", 0): _vec(0.85),
        ("po", 0): _vec(0.0),
    }
    inst, estado = _preparar(tmp_path, ubicaciones, huellas)
    props = proponer(inst, estado)
    assert props[0].segura is False


def test_sin_huella_devuelve_sin_candidatas(tmp_path):
    ubicaciones = {
        "p1_a": Ubicacion("p1_a", "persona_1", "a.jpg", 0, None),
        "po": Ubicacion("po", "por_organizar", "c.jpg", None, "revisar"),
    }
    huellas = {("p1_a", 0): _vec(0.0)}
    inst, estado = _preparar(tmp_path, ubicaciones, huellas)
    props = proponer(inst, estado)
    assert len(props) == 1
    assert props[0].candidatas == []
    assert props[0].segura is False


def test_maximo_cinco(tmp_path):
    ubicaciones = {"po": Ubicacion("po", "por_organizar", "z.jpg", 0, None)}
    huellas = {("po", 0): _vec(0.0)}
    for i in range(1, 8):
        fid = f"p{i}_a"
        ubicaciones[fid] = Ubicacion(fid, f"persona_{i}", f"{i}.jpg", 0, None)
        huellas[(fid, 0)] = _vec(0.1 * i)

    inst, estado = _preparar(tmp_path, ubicaciones, huellas)
    props = proponer(inst, estado)
    assert len(props[0].candidatas) == 5
    assert [c.carpeta for c in props[0].candidatas] == [
        "persona_1",
        "persona_2",
        "persona_3",
        "persona_4",
        "persona_5",
    ]
