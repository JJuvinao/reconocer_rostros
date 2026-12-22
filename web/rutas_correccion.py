"""Rutas API para revisión y corrección manual tras la organización."""

from pathlib import Path

from flask import Flask, jsonify, request

import config
from organizador.correccion.estado import (
    SinDatosDeCorreccion,
    cargar,
    es_carpeta_persona,
)
from organizador.correccion.operaciones import (
    deshacer,
    eliminar_sin_rostro,
    juntar,
    marcar_distintas,
    reubicar,
    renombrar_persona,
    sacar,
)
from organizador.correccion.sugerencias import (
    ordenar_por_sospecha,
    pares_para_juntar,
    proponer,
)
from organizador.instancia import ErrorInstancia, Instancia


def _etiqueta_parecido(dist: float | None) -> str | None:
    if dist is None:
        return None
    if dist < config.UMBRAL_SEGURA:
        return "Muy parecido"
    if dist < config.UMBRAL_POCO_PARECIDO:
        return "Parecido"
    return "Poco parecido"


def _orden_carpeta(nombre: str, cantidad: int) -> tuple[int, int, int | str]:
    if nombre.startswith("persona_") and nombre.split("_")[1].isdigit():
        return (0, -cantidad, int(nombre.split("_")[1]))
    return (1, -cantidad, nombre)


def _nombre_foto(registros: dict, foto_id: str) -> str:
    reg = registros.get(foto_id)
    if reg is None:
        return foto_id
    return Path(reg.ruta_relativa).name


def _muestras_carpeta(estado, carpeta: str, limite: int = 4, registros: dict | None = None) -> list[dict]:
    items = sorted(
        (u for u in estado.ubicaciones.values() if u.carpeta == carpeta),
        key=lambda u: u.foto_id,
    )
    muestras = []
    for u in items[:limite]:
        min_url = (
            f"/api/miniatura/{u.foto_id}/{u.rostro}"
            if u.rostro is not None
            else f"/api/foto/{u.foto_id}"
        )
        muestra = {
            "foto_id": u.foto_id,
            "miniatura_url": min_url,
            "foto_url": f"/api/foto/{u.foto_id}",
        }
        if registros is not None:
            muestra["nombre"] = _nombre_foto(registros, u.foto_id)
        muestras.append(muestra)
    return muestras


