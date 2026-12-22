import errno
import shutil
import pytest

from organizador.correccion.estado import EstadoCorreccion, Ubicacion, cargar, guardar
from organizador.correccion.operaciones import (
    ArchivoFaltante,
    deshacer,
    eliminar_sin_rostro,
    juntar,
    marcar_distintas,
    reubicar,
    renombrar_persona,
    sacar,
)
from organizador.instancia import ErrorInstancia, Instancia


def _preparar_instancia(tmp_path, layout: dict[str, list[tuple[str, str, int | None]]]):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    ubicaciones = {}
    max_num = 0
    for carpeta, items in layout.items():
        if carpeta.startswith("persona_"):
            max_num = max(max_num, int(carpeta.split("_")[1]))
        cdir = inst.fotos_dir / carpeta
        cdir.mkdir(parents=True, exist_ok=True)
        for fid, nombre, rostro in items:
            (cdir / nombre).write_bytes(f"data-{fid}".encode("utf-8"))
            ubicaciones[fid] = Ubicacion(fid, carpeta, nombre, rostro, None)

    inst.guardar_informe({
        "total_entrada": len(ubicaciones),
        "total_salida": len(ubicaciones),
        "por_carpeta": {c: len(items) for c, items in layout.items()},
    })
    inst.establecer_estado("organizada")
    guardar(
        inst.datos_dir,
        EstadoCorreccion(
            version=0,
            siguiente_persona=max_num + 1,
            ubicaciones=ubicaciones,
            distintas=[],
            historial=[],
        ),
    )
    return inst


def _arbol_fotos(inst: Instancia) -> dict[str, bytes]:
    return {
        p.relative_to(inst.fotos_dir).as_posix(): p.read_bytes()
        for p in sorted(inst.fotos_dir.rglob("*"))
        if p.is_file()
    }


def test_sacar_recuerda_origen_y_rostro(tmp_path):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("f1", "a.jpg", 0), ("f2", "b.jpg", 0)],
    })
    est = sacar(inst, [("f2", 1)])
    assert est.ubicaciones["f2"].carpeta == "por_organizar"
    assert est.ubicaciones["f2"].origen == "persona_1"
    assert est.ubicaciones["f2"].rostro == 1
    assert (inst.fotos_dir / "por_organizar" / "b.jpg").is_file()
    assert not (inst.fotos_dir / "persona_1" / "b.jpg").exists()


def test_eliminar_sin_rostro_conserva_original_y_se_puede_deshacer(tmp_path):
    inst = _preparar_instancia(tmp_path, {
        "sin_rostro": [("paisaje", "paisaje.jpg", None)],
    })
    original = inst.originales / "paisaje.jpg"
    original.write_bytes(b"original")
    antes = _arbol_fotos(inst)

    estado = eliminar_sin_rostro(inst, "paisaje")

    assert "paisaje" not in estado.ubicaciones
    assert not (inst.fotos_dir / "sin_rostro" / "paisaje.jpg").exists()
    assert original.read_bytes() == b"original"
    assert inst.leer_informe()["total_salida"] == 0

    deshacer(inst)

    assert _arbol_fotos(inst) == antes
    assert cargar(inst.datos_dir).ubicaciones["paisaje"].carpeta == "sin_rostro"
    assert inst.leer_informe()["total_salida"] == 1


def test_eliminar_sin_rostro_rechaza_otra_carpeta(tmp_path):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("persona", "persona.jpg", 0)],
    })

    with pytest.raises(ErrorInstancia, match="sin_rostro"):
        eliminar_sin_rostro(inst, "persona")

    assert (inst.fotos_dir / "persona_1" / "persona.jpg").is_file()
    assert cargar(inst.datos_dir).version == 0


def test_renombrar_persona_cambia_carpeta_y_deshacer_la_restaura(tmp_path):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("f1", "a.jpg", 0), ("f2", "b.jpg", 0)],
        "persona_2": [("f3", "c.jpg", 0)],
    })
    antes = _arbol_fotos(inst)

    estado = renombrar_persona(inst, "persona_1", "Ana Pérez")

    assert not (inst.fotos_dir / "persona_1").exists()
    assert sorted(p.name for p in (inst.fotos_dir / "Ana Pérez").iterdir()) == ["a.jpg", "b.jpg"]
    assert {u.carpeta for u in estado.ubicaciones.values()} == {"Ana Pérez", "persona_2"}
    assert "Ana Pérez" in estado.carpetas_persona
    assert cargar(inst.datos_dir).carpetas_persona == {"Ana Pérez"}
    assert inst.leer_informe()["carpetas_persona"] == ["Ana Pérez", "persona_2"]

    deshacer(inst)

    assert _arbol_fotos(inst) == antes
    assert {u.carpeta for u in cargar(inst.datos_dir).ubicaciones.values()} == {
        "persona_1",
        "persona_2",
    }


@pytest.mark.parametrize("nombre", ["", "../afuera", "por_organizar", "a/b", "x" * 81])
def test_renombrar_persona_rechaza_nombre_invalido(tmp_path, nombre):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("f1", "a.jpg", 0)],
    })

    with pytest.raises(ErrorInstancia):
        renombrar_persona(inst, "persona_1", nombre)

    assert (inst.fotos_dir / "persona_1" / "a.jpg").is_file()
    assert cargar(inst.datos_dir).version == 0


