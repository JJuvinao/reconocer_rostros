import threading
import io
import shutil
import subprocess
from pathlib import Path
from flask import Flask, render_template_string, request, jsonify, send_file

from agrupar_caras import TOLERANCIA_DEFECTO, agrupar_caras
from codificar_caras import codificar_fotos_en_paralelo

EXTENSIONES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

app = Flask(__name__)

estado = {
    "carpeta": None,
    "fotos": [],
    "procesando": False,
    "progreso_actual": 0,
    "progreso_total": 0,
    "log": [],
    "resultados": [],
    "terminado": False,
    "error": None,
}

estado_lock = threading.Lock()

CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: #f5f5f5; color: #333; line-height: 1.6; }
.container { max-width: 1100px; margin: 0 auto; padding: 20px; }
header { background: #2c3e50; color: #fff; padding: 20px; border-radius: 8px 8px 0 0; margin-bottom: 20px; }
header h1 { font-size: 1.5rem; }
.card { background: #fff; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); margin-bottom: 20px; overflow: hidden; }
.card-header { background: #ecf0f1; padding: 15px 20px; border-bottom: 1px solid #bdc3c7; font-weight: 600; font-size: 1rem; }
.card-body { padding: 20px; }
.form-group { margin-bottom: 15px; }
label { display: block; margin-bottom: 6px; font-weight: 600; font-size: 0.9rem; }
input[type="text"] { width: 100%; padding: 10px; border: 1px solid #ccc; border-radius: 4px; font-size: 0.95rem; }
input[type="text"]:focus { outline: none; border-color: #3498db; }
button { background: #3498db; color: #fff; border: none; padding: 10px 20px; border-radius: 4px; cursor: pointer; font-size: 0.95rem; font-weight: 600; }
button:hover { background: #2980b9; }
button:disabled { background: #bdc3c7; cursor: not-allowed; }
button.secondary { background: #95a5a6; }
button.secondary:hover { background: #7f8c8d; }
button.success { background: #27ae60; }
button.success:hover { background: #219150; }
.actions { display: flex; gap: 10px; flex-wrap: wrap; }
#carpeta-info { margin-top: 10px; font-weight: 600; color: #2c3e50; display: none; }
.progress-container { background: #ecf0f1; height: 20px; border-radius: 10px; overflow: hidden; margin: 15px 0; }
.progress-bar { background: #3498db; height: 100%; width: 0%; transition: width 0.3s; }
#progreso-texto { font-size: 0.85rem; color: #7f8c8d; }
#log { background: #2c3e50; color: #ecf0f1; padding: 15px; border-radius: 4px; font-family: 'Consolas', 'Monaco', monospace; font-size: 0.85rem; height: 200px; overflow-y: auto; white-space: pre-wrap; }
table { width: 100%; border-collapse: collapse; margin-top: 10px; }
th, td { padding: 10px; border: 1px solid #ddd; text-align: left; font-size: 0.85rem; }
th { background: #34495e; color: #fff; }
tr:nth-child(even) { background: #f9f9f9; }
td.codigo { font-family: monospace; font-size: 0.75rem; color: #555; max-width: 300px; }
.vacío { text-align: center; color: #7f8c8d; padding: 30px; }
.alert { padding: 12px; border-radius: 4px; margin-bottom: 15px; }
.alert-success { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
.alert-error { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
.ubicacion { font-family: monospace; font-size: 0.8rem; }
.grupos-caras { display: grid; gap: 15px; margin-top: 15px; }
.grupo-cara { border: 1px solid #ddd; border-radius: 6px; padding: 15px; }
.fotos-grupo { display: flex; flex-wrap: wrap; gap: 12px; margin-top: 10px; }
.foto-grupo { width: 130px; font-size: 0.8rem; overflow-wrap: anywhere; }
.foto-grupo img { width: 110px; height: 110px; object-fit: cover; border-radius: 6px; display: block; margin-bottom: 5px; }
button.boton-miniatura { background: transparent; border: 0; padding: 0; }
button.boton-miniatura:hover { background: transparent; opacity: 0.85; }
dialog.modal-foto { width: min(92vw, 1100px); max-width: 1100px; max-height: 90vh; padding: 16px; border: 0; border-radius: 8px; box-shadow: 0 8px 30px rgba(0,0,0,0.35); }
dialog.modal-foto::backdrop { background: rgba(0,0,0,0.7); }
.modal-foto-cabecera { display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 12px; }
.modal-foto-imagen { display: block; max-width: 100%; max-height: 75vh; width: auto; height: auto; object-fit: contain; margin: 0 auto; }
summary.card-header { cursor: pointer; user-select: none; }
"""
HTML_INICIO = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Reconocer Rostros - Detección y Codificación</title>
<style>
""" + CSS + """
</style>
</head>
<body>
<div class="container">
    <header>
        <h1>🔍 Reconocer Rostros - Detección y Codificación</h1>
        <p>Selecciona una carpeta con fotos, procesa cada imagen y exporta la lista de caras detectadas.</p>
    </header>

    <div class="card">
        <div class="card-header">1. Seleccionar carpeta de fotos</div>
        <div class="card-body">
            <div class="form-group">
                <label for="ruta-carpeta">Ruta de la carpeta</label>
                <input type="text" id="ruta-carpeta" placeholder="/home/usuario/fotos">
            </div>
            <div class="actions">
                <button onclick="seleccionarCarpeta()">Examinar carpetas</button>
                <button class="secondary" onclick="usarRuta()">Usar ruta escrita</button>
                <button class="secondary" onclick="limpiarCarpeta()">Limpiar</button>
            </div>
            <div id="carpeta-info">Carpeta: <span id="nom-carpeta"></span> (<span id="num-fotos">0</span> fotos)</div>
        </div>
    </div>

    <div class="card">
        <div class="card-header">2. Procesar fotos</div>
        <div class="card-body">
            <div class="actions">
                <button id="btn-iniciar" onclick="iniciarProcesamiento()" disabled>Iniciar procesamiento</button>
                <button id="btn-exportar" class="success" onclick="exportarLista()" disabled>Exportar lista a TXT</button>
            </div>
            <div class="progress-container">
                <div class="progress-bar" id="barra-progreso"></div>
            </div>
            <div id="progreso-texto">Listo</div>
            <div id="alerta"></div>

            <div class="card-header" style="margin-top:20px;">Proceso en tiempo real</div>
            <div id="log">Esperando a iniciar...</div>

            <details id="detalles-resultados" open>
                <summary class="card-header" style="margin-top:20px;">Caras detectadas y codificadas</summary>
                <div id="tabla-container">
                    <table id="tabla-resultados">
                        <thead>
                            <tr>
                                <th>#</th>
                                <th>Foto</th>
                                <th>Ubicación (top,right,bottom,left)</th>
                                <th>Codificación (primeros valores de 128)</th>
                            </tr>
                        </thead>
                        <tbody id="cuerpo-tabla"></tbody>
                    </table>
                    <div id="vacio-tabla" class="vacío" style="display:none;">No hay caras detectadas todavía.</div>
                </div>
            </details>
            <div class="card-header" style="margin-top:20px;">Fotos agrupadas por rostro</div>
            <p>El agrupamiento es aproximado; revisa las coincidencias antes de usarlas.</p>
            <div class="actions" style="margin-top:10px;">
                <button id="btn-agrupar" class="secondary" onclick="agruparCaras()" disabled>Agrupar caras</button>
            </div>
            <div id="agrupaciones-caras" class="grupos-caras"></div>
        </div>
    </div>
    <dialog id="modal-foto-completa" class="modal-foto" aria-labelledby="modal-foto-titulo">
        <div class="modal-foto-cabecera">
            <h2 id="modal-foto-titulo">Foto completa</h2>
            <button type="button" class="secondary" onclick="cerrarFotoCompleta()">Cerrar</button>
        </div>
        <img id="modal-foto-imagen" class="modal-foto-imagen" alt="">
    </dialog>
</div>
"""

HTML_JS = """
<script>
let estadoActual = {};

async function seleccionarCarpeta() {
    const res = await fetch('/elegir_carpeta');
    const data = await res.json();
    if (data.cancelado) return;
    if (!data.ok) {
        mostrarAlerta(data.error || 'No se pudo abrir el selector de carpetas', 'error');
        return;
    }
    document.getElementById('ruta-carpeta').value = data.ruta;
    await registrarCarpeta(data.ruta);
}

async function usarRuta() {
    const ruta = document.getElementById('ruta-carpeta').value.trim();
    if (!ruta) {
        mostrarAlerta('Por favor ingresa una ruta de carpeta', 'error');
        return;
    }
    await registrarCarpeta(ruta);
}

async function registrarCarpeta(ruta) {
    const res = await fetch('/seleccionar', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ruta: ruta})
    });
    const data = await res.json();
    if (data.ok) {
        document.getElementById('carpeta-info').style.display = 'block';
        document.getElementById('nom-carpeta').textContent = data.carpeta;
        document.getElementById('num-fotos').textContent = data.num_fotos;
        document.getElementById('btn-iniciar').disabled = data.num_fotos === 0;
        document.getElementById('btn-exportar').disabled = true;
        document.getElementById('btn-agrupar').disabled = true;
        document.getElementById('cuerpo-tabla').innerHTML = '';
        document.getElementById('agrupaciones-caras').textContent = '';
        document.getElementById('vacio-tabla').style.display = 'none';
        document.getElementById('log').textContent = 'Esperando a iniciar...';
        document.getElementById('barra-progreso').style.width = '0%';
        document.getElementById('progreso-texto').textContent = 'Listo';
        mostrarAlerta('Se encontraron ' + data.num_fotos + ' fotos en la carpeta', 'success');
    } else {
        mostrarAlerta(data.error || 'Error al seleccionar carpeta', 'error');
    }
}

function limpiarCarpeta() {
    document.getElementById('ruta-carpeta').value = '';
    document.getElementById('carpeta-info').style.display = 'none';
    document.getElementById('btn-iniciar').disabled = true;
    document.getElementById('btn-exportar').disabled = true;
    document.getElementById('btn-agrupar').disabled = true;
    document.getElementById('cuerpo-tabla').innerHTML = '';
    document.getElementById('agrupaciones-caras').textContent = '';
    document.getElementById('vacio-tabla').style.display = 'none';
    document.getElementById('log').textContent = 'Esperando a iniciar...';
    document.getElementById('barra-progreso').style.width = '0%';
    document.getElementById('progreso-texto').textContent = 'Listo';
    document.getElementById('alerta').innerHTML = '';
}

async function iniciarProcesamiento() {
    document.getElementById('btn-iniciar').disabled = true;
    document.getElementById('btn-exportar').disabled = true;
    document.getElementById('btn-agrupar').disabled = true;
    document.getElementById('cuerpo-tabla').innerHTML = '';
    document.getElementById('agrupaciones-caras').textContent = '';
    document.getElementById('vacio-tabla').style.display = 'none';
    document.getElementById('log').textContent = '';
    document.getElementById('barra-progreso').style.width = '0%';
    document.getElementById('progreso-texto').textContent = 'Procesando...';
    document.getElementById('alerta').innerHTML = '';

    const res = await fetch('/iniciar', {method: 'POST'});
    const data = await res.json();
    if (!data.ok) {
        mostrarAlerta(data.error || 'Error al iniciar', 'error');
        document.getElementById('btn-iniciar').disabled = false;
        return;
    }
    pollingEstado();
}

async function pollingEstado() {
    const res = await fetch('/estado');
    const data = await res.json();
    estadoActual = data;

    if (data.progreso_total > 0) {
        const pct = Math.round((data.progreso_actual / data.progreso_total) * 100);
        document.getElementById('barra-progreso').style.width = pct + '%';
    }
    document.getElementById('progreso-texto').textContent = data.mensaje_estado || 'Procesando...';

    if (data.log_ultimo) {
        const logEl = document.getElementById('log');
        logEl.textContent += (logEl.textContent ? '\\n' : '') + data.log_ultimo;
        logEl.scrollTop = logEl.scrollHeight;
    }

    const cuerpo = document.getElementById('cuerpo-tabla');
    const vacio = document.getElementById('vacio-tabla');
    if (data.resultados && data.resultados.length > 0) {
        vacio.style.display = 'none';
        if (data.resultados.length !== cuerpo.rows.length) {
            cuerpo.innerHTML = '';
            data.resultados.forEach(function(r, i) {
                const tr = document.createElement('tr');
                const valores = [
                    [r.numero, ''],
                    [r.foto, ''],
                    ['(' + r.ubicacion.join(', ') + ')', 'ubicacion'],
                    [r.codigo_resumen, 'codigo']
                ];
                valores.forEach(function(valor) {
                    const td = document.createElement('td');
                    td.textContent = valor[0];
                    if (valor[1]) td.className = valor[1];
                    tr.appendChild(td);
                });
                cuerpo.appendChild(tr);
            });
        }
    }

    if (data.terminado || data.error) {
        document.getElementById('btn-iniciar').disabled = false;
        document.getElementById('btn-exportar').disabled = !(data.resultados && data.resultados.length > 0);
        document.getElementById('btn-agrupar').disabled = !(data.resultados && data.resultados.length > 0);
        if (data.error) {
            mostrarAlerta(data.error, 'error');
            document.getElementById('progreso-texto').textContent = 'Error';
        } else {
            mostrarAlerta('Proceso finalizado. ' + data.total_caras + ' caras detectadas en ' + data.progreso_total + ' fotos.', 'success');
            document.getElementById('progreso-texto').textContent = 'Finalizado';
        }
        return;
    }

    setTimeout(pollingEstado, 1000);
}

async function agruparCaras() {
    const boton = document.getElementById('btn-agrupar');
    const contenedor = document.getElementById('agrupaciones-caras');
    boton.disabled = true;
    contenedor.textContent = 'Agrupando caras...';

    try {
        const res = await fetch('/agrupar', {method: 'POST'});
        const data = await res.json();
        if (!data.ok) throw new Error(data.error || 'No se pudieron agrupar las caras');

        contenedor.textContent = '';
        data.grupos.forEach(function(grupo) {
            const tarjeta = document.createElement('section');
            tarjeta.className = 'grupo-cara';
            const titulo = document.createElement('h3');
            titulo.textContent = 'Grupo ' + grupo.numero + ' (' + grupo.num_fotos + ' fotos)';
            tarjeta.appendChild(titulo);

            const fotos = document.createElement('div');
            fotos.className = 'fotos-grupo';
            grupo.fotos.forEach(function(foto) {
                const elemento = document.createElement('div');
                elemento.className = 'foto-grupo';
                const botonImagen = document.createElement('button');
                botonImagen.type = 'button';
                botonImagen.className = 'boton-miniatura';
                botonImagen.setAttribute('aria-label', 'Ver foto completa: ' + foto.nombre);
                const imagen = document.createElement('img');
                imagen.src = foto.miniatura;
                imagen.alt = 'Miniatura del rostro en ' + foto.nombre;
                botonImagen.appendChild(imagen);
                botonImagen.addEventListener('click', function() {
                    mostrarFotoCompleta(foto.foto_completa, foto.nombre);
                });
                const nombre = document.createElement('span');
                nombre.textContent = foto.nombre;
                elemento.appendChild(botonImagen);
                elemento.appendChild(nombre);
                fotos.appendChild(elemento);
            });

            tarjeta.appendChild(fotos);
            contenedor.appendChild(tarjeta);
        });

        if (data.grupos.length === 0) {
            contenedor.textContent = 'No se detectaron caras para agrupar.';
        }
    } catch (error) {
        contenedor.textContent = '';
        mostrarAlerta('Error al agrupar caras: ' + error.message, 'error');
    } finally {
        boton.disabled = false;
    }
}

function mostrarFotoCompleta(url, nombre) {
    const dialogo = document.getElementById('modal-foto-completa');
    const imagen = document.getElementById('modal-foto-imagen');
    document.getElementById('modal-foto-titulo').textContent = nombre;
    imagen.alt = 'Foto completa: ' + nombre;
    imagen.src = url;
    dialogo.showModal();
}

function cerrarFotoCompleta() {
    document.getElementById('modal-foto-completa').close();
}

document.getElementById('modal-foto-completa').addEventListener('click', function(event) {
    if (event.target === this) this.close();
});
document.getElementById('modal-foto-completa').addEventListener('close', function() {
    document.getElementById('modal-foto-imagen').removeAttribute('src');
});

async function exportarLista() {
    const res = await fetch('/exportar');
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'caras_detectadas.txt';
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
}

function mostrarAlerta(texto, tipo) {
    const alerta = document.getElementById('alerta');
    alerta.className = 'alert ' + (tipo === 'error' ? 'alert-error' : 'alert-success');
    alerta.textContent = texto;
}
</script>
</body>
</html>
"""

HTML_COMPLETO = HTML_INICIO + HTML_JS

def listar_fotos(carpeta):
    return sorted(p for p in carpeta.rglob("*") if p.suffix.lower() in EXTENSIONES)

@app.route('/')
def index():
    return render_template_string(HTML_COMPLETO)

@app.route('/elegir_carpeta')
def elegir_carpeta():
    zenity = shutil.which("zenity")
    kdialog = shutil.which("kdialog")
    if zenity:
        comando = [
            zenity,
            "--file-selection",
            "--directory",
            "--title=Selecciona una carpeta de fotos",
        ]
    elif kdialog:
        comando = [
            kdialog,
            "--getexistingdirectory",
            str(Path.home()),
            "--title",
            "Selecciona una carpeta de fotos",
        ]
    else:
        return jsonify({
            "ok": False,
            "error": "No hay un selector gráfico disponible; escribe la ruta manualmente.",
        }), 503

    try:
        resultado = subprocess.run(comando, capture_output=True, text=True, check=False)
    except OSError as e:
        return jsonify({"ok": False, "error": f"No se pudo abrir el selector: {e}"}), 500

    if resultado.returncode != 0:
        if not resultado.stderr.strip():
            return jsonify({"ok": False, "cancelado": True})
        return jsonify({
            "ok": False,
            "error": f"No se pudo abrir el selector: {resultado.stderr.strip()}",
        }), 500

    ruta = resultado.stdout.strip()
    if not ruta or not Path(ruta).is_dir():
        return jsonify({"ok": False, "error": "El selector no devolvió una carpeta válida"}), 400
    return jsonify({"ok": True, "ruta": ruta})

@app.route('/seleccionar', methods=['POST'])
def seleccionar():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"ok": False, "error": "Solicitud JSON inválida"}), 400
    ruta = data.get('ruta')
    if not isinstance(ruta, str):
        return jsonify({"ok": False, "error": "La ruta debe ser texto"}), 400
    ruta = ruta.strip()
    if not ruta:
        return jsonify({"ok": False, "error": "Ruta vacía"}), 400
    p = Path(ruta).expanduser()
    if not p.is_dir():
        return jsonify({"ok": False, "error": "La ruta no es una carpeta válida"}), 400
    fotos = listar_fotos(p)
    with estado_lock:
        if estado["procesando"]:
            return jsonify({"ok": False, "error": "No se puede cambiar la carpeta durante el procesamiento"}), 409
        estado["carpeta"] = str(p)
        estado["fotos"] = fotos
        estado["procesando"] = False
        estado["progreso_actual"] = 0
        estado["progreso_total"] = len(fotos)
        estado["log"] = []
        estado["resultados"] = []
        estado["terminado"] = False
        estado["error"] = None
        estado.pop("log_ultimo", None)
        estado.pop("total_caras", None)
    return jsonify({
        "ok": True,
        "carpeta": str(p),
        "num_fotos": len(fotos)
    })

@app.route('/iniciar', methods=['POST'])
def iniciar():
    with estado_lock:
        if estado["procesando"]:
            return jsonify({"ok": False, "error": "Ya se está procesando"}), 409
        if not estado["fotos"]:
            return jsonify({"ok": False, "error": "No hay fotos para procesar"}), 400
        estado["procesando"] = True
        estado["progreso_actual"] = 0
        estado["progreso_total"] = len(estado["fotos"])
        estado["log"] = []
        estado["resultados"] = []
        estado["terminado"] = False
        estado["error"] = None
        estado.pop("log_ultimo", None)
        estado.pop("total_caras", None)
    fotos = list(estado["fotos"])
    hilo = threading.Thread(target=procesar_hilo, args=(fotos,), daemon=True)
    try:
        hilo.start()
    except RuntimeError as e:
        with estado_lock:
            estado["procesando"] = False
            estado["error"] = f"No se pudo iniciar el procesamiento: {e}"
        return jsonify({"ok": False, "error": estado["error"]}), 500
    return jsonify({"ok": True})

def procesar_hilo(fotos):
    caras_totales = []
    try:
        total = len(fotos)
        with estado_lock:
            estado["log_ultimo"] = f"Codificando {total} fotos en paralelo..."
        caras_por_foto = codificar_fotos_en_paralelo(fotos)
        for i, (foto, caras) in enumerate(zip(fotos, caras_por_foto), 1):
            for cara in caras:
                entrada = {
                    "numero": len(caras_totales) + 1,
                    "foto": str(foto),
                    "ubicacion": cara["ubicacion"],
                    "codigo": cara["codigo"],
                }
                caras_totales.append(entrada)
                with estado_lock:
                    estado["resultados"].append(entrada)
            with estado_lock:
                estado["progreso_actual"] = i
                estado["log_ultimo"] = f"[{i}/{total}] Procesada {foto.name}."
        with estado_lock:
            estado["terminado"] = True
            estado["total_caras"] = len(caras_totales)
            estado["procesando"] = False
    except Exception as e:
        with estado_lock:
            estado["error"] = f"Error procesando las fotos: {e}"
            estado["procesando"] = False

@app.route('/estado')
def estado_endpoint():
    with estado_lock:
        copia = dict(estado)
        copia.pop("fotos", None)
        copia.pop("log", None)
        log_ultimo = copia.pop("log_ultimo", None)
        resultados_resumen = []
        for r in copia.get("resultados", []):
            cod = r["codigo"]
            resumen = "[" + ", ".join(f"{v:.3f}" for v in cod[:5]) + f"... ({len(cod)} valores)]"
            resultados_resumen.append({
                "numero": r["numero"],
                "foto": Path(r["foto"]).name,
                "ubicacion": r["ubicacion"],
                "codigo_resumen": resumen,
            })
        copia["resultados"] = resultados_resumen
        copia["log_ultimo"] = log_ultimo
        copia["mensaje_estado"] = (
            f"Procesando {copia['progreso_actual']}/{copia['progreso_total']}..."
            if copia["procesando"] else ("Finalizado" if copia["terminado"] else "Listo")
        )
    return jsonify(copia)

@app.route('/exportar')
def exportar():
    with estado_lock:
        resultados = list(estado.get("resultados", []))
    if not resultados:
        return jsonify({"ok": False, "error": "No hay resultados para exportar"}), 400
    buf = io.StringIO()
    buf.write("Lista de caras detectadas y codificadas\n")
    buf.write("=" * 60 + "\n\n")
    for i, e in enumerate(resultados, 1):
        ub = e["ubicacion"]
        cod = e["codigo"]
        buf.write(f"{i}. Foto: {e['foto']}\n")
        buf.write(f"   Ubicación: top={ub[0]}, right={ub[1]}, bottom={ub[2]}, left={ub[3]}\n")
        buf.write(f"   Codificación (128 valores): {cod}\n\n")
    mem = io.BytesIO(buf.getvalue().encode("utf-8"))
    mem.seek(0)
    return send_file(
        mem,
        mimetype="text/plain",
        as_attachment=True,
        download_name="caras_detectadas.txt",
    )

@app.route('/agrupar', methods=['POST'])
def agrupar():
    with estado_lock:
        if estado["procesando"]:
            return jsonify({"ok": False, "error": "Espera a que termine el procesamiento"}), 409
        resultados = [dict(resultado) for resultado in estado["resultados"]]

    if not resultados:
        return jsonify({"ok": False, "error": "No hay caras detectadas para agrupar"}), 400

    try:
        grupos = agrupar_caras(resultados)
    except (KeyError, TypeError, ValueError) as e:
        return jsonify({"ok": False, "error": f"No se pudieron comparar las caras: {e}"}), 500

    grupos_respuesta = []
    fotos_vistas = set()
    for grupo in grupos:
        fotos = []
        for cara in grupo:
            ruta = cara["foto"]
            ruta_unica = str(Path(ruta).resolve())
            if ruta_unica in fotos_vistas:
                continue
            fotos_vistas.add(ruta_unica)
            fotos.append({
                "nombre": Path(ruta).name,
                "miniatura": f"/miniatura/{cara['numero']}",
                "foto_completa": f"/foto_completa/{cara['numero']}",
            })
        if not fotos:
            continue
        grupos_respuesta.append({
            "numero": len(grupos_respuesta) + 1,
            "num_fotos": len(fotos),
            "fotos": fotos,
        })

    return jsonify({
        "ok": True,
        "tolerancia": TOLERANCIA_DEFECTO,
        "grupos": grupos_respuesta,
    })

@app.route('/miniatura/<int:numero>')
def miniatura(numero):
    with estado_lock:
        cara = next(
            (dict(resultado) for resultado in estado["resultados"] if resultado["numero"] == numero),
            None,
        )
    if cara is None:
        return jsonify({"ok": False, "error": "No se encontró esa cara"}), 404

    try:
        from PIL import Image

        top, right, bottom, left = cara["ubicacion"]
        with Image.open(cara["foto"]) as imagen:
            ancho = right - left
            alto = bottom - top
            if ancho <= 0 or alto <= 0:
                return jsonify({"ok": False, "error": "La ubicación de la cara no es válida"}), 400

            margen_x = max(4, int(ancho * 0.2))
            margen_y = max(4, int(alto * 0.2))
            caja = (
                max(0, left - margen_x),
                max(0, top - margen_y),
                min(imagen.width, right + margen_x),
                min(imagen.height, bottom + margen_y),
            )
            recorte = imagen.convert("RGB").crop(caja)
            recorte.thumbnail((128, 128), Image.Resampling.LANCZOS)
            memoria = io.BytesIO()
            recorte.save(memoria, format="JPEG", quality=85)
            memoria.seek(0)
    except (OSError, KeyError, TypeError, ValueError) as e:
        return jsonify({"ok": False, "error": f"No se pudo crear la miniatura: {e}"}), 500

    return send_file(memoria, mimetype="image/jpeg")

@app.route('/foto_completa/<int:numero>')
def foto_completa(numero):
    with estado_lock:
        cara = next(
            (dict(resultado) for resultado in estado["resultados"] if resultado["numero"] == numero),
            None,
        )
    if cara is None:
        return jsonify({"ok": False, "error": "No se encontró esa cara"}), 404

    ruta = Path(cara["foto"])
    if not ruta.is_file():
        return jsonify({"ok": False, "error": "La foto original ya no está disponible"}), 404
    return send_file(ruta, as_attachment=False, conditional=True)

if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=5000)



