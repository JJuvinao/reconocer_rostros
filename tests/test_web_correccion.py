from io import BytesIO
import json
from pathlib import Path

import numpy as np
from PIL import Image

import config
from organizador.almacen import crear_foto_id
from organizador.comparacion.personas import comparar_instancia
from organizador.correccion.estado import Ubicacion, cargar, guardar
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro, RostroRegistro
from organizador.salida import organizar_salida
from web.rutas import crear_app


def _vec(val: float) -> np.ndarray:
    v = np.zeros((config.DIM_HUELLA,), dtype=np.float32)
    v[0] = val
    return v


def _preparar_instancia_organizada(tmp_path):
    orig = tmp_path / "orig"
    orig.mkdir()
    Image.new("RGB", (200, 200)).save(orig / "a1.jpg")
    Image.new("RGB", (200, 200)).save(orig / "a2.jpg")
    Image.new("RGB", (200, 200)).save(orig / "b1.jpg")

    inst = Instancia.crear(orig, tmp_path / "inst")
    for nombre, val in (("a1.jpg", 0.0), ("a2.jpg", 0.1), ("b1.jpg", 0.5)):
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


def _agregar_foto_sin_rostro(inst):
    fid = crear_foto_id("paisaje.jpg")
    original = inst.originales / "paisaje.jpg"
    Image.new("RGB", (240, 160), color=(90, 130, 170)).save(original)
    inst.almacen.guardar_foto(FotoRegistro(fid, "paisaje.jpg", "sin_rostro", None, []))

    carpeta = inst.fotos_dir / "sin_rostro"
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / "paisaje.jpg"
    destino.write_bytes(original.read_bytes())

    estado = cargar(inst.datos_dir)
    estado.ubicaciones[fid] = Ubicacion(fid, "sin_rostro", "paisaje.jpg", None)
    guardar(inst.datos_dir, estado)
    informe = inst.leer_informe()
    informe["total_salida"] += 1
    informe["por_carpeta"]["sin_rostro"] = 1
    inst.guardar_informe(informe)
    return fid, original, destino