def test_renombrar_persona_no_permite_colision(tmp_path):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("f1", "a.jpg", 0)],
        "persona_2": [("f2", "b.jpg", 0)],
    })

    with pytest.raises(ErrorInstancia, match="Ya existe"):
        renombrar_persona(inst, "persona_1", "persona_2")

    assert (inst.fotos_dir / "persona_1" / "a.jpg").is_file()


def test_persona_nueva_usa_siguiente_numero(tmp_path):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("f1", "a.jpg", 0), ("f2", "b.jpg", 0)],
        "persona_2": [("f3", "c.jpg", 0)],
        "persona_3": [("f4", "d.jpg", 0)],
    })
    sacar(inst, [("f4", 0)])
    est = reubicar(inst, {"f4": None})
    assert est.ubicaciones["f4"].carpeta == "persona_4"
    assert est.siguiente_persona == 5

    juntar(inst, "persona_2", "persona_4")
    sacar(inst, [("f2", 0)])
    est2 = reubicar(inst, {"f2": None})
    assert est2.ubicaciones["f2"].carpeta == "persona_5"


def test_juntar_pasa_a_la_de_mas_fotos_y_borra_la_vacia(tmp_path):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("f1", "a.jpg", 0), ("f2", "b.jpg", 0)],
        "persona_2": [("f3", "c.jpg", 0)],
    })
    est = juntar(inst, "persona_2", "persona_1")
    assert est.ubicaciones["f3"].carpeta == "persona_1"
    assert not (inst.fotos_dir / "persona_2").exists()
    assert (inst.fotos_dir / "persona_1" / "c.jpg").is_file()


def test_juntar_consigo_misma_se_rechaza(tmp_path):
    inst = _preparar_instancia(tmp_path, {"persona_1": [("f1", "a.jpg", 0)]})
    with pytest.raises(ErrorInstancia):
        juntar(inst, "persona_1", "persona_1")


@pytest.mark.parametrize("accion", ["sacar", "reubicar", "juntar", "marcar_distintas"])
def test_deshacer(tmp_path, accion):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("f1", "a.jpg", 0), ("f2", "b.jpg", 0)],
        "persona_2": [("f3", "c.jpg", 0)],
    })
    if accion == "reubicar":
        sacar(inst, [("f2", 0)])
        antes = _arbol_fotos(inst)
        reubicar(inst, {"f2": "persona_2"})
    elif accion == "sacar":
        antes = _arbol_fotos(inst)
        sacar(inst, [("f2", 0)])
    elif accion == "juntar":
        antes = _arbol_fotos(inst)
        juntar(inst, "persona_1", "persona_2")
    elif accion == "marcar_distintas":
        antes = _arbol_fotos(inst)
        marcar_distintas(inst, "persona_1", "persona_2")

    deshacer(inst)
    assert _arbol_fotos(inst) == antes


def test_no_reemplaza_nombre_existente(tmp_path):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("f1", "dup.jpg", 0)],
        "persona_2": [("f2", "dup.jpg", 0)],
    })
    est = juntar(inst, "persona_1", "persona_2")
    destino_carpeta = est.ubicaciones["f1"].carpeta
    archivos = sorted(p.name for p in (inst.fotos_dir / destino_carpeta).iterdir())
    assert archivos == ["dup.jpg", "dup_2.jpg"]


def test_total_de_fotos_constante(tmp_path):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("f1", "a.jpg", 0), ("f2", "b.jpg", 0)],
        "persona_2": [("f3", "c.jpg", 0)],
    })
    assert len(_arbol_fotos(inst)) == 3
    sacar(inst, [("f2", 0)])
    assert len(_arbol_fotos(inst)) == 3
    reubicar(inst, {"f2": None})
    assert len(_arbol_fotos(inst)) == 3
    juntar(inst, "persona_1", "persona_3")
    assert len(_arbol_fotos(inst)) == 3
    deshacer(inst)
    assert len(_arbol_fotos(inst)) == 3


def test_archivo_movido_a_mano_rechaza_sin_tocar_nada(tmp_path):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("f1", "a.jpg", 0), ("f2", "b.jpg", 0)],
    })
    (inst.fotos_dir / "persona_1" / "b.jpg").unlink()
    antes = _arbol_fotos(inst)

    with pytest.raises(ArchivoFaltante, match="b.jpg"):
        sacar(inst, [("f1", 0), ("f2", 0)])

    assert _arbol_fotos(inst) == antes
    assert cargar(inst.datos_dir).version == 0


def test_fallo_a_mitad_revierte_el_lote(tmp_path, monkeypatch):
    inst = _preparar_instancia(tmp_path, {
        "persona_1": [("f1", "a.jpg", 0), ("f2", "b.jpg", 0)],
    })
    antes = _arbol_fotos(inst)

    orig_move = shutil.move
    llamadas = {"n": 0}

    def falla_en_segundo(src, dst):
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise OSError(errno.ENOSPC, "No space left on device")
        return orig_move(src, dst)

    monkeypatch.setattr(shutil, "move", falla_en_segundo)
    with pytest.raises(OSError, match="No space left on device"):
        sacar(inst, [("f1", 0), ("f2", 0)])

    assert _arbol_fotos(inst) == antes
    assert cargar(inst.datos_dir).version == 0
