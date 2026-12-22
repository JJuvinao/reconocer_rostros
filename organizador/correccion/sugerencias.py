"""Sugerencias de reubicación, sospecha de mezclas y pares para juntar."""

from dataclasses import dataclass
import numpy as np

import config
from organizador.correccion.estado import EstadoCorreccion, es_carpeta_persona
from organizador.instancia import Instancia


@dataclass
class Candidata:
    carpeta: str
    distancia: float


@dataclass
class Propuesta:
    foto_id: str
    segura: bool
    candidatas: list[Candidata]


def _cargar_huella_segura(inst: Instancia, foto_id: str, rostro: int | None) -> np.ndarray | None:
    if rostro is None:
        return None
    try:
        return inst.almacen.cargar_huella((foto_id, rostro))
    except FileNotFoundError:
        return None


def _ejemplos_por_persona(
    inst: Instancia,
    estado: EstadoCorreccion,
) -> dict[str, list[np.ndarray]]:
    """Devuelve las huellas representantes actuales de cada carpeta persona_N."""
    ejemplos: dict[str, list[np.ndarray]] = {}
    for u in estado.ubicaciones.values():
        if not es_carpeta_persona(estado, u.carpeta):
            continue
        vec = _cargar_huella_segura(inst, u.foto_id, u.rostro)
        if vec is not None:
            ejemplos.setdefault(u.carpeta, []).append(vec)
    return ejemplos


def proponer(inst: Instancia, estado: EstadoCorreccion) -> list[Propuesta]:
    """Propone hasta MAX_CANDIDATAS carpetas persona_N para cada foto en por_organizar."""
    ejemplos = _ejemplos_por_persona(inst, estado)
    pendientes = sorted(
        (u for u in estado.ubicaciones.values() if u.carpeta == "por_organizar"),
        key=lambda u: u.foto_id,
    )

    propuestas: list[Propuesta] = []
    for u in pendientes:
        vec = _cargar_huella_segura(inst, u.foto_id, u.rostro)
        if vec is None or not ejemplos:
            propuestas.append(Propuesta(foto_id=u.foto_id, segura=False, candidatas=[]))
            continue

        candidatas: list[Candidata] = []
        for carpeta, lista_vecs in ejemplos.items():
            if carpeta == u.origen:
                continue
            dist = float(np.mean([float(np.linalg.norm(vec - v)) for v in lista_vecs]))
            candidatas.append(Candidata(carpeta=carpeta, distancia=dist))

        candidatas.sort(key=lambda c: (c.distancia, c.carpeta))
        candidatas = candidatas[: config.MAX_CANDIDATAS]

        segura = False
        if candidatas and candidatas[0].distancia < config.UMBRAL_SEGURA:
            if len(candidatas) == 1 or (
                candidatas[1].distancia - candidatas[0].distancia >= config.MARGEN_SEGURA
            ):
                segura = True

        propuestas.append(
            Propuesta(foto_id=u.foto_id, segura=segura, candidatas=candidatas)
        )

    return propuestas


def ordenar_por_sospecha(
    inst: Instancia,
    estado: EstadoCorreccion,
    carpeta: str,
) -> list[tuple[str, float | None]]:
    """Ordena las fotos de `carpeta` de mayor a menor distancia promedio al resto."""
    en_carpeta = sorted(
        (u for u in estado.ubicaciones.values() if u.carpeta == carpeta),
        key=lambda u: u.foto_id,
    )
    if not en_carpeta:
        return []

    vectores: dict[str, np.ndarray] = {}
    for u in en_carpeta:
        vec = _cargar_huella_segura(inst, u.foto_id, u.rostro)
        if vec is not None:
            vectores[u.foto_id] = vec

    resultado: list[tuple[str, float | None]] = []
    for u in en_carpeta:
        vec = vectores.get(u.foto_id)
        otros = [v for fid_o, v in vectores.items() if fid_o != u.foto_id]
        if vec is None or not otros:
            resultado.append((u.foto_id, None))
        else:
            dist = float(np.mean([float(np.linalg.norm(vec - o)) for o in otros]))
            resultado.append((u.foto_id, dist))

    resultado.sort(key=lambda item: (item[1] is None, -(item[1] or 0.0), item[0]))
    return resultado


@dataclass
class ParSugerido:
    a: str
    b: str
    distancia: float


def pares_para_juntar(
    inst: Instancia,
    estado: EstadoCorreccion,
) -> list[ParSugerido]:
    """Sugiere pares de carpetas persona_N que podrían ser la misma persona."""
    por_carpeta: dict[str, list[tuple[str, np.ndarray]]] = {}
    for u in estado.ubicaciones.values():
        if not es_carpeta_persona(estado, u.carpeta):
            continue
        vec = _cargar_huella_segura(inst, u.foto_id, u.rostro)
        if vec is not None:
            por_carpeta.setdefault(u.carpeta, []).append((u.foto_id, vec))

    descartadas = {tuple(sorted(par)) for par in estado.distintas}
    carpetas = sorted(por_carpeta.keys())
    pares: list[ParSugerido] = []

    for i in range(len(carpetas)):
        ca = carpetas[i]
        items_a = por_carpeta[ca]
        fotos_a = {fid for fid, _ in items_a}
        for j in range(i + 1, len(carpetas)):
            cb = carpetas[j]
            if tuple(sorted((ca, cb))) in descartadas:
                continue
            items_b = por_carpeta[cb]
            fotos_b = {fid for fid, _ in items_b}
            if fotos_a & fotos_b:
                continue

            dists = [
                float(np.linalg.norm(va - vb))
                for _, va in items_a
                for _, vb in items_b
            ]
            dist_prom = float(np.mean(dists))
            if dist_prom < config.UMBRAL_UNION:
                pares.append(ParSugerido(a=ca, b=cb, distancia=dist_prom))

    pares.sort(key=lambda p: (p.distancia, p.a, p.b))
    return pares
