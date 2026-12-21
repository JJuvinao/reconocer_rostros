import json
import pytest

from organizador.instancia import (
    ErrorInstancia,
    Instancia,
    RutaConContenido,
    RutaInvalida,
    validar_ruta,
)


def test_validar_ruta_ok(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    destino = tmp_path / "instancia"
    assert validar_ruta(orig, destino) == "ok"


def test_validar_ruta_con_contenido(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    destino = tmp_path / "instancia"
    destino.mkdir()
    (destino / "archivo.txt").write_text("hola")

    assert validar_ruta(orig, destino) == "con_contenido"
    with pytest.raises(RutaConContenido):
        Instancia.crear(orig, destino)

    inst = Instancia.crear(orig, destino, continuar_con_contenido=True)
    assert (destino / "archivo.txt").read_text() == "hola"
    assert inst.estado() == "creada"


def test_validar_ruta_instancia_existente(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    destino = tmp_path / "instancia"
    Instancia.crear(orig, destino)

    assert validar_ruta(orig, destino) == "instancia_existente"


def test_validar_ruta_datos_ajenos(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    destino = tmp_path / "instancia"
    (destino / "_datos").mkdir(parents=True)

    assert validar_ruta(orig, destino) == "datos_ajenos"
    with pytest.raises(RutaInvalida):
        Instancia.crear(orig, destino, continuar_con_contenido=True)


def test_validar_ruta_dentro_de_originales(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    destino = orig / "sub"

    assert validar_ruta(orig, destino) == "dentro_de_originales"
    assert validar_ruta(orig, orig) == "dentro_de_originales"
    with pytest.raises(RutaInvalida):
        Instancia.crear(orig, destino)


def test_terminar_sin_confirmar_no_borra(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("organizada")

    with pytest.raises(ErrorInstancia):
        inst.terminar(confirmado=False)

    assert inst.datos_dir.exists()
    assert inst.estado() == "organizada"


def test_terminar_conserva_fotos(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    (inst.fotos_dir / "persona_1").mkdir(parents=True)
    foto_out = inst.fotos_dir / "persona_1" / "a.jpg"
    foto_out.write_bytes(b"img")
    inst.establecer_estado("organizada")

    inst.terminar(confirmado=True)

    assert not inst.datos_dir.exists()
    assert foto_out.exists()
    assert inst.estado() == "terminada"


def test_terminar_con_copia_incompleta_falla(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("comparada")

    with pytest.raises(ErrorInstancia):
        inst.terminar(confirmado=True)

    assert inst.datos_dir.exists()


def test_abrir_recupera_estado(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    destino = tmp_path / "inst"
    inst = Instancia.crear(orig, destino)
    inst.establecer_estado("mapeada")

    reabierta = Instancia.abrir(destino)
    assert reabierta.originales == orig.resolve()
    assert reabierta.estado() == "mapeada"
    assert json.loads((destino / "instancia.json").read_text(encoding="utf-8"))["estado"] == "mapeada"


def test_informe_sobrevive_a_reabrir_y_terminar(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    destino = tmp_path / "inst"
    inst = Instancia.crear(orig, destino)
    informe = {"total_entrada": 3, "total_salida": 3, "por_carpeta": {"persona_1": 3}}
    inst.guardar_informe(informe)
    inst.establecer_estado("organizada")

    reabierta = Instancia.abrir(destino)
    assert reabierta.leer_informe() == informe

    reabierta.terminar(confirmado=True)
    terminada = Instancia.abrir(destino)
    assert terminada.leer_informe() == informe


def test_crear_en_ruta_reutilizada_no_hereda_informe(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    destino = tmp_path / "inst"
    inst1 = Instancia.crear(orig, destino)
    inst1.guardar_informe({"total_entrada": 2, "total_salida": 2, "por_carpeta": {"persona_1": 2}})
    inst1.establecer_estado("organizada")
    inst1.terminar(confirmado=True)

    inst2 = Instancia.crear(orig, destino, continuar_con_contenido=True)
    assert inst2.leer_informe() is None


def test_terminar_con_datos_borrados_a_mano_termina(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("organizada")
    inst.almacen.borrar_todo()
    assert not inst.datos_dir.exists()

    inst.terminar(confirmado=True)
    assert inst.estado() == "terminada"


def test_reiniciar_mapeo_recrea_datos_y_marcador(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("mapeada")
    inst.almacen.borrar_todo()
    assert not inst.datos_disponibles()

    inst.reiniciar_mapeo()
    assert inst.datos_disponibles()
    assert inst.estado() == "creada"


def test_reiniciar_mapeo_no_permitido_si_organizada(tmp_path):
    orig = tmp_path / "originales"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("organizada")

    with pytest.raises(ErrorInstancia):
        inst.reiniciar_mapeo()
