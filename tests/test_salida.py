import errno
import hashlib
import shutil
import pytest

from organizador.almacen import crear_foto_id
from organizador.comparacion.personas import ResultadoComparacion
from organizador.instancia import ErrorInstancia, Instancia
from organizador.modelos_datos import FotoRegistro
from organizador.salida import organizar_salida


def _preparar_con_fotos(tmp_path, rutas_relativas):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    registros = []
    for rel in rutas_relativas:
        p = orig / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(f"contenido-{rel}".encode("utf-8"))
        fid = crear_foto_id(rel)
        reg = FotoRegistro(fid, rel, "sin_rostro", None, [])
        inst.almacen.guardar_foto(reg)
        registros.append(reg)
    return orig, inst, registros


def test_cada_foto_aparece_una_vez(tmp_path):
    _, inst, regs = _preparar_con_fotos(tmp_path, ["a.jpg", "b.jpg", "c.jpg"])
    res = ResultadoComparacion(
        por_persona={1: [regs[0].foto_id, regs[1].foto_id]},
        grupos_sin_coincidencia=[],
        sin_rostro=[regs[2].foto_id],
        revisar=[],
        errores=[],
    )
    informe = organizar_salida(inst, res)
    archivos_salida = [p for p in inst.fotos_dir.rglob("*") if p.is_file()]
    assert len(archivos_salida) == 3
    assert informe.total_entrada == informe.total_salida == 3
    assert inst.leer_informe()["carpetas_persona"] == ["persona_1"]


def test_no_reemplaza_existentes(tmp_path):
    _, inst, regs = _preparar_con_fotos(tmp_path, ["foto.jpg"])
    carpeta = inst.fotos_dir / "persona_1"
    carpeta.mkdir(parents=True)
    existente = carpeta / "foto.jpg"
    existente.write_bytes(b"archivo-previo")

    res = ResultadoComparacion({1: [regs[0].foto_id]}, [], [], [], [])
    organizar_salida(inst, res)

    assert existente.read_bytes() == b"archivo-previo"
    assert (carpeta / "foto_2.jpg").exists()


def test_nombres_repetidos_reciben_sufijo(tmp_path):
    _, inst, regs = _preparar_con_fotos(tmp_path, ["sub1/dup.jpg", "sub2/dup.jpg"])
    res = ResultadoComparacion({1: [regs[0].foto_id, regs[1].foto_id]}, [], [], [], [])
    organizar_salida(inst, res)

    carpeta = inst.fotos_dir / "persona_1"
    assert (carpeta / "dup.jpg").exists()
    assert (carpeta / "dup_2.jpg").exists()


def test_totales_cuadran(tmp_path):
    _, inst, regs = _preparar_con_fotos(tmp_path, ["a.jpg", "b.jpg"])
    res = ResultadoComparacion({1: [regs[0].foto_id]}, [], [], [], [])

    with pytest.raises(ValueError, match="no cuadran"):
        organizar_salida(inst, res)
    assert inst.estado() == "creada"


def test_disco_lleno_no_marca_organizada(tmp_path, monkeypatch):
    _, inst, regs = _preparar_con_fotos(tmp_path, ["a.jpg"])
    res = ResultadoComparacion({1: [regs[0].foto_id]}, [], [], [], [])

    def fail_copy(src, dst):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr(shutil, "copy2", fail_copy)
    with pytest.raises(OSError, match="No space left on device"):
        organizar_salida(inst, res)
    assert inst.estado() == "creada"


def test_originales_intactos(tmp_path):
    orig, inst, regs = _preparar_con_fotos(tmp_path, ["a.jpg", "sub/b.jpg"])
    hashes_antes = {
        p.relative_to(orig): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in orig.rglob("*")
        if p.is_file()
    }

    res = ResultadoComparacion({1: [regs[0].foto_id]}, [], [regs[1].foto_id], [], [])
    organizar_salida(inst, res)

    hashes_despues = {
        p.relative_to(orig): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in orig.rglob("*")
        if p.is_file()
    }
    assert hashes_antes == hashes_despues


def test_segunda_copia_lanza_error_y_no_duplica(tmp_path):
    _, inst, regs = _preparar_con_fotos(tmp_path, ["a.jpg", "b.jpg"])
    res = ResultadoComparacion({1: [regs[0].foto_id, regs[1].foto_id]}, [], [], [], [])

    organizar_salida(inst, res)
    with pytest.raises(ErrorInstancia):
        organizar_salida(inst, res)

    archivos = sorted(p.name for p in (inst.fotos_dir / "persona_1").iterdir())
    assert archivos == ["a.jpg", "b.jpg"]


