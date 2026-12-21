from organizador.almacen import crear_foto_id
from organizador.comparacion.personas import ResultadoComparacion
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro
from web.rutas import crear_app


def test_terminar_sin_confirmar_devuelve_400(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("organizada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/terminar", json={"confirmado": False})
    assert resp.status_code == 400
    assert inst.datos_dir.exists()


def test_terminar_borra_solo_datos(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    (orig / "a.jpg").write_bytes(b"orig")
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("organizada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/terminar", json={"confirmado": True})
    assert resp.status_code == 200
    assert not inst.datos_dir.exists()
    assert (orig / "a.jpg").exists()


def test_terminar_conserva_fotos_organizadas(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    (inst.fotos_dir / "persona_1").mkdir(parents=True)
    foto_out = inst.fotos_dir / "persona_1" / "foto.jpg"
    foto_out.write_bytes(b"copia")
    inst.establecer_estado("organizada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/terminar", json={"confirmado": True})
    assert resp.status_code == 200
    assert foto_out.exists()
    assert foto_out.read_bytes() == b"copia"


def test_terminar_antes_de_organizar_devuelve_409(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("comparada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/terminar", json={"confirmado": True})
    assert resp.status_code == 409
    assert inst.datos_dir.exists()


def test_api_salida_dos_veces_devuelve_409(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    (orig / "a.jpg").write_bytes(b"img")
    inst = Instancia.crear(orig, tmp_path / "inst")
    fid = crear_foto_id("a.jpg")
    inst.almacen.guardar_foto(FotoRegistro(fid, "a.jpg", "sin_rostro", None, []))
    inst.establecer_estado("comparada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    app.config["ESTADO_APP"]["resultado"] = ResultadoComparacion(
        por_persona={},
        grupos_sin_coincidencia=[],
        sin_rostro=[fid],
        revisar=[],
        errores=[],
    )
    cliente = app.test_client()

    resp1 = cliente.post("/api/salida")
    assert resp1.status_code == 200

    resp2 = cliente.post("/api/salida")
    assert resp2.status_code == 409


def test_segunda_instancia_no_hereda_resultado_ni_informe(tmp_path):
    orig_a = tmp_path / "orig_a"
    orig_a.mkdir()
    for i in range(2):
        (orig_a / f"a{i}.jpg").write_bytes(b"img")

    orig_b = tmp_path / "orig_b"
    orig_b.mkdir()
    for i in range(5):
        (orig_b / f"b{i}.jpg").write_bytes(b"img")

    app = crear_app()
    cliente = app.test_client()

    # Instancia A completa y terminada
    inst_a_dir = tmp_path / "inst_a"
    assert cliente.post(
        "/api/instancia",
        json={"originales": str(orig_a), "ruta": str(inst_a_dir), "continuar": False},
    ).status_code == 200
    inst_a = app.config["ESTADO_APP"]["instancia"]
    fids_a = []
    for i in range(2):
        fid = crear_foto_id(f"a{i}.jpg")
        inst_a.almacen.guardar_foto(FotoRegistro(fid, f"a{i}.jpg", "sin_rostro", None, []))
        fids_a.append(fid)
    inst_a.establecer_estado("comparada")
    app.config["ESTADO_APP"]["resultado"] = ResultadoComparacion({}, [], fids_a, [], [])
    assert cliente.post("/api/salida").status_code == 200
    assert cliente.post("/api/terminar", json={"confirmado": True}).status_code == 200

    # Instancia B hasta comparada
    inst_b_dir = tmp_path / "inst_b"
    assert cliente.post(
        "/api/instancia",
        json={"originales": str(orig_b), "ruta": str(inst_b_dir), "continuar": False},
    ).status_code == 200
    inst_b = app.config["ESTADO_APP"]["instancia"]
    fids_b = []
    for i in range(5):
        fid = crear_foto_id(f"b{i}.jpg")
        inst_b.almacen.guardar_foto(FotoRegistro(fid, f"b{i}.jpg", "sin_rostro", None, []))
        fids_b.append(fid)
    inst_b.establecer_estado("comparada")
    app.config["ESTADO_APP"]["resultado"] = ResultadoComparacion({}, [], fids_b, [], [])

    final_b = cliente.get("/api/final").get_json()
    assert final_b["informe"] is None
    assert cliente.post("/api/salida").status_code == 200
    assert len(list((inst_b.fotos_dir / "sin_rostro").iterdir())) == 5


def test_abrir_instancia_reinicia_estado(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst_dir = tmp_path / "inst"
    Instancia.crear(orig, inst_dir)

    app = crear_app()
    app.config["ESTADO_APP"]["resultado"] = ResultadoComparacion({}, [], ["viejo"], [], [])
    app.config["ESTADO_APP"]["informe"] = {"total_entrada": 1}
    cliente = app.test_client()

    resp = cliente.post("/api/instancia/abrir", json={"ruta": str(inst_dir)})
    assert resp.status_code == 200
    assert app.config["ESTADO_APP"]["resultado"] is None
    assert app.config["ESTADO_APP"]["informe"] is None


def test_crear_con_mapeo_en_curso_devuelve_409(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst_dir = tmp_path / "inst"
    Instancia.crear(orig, inst_dir)

    app = crear_app()
    app.config["ESTADO_APP"]["mapeo"]["en_curso"] = True
    cliente = app.test_client()

    assert cliente.post(
        "/api/instancia",
        json={"originales": str(orig), "ruta": str(tmp_path / "otra"), "continuar": False},
    ).status_code == 409
    assert cliente.post("/api/instancia/abrir", json={"ruta": str(inst_dir)}).status_code == 409


def test_informe_sobrevive_a_reabrir_instancia_organizada(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    (orig / "a.jpg").write_bytes(b"img")
    inst_dir = tmp_path / "inst"
    inst = Instancia.crear(orig, inst_dir)
    fid = crear_foto_id("a.jpg")
    inst.almacen.guardar_foto(FotoRegistro(fid, "a.jpg", "sin_rostro", None, []))
    inst.establecer_estado("comparada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    app.config["ESTADO_APP"]["resultado"] = ResultadoComparacion({}, [], [fid], [], [])
    cliente = app.test_client()
    assert cliente.post("/api/salida").status_code == 200

    # Simular reinicio abriendo en una app nueva
    app2 = crear_app()
    cliente2 = app2.test_client()
    assert cliente2.post("/api/instancia/abrir", json={"ruta": str(inst_dir)}).status_code == 200
    datos = cliente2.get("/api/final").get_json()
    assert datos["informe"]["total_salida"] == 1


def test_informe_sobrevive_a_terminar(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    (orig / "a.jpg").write_bytes(b"img")
    inst_dir = tmp_path / "inst"
    inst = Instancia.crear(orig, inst_dir)
    fid = crear_foto_id("a.jpg")
    inst.almacen.guardar_foto(FotoRegistro(fid, "a.jpg", "sin_rostro", None, []))
    inst.establecer_estado("comparada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    app.config["ESTADO_APP"]["resultado"] = ResultadoComparacion({}, [], [fid], [], [])
    cliente = app.test_client()
    assert cliente.post("/api/salida").status_code == 200
    assert cliente.post("/api/terminar", json={"confirmado": True}).status_code == 200

    datos = cliente.get("/api/final").get_json()
    assert datos["estado"] == "terminada"
    assert datos["informe"]["total_salida"] == 1


def test_final_html_tiene_boton_nueva_instancia():
    app = crear_app()
    cliente = app.test_client()
    html = cliente.get("/final").get_data(as_text=True)
    assert 'id="btn-nueva-instancia"' in html
    assert 'href="/"' in html
    assert "oculto" in html


def test_informe_en_orden_natural(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    fids = []
    por_persona = {}
    for i in range(1, 11):
        nombre = f"f{i}.jpg"
        (orig / nombre).write_bytes(b"img")
        fid = crear_foto_id(nombre)
        inst.almacen.guardar_foto(FotoRegistro(fid, nombre, "sin_rostro", None, []))
        fids.append(fid)
        por_persona[i] = [fid]
    inst.establecer_estado("comparada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    app.config["ESTADO_APP"]["resultado"] = ResultadoComparacion(por_persona, [], [], [], [])
    cliente = app.test_client()

    resp = cliente.post("/api/salida")
    assert resp.status_code == 200
    texto = resp.get_data(as_text=True)
    assert texto.index('"persona_2"') < texto.index('"persona_10"')


def test_final_copia_si_estado_comparada_aunque_haya_informe(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    (orig / "a.jpg").write_bytes(b"img")
    inst = Instancia.crear(orig, tmp_path / "inst")
    fid = crear_foto_id("a.jpg")
    inst.almacen.guardar_foto(FotoRegistro(fid, "a.jpg", "sin_rostro", None, []))
    inst.guardar_informe({"total_entrada": 99, "total_salida": 99, "por_carpeta": {}})
    inst.establecer_estado("comparada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    app.config["ESTADO_APP"]["resultado"] = ResultadoComparacion({}, [], [fid], [], [])
    cliente = app.test_client()

    # Aunque haya un informe previo, el estado es "comparada", así que /api/salida debe copiar
    resp = cliente.post("/api/salida")
    assert resp.status_code == 200
    assert resp.get_json()["total_salida"] == 1
    assert (inst.fotos_dir / "sin_rostro" / "a.jpg").exists()

    # Y final.js debe decidir por datos.estado === "comparada" sin exigir !datos.informe
    from pathlib import Path
    final_js = Path("web/static/js/final.js").read_text(encoding="utf-8")
    assert '!datos.informe && datos.estado === "comparada"' not in final_js


def test_terminar_con_datos_sin_marcador_devuelve_409_json(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("organizada")
    (inst.datos_dir / ".organizador").unlink()

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/terminar", json={"confirmado": True})
    assert resp.status_code == 409
    assert resp.is_json
    assert "error" in resp.get_json()


def test_error_inesperado_devuelve_json():
    app = crear_app()

    @app.get("/api/fallo-prueba")
    def _fallo():
        raise RuntimeError("boom")

    cliente = app.test_client()
    resp = cliente.get("/api/fallo-prueba")
    assert resp.status_code == 500
    assert resp.is_json
    assert "Error inesperado" in resp.get_json()["error"]


def test_revision_sin_datos_devuelve_409_datos_perdidos(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("mapeada")
    inst.almacen.borrar_todo()

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.get("/api/revision")
    assert resp.status_code == 409
    assert resp.get_json()["codigo"] == "datos_perdidos"

    fid = crear_foto_id("a.jpg")
    assert cliente.get(f"/api/foto/{fid}").status_code == 409
    assert cliente.get(f"/api/miniatura/{fid}/0").status_code == 409


def test_comparar_sin_datos_devuelve_409(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("codificada")
    inst.almacen.borrar_todo()

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/comparacion/iniciar")
    assert resp.status_code == 409
    assert resp.get_json()["codigo"] == "datos_perdidos"


def test_salida_sin_datos_devuelve_409(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("comparada")
    inst.almacen.borrar_todo()

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    app.config["ESTADO_APP"]["resultado"] = ResultadoComparacion({}, [], [], [], [])
    cliente = app.test_client()

    resp = cliente.post("/api/salida")
    assert resp.status_code == 409
    assert resp.get_json()["codigo"] == "datos_perdidos"


def test_final_informa_datos_presentes(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("organizada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    assert cliente.get("/api/final").get_json()["datos_presentes"] is True
    inst.almacen.borrar_todo()
    assert cliente.get("/api/final").get_json()["datos_presentes"] is False


def test_js_no_llama_resp_json_directo():
    from pathlib import Path

    for js in Path("web/static/js").glob("*.js"):
        if js.name == "api.js":
            continue
        contenido = js.read_text(encoding="utf-8")
        assert ".json()" not in contenido, f"{js} llama a .json() directo"


def test_final_html_tiene_modal_de_peligro():
    app = crear_app()
    cliente = app.test_client()
    resp = cliente.get("/final")
    assert resp.status_code == 200
    html = resp.data.decode("utf-8")
    assert "modal-peligro" in html
    assert "btn-peligro" in html
    assert "Esta acción no se puede deshacer." in html
    assert "Total de salida" in html