def test_rutas_correccion_exito(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    # GET /api/correccion
    r1 = cliente.get("/api/correccion")
    assert r1.status_code == 200
    d1 = r1.get_json()
    assert d1["version"] == 0
    assert d1["puede_deshacer"] is False
    assert len(d1["carpetas"]) == 1
    assert len(d1["carpetas"][0]["fotos"]) == 3

    # POST /api/correccion/sacar
    fid_b1 = crear_foto_id("b1.jpg")
    r_sacar = cliente.post(
        "/api/correccion/sacar",
        json={"version": 0, "seleccion": [{"foto_id": fid_b1, "rostro": 0}]},
    )
    assert r_sacar.status_code == 200
    assert r_sacar.get_json()["version"] == 1

    # GET /api/correccion/propuestas
    r_prop = cliente.get("/api/correccion/propuestas")
    assert r_prop.status_code == 200
    assert len(r_prop.get_json()["propuestas"]) == 1

    # POST /api/correccion/reubicar a persona nueva
    r_reub = cliente.post(
        "/api/correccion/reubicar",
        json={"version": 1, "destinos": {fid_b1: None}},
    )
    assert r_reub.status_code == 200
    assert r_reub.get_json()["version"] == 2

    # GET /api/correccion/pares
    r_pares = cliente.get("/api/correccion/pares")
    assert r_pares.status_code == 200
    assert len(r_pares.get_json()["pares"]) == 1

    # POST /api/correccion/distintas
    r_dist = cliente.post(
        "/api/correccion/distintas",
        json={"version": 2, "a": "persona_1", "b": "persona_2"},
    )
    assert r_dist.status_code == 200
    assert r_dist.get_json()["version"] == 3

    # POST /api/correccion/deshacer
    r_undo = cliente.post("/api/correccion/deshacer", json={"version": 3})
    assert r_undo.status_code == 200
    assert r_undo.get_json()["version"] == 4

    # POST /api/correccion/juntar
    r_juntar = cliente.post(
        "/api/correccion/juntar",
        json={"version": 4, "a": "persona_1", "b": "persona_2"},
    )
    assert r_juntar.status_code == 200
    assert r_juntar.get_json()["version"] == 5


def test_version_vieja_409(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    fid_b1 = crear_foto_id("b1.jpg")
    assert cliente.post(
        "/api/correccion/sacar",
        json={"version": 0, "seleccion": [{"foto_id": fid_b1, "rostro": 0}]},
    ).status_code == 200

    # Repetir con version=0 debe dar 409
    resp = cliente.post(
        "/api/correccion/reubicar",
        json={"version": 0, "destinos": {fid_b1: None}},
    )
    assert resp.status_code == 409


def test_instancia_antigua_409_con_codigo(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    (inst.datos_dir / "ubicaciones.json").unlink()

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.get("/api/correccion")
    assert resp.status_code == 409
    assert resp.get_json()["codigo"] == "sin_datos_de_correccion"


def test_carpeta_con_puntos_dobles_400(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post(
        "/api/correccion/juntar",
        json={"version": 0, "a": "persona_1", "b": "../otra"},
    )
    assert resp.status_code == 400


def test_instancia_terminada_409(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    inst.terminar(confirmado=True)

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.get("/api/correccion")
    assert resp.status_code == 409


def test_api_correccion_incluye_nombre_de_archivo(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    d = cliente.get("/api/correccion").get_json()
    nombres = {f["nombre"] for f in d["carpetas"][0]["fotos"]}
    assert nombres == {"a1.jpg", "a2.jpg", "b1.jpg"}

    fid_b1 = crear_foto_id("b1.jpg")
    cliente.post(
        "/api/correccion/sacar",
        json={"version": 0, "seleccion": [{"foto_id": fid_b1, "rostro": 0}]},
    )
    props = cliente.get("/api/correccion/propuestas").get_json()["propuestas"]
    assert props[0]["nombre"] == "b1.jpg"

    cliente.post(
        "/api/correccion/reubicar",
        json={"version": 1, "destinos": {fid_b1: None}},
    )
    pares = cliente.get("/api/correccion/pares").get_json()["pares"]
    assert pares[0]["muestras_a"][0]["nombre"] in {"a1.jpg", "a2.jpg", "b1.jpg"}
    assert pares[0]["muestras_b"][0]["nombre"] in {"a1.jpg", "a2.jpg", "b1.jpg"}


def test_api_lista_fotos_sin_rostro_y_carpetas_de_personas(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    fid, _, _ = _agregar_foto_sin_rostro(inst)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst

    datos = app.test_client().get("/api/correccion").get_json()

    assert datos["personas"] == ["persona_1"]
    assert datos["sin_rostro"] == [{
        "foto_id": fid,
        "nombre": "paisaje.jpg",
        "foto_url": f"/api/foto/{fid}",
    }]


def test_api_reubica_foto_sin_rostro_a_persona(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    fid, original, destino = _agregar_foto_sin_rostro(inst)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    invalida = cliente.post(
        "/api/correccion/sin-rostro/reubicar",
        json={"version": 0, "foto_id": fid, "destino": "../fuera"},
    )
    assert invalida.status_code == 400

    resp = cliente.post(
        "/api/correccion/sin-rostro/reubicar",
        json={"version": 0, "foto_id": fid, "destino": "persona_1"},
    )

    assert resp.status_code == 200
    assert not destino.exists()
    assert (inst.fotos_dir / "persona_1" / "paisaje.jpg").is_file()
    assert original.is_file()
    assert cargar(inst.datos_dir).ubicaciones[fid].carpeta == "persona_1"


def test_api_elimina_copia_sin_rostro_y_permite_deshacer(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    fid, original, destino = _agregar_foto_sin_rostro(inst)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    resp = cliente.post(
        "/api/correccion/sin-rostro/eliminar",
        json={"version": 0, "foto_id": fid},
    )

    assert resp.status_code == 200
    assert not destino.exists()
    assert original.is_file()
    assert fid not in cargar(inst.datos_dir).ubicaciones
    assert inst.leer_informe()["total_salida"] == 3

    deshacer = cliente.post("/api/correccion/deshacer", json={"version": 1})
    assert deshacer.status_code == 200
    assert destino.is_file()
    assert fid in cargar(inst.datos_dir).ubicaciones
    assert inst.leer_informe()["total_salida"] == 4


def test_renombrar_carpeta_y_reubicar_foto_de_revisar(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    fid = crear_foto_id("dudosa.jpg")
    original = inst.originales / "dudosa.jpg"
    Image.new("RGB", (240, 160), color=(150, 100, 80)).save(original)
    inst.almacen.guardar_foto(
        FotoRegistro(fid, "dudosa.jpg", "mapeada", None, [], huellas_calculadas=True)
    )
    (inst.fotos_dir / "revisar").mkdir()
    (inst.fotos_dir / "revisar" / "dudosa.jpg").write_bytes(original.read_bytes())
    estado = cargar(inst.datos_dir)
    estado.ubicaciones[fid] = Ubicacion(fid, "revisar", "dudosa.jpg", None)
    guardar(inst.datos_dir, estado)
    informe = inst.leer_informe()
    informe["total_salida"] += 1
    informe["por_carpeta"]["revisar"] = 1
    inst.guardar_informe(informe)

    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()

    renombrado = cliente.post(
        "/api/correccion/renombrar-persona",
        json={"version": 0, "carpeta": "persona_1", "nuevo_nombre": "Ana Pérez"},
    )
    assert renombrado.status_code == 200
    assert (inst.fotos_dir / "Ana Pérez").is_dir()

    datos = cliente.get("/api/correccion").get_json()
    assert datos["personas"] == ["Ana Pérez"]
    assert datos["revisar"][0]["nombre"] == "dudosa.jpg"

    reubicada = cliente.post(
        "/api/correccion/revisar/reubicar",
        json={"version": 1, "foto_id": fid, "destino": "Ana Pérez"},
    )
    assert reubicada.status_code == 200
    assert (inst.fotos_dir / "Ana Pérez" / "dudosa.jpg").is_file()
    assert original.is_file()
    assert cargar(inst.datos_dir).ubicaciones[fid].carpeta == "Ana Pérez"


def test_api_diagnostico_generar_plantilla_y_analizar_sin_cambiar_umbral(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst
    cliente = app.test_client()
    umbral_inicial = config.UMBRAL_PERSONA

    assert cliente.get("/api/diagnostico/descargar").status_code == 404

    plantilla = cliente.post("/api/diagnostico/plantilla")
    assert plantilla.status_code == 200
    datos_plantilla = plantilla.get_json()
    assert datos_plantilla["rostros"] == 3
    assert cliente.get(datos_plantilla["hoja_url"]).status_code == 200
    plantilla_json = cliente.get(datos_plantilla["etiquetas_url"])
    assert plantilla_json.status_code == 200
    assert len(json.loads(plantilla_json.data)) == 3

    etiquetas = {
        "a1.jpg/0": "ana",
        "a2.jpg/0": "ana",
        "b1.jpg/0": "luis",
    }
    analisis = cliente.post(
        "/api/diagnostico/analizar",
        data={"etiquetas": (BytesIO(json.dumps(etiquetas).encode()), "etiquetas.json")},
        content_type="multipart/form-data",
    )

    assert analisis.status_code == 200
    datos = analisis.get_json()
    assert datos["rostros_etiquetados"] == 3
    assert len(datos["barrido"]) == 13
    assert datos["parametros_modificados"] is False
    assert datos["descarga_url"] == "/api/diagnostico/descargar"
    assert config.UMBRAL_PERSONA == umbral_inicial
    descarga = cliente.get(datos["descarga_url"])
    assert descarga.status_code == 200
    assert descarga.mimetype == "application/json"
    assert descarga.headers["Content-Disposition"] == (
        "attachment; filename=resultados_diagnostico.json"
    )
    assert json.loads(descarga.data) == datos


def test_diagnostico_rechaza_etiquetas_invalidas(tmp_path):
    inst = _preparar_instancia_organizada(tmp_path)
    app = crear_app()
    app.config["ESTADO_APP"]["instancia"] = inst

    respuesta = app.test_client().post(
        "/api/diagnostico/analizar",
        data={"etiquetas": (BytesIO(b'{"desconocido.jpg/0": "ana"}'), "etiquetas.json")},
        content_type="multipart/form-data",
    )

    assert respuesta.status_code == 400
    assert "rostro inexistente" in respuesta.get_json()["error"]


def test_correccion_muestra_apartado_sin_rostro(tmp_path):
    app = crear_app()
    cliente = app.test_client()

    resp = cliente.get("/correccion")
    html = resp.data.decode("utf-8")
    js = Path("web/static/js/correccion.js").read_text(encoding="utf-8")

    assert resp.status_code == 200
    assert 'id="tab-sin-rostro"' in html
    assert 'id="tab-revisar"' in html
    assert "/diagnostico" in html
    assert 'id="lista-sin-rostro-corr"' in html
    assert "/api/correccion/sin-rostro/reubicar" in js
    assert "/api/correccion/sin-rostro/eliminar" in js


def test_pagina_diagnostico_exhibe_flujo_de_etiquetado_y_barrido():
    app = crear_app()
    respuesta = app.test_client().get("/diagnostico")
    html = respuesta.data.decode("utf-8")

    assert respuesta.status_code == 200
    assert "Crear la plantilla de etiquetas" in html
    assert 'id="form-diagnostico"' in html
    assert 'id="filas-barrido"' in html
    assert 'id="btn-descargar-resultados"' in html
    assert "no modifica" in html
