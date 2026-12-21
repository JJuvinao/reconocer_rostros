import numpy as np
from PIL import Image

import config
from organizador.almacen import crear_foto_id
from organizador.comparacion.personas import comparar_instancia
from organizador.correccion.estado import cargar
from organizador.correccion.operaciones import deshacer, juntar, reubicar, sacar
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro, RostroRegistro
from organizador.salida import organizar_salida
from web.rutas import crear_app


def _vec(val: float) -> np.ndarray:
    v = np.zeros((config.DIM_HUELLA,), dtype=np.float32)
    v[0] = val
    return v


def _preparar(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    for nombre in ("a1.jpg", "a2.jpg", "b1.jpg", "c1.jpg"):
        Image.new("RGB", (200, 200)).save(orig / nombre)

    inst = Instancia.crear(orig, tmp_path / "inst")
    for nombre, val in (("a1.jpg", 0.0), ("a2.jpg", 0.1), ("b1.jpg", 0.2), ("c1.jpg", 4.0)):
        fid = crear_foto_id(nombre)
        inst.almacen.guardar_foto(
            FotoRegistro(
                fid,
                nombre,
                "mapeada",
                None,
                [RostroRegistro(0, (10, 10, 80, 80), None, "mapeado", None)],
                huellas_calculadas=True,
            )
        )
        inst.almacen.guardar_huella((fid, 0), _vec(val))
        inst.almacen.guardar_miniatura((fid, 0), Image.new("RGB", (64, 64)))

    inst.establecer_estado("codificada")
    res = comparar_instancia(inst)
    organizar_salida(inst, res)
    return inst


def test_final_cuenta_por_organizar(tmp_path):
    inst = _preparar(tmp_path)
    fid_b1 = crear_foto_id("b1.jpg")
    sacar(inst, [(fid_b1, 0)])

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.get("/api/final")
    assert resp.status_code == 200
    assert resp.get_json()["por_organizar"] == 1


def test_recorrido(tmp_path):
    inst = _preparar(tmp_path)
    fid_a2 = crear_foto_id("a2.jpg")
    fid_b1 = crear_foto_id("b1.jpg")
    fid_c1 = crear_foto_id("c1.jpg")

    # 1. Sacar 2 fotos a por_organizar
    sacar(inst, [(fid_a2, 0), (fid_b1, 0)])

    # 2. Cerrar y reabrir la instancia: siguen en por_organizar con su origen
    reabierta = Instancia.abrir(inst.ruta)
    est = cargar(reabierta.datos_dir)
    assert est.ubicaciones[fid_a2].carpeta == "por_organizar"
    assert est.ubicaciones[fid_a2].origen == "persona_1"
    assert est.ubicaciones[fid_b1].carpeta == "por_organizar"
    assert est.ubicaciones[fid_b1].origen == "persona_1"

    # 3. Reubicar 1 a persona_2 (donde está c1) y 1 a persona nueva
    est = reubicar(reabierta, {fid_a2: "persona_2", fid_b1: None})
    nueva_carpeta = est.ubicaciones[fid_b1].carpeta
    assert nueva_carpeta == "persona_3"

    # 4. Juntar y luego deshacer
    juntar(reabierta, "persona_2", nueva_carpeta)
    deshacer(reabierta)
    est_post_undo = cargar(reabierta.datos_dir)
    assert est_post_undo.ubicaciones[fid_b1].carpeta == nueva_carpeta

    # Totales constantes en fotos/
    archivos_fotos = [p for p in reabierta.fotos_dir.rglob("*") if p.is_file()]
    assert len(archivos_fotos) == 4

    # 5. Terminar instancia: _datos/ borrado y fotos/ intacto
    reabierta.terminar(confirmado=True)
    assert not reabierta.datos_dir.exists()
    assert len([p for p in reabierta.fotos_dir.rglob("*") if p.is_file()]) == 4
