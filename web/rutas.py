"""Aplicación web Flask: solo orquestación y vistas, sin lógica de rostros."""

from dataclasses import asdict
from io import BytesIO
import json
from pathlib import Path
import re
import threading
from flask import Flask, jsonify, render_template, request, send_file
from PIL import Image, ImageDraw
from werkzeug.exceptions import HTTPException

from organizador.comparacion.personas import comparar_instancia
from organizador.exploracion import ErrorExploracion, crear_carpeta, listar_carpeta
from organizador.instancia import (
    ErrorInstancia,
    Instancia,
    RutaConContenido,
    RutaInvalida,
    validar_ruta,
)
from organizador.mapeo.codificador import codificar_instancia
from organizador.mapeo.imagen import abrir_imagen
from organizador.mapeo.mapeador import mapear_instancia
from organizador.mapeo.modelos import ErrorModelo, precargar_modelo_codificacion, precargar_modelos_mapeo
from organizador.mapeo.puntos import dibujar_puntos
from organizador.salida import organizar_salida
from web.rutas_correccion import registrar as registrar_rutas_correccion

_FOTO_ID_RE = re.compile(r"^[0-9a-f]{40}$")


def crear_app() -> Flask:
    """Crea y configura la aplicación Flask."""
    app = Flask(__name__, template_folder="templates", static_folder="static")
    app.json.sort_keys = False

    estado_app = {
        "instancia": None,
        "resultado": None,
        "informe": None,
        "diagnostico_resultado": None,
        "mapeo": {
            "fase": "mapeo",
            "hechas": 0,
            "total": 0,
            "terminado": False,
            "error": None,
            "en_curso": False,
        },
        "lock": threading.RLock(),
    }
    app.config["ESTADO_APP"] = estado_app

    def _reiniciar_estado_instancia(inst: Instancia, mapeo_terminado: bool = False) -> None:
        estado_app["instancia"] = inst
        estado_app["resultado"] = None
        estado_app["informe"] = inst.leer_informe()
        estado_app["diagnostico_resultado"] = None
        estado_app["mapeo"] = {
            "fase": "mapeo",
            "hechas": 0,
            "total": 0,
            "terminado": mapeo_terminado,
            "error": None,
            "en_curso": False,
        }

    @app.errorhandler(ErrorInstancia)
    def _manejar_error_instancia(exc: ErrorInstancia):
        if request.path.startswith("/api/"):
            return jsonify({"error": str(exc)}), 409
        return str(exc), 409

    @app.errorhandler(Exception)
    def _manejar_error_inesperado(exc: Exception):
        if isinstance(exc, HTTPException):
            return exc
        app.logger.exception("Error inesperado en %s", request.path)
        if request.path.startswith("/api/"):
            return jsonify({"error": f"Error inesperado: {exc}"}), 500
        return "Error inesperado", 500

    def _respuesta_datos_perdidos(inst: Instancia):
        if inst.estado() in ("mapeada", "codificada", "comparada") and not inst.datos_disponibles():
            return jsonify({
                "error": "No se encontraron los datos temporales de la instancia (_datos/).",
                "codigo": "datos_perdidos",
            }), 409
        return None

    @app.before_request
    def _verificar_host_local():
        if request.path.startswith("/api/"):
            host_sin_puerto = request.host.split(":")[0].lower()
            if host_sin_puerto not in ("127.0.0.1", "localhost"):
                return jsonify({"error": "Acceso denegado."}), 403
        return None

    @app.context_processor
    def _contexto_base():
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
        inst_terminada = False
        if inst is not None:
            try:
                inst_terminada = inst.estado() == "terminada"
            except Exception:
                inst_terminada = False
        return {
            "instancia_terminada": inst_terminada,
        }

    @app.get("/")
    def inicio():
        return render_template("inicio.html", paso="carpetas")

    @app.get("/revision")
    def revision():
        return render_template("revision.html", paso="revision")

    @app.get("/final")
    def final():
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
        paso = "organizar"
        if inst is not None:
            try:
                if inst.estado() == "terminada":
                    paso = "terminar"
            except Exception:
                pass
        return render_template("final.html", paso=paso)

    @app.get("/correccion")
    def correccion():
        return render_template("correccion.html", paso="correccion")

    @app.get("/diagnostico")
    def diagnostico():
        return render_template("diagnostico.html", paso="correccion")

    def _instancia_para_diagnostico():
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
        if inst is None:
            return None, (jsonify({"error": "No hay ninguna instancia abierta."}), 400)
        if inst.estado() not in ("codificada", "comparada", "organizada"):
            return None, (
                jsonify({"error": "La instancia debe estar codificada y no terminada."}),
                409,
            )
        if not inst.datos_disponibles():
            return None, (
                jsonify({"error": "Faltan los datos temporales de la instancia."}),
                409,
            )
        return inst, None

    @app.post("/api/diagnostico/plantilla")
    def api_diagnostico_plantilla():
        from herramientas.diagnostico import generar_plantilla

        inst, error = _instancia_para_diagnostico()
        if error is not None:
            return error
        salida = inst.datos_dir / "diagnostico"
        if (
            inst.datos_dir.is_symlink()
            or salida.is_symlink()
            or any(
                (salida / nombre).is_symlink()
                for nombre in ("hoja.html", "etiquetas_plantilla.json")
            )
        ):
            return jsonify({"error": "La carpeta de diagnóstico contiene una ruta no segura."}), 409
        hoja, etiquetas = generar_plantilla(inst, salida)
        return jsonify({
            "hoja_url": "/api/diagnostico/plantilla/hoja.html",
            "etiquetas_url": "/api/diagnostico/plantilla/etiquetas_plantilla.json",
            "rostros": len(json.loads(etiquetas.read_text(encoding="utf-8"))),
            "archivo_generado": hoja.name,
        }), 200

    @app.get("/api/diagnostico/plantilla/<archivo>")
    def api_descargar_plantilla_diagnostico(archivo: str):
        permitidos = {"hoja.html", "etiquetas_plantilla.json"}
        if archivo not in permitidos:
            return jsonify({"error": "Archivo de diagnóstico no permitido."}), 404
        inst, error = _instancia_para_diagnostico()
        if error is not None:
            return error
        directorio = inst.datos_dir / "diagnostico"
        ruta = directorio / archivo
        if (
            inst.datos_dir.is_symlink()
            or directorio.is_symlink()
            or not ruta.is_file()
            or ruta.is_symlink()
            or ruta.resolve().parent != directorio.resolve()
        ):
            return jsonify({"error": "Genera primero la plantilla de diagnóstico."}), 404
        return send_file(
            ruta,
            mimetype="text/html" if archivo.endswith(".html") else "application/json",
            as_attachment=False if archivo.endswith(".html") else True,
            download_name=archivo,
        )

    @app.post("/api/diagnostico/analizar")
    def api_analizar_diagnostico():
        from herramientas.diagnostico import (
            _cargar_datos_instancia,
            _parsear_etiquetas,
            barrido_con_y_sin_regla,
            calcular_distribuciones_y_auc,
        )

        inst, error = _instancia_para_diagnostico()
        if error is not None:
            return error
        archivo = request.files.get("etiquetas")
        if archivo is None or not archivo.filename:
            return jsonify({"error": "Selecciona un archivo JSON de etiquetas."}), 400
        if Path(archivo.filename).suffix.lower() != ".json":
            return jsonify({"error": "El archivo de etiquetas debe tener extensión .json."}), 400

        contenido = archivo.stream.read(1_000_001)
        if len(contenido) > 1_000_000:
            return jsonify({"error": "El archivo de etiquetas supera el límite de 1 MB."}), 413
        try:
            bruto = json.loads(contenido.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return jsonify({"error": "El archivo de etiquetas no contiene JSON UTF-8 válido."}), 400
        try:
            registros, huellas = _cargar_datos_instancia(inst)
            etiquetas = _parsear_etiquetas(registros, bruto)
        except (ValueError, RuntimeError) as exc:
            return jsonify({"error": str(exc)}), 400
        if len(etiquetas) < 2:
            return jsonify({"error": "Etiqueta al menos dos rostros para comparar."}), 400

        distribuciones = calcular_distribuciones_y_auc(huellas, etiquetas)
        barrido = barrido_con_y_sin_regla(huellas, etiquetas)
        salida = {
            "rostros_etiquetados": len(etiquetas),
            "personas_etiquetadas": len(set(etiquetas.values())),
            "distribuciones": distribuciones,
            "barrido": barrido,
            "parametros_modificados": False,
            "descarga_url": "/api/diagnostico/descargar",
        }
        with estado_app["lock"]:
            if estado_app["instancia"] is not inst:
                return jsonify({"error": "La instancia cambió durante el análisis."}), 409
            estado_app["diagnostico_resultado"] = salida
        return jsonify(salida), 200

    @app.get("/api/diagnostico/descargar")
    def api_descargar_resultado_diagnostico():
        with estado_app["lock"]:
            resultado = estado_app["diagnostico_resultado"]
        if resultado is None:
            return jsonify({"error": "No hay resultados de diagnóstico para descargar."}), 404
        contenido = json.dumps(resultado, ensure_ascii=False, indent=2).encode("utf-8")
        return send_file(
            BytesIO(contenido),
            mimetype="application/json",
            as_attachment=True,
            download_name="resultados_diagnostico.json",
        )

    @app.get("/api/carpetas")
    def api_listar_carpetas():
        ruta = request.args.get("ruta", "")
        try:
            return jsonify(listar_carpeta(ruta)), 200
        except ErrorExploracion as exc:
            return jsonify({"error": exc.mensaje}), exc.codigo

    @app.post("/api/carpetas/crear")
    def api_crear_carpeta():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            return jsonify({"error": "JSON inválido."}), 400
        ruta_padre = datos.get("ruta_padre")
        nombre = datos.get("nombre")
        if not isinstance(ruta_padre, str) or not ruta_padre.strip():
            return jsonify({"error": "Falta la carpeta padre."}), 400
        if not isinstance(nombre, str):
            return jsonify({"error": "Falta el nombre de la carpeta."}), 400
        try:
            creada = crear_carpeta(ruta_padre, nombre)
            return jsonify({"ruta": creada}), 201
        except ErrorExploracion as exc:
            return jsonify({"error": exc.mensaje}), exc.codigo

    @app.post("/api/instancia")
    def api_crear_instancia():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            return jsonify({"error": "JSON inválido."}), 400

        originales_str = datos.get("originales")
        ruta_str = datos.get("ruta")
        continuar = bool(datos.get("continuar", False))

        if not isinstance(originales_str, str) or not originales_str.strip():
            return jsonify({"error": "Falta la ruta de fotos originales."}), 400
        if not isinstance(ruta_str, str) or not ruta_str.strip():
            return jsonify({"error": "Falta la ruta de la instancia."}), 400

        originales = Path(originales_str.strip())
        if not originales.is_dir():
            return jsonify({"error": "La carpeta de fotos originales no existe."}), 400

        with estado_app["lock"]:
            if estado_app["mapeo"]["en_curso"]:
                return jsonify({"error": "Hay un mapeo en curso; espera a que termine antes de cambiar de instancia."}), 409

        ruta = Path(ruta_str.strip())
        try:
            inst = Instancia.crear(originales, ruta, continuar_con_contenido=continuar)
        except RutaConContenido as exc:
            return jsonify({"estado": "con_contenido", "error": str(exc)}), 409
        except RutaInvalida as exc:
            estado_ruta = validar_ruta(originales, ruta)
            if estado_ruta == "instancia_existente":
                return jsonify({"estado": estado_ruta, "error": str(exc)}), 409
            return jsonify({"estado": estado_ruta, "error": str(exc)}), 400

        with estado_app["lock"]:
            _reiniciar_estado_instancia(inst, mapeo_terminado=False)

        return jsonify({"estado": inst.estado(), "ruta": str(inst.ruta)}), 200

    @app.post("/api/instancia/abrir")
    def api_abrir_instancia():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            return jsonify({"error": "JSON inválido."}), 400

        ruta_str = datos.get("ruta")
        if not isinstance(ruta_str, str) or not ruta_str.strip():
            return jsonify({"error": "Falta la ruta de la instancia."}), 400

        with estado_app["lock"]:
            if estado_app["mapeo"]["en_curso"]:
                return jsonify({"error": "Hay un mapeo en curso; espera a que termine antes de cambiar de instancia."}), 409

        try:
            inst = Instancia.abrir(Path(ruta_str.strip()))
        except (RutaInvalida, OSError) as exc:
            return jsonify({"error": str(exc)}), 400

        with estado_app["lock"]:
            _reiniciar_estado_instancia(
                inst,
                mapeo_terminado=inst.estado() in ("codificada", "comparada", "organizada", "terminada"),
            )

        return jsonify({"estado": inst.estado(), "ruta": str(inst.ruta)}), 200

    @app.post("/api/instancia/reiniciar-mapeo")
    def api_reiniciar_mapeo():
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
            en_curso = estado_app["mapeo"]["en_curso"]
        if inst is None:
            return jsonify({"error": "No hay ninguna instancia abierta."}), 400
        if en_curso:
            return jsonify({"error": "Hay un mapeo en curso."}), 409
        inst.reiniciar_mapeo()
        with estado_app["lock"]:
            _reiniciar_estado_instancia(inst, mapeo_terminado=False)
        return jsonify({"estado": inst.estado()}), 200

    @app.post("/api/mapeo/iniciar")
    def api_iniciar_mapeo():
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
            if inst is None:
                return jsonify({"error": "No hay ninguna instancia abierta."}), 400
            if estado_app["mapeo"]["en_curso"]:
                return jsonify({"iniciado": True}), 202

        estado_inicial = inst.estado()
        if estado_inicial not in ("creada", "mapeada", "codificada"):
            return jsonify({"error": f"No se puede procesar una instancia en estado '{estado_inicial}'."}), 409

        try:
            precargar_modelos_mapeo()
            precargar_modelo_codificacion()
        except ErrorModelo as exc:
            return jsonify({"error": str(exc)}), 400

        with estado_app["lock"]:
            estado_app["mapeo"] = {
                "fase": "mapeo",
                "hechas": 0,
                "total": 0,
                "terminado": False,
                "error": None,
                "en_curso": True,
            }

        def _progreso(hechas: int, total: int) -> None:
            with estado_app["lock"]:
                estado_app["mapeo"]["hechas"] = hechas
                estado_app["mapeo"]["total"] = total

        def _trabajador() -> None:
            try:
                with estado_app["lock"]:
                    estado_app["mapeo"]["fase"] = "mapeo"
                    estado_app["mapeo"]["hechas"] = 0
                    estado_app["mapeo"]["total"] = 0
                mapear_instancia(inst, progreso=_progreso)
                if inst.estado() == "mapeada":
                    with estado_app["lock"]:
                        estado_app["mapeo"]["fase"] = "codificacion"
                        estado_app["mapeo"]["hechas"] = 0
                        estado_app["mapeo"]["total"] = 0
                    codificar_instancia(inst, progreso=_progreso)

                with estado_app["lock"]:
                    estado_app["mapeo"]["terminado"] = True
                    estado_app["mapeo"]["en_curso"] = False
            except Exception as exc:
                with estado_app["lock"]:
                    estado_app["mapeo"]["error"] = str(exc)
                    estado_app["mapeo"]["terminado"] = True
                    estado_app["mapeo"]["en_curso"] = False

        hilo = threading.Thread(target=_trabajador, daemon=True)
        hilo.start()
        return jsonify({"iniciado": True}), 202

    @app.get("/api/mapeo/estado")
    def api_estado_mapeo():
        with estado_app["lock"]:
            m = estado_app["mapeo"]
            return jsonify({
                "fase": m["fase"],
                "hechas": m["hechas"],
                "total": m["total"],
                "terminado": m["terminado"],
                "error": m["error"],
            }), 200

    def _vista_foto(reg) -> dict:
        return {
            "foto_id": reg.foto_id,
            "nombre": Path(reg.ruta_relativa).name,
            "ruta_relativa": reg.ruta_relativa,
            "estado": reg.estado,
            "motivo": reg.motivo,
            "foto_url": f"/api/foto/{reg.foto_id}",
            "rostros": [
                {
                    "indice": r.indice,
                    "caja": list(r.caja),
                    "estado": r.estado,
                    "motivo": r.motivo,
                    "aviso": r.aviso,
                    "miniatura_url": f"/api/miniatura/{reg.foto_id}/{r.indice}",
                }
                for r in reg.rostros
            ],
        }

    @app.get("/api/revision")
    def api_revision():
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
        if inst is None:
            return jsonify({"error": "No hay ninguna instancia abierta."}), 400
        perdidos = _respuesta_datos_perdidos(inst)
        if perdidos is not None:
            return perdidos

        registros = inst.almacen.listar_fotos()
        bien = []
        fallidas_grupales = []
        fallidas_individuales = []
        sin_rostro_o_error = []

        for reg in registros:
            vista = _vista_foto(reg)
            if reg.estado in ("sin_rostro", "error"):
                sin_rostro_o_error.append(vista)
            elif reg.estado == "mapeada":
                bien.append(vista)
            elif len(reg.rostros) >= 2:
                fallidas_grupales.append(vista)
            else:
                fallidas_individuales.append(vista)

        resumen = {
            "total": len(registros),
            "bien": len(bien),
            "fallidas_grupales": len(fallidas_grupales),
            "fallidas_individuales": len(fallidas_individuales),
            "sin_rostro_o_error": len(sin_rostro_o_error),
            "rostros": sum(len(reg.rostros) for reg in registros),
        }
        return jsonify({
            "resumen": resumen,
            "bien": bien,
            "fallidas_grupales": fallidas_grupales,
            "fallidas_individuales": fallidas_individuales,
            "sin_rostro_o_error": sin_rostro_o_error,
        }), 200

    @app.get("/api/miniatura/<foto_id>/<int:indice>")
    def api_miniatura(foto_id: str, indice: int):
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
        if inst is None or not _FOTO_ID_RE.match(foto_id):
            return jsonify({"error": "No encontrado."}), 404
        perdidos = _respuesta_datos_perdidos(inst)
        if perdidos is not None:
            return perdidos

        reg = inst.almacen.cargar_foto(foto_id)
        if reg is None or indice < 0 or indice >= len(reg.rostros):
            return jsonify({"error": "Miniatura no encontrada."}), 404

        ruta_min = inst.almacen.ruta_miniatura((foto_id, indice)).resolve()
        if inst.datos_dir.resolve() not in ruta_min.parents or not ruta_min.is_file():
            return jsonify({"error": "Miniatura no encontrada."}), 404

        if request.args.get("puntos") == "0":
            return send_file(ruta_min, mimetype="image/jpeg")

        with Image.open(ruta_min) as img:
            con_puntos = dibujar_puntos(img, reg.rostros[indice].puntos)
            buf = BytesIO()
            con_puntos.save(buf, format="JPEG")
            buf.seek(0)
        return send_file(buf, mimetype="image/jpeg")

    @app.get("/api/foto/<foto_id>")
    def api_foto(foto_id: str):
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
        if inst is None or not _FOTO_ID_RE.match(foto_id):
            return jsonify({"error": "No encontrado."}), 404
        perdidos = _respuesta_datos_perdidos(inst)
        if perdidos is not None:
            return perdidos
        perdidos = _respuesta_datos_perdidos(inst)
        if perdidos is not None:
            return perdidos

        reg = inst.almacen.cargar_foto(foto_id)
        if reg is None:
            return jsonify({"error": "Foto no encontrada."}), 404

        ruta_orig = (inst.originales / reg.ruta_relativa).resolve()
        if inst.originales.resolve() not in ruta_orig.parents or not ruta_orig.is_file():
            return jsonify({"error": "Archivo original no encontrado."}), 404

        img = abrir_imagen(ruta_orig)
        try:
            draw = ImageDraw.Draw(img)
            grosor = max(2, min(img.size) // 150)
            for r in reg.rostros:
                x, y, w, h = r.caja
                color = (34, 197, 94) if r.estado == "mapeado" else (220, 38, 38)
                draw.rectangle((x, y, x + w, y + h), outline=color, width=grosor)
            buf = BytesIO()
            img.save(buf, format="JPEG")
            buf.seek(0)
        finally:
            img.close()
        return send_file(buf, mimetype="image/jpeg")

    @app.post("/api/comparacion/iniciar")
    def api_iniciar_comparacion():
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
            en_curso = estado_app["mapeo"]["en_curso"]
        if inst is None:
            return jsonify({"error": "No hay ninguna instancia abierta."}), 400
        if en_curso or inst.estado() not in ("codificada", "comparada"):
            return jsonify({"error": "El mapeo y la codificación deben estar terminados antes de comparar."}), 409
        perdidos = _respuesta_datos_perdidos(inst)
        if perdidos is not None:
            return perdidos
        try:
            resultado = comparar_instancia(inst)
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500
        with estado_app["lock"]:
            estado_app["resultado"] = resultado
        return jsonify({
            "personas": len(resultado.por_persona),
            "grupos_sin_coincidencia": len(resultado.grupos_sin_coincidencia),
            "sin_rostro": len(resultado.sin_rostro),
            "revisar": len(resultado.revisar),
            "errores": len(resultado.errores),
        }), 200

    @app.post("/api/salida")
    def api_salida():
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
            resultado = estado_app["resultado"]
        if inst is None:
            return jsonify({"error": "No hay ninguna instancia abierta."}), 400
        if inst.estado() != "comparada":
            return jsonify({"error": "La instancia debe estar comparada antes de organizar la salida."}), 409
        perdidos = _respuesta_datos_perdidos(inst)
        if perdidos is not None:
            return perdidos
        if resultado is None:
            return jsonify({"error": "No hay comparación lista para organizar."}), 400
        try:
            informe = organizar_salida(inst, resultado)
        except ErrorInstancia as exc:
            return jsonify({"error": str(exc)}), 409
        except Exception as exc:
            return jsonify({"error": str(exc)}), 500
        with estado_app["lock"]:
            estado_app["informe"] = informe
        return jsonify(asdict(informe)), 200

    @app.get("/api/final")
    def api_estado_final():
        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
        if inst is None:
            return jsonify({"error": "No hay ninguna instancia abierta."}), 400
        bytes_datos = 0
        if inst.datos_dir.exists():
            bytes_datos = sum(
                p.stat().st_size for p in inst.datos_dir.rglob("*") if p.is_file()
            )
        por_org_dir = inst.fotos_dir / "por_organizar"
        por_organizar = (
            sum(1 for p in por_org_dir.iterdir() if p.is_file())
            if por_org_dir.is_dir()
            else 0
        )
        return jsonify({
            "estado": inst.estado(),
            "informe": inst.leer_informe(),
            "espacio_datos_bytes": bytes_datos,
            "datos_presentes": inst.datos_disponibles(),
            "por_organizar": por_organizar,
            "ruta_fotos": str(inst.fotos_dir),
        }), 200

    @app.post("/api/terminar")
    def api_terminar():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict) or datos.get("confirmado") is not True:
            return jsonify({"error": "Se requiere confirmación explícita para terminar la instancia."}), 400

        with estado_app["lock"]:
            inst: Instancia | None = estado_app["instancia"]
        if inst is None:
            return jsonify({"error": "No hay ninguna instancia abierta."}), 400
        if inst.estado() != "organizada":
            return jsonify({"error": "No se puede terminar antes de organizar las fotos de salida."}), 409

        inst.terminar(confirmado=True)
        return jsonify({"estado": inst.estado()}), 200

    registrar_rutas_correccion(app)

    return app