def test_reintento_tras_fallo_no_deja_copias_viejas(tmp_path, monkeypatch):
    _, inst, regs = _preparar_con_fotos(tmp_path, ["a.jpg", "b.jpg"])
    res = ResultadoComparacion({1: [regs[0].foto_id, regs[1].foto_id]}, [], [], [], [])

    original_copy2 = shutil.copy2
    llamadas = {"n": 0}

    def copy2_falla_en_segunda(src, dst):
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise OSError(errno.ENOSPC, "No space left on device")
        return original_copy2(src, dst)

    monkeypatch.setattr(shutil, "copy2", copy2_falla_en_segunda)
    with pytest.raises(OSError, match="No space left on device"):
        organizar_salida(inst, res)

    monkeypatch.setattr(shutil, "copy2", original_copy2)
    organizar_salida(inst, res)

    archivos = sorted(p.name for p in (inst.fotos_dir / "persona_1").iterdir())
    assert archivos == ["a.jpg", "b.jpg"]


def test_reintento_no_borra_archivos_ajenos(tmp_path, monkeypatch):
    _, inst, regs = _preparar_con_fotos(tmp_path, ["a.jpg", "b.jpg"])
    carpeta = inst.fotos_dir / "persona_1"
    carpeta.mkdir(parents=True, exist_ok=True)
    ajeno = carpeta / "previo_usuario.jpg"
    ajeno.write_bytes(b"usuario")

    res = ResultadoComparacion({1: [regs[0].foto_id, regs[1].foto_id]}, [], [], [], [])

    original_copy2 = shutil.copy2
    llamadas = {"n": 0}

    def copy2_falla_en_segunda(src, dst):
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise OSError(errno.ENOSPC, "No space left on device")
        return original_copy2(src, dst)

    monkeypatch.setattr(shutil, "copy2", copy2_falla_en_segunda)
    with pytest.raises(OSError):
        organizar_salida(inst, res)

    monkeypatch.setattr(shutil, "copy2", original_copy2)
    organizar_salida(inst, res)

    assert ajeno.exists()
    assert ajeno.read_bytes() == b"usuario"
    assert sorted(p.name for p in carpeta.iterdir()) == [
        "a.jpg",
        "b.jpg",
        "previo_usuario.jpg",
    ]


def test_copias_json_se_guarda_aunque_falle_la_copia(tmp_path, monkeypatch):
    _, inst, regs = _preparar_con_fotos(tmp_path, ["a.jpg", "b.jpg", "c.jpg"])
    res = ResultadoComparacion(
        {1: [regs[0].foto_id, regs[1].foto_id, regs[2].foto_id]}, [], [], [], []
    )

    original_copy2 = shutil.copy2
    llamadas = {"n": 0}

    def falla_en_tercera(src, dst):
        llamadas["n"] += 1
        if llamadas["n"] == 3:
            raise OSError(errno.ENOSPC, "No space left on device")
        return original_copy2(src, dst)

    monkeypatch.setattr(shutil, "copy2", falla_en_tercera)
    with pytest.raises(OSError):
        organizar_salida(inst, res)

    assert (inst.datos_dir / "copias.json").exists()
    monkeypatch.setattr(shutil, "copy2", original_copy2)
    organizar_salida(inst, res)

    archivos = sorted(p.name for p in (inst.fotos_dir / "persona_1").iterdir())
    assert archivos == ["a.jpg", "b.jpg", "c.jpg"]


def test_copias_json_no_se_reescribe_por_foto(tmp_path, monkeypatch):
    import organizador.salida as salida_mod

    nombres = [f"f_{i:03d}.jpg" for i in range(120)]
    _, inst, regs = _preparar_con_fotos(tmp_path, nombres)
    res = ResultadoComparacion({1: [r.foto_id for r in regs]}, [], [], [], [])

    escrituras = {"n": 0}
    original_guardar = salida_mod._guardar_copias

    def contar_guardar(copias_path, rutas):
        escrituras["n"] += 1
        return original_guardar(copias_path, rutas)

    monkeypatch.setattr(salida_mod, "_guardar_copias", contar_guardar)
    organizar_salida(inst, res)
    assert escrituras["n"] < 10