def registrar(app: Flask) -> None:
    """Registra las rutas /api/correccion* sobre la aplicación Flask."""
    estado_app = app.config["ESTADO_APP"]

    def _obtener_instancia_y_estado():
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
        if inst is None:
            return None, None, (jsonify({"error": "No hay ninguna instancia abierta."}), 400)
        if inst.estado() != "organizada":
            return None, None, (
                jsonify({"error": "La instancia debe estar organizada para revisar."}),
                409,
            )
        try:
            est = cargar(inst.datos_dir)
        except SinDatosDeCorreccion as exc:
            return None, None, (
                jsonify({"error": str(exc), "codigo": "sin_datos_de_correccion"}),
                409,
            )
        return inst, est, None

    @app.get("/api/correccion")
    def api_correccion_estado():
        inst, est, err = _obtener_instancia_y_estado()
        if err is not None:
            return err

        registros = {r.foto_id: r for r in inst.almacen.listar_fotos()}
        conteo: dict[str, int] = {}
        for u in est.ubicaciones.values():
            if es_carpeta_persona(est, u.carpeta) or u.carpeta == "grupos_sin_coincidencia":
                conteo[u.carpeta] = conteo.get(u.carpeta, 0) + 1

        nombres_ordenados = sorted(
            conteo.keys(),
            key=lambda c: _orden_carpeta(c, conteo[c]),
        )

        carpetas = []
        for nombre in nombres_ordenados:
            orden = ordenar_por_sospecha(inst, est, nombre)
            fotos_vista = []
            for fid, dist in orden:
                u = est.ubicaciones[fid]
                reg = registros.get(fid)
                n_rostros = len(reg.rostros) if reg is not None else 0
                min_url = (
                    f"/api/miniatura/{fid}/{u.rostro}"
                    if u.rostro is not None
                    else f"/api/foto/{fid}"
                )
                fotos_vista.append({
                    "foto_id": fid,
                    "nombre": _nombre_foto(registros, fid),
                    "rostro": u.rostro,
                    "miniatura_url": min_url,
                    "foto_url": f"/api/foto/{fid}",
                    "rostros_en_foto": n_rostros,
                    "parecido": _etiqueta_parecido(dist),
                })
            carpetas.append({"nombre": nombre, "fotos": fotos_vista})

        personas = sorted(
            {
                u.carpeta
                for u in est.ubicaciones.values()
                if es_carpeta_persona(est, u.carpeta)
            },
            key=lambda nombre: _orden_carpeta(nombre, conteo.get(nombre, 0)),
        )
        sin_rostro = [
            {
                "foto_id": fid,
                "nombre": _nombre_foto(registros, fid),
                "foto_url": f"/api/foto/{fid}",
            }
            for fid, ubicacion in sorted(est.ubicaciones.items())
            if ubicacion.carpeta == "sin_rostro"
        ]
        revisar = [
            {
                "foto_id": fid,
                "nombre": _nombre_foto(registros, fid),
                "foto_url": f"/api/foto/{fid}",
            }
            for fid, ubicacion in sorted(est.ubicaciones.items())
            if ubicacion.carpeta == "revisar"
        ]
        return jsonify({
            "version": est.version,
            "carpetas": carpetas,
            "personas": personas,
            "sin_rostro": sin_rostro,
            "revisar": revisar,
            "puede_deshacer": len(est.historial) > 0,
        }), 200

    @app.get("/api/correccion/propuestas")
    def api_correccion_propuestas():
        inst, est, err = _obtener_instancia_y_estado()
        if err is not None:
            return err

        registros = {r.foto_id: r for r in inst.almacen.listar_fotos()}
        props = proponer(inst, est)
        salida = []
        for p in props:
            u = est.ubicaciones[p.foto_id]
            reg = registros.get(p.foto_id)
            min_url = (
                f"/api/miniatura/{p.foto_id}/{u.rostro}"
                if u.rostro is not None
                else f"/api/foto/{p.foto_id}"
            )
            cands = []
            for c in p.candidatas:
                muestras = _muestras_carpeta(est, c.carpeta, limite=1)
                cands.append({
                    "carpeta": c.carpeta,
                    "parecido": _etiqueta_parecido(c.distancia),
                    "miniatura_url": muestras[0]["miniatura_url"] if muestras else None,
                })
            salida.append({
                "foto_id": p.foto_id,
                "nombre": _nombre_foto(registros, p.foto_id),
                "origen": u.origen,
                "miniatura_url": min_url,
                "foto_url": f"/api/foto/{p.foto_id}",
                "rostros_en_foto": len(reg.rostros) if reg is not None else 0,
                "segura": p.segura,
                "candidatas": cands,
            })

        return jsonify({"version": est.version, "propuestas": salida}), 200

    @app.get("/api/correccion/pares")
    def api_correccion_pares():
        inst, est, err = _obtener_instancia_y_estado()
        if err is not None:
            return err

        registros = {r.foto_id: r for r in inst.almacen.listar_fotos()}
        pares = pares_para_juntar(inst, est)
        salida = [
            {
                "a": par.a,
                "b": par.b,
                "parecido": _etiqueta_parecido(par.distancia),
                "muestras_a": _muestras_carpeta(est, par.a, limite=4, registros=registros),
                "muestras_b": _muestras_carpeta(est, par.b, limite=4, registros=registros),
            }
            for par in pares
        ]
        return jsonify({"version": est.version, "pares": salida}), 200

    def _validar_post_con_version():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            return None, None, None, (jsonify({"error": "JSON inválido."}), 400)
        version = datos.get("version")
        if not isinstance(version, int) or isinstance(version, bool):
            return None, None, None, (jsonify({"error": "Falta el número de versión."}), 400)

        inst, est, err = _obtener_instancia_y_estado()
        if err is not None:
            return None, None, None, err
        if est.version != version:
            return None, None, None, (
                jsonify({"error": "Los datos cambiaron; recarga la página."}),
                409,
            )
        return datos, inst, est, None

    @app.post("/api/correccion/renombrar-persona")
    def api_correccion_renombrar_persona():
        with estado_app["lock"]:
            datos, inst, est, err = _validar_post_con_version()
            if err is not None:
                return err
            carpeta = datos.get("carpeta")
            nuevo_nombre = datos.get("nuevo_nombre")
            if not isinstance(carpeta, str) or not isinstance(nuevo_nombre, str):
                return jsonify({"error": "Carpeta o nombre nuevo inválido."}), 400
            if not es_carpeta_persona(est, carpeta):
                return jsonify({"error": "Solo se pueden renombrar carpetas de personas."}), 400
            try:
                nuevo = renombrar_persona(inst, carpeta, nuevo_nombre)
            except ErrorInstancia as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"version": nuevo.version, "nombre": nuevo_nombre.strip()}), 200

    @app.post("/api/correccion/revisar/reubicar")
    def api_correccion_reubicar_revisar():
        with estado_app["lock"]:
            datos, inst, est, err = _validar_post_con_version()
            if err is not None:
                return err
            foto_id = datos.get("foto_id")
            destino = datos.get("destino")
            if not isinstance(foto_id, str) or not isinstance(destino, str):
                return jsonify({"error": "Foto o carpeta de destino inválida."}), 400
            ubicacion = est.ubicaciones.get(foto_id)
            personas = {
                u.carpeta for u in est.ubicaciones.values()
                if es_carpeta_persona(est, u.carpeta)
            }
            if ubicacion is None or ubicacion.carpeta != "revisar":
                return jsonify({"error": "La foto ya no está en la carpeta revisar."}), 400
            if destino not in personas:
                return jsonify({"error": "La carpeta de destino no existe."}), 400
            try:
                nuevo = reubicar(inst, {foto_id: destino})
            except ErrorInstancia as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"version": nuevo.version}), 200

    @app.post("/api/correccion/sin-rostro/reubicar")
    def api_correccion_reubicar_sin_rostro():
        with estado_app["lock"]:
            datos, inst, est, err = _validar_post_con_version()
            if err is not None:
                return err
            foto_id = datos.get("foto_id")
            destino = datos.get("destino")
            if not isinstance(foto_id, str) or not isinstance(destino, str):
                return jsonify({"error": "Foto o carpeta de destino inválida."}), 400
            ubicacion = est.ubicaciones.get(foto_id)
            personas = {
                u.carpeta for u in est.ubicaciones.values()
                if es_carpeta_persona(est, u.carpeta)
            }
            if ubicacion is None or ubicacion.carpeta != "sin_rostro":
                return jsonify({"error": "La foto ya no está en sin_rostro."}), 400
            if destino not in personas:
                return jsonify({"error": "La carpeta de destino no existe."}), 400
            try:
                nuevo = reubicar(inst, {foto_id: destino})
            except ErrorInstancia as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"version": nuevo.version}), 200

    @app.post("/api/correccion/sin-rostro/eliminar")
    def api_correccion_eliminar_sin_rostro():
        with estado_app["lock"]:
            datos, inst, _, err = _validar_post_con_version()
            if err is not None:
                return err
            foto_id = datos.get("foto_id")
            if not isinstance(foto_id, str):
                return jsonify({"error": "Foto inválida."}), 400
            try:
                nuevo = eliminar_sin_rostro(inst, foto_id)
            except ErrorInstancia as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"version": nuevo.version}), 200

    @app.post("/api/correccion/sacar")
    def api_correccion_sacar():
        with estado_app["lock"]:
            datos, inst, est, err = _validar_post_con_version()
            if err is not None:
                return err
            sel_raw = datos.get("seleccion")
            if not isinstance(sel_raw, list) or not sel_raw:
                return jsonify({"error": "Selección inválida."}), 400
            seleccion = []
            for item in sel_raw:
                if not isinstance(item, dict) or not isinstance(item.get("foto_id"), str):
                    return jsonify({"error": "Elemento de selección inválido."}), 400
                rostro = item.get("rostro")
                if rostro is not None and (not isinstance(rostro, int) or isinstance(rostro, bool)):
                    return jsonify({"error": "Índice de rostro inválido."}), 400
                seleccion.append((item["foto_id"], rostro))
            try:
                nuevo = sacar(inst, seleccion)
            except ErrorInstancia as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"version": nuevo.version}), 200

    @app.post("/api/correccion/reubicar")
    def api_correccion_reubicar():
        with estado_app["lock"]:
            datos, inst, est, err = _validar_post_con_version()
            if err is not None:
                return err
            destinos = datos.get("destinos")
            if not isinstance(destinos, dict) or not destinos:
                return jsonify({"error": "Destinos inválidos."}), 400
            carpetas_validas = {u.carpeta for u in est.ubicaciones.values()}
            for fid, dest in destinos.items():
                if not isinstance(fid, str) or fid not in est.ubicaciones:
                    return jsonify({"error": f"Foto inválida: {fid}"}), 400
                if dest is not None and (not isinstance(dest, str) or dest not in carpetas_validas):
                    return jsonify({"error": f"Carpeta inválida: {dest}"}), 400
            try:
                nuevo = reubicar(inst, destinos)
            except ErrorInstancia as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"version": nuevo.version}), 200

    @app.post("/api/correccion/juntar")
    def api_correccion_juntar():
        with estado_app["lock"]:
            datos, inst, est, err = _validar_post_con_version()
            if err is not None:
                return err
            a = datos.get("a")
            b = datos.get("b")
            carpetas_validas = {u.carpeta for u in est.ubicaciones.values()}
            if not isinstance(a, str) or not isinstance(b, str) or a not in carpetas_validas or b not in carpetas_validas:
                return jsonify({"error": "Carpeta inválida."}), 400
            try:
                nuevo = juntar(inst, a, b)
            except ErrorInstancia as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"version": nuevo.version}), 200

    @app.post("/api/correccion/distintas")
    def api_correccion_distintas():
        with estado_app["lock"]:
            datos, inst, est, err = _validar_post_con_version()
            if err is not None:
                return err
            a = datos.get("a")
            b = datos.get("b")
            carpetas_validas = {u.carpeta for u in est.ubicaciones.values()}
            if not isinstance(a, str) or not isinstance(b, str) or a not in carpetas_validas or b not in carpetas_validas:
                return jsonify({"error": "Carpeta inválida."}), 400
            try:
                nuevo = marcar_distintas(inst, a, b)
            except ErrorInstancia as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"version": nuevo.version}), 200

    @app.post("/api/correccion/deshacer")
    def api_correccion_deshacer():
        with estado_app["lock"]:
            datos, inst, est, err = _validar_post_con_version()
            if err is not None:
                return err
            try:
                nuevo = deshacer(inst)
            except ErrorInstancia as exc:
                return jsonify({"error": str(exc)}), 400
            return jsonify({"version": nuevo.version}), 200
