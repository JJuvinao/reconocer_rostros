from pathlib import Path
import numpy as np
import pytest

import config
from organizador.almacen import crear_foto_id
from organizador.comparacion.personas import Persona, asignar_fotos
from organizador.correccion.estado import (
    EstadoCorreccion,
    SinDatosDeCorreccion,
    Ubicacion,
    cargar,
    guardar,
)
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro, RostroRegistro
from organizador.salida import organizar_salida


def test_rostro_por_foto_es_el_de_la_persona_elegida():
    # Foto g1 tiene rostros 0 (de persona B, 1 foto) y 1 (de persona A, 2 fotos).
    # Debe ganar persona A y rostro_por_foto["g1"] == 1.
    reg_a = FotoRegistro(
        "a1",
        "a1.jpg",
        "mapeada",
        None,
        [RostroRegistro(0, (0, 0, 80, 80), None, "mapeado", None)],
        huellas_calculadas=True,
    )
    reg_g = FotoRegistro(
        "g1",
        "g1.jpg",
        "mapeada",
        None,
        [
            RostroRegistro(0, (0, 0, 80, 80), None, "mapeado", None),
            RostroRegistro(1, (90, 0, 80, 80), None, "mapeado", None),
        ],
    )
    p_a = Persona(id=1, rostros=[("a1", 0), ("g1", 1)], fotos=["a1", "g1"])
    p_b = Persona(id=2, rostros=[("g1", 0)], fotos=["g1"])

    res = asignar_fotos([p_a, p_b], [reg_a, reg_g])
    assert res.rostro_por_foto["a1"] == 0
    assert res.rostro_por_foto["g1"] == 1


def test_salida_guarda_ubicaciones(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    (orig / "sub1").mkdir()
    (orig / "sub2").mkdir()
    (orig / "sub1" / "a.jpg").write_bytes(b"img1")
    (orig / "sub2" / "a.jpg").write_bytes(b"img2")

    inst = Instancia.crear(orig, tmp_path / "inst")
    fid1 = crear_foto_id("sub1/a.jpg")
    fid2 = crear_foto_id("sub2/a.jpg")
    inst.almacen.guardar_foto(
        FotoRegistro(
            fid1,
            "sub1/a.jpg",
            "mapeada",
            None,
            [RostroRegistro(0, (0, 0, 80, 80), None, "mapeado", None)],
            huellas_calculadas=True,
        )
    )
    inst.almacen.guardar_foto(
        FotoRegistro(
            fid2,
            "sub2/a.jpg",
            "mapeada",
            None,
            [RostroRegistro(0, (0, 0, 80, 80), None, "mapeado", None)],
            huellas_calculadas=True,
        )
    )
    inst.almacen.guardar_huella((fid1, 0), np.zeros((config.DIM_HUELLA,), dtype=np.float32))
    inst.almacen.guardar_huella((fid2, 0), np.zeros((config.DIM_HUELLA,), dtype=np.float32))

    from organizador.comparacion.personas import comparar_instancia

    inst.establecer_estado("codificada")
    resultado = comparar_instancia(inst)
    organizar_salida(inst, resultado)

    estado = cargar(inst.datos_dir)
    assert estado.version == 0
    assert estado.siguiente_persona == 2
    assert set(estado.ubicaciones.keys()) == {fid1, fid2}
    archivos = sorted(u.archivo for u in estado.ubicaciones.values())
    assert archivos == ["a.jpg", "a_2.jpg"]
    assert all(u.carpeta == "persona_1" and u.rostro == 0 for u in estado.ubicaciones.values())


def test_ida_y_vuelta(tmp_path):
    datos_dir = tmp_path / "_datos"
    datos_dir.mkdir()
    estado = EstadoCorreccion(
        version=3,
        siguiente_persona=5,
        ubicaciones={
            "f1": Ubicacion("f1", "persona_1", "a.jpg", 0, None),
            "f2": Ubicacion("f2", "por_organizar", "b.jpg", 1, "persona_2"),
        },
        distintas=[("persona_1", "persona_3")],
        historial=[{"tipo": "sacar", "datos": ["f2"]}],
    )
    guardar(datos_dir, estado)
    cargado = cargar(datos_dir)
    assert cargado == estado


def test_cargar_sin_archivo_lanza_SinDatosDeCorreccion(tmp_path):
    with pytest.raises(SinDatosDeCorreccion):
        cargar(tmp_path / "_datos")
