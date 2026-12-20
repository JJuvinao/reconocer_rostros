from pathlib import Path

from organizador.almacen import crear_foto_id
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro
from web.rutas import crear_app


def test_servidor_escucha_solo_en_local():
    contenido = Path("run.py").read_text(encoding="utf-8")
    assert 'host="127.0.0.1"' in contenido or "host='127.0.0.1'" in contenido
    assert "0.0.0.0" not in contenido


def test_no_hay_debug():
    contenido = Path("run.py").read_text(encoding="utf-8")
    assert "debug=False" in contenido
    assert "debug=True" not in contenido


def test_no_se_sirven_archivos_fuera_de_la_instancia(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    secreto = tmp_path / "secreto.jpg"
    secreto.write_bytes(b"secreto")

    inst = Instancia.crear(orig, tmp_path / "inst")
    fid_malicioso = crear_foto_id("../secreto.jpg")
    inst.almacen.guardar_foto(
        FotoRegistro(fid_malicioso, "../secreto.jpg", "mapeada", None, [])
    )

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    assert cliente.get(f"/api/foto/{fid_malicioso}").status_code == 404
    assert cliente.get("/api/foto/../../secreto.jpg").status_code == 404
    assert cliente.get("/api/miniatura/../../secreto/0").status_code == 404


def test_js_no_usa_innerHTML_con_datos():
    js_files = list(Path("web/static/js").glob("*.js"))
    assert len(js_files) > 0
    for js in js_files:
        contenido = js.read_text(encoding="utf-8")
        assert "innerHTML" not in contenido, f"{js} usa innerHTML"


def test_selector_no_usa_innerHTML():
    selector_js = Path("web/static/js/selector.js").read_text(encoding="utf-8")
    assert "innerHTML" not in selector_js
    assert "textContent" in selector_js


def test_nombre_de_carpeta_con_html_se_muestra_como_texto(tmp_path):
    nombre_xss = "<img src=x onerror=alert(1)>"
    (tmp_path / nombre_xss).mkdir()

    app = crear_app()
    cliente = app.test_client()
    resp = cliente.get(f"/api/carpetas?ruta={tmp_path}")
    assert resp.status_code == 200
    datos = resp.get_json()
    assert datos["carpetas"][0]["nombre"] == nombre_xss
