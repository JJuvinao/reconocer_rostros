"""Diagnóstico de solo lectura para las huellas dlib y los umbrales de agrupamiento."""

import argparse
import base64
from html import escape
import json
from pathlib import Path
import sys

if __name__ == "__main__" and str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import pdist

from organizador.comparacion.personas import agrupar_rostros, asignar_fotos
from organizador.instancia import Instancia
from organizador.modelos_datos import FotoRegistro, RostroId


def _cargar_datos_instancia(
    instancia: Instancia,
) -> tuple[list[FotoRegistro], dict[RostroId, np.ndarray]]:
    if not instancia.datos_disponibles():
        raise RuntimeError(
            "La instancia no tiene datos temporales (_datos/). "
            "No pulses 'Terminar instancia' antes de ejecutar el diagnóstico."
        )
    if instancia.estado() not in ("codificada", "comparada", "organizada"):
        raise RuntimeError("La instancia debe estar codificada antes del diagnóstico.")

    registros = instancia.almacen.listar_fotos()
    huellas: dict[RostroId, np.ndarray] = {}
    for registro in registros:
        if registro.estado == "error" or not registro.huellas_calculadas:
            continue
        for rostro in registro.rostros:
            if rostro.estado != "mapeado" or rostro.aviso == "duplicado":
                continue
            rid = (registro.foto_id, rostro.indice)
            huellas[rid] = instancia.almacen.cargar_huella(rid)
    return registros, huellas


def _cargar_etiquetas(
    registros: list[FotoRegistro],
    ruta_etiquetas: Path,
) -> dict[RostroId, str]:
    bruto = json.loads(Path(ruta_etiquetas).read_text(encoding="utf-8"))
    return _parsear_etiquetas(registros, bruto)


def _parsear_etiquetas(
    registros: list[FotoRegistro],
    bruto: object,
) -> dict[RostroId, str]:
    if not isinstance(bruto, dict):
        raise ValueError("El archivo de etiquetas debe ser un objeto JSON.")

    por_clave: dict[str, RostroId] = {}
    for registro in registros:
        for rostro in registro.rostros:
            if registro.estado == "error" or not registro.huellas_calculadas:
                continue
            if rostro.estado != "mapeado" or rostro.aviso == "duplicado":
                continue
            rid = (registro.foto_id, rostro.indice)
            por_clave[f"{registro.ruta_relativa}/{rostro.indice}"] = rid
            por_clave[f"{registro.foto_id}/{rostro.indice}"] = rid

    etiquetas: dict[RostroId, str] = {}
    for clave, valor in bruto.items():
        if clave not in por_clave:
            raise ValueError(f"La etiqueta refiere a un rostro inexistente: {clave}")
        if valor is None:
            continue
        if not isinstance(valor, str) or not valor.strip():
            raise ValueError(f"La etiqueta de {clave} debe ser un nombre o null.")
        rid = por_clave[clave]
        nombre = valor.strip()
        if rid in etiquetas and etiquetas[rid] != nombre:
            raise ValueError(f"El rostro {clave} tiene etiquetas contradictorias.")
        etiquetas[rid] = nombre
    return etiquetas


