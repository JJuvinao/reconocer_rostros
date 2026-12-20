from web.rutas import crear_app


def test_inicio_responde_200():
    app = crear_app()
    cliente = app.test_client()

    resp = cliente.get("/")
    assert resp.status_code == 200
    assert "Elige las carpetas".encode("utf-8") in resp.data

    css = cliente.get("/static/css/base.css")
    assert css.status_code == 200
    js = cliente.get("/static/js/inicio.js")
    assert js.status_code == 200


def test_inicio_tiene_selector_y_progreso():
    app = crear_app()
    cliente = app.test_client()
    resp = cliente.get("/")
    html = resp.data.decode("utf-8")
    assert 'id="modal-selector"' in html
    assert 'id="panel-progreso"' in html
    assert "Si cierras el programa, el avance se guarda." in html
    assert 'id="btn-crear"' in html


def test_inicio_no_tiene_boton_pausar():
    app = crear_app()
    cliente = app.test_client()
    resp = cliente.get("/")
    html = resp.data.decode("utf-8")
    assert "Pausar" not in html


def test_ruta_con_contenido_devuelve_409(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    destino = tmp_path / "inst"
    destino.mkdir()
    (destino / "previo.txt").write_text("hola")

    app = crear_app()
    cliente = app.test_client()
    resp = cliente.post(
        "/api/instancia",
        json={"originales": str(orig), "ruta": str(destino), "continuar": False},
    )
    assert resp.status_code == 409
    assert resp.get_json()["estado"] == "con_contenido"


def test_ruta_dentro_de_originales_devuelve_400(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    destino = orig / "sub"

    app = crear_app()
    cliente = app.test_client()
    resp = cliente.post(
        "/api/instancia",
        json={"originales": str(orig), "ruta": str(destino), "continuar": False},
    )
    assert resp.status_code == 400


def test_api_mapeo_sin_modelo_devuelve_400(tmp_path, monkeypatch):
    from organizador.instancia import Instancia
    from organizador.mapeo.modelos import ErrorModelo
    import web.rutas as rutas

    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")

    def fail_precargar():
        raise ErrorModelo("Falta modelos/face_landmarker.task")

    monkeypatch.setattr(rutas, "precargar_modelos_mapeo", fail_precargar)

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/mapeo/iniciar")
    assert resp.status_code == 400
    assert "face_landmarker.task" in resp.get_json()["error"]


def test_comparar_antes_de_mapear_devuelve_409(tmp_path):
    from organizador.instancia import Instancia

    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/comparacion/iniciar")
    assert resp.status_code == 409

    inst.establecer_estado("mapeada")
    app.config["ESTADO_APP"]["mapeo"]["en_curso"] = True
    resp_en_curso = cliente.post("/api/comparacion/iniciar")
    assert resp_en_curso.status_code == 409


def test_salida_antes_de_comparar_devuelve_409(tmp_path):
    from organizador.instancia import Instancia

    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("mapeada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/salida")
    assert resp.status_code == 409
    assert resp.get_json()["estado"] == "dentro_de_originales"


def test_json_invalido_devuelve_400():
    app = crear_app()
    cliente = app.test_client()
    resp = cliente.post(
        "/api/instancia",
        data="{json roto",
        content_type="application/json",
    )
    assert resp.status_code == 400


def test_api_mapeo_sin_modelo_devuelve_400(tmp_path, monkeypatch):
    from organizador.instancia import Instancia
    from organizador.mapeo.modelos import ErrorModelo
    import web.rutas as rutas

    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")

    def fail_precargar():
        raise ErrorModelo("Falta modelos/face_landmarker.task")

    monkeypatch.setattr(rutas, "precargar_modelos_mapeo", fail_precargar)

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/mapeo/iniciar")
    assert resp.status_code == 400
    assert "face_landmarker.task" in resp.get_json()["error"]


def test_comparar_antes_de_mapear_devuelve_409(tmp_path):
    from organizador.instancia import Instancia

    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/comparacion/iniciar")
    assert resp.status_code == 409

    inst.establecer_estado("mapeada")
    app.config["ESTADO_APP"]["mapeo"]["en_curso"] = True
    resp_en_curso = cliente.post("/api/comparacion/iniciar")
    assert resp_en_curso.status_code == 409


def test_salida_antes_de_comparar_devuelve_409(tmp_path):
    from organizador.instancia import Instancia

    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    inst.establecer_estado("mapeada")

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post("/api/salida")
    assert resp.status_code == 409
