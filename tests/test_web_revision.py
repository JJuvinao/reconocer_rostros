from pathlib import Path
from PIL import Image

from organizador.almacen import crear_foto_id
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro, RostroRegistro
from web.rutas import crear_app


def _preparar_instancia(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    Image.new("RGB", (200, 200), color=(100, 120, 140)).save(orig / "ok.jpg")
    Image.new("RGB", (300, 200), color=(80, 90, 100)).save(orig / "grupo.jpg")
    Image.new("RGB", (150, 150), color=(50, 50, 50)).save(orig / "sola_mal.jpg")
    Image.new("RGB", (100, 100), color=(10, 20, 30)).save(orig / "paisaje.jpg")

    inst = Instancia.crear(orig, tmp_path / "inst")

    id_ok = crear_foto_id("ok.jpg")
    inst.almacen.guardar_foto(FotoRegistro(
        foto_id=id_ok,
        ruta_relativa="ok.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[RostroRegistro(0, (10, 10, 80, 80), [(20.0, 20.0)], "mapeado", None)],
    ))
    inst.almacen.guardar_miniatura((id_ok, 0), Image.new("RGB", (80, 80)))

    id_grupo = crear_foto_id("grupo.jpg")
    inst.almacen.guardar_foto(FotoRegistro(
        foto_id=id_grupo,
        ruta_relativa="grupo.jpg",
        estado="con_fallos",
        motivo=None,
        rostros=[
            RostroRegistro(0, (10, 10, 80, 80), [(20.0, 20.0)], "mapeado", None),
            RostroRegistro(1, (120, 10, 40, 40), None, "fallido", "muy_pequeno"),
        ],
    ))
    inst.almacen.guardar_miniatura((id_grupo, 0), Image.new("RGB", (80, 80)))
    inst.almacen.guardar_miniatura((id_grupo, 1), Image.new("RGB", (40, 40)))

    id_sola = crear_foto_id("sola_mal.jpg")
    inst.almacen.guardar_foto(FotoRegistro(
        foto_id=id_sola,
        ruta_relativa="sola_mal.jpg",
        estado="con_fallos",
        motivo=None,
        rostros=[RostroRegistro(0, (10, 10, 64, 64), None, "fallido", "borroso")],
    ))

    id_paisaje = crear_foto_id("paisaje.jpg")
    inst.almacen.guardar_foto(FotoRegistro(
        foto_id=id_paisaje,
        ruta_relativa="paisaje.jpg",
        estado="sin_rostro",
        motivo=None,
        rostros=[],
    ))
    return inst


def test_cada_foto_en_un_solo_lado(tmp_path):
    inst = _preparar_instancia(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.get("/api/revision")
    assert resp.status_code == 200
    datos = resp.get_json()

    todos_ids = (
        [f["foto_id"] for f in datos["bien"]]
        + [f["foto_id"] for f in datos["fallidas_grupales"]]
        + [f["foto_id"] for f in datos["fallidas_individuales"]]
        + [f["foto_id"] for f in datos["sin_rostro_o_error"]]
    )
    assert len(todos_ids) == len(set(todos_ids)) == 4


def test_totales_cuadran(tmp_path):
    inst = _preparar_instancia(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    r = cliente.get("/api/revision").get_json()["resumen"]
    assert r["bien"] + r["fallidas_grupales"] + r["fallidas_individuales"] + r["sin_rostro_o_error"] == r["total"]


def test_grupal_con_un_fallo_va_a_la_derecha(tmp_path):
    inst = _preparar_instancia(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    datos = cliente.get("/api/revision").get_json()
    assert [f["ruta_relativa"] for f in datos["fallidas_grupales"]] == ["grupo.jpg"]
    assert len(datos["fallidas_grupales"][0]["rostros"]) == 2
    assert [f["ruta_relativa"] for f in datos["bien"]] == ["ok.jpg"]


def test_foto_id_inexistente_devuelve_404(tmp_path):
    inst = _preparar_instancia(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    assert cliente.get("/api/foto/" + ("a" * 40)).status_code == 404
    assert cliente.get("/api/miniatura/" + ("a" * 40) + "/0").status_code == 404
    assert cliente.get("/api/foto/invalido").status_code == 404


def test_nombre_con_html_se_escapa(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    inst = Instancia.crear(orig, tmp_path / "inst")
    nombre_xss = "<img onerror=alert(1) src=x>.jpg"
    inst.almacen.guardar_foto(FotoRegistro(
        foto_id=crear_foto_id(nombre_xss),
        ruta_relativa=nombre_xss,
        estado="sin_rostro",
        motivo=None,
        rostros=[],
    ))

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    js = Path("web/static/js/revision.js").read_text(encoding="utf-8")
    assert "innerHTML" not in js
    assert "textContent" in js

    datos = cliente.get("/api/revision").get_json()
    assert datos["sin_rostro_o_error"][0]["ruta_relativa"] == nombre_xss


def _preparar_instancia_con_aviso(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    Image.new("RGB", (200, 200), color=(100, 120, 140)).save(orig / "aviso.jpg")
    inst = Instancia.crear(orig, tmp_path / "inst")
    fid = crear_foto_id("aviso.jpg")
    inst.almacen.guardar_foto(FotoRegistro(
        foto_id=fid,
        ruta_relativa="aviso.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[RostroRegistro(0, (10, 10, 80, 80), None, "mapeado", None, aviso="sin_puntos")],
    ))
    inst.almacen.guardar_miniatura((fid, 0), Image.new("RGB", (80, 80), color=(50, 60, 70)))
    return inst, fid


def test_revision_foto_con_aviso_va_a_la_izquierda(tmp_path):
    inst, _ = _preparar_instancia_con_aviso(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    datos = cliente.get("/api/revision").get_json()
    assert [f["ruta_relativa"] for f in datos["bien"]] == ["aviso.jpg"]
    assert datos["bien"][0]["rostros"][0]["aviso"] == "sin_puntos"


def test_miniatura_sin_puntos_se_devuelve(tmp_path):
    inst, fid = _preparar_instancia_con_aviso(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.get(f"/api/miniatura/{fid}/0")
    assert resp.status_code == 200
    assert resp.mimetype == "image/jpeg"


def test_resumen_no_cuenta_avisos_como_fallos(tmp_path):
    inst, _ = _preparar_instancia_con_aviso(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    r = cliente.get("/api/revision").get_json()["resumen"]
    assert r["bien"] == 1
    assert r["fallidas_individuales"] == 0
    assert r["fallidas_grupales"] == 0


def test_revision_muestra_aviso_duplicado(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    Image.new("RGB", (200, 200)).save(orig / "dup.jpg")
    inst = Instancia.crear(orig, tmp_path / "inst")
    fid = crear_foto_id("dup.jpg")
    inst.almacen.guardar_foto(FotoRegistro(
        foto_id=fid,
        ruta_relativa="dup.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[
            RostroRegistro(0, (10, 10, 100, 100), None, "mapeado", None, aviso=None),
            RostroRegistro(1, (20, 20, 50, 50), None, "mapeado", None, aviso="duplicado"),
        ],
    ))

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()
    datos = cliente.get("/api/revision").get_json()
    assert [f["ruta_relativa"] for f in datos["bien"]] == ["dup.jpg"]
    assert datos["bien"][0]["rostros"][1]["aviso"] == "duplicado"

    rev_js = Path("web/static/js/revision.js").read_text(encoding="utf-8")
    assert "duplicado" in rev_js


def _preparar_miniatura_con_puntos(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    Image.new("RGB", (200, 200), color=(100, 120, 140)).save(orig / "p.jpg")
    inst = Instancia.crear(orig, tmp_path / "inst")
    fid = crear_foto_id("p.jpg")
    inst.almacen.guardar_foto(FotoRegistro(
        foto_id=fid,
        ruta_relativa="p.jpg",
        estado="mapeada",
        motivo=None,
        rostros=[RostroRegistro(0, (10, 10, 80, 80), [(20.0, 20.0), (50.0, 50.0)], "mapeado", None)],
    ))
    ruta_min = inst.almacen.guardar_miniatura((fid, 0), Image.new("RGB", (80, 80), color=(50, 60, 70)))
    return inst, fid, ruta_min


def test_miniatura_puntos_0_devuelve_recorte_sin_dibujar(tmp_path):
    from io import BytesIO
    import numpy as np

    inst, fid, ruta_min = _preparar_miniatura_con_puntos(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.get(f"/api/miniatura/{fid}/0?puntos=0")
    assert resp.status_code == 200
    assert resp.data == ruta_min.read_bytes()
    with Image.open(BytesIO(resp.data)) as img_resp, Image.open(ruta_min) as img_orig:
        assert np.array_equal(np.asarray(img_resp), np.asarray(img_orig))


def test_miniatura_sin_parametro_dibuja_puntos(tmp_path):
    from io import BytesIO
    import numpy as np

    inst, fid, ruta_min = _preparar_miniatura_con_puntos(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.get(f"/api/miniatura/{fid}/0")
    assert resp.status_code == 200
    with Image.open(BytesIO(resp.data)) as img_resp, Image.open(ruta_min) as img_orig:
        assert not np.array_equal(np.asarray(img_resp), np.asarray(img_orig))


def test_miniatura_puntos_valor_raro_dibuja(tmp_path):
    from io import BytesIO
    import numpy as np

    inst, fid, ruta_min = _preparar_miniatura_con_puntos(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.get(f"/api/miniatura/{fid}/0?puntos=abc")
    assert resp.status_code == 200
    with Image.open(BytesIO(resp.data)) as img_resp, Image.open(ruta_min) as img_orig:
        assert not np.array_equal(np.asarray(img_resp), np.asarray(img_orig))


def test_revision_incluye_nombre_y_total_de_rostros(tmp_path):
    inst = _preparar_instancia(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    datos = cliente.get("/api/revision").get_json()
    assert datos["resumen"]["rostros"] == 4  # ok(1) + grupo(2) + sola_mal(1) + paisaje(0)
    assert datos["bien"][0]["nombre"] == "ok.jpg"
    assert datos["fallidas_grupales"][0]["nombre"] == "grupo.jpg"
    assert datos["fallidas_individuales"][0]["nombre"] == "sola_mal.jpg"
    assert datos["sin_rostro_o_error"][0]["nombre"] == "paisaje.jpg"


def test_revision_html_tiene_interruptor_de_puntos():
    app = crear_app()
    cliente = app.test_client()
    resp = cliente.get("/revision")
    assert resp.status_code == 200
    html = resp.data.decode("utf-8")
    assert 'id="chk-puntos-rev"' in html
    assert "Ver puntos faciales" in html
    assert "Fotos detectadas bien" in html
    assert "Rostros encontrados" in html
    assert "checked" in html