def generar_plantilla(
    instancia: Instancia,
    salida_dir: Path,
) -> tuple[Path, Path]:
    """Genera una hoja de miniaturas y un JSON vacío para etiquetar cada rostro."""
    registros, huellas = _cargar_datos_instancia(instancia)
    resultado = asignar_fotos(agrupar_rostros(huellas), registros)
    mapa_reg = {registro.foto_id: registro for registro in registros}
    secciones: list[tuple[str, list[str]]] = [
        (f"persona_{persona_id}", foto_ids)
        for persona_id, foto_ids in sorted(resultado.por_persona.items())
    ]
    if resultado.grupos_sin_coincidencia:
        secciones.append(("grupos_sin_coincidencia", resultado.grupos_sin_coincidencia))
    if resultado.revisar:
        secciones.append(("revisar", resultado.revisar))

    plantilla: dict[str, None] = {}
    bloques_html: list[str] = []
    for titulo, foto_ids in secciones:
        tarjetas: list[str] = []
        for foto_id in foto_ids:
            registro = mapa_reg.get(foto_id)
            if registro is None:
                continue
            for rostro in registro.rostros:
                rid = (registro.foto_id, rostro.indice)
                if rid not in huellas:
                    continue
                identificador = f"{registro.ruta_relativa}/{rostro.indice}"
                plantilla[identificador] = None
                ruta_miniatura = instancia.almacen.ruta_miniatura(rid)
                contenido = base64.b64encode(ruta_miniatura.read_bytes()).decode("ascii")
                identificador_html = escape(identificador, quote=True)
                tarjetas.append(
                    f'<div class="rostro"><img src="data:image/jpeg;base64,{contenido}" '
                    f'alt="{identificador_html}"><span>{identificador_html}</span></div>'
                )
        if tarjetas:
            bloques_html.append(
                f"<section><h2>{escape(titulo)}</h2>"
                f"<div class='rejilla'>{''.join(tarjetas)}</div></section>"
            )

    salida_dir = Path(salida_dir)
    salida_dir.mkdir(parents=True, exist_ok=True)
    hoja_path = salida_dir / "hoja.html"
    plantilla_path = salida_dir / "etiquetas_plantilla.json"
    html_doc = (
        "<!DOCTYPE html><html lang='es'><head><meta charset='UTF-8'>"
        "<title>Hoja de diagnóstico</title>"
        "<style>body{font-family:sans-serif;padding:1rem}.rejilla{display:flex;"
        "flex-wrap:wrap;gap:8px}.rostro{border:1px solid #ccc;padding:4px;"
        "text-align:center;font-size:12px}.rostro img{display:block;width:80px;"
        "height:80px;object-fit:cover;margin-bottom:4px}</style>"
        "</head><body><h1>Rostros detectados</h1>"
        + "".join(bloques_html)
        + "</body></html>"
    )
    hoja_path.write_text(html_doc, encoding="utf-8")
    plantilla_path.write_text(
        json.dumps(plantilla, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return hoja_path, plantilla_path


def _resumen_vector(valores: list[float]) -> dict[str, float | int]:
    arreglo = np.asarray(valores, dtype=np.float64)
    if arreglo.size == 0:
        return {"count": 0, "min": 0.0, "p5": 0.0, "p50": 0.0, "p95": 0.0, "max": 0.0}
    return {
        "count": int(arreglo.size),
        "min": float(np.min(arreglo)),
        "p5": float(np.percentile(arreglo, 5)),
        "p50": float(np.percentile(arreglo, 50)),
        "p95": float(np.percentile(arreglo, 95)),
        "max": float(np.max(arreglo)),
    }


def calcular_distribuciones_y_auc(
    huellas: dict[RostroId, np.ndarray],
    etiquetas: dict[RostroId, str],
) -> dict:
    """Resume distancias entre pares de la misma persona y de personas distintas."""
    ids = sorted(rid for rid in huellas if rid in etiquetas)
    mismo: list[float] = []
    distinto: list[float] = []
    for indice, rid_a in enumerate(ids):
        for rid_b in ids[indice + 1 :]:
            distancia = float(np.linalg.norm(huellas[rid_a] - huellas[rid_b]))
            if etiquetas[rid_a] == etiquetas[rid_b]:
                mismo.append(distancia)
            else:
                distinto.append(distancia)

    auc: float | None = None
    if mismo and distinto:
        distancias_mismas = np.asarray(mismo)[:, None]
        distancias_distintas = np.asarray(distinto)[None, :]
        auc = float(
            (
                np.sum(distancias_mismas < distancias_distintas)
                + 0.5 * np.sum(distancias_mismas == distancias_distintas)
            )
            / (len(mismo) * len(distinto))
        )
    return {
        "mismo": _resumen_vector(mismo),
        "distinto": _resumen_vector(distinto),
        "auc": auc,
    }


def _evaluar_clusters(
    grupos_rostros: list[list[RostroId]],
    etiquetas: dict[RostroId, str],
) -> dict[str, int]:
    por_cluster: dict[int, set[str]] = {}
    clusters_por_persona: dict[str, set[int]] = {}
    for cluster_id, rostros in enumerate(grupos_rostros):
        for rid in rostros:
            nombre = etiquetas.get(rid)
            if nombre is None:
                continue
            por_cluster.setdefault(cluster_id, set()).add(nombre)
            clusters_por_persona.setdefault(nombre, set()).add(cluster_id)
    return {
        "personas_obtenidas": len(por_cluster),
        "repartidas": sum(len(ids) > 1 for ids in clusters_por_persona.values()),
        "mezcladas": sum(len(nombres) > 1 for nombres in por_cluster.values()),
    }


def barrido_con_y_sin_regla(
    huellas: dict[RostroId, np.ndarray],
    etiquetas: dict[RostroId, str],
    umbrales: list[float] | None = None,
) -> list[dict]:
    """Evalúa UPGMA entre 0.40 y 0.70, con y sin regla de una persona por foto."""
    if umbrales is None:
        umbrales = [round(0.40 + 0.025 * indice, 3) for indice in range(13)]
    huellas_etiquetadas = {rid: vec for rid, vec in huellas.items() if rid in etiquetas}
    ids = sorted(huellas_etiquetadas)
    if len(ids) < 2:
        return []

    vectores = np.stack([np.asarray(huellas_etiquetadas[rid], dtype=np.float32) for rid in ids])
    enlace_sin_regla = linkage(pdist(vectores, metric="euclidean"), method="average")
    filas: list[dict] = []
    for umbral in umbrales:
        con_regla = [
            persona.rostros
            for persona in agrupar_rostros(huellas_etiquetadas, umbral=umbral)
        ]
        grupos_sin_regla: dict[int, list[RostroId]] = {}
        for rid, cluster_id in zip(
            ids,
            fcluster(enlace_sin_regla, t=umbral, criterion="distance"),
        ):
            grupos_sin_regla.setdefault(int(cluster_id), []).append(rid)
        filas.append(
            {
                "umbral": float(umbral),
                "con_regla": _evaluar_clusters(con_regla, etiquetas),
                "sin_regla": _evaluar_clusters(list(grupos_sin_regla.values()), etiquetas),
            }
        )
    return filas


def main() -> None:
    parser = argparse.ArgumentParser(description="Diagnóstico de comparación de rostros.")
    subcomandos = parser.add_subparsers(dest="comando", required=True)

    plantilla = subcomandos.add_parser(
        "plantilla",
        help="Genera una hoja visual y un JSON para etiquetar rostros",
    )
    plantilla.add_argument("ruta_instancia")
    plantilla.add_argument("salida", nargs="?", default="diagnostico_salida")

    distancias = subcomandos.add_parser(
        "distancias",
        help="Calcula distribuciones, AUC y barrido de umbrales",
    )
    distancias.add_argument("ruta_instancia")
    distancias.add_argument("etiquetas")

    args = parser.parse_args()
    instancia = Instancia.abrir(Path(args.ruta_instancia))
    if args.comando == "plantilla":
        hoja, etiquetas = generar_plantilla(instancia, Path(args.salida))
        print(f"Generado: {hoja}")
        print(f"Plantilla: {etiquetas}")
        return

    registros, huellas = _cargar_datos_instancia(instancia)
    etiquetas = _cargar_etiquetas(registros, Path(args.etiquetas))
    if not etiquetas:
        raise ValueError("No hay rostros etiquetados para calcular el diagnóstico.")
    distribuciones = calcular_distribuciones_y_auc(huellas, etiquetas)
    print("Distancias y AUC:", json.dumps(distribuciones, indent=2))
    print("Barrido de umbrales (con vs sin regla de la misma foto):")
    for fila in barrido_con_y_sin_regla(huellas, etiquetas):
        con_regla = fila["con_regla"]
        sin_regla = fila["sin_regla"]
        print(
            f"  u={fila['umbral']:.3f} | "
            f"CON: personas={con_regla['personas_obtenidas']} "
            f"repartidas={con_regla['repartidas']} mezcladas={con_regla['mezcladas']} | "
            f"SIN: personas={sin_regla['personas_obtenidas']} "
            f"repartidas={sin_regla['repartidas']} mezcladas={sin_regla['mezcladas']}"
        )


if __name__ == "__main__":
    main()
