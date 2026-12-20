"""Etapa 2: codificación de fotos reanudable con workers por proceso."""

from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
import multiprocessing
from pathlib import Path
import traceback
from typing import Callable

import numpy as np

import config
from organizador.instancia import ErrorInstancia, Instancia
from organizador.mapeo.huellas import (
    calcular_huellas,
    nombre_modelo,
    validar_huella,
)
from organizador.mapeo.imagen import abrir_imagen
from organizador.mapeo.modelos import ErrorModelo, precargar_modelo_codificacion
from organizador.mapeo.procesos import limitar_hilos_nativos, numero_workers
from organizador.modelos_datos import FotoRegistro, RostroRegistro


def _io_min(caja_a: tuple[int, int, int, int], caja_b: tuple[int, int, int, int]) -> float:
    x1, y1, w1, h1 = caja_a
    x2, y2, w2, h2 = caja_b
    xi = max(x1, x2)
    yi = max(y1, y2)
    wi = min(x1 + w1, x2 + w2) - xi
    hi = min(y1 + h1, y2 + h2) - yi
    if wi <= 0 or hi <= 0:
        return 0.0
    inter = wi * hi
    area_min = min(w1 * h1, w2 * h2)
    return inter / area_min if area_min > 0 else 0.0


def _marcar_duplicados(
    rostros: list[RostroRegistro],
    huellas_locales: dict[int, np.ndarray],
) -> None:
    """Marca como duplicado el rostro menor cuando dos cajas coinciden."""
    for i, rostro_a in enumerate(rostros):
        if (
            rostro_a.estado != "mapeado"
            or rostro_a.aviso == "duplicado"
            or rostro_a.indice not in huellas_locales
        ):
            continue
        for rostro_b in rostros[i + 1 :]:
            if (
                rostro_b.estado != "mapeado"
                or rostro_b.aviso == "duplicado"
                or rostro_b.indice not in huellas_locales
            ):
                continue
            if _io_min(rostro_a.caja, rostro_b.caja) < config.DUPLICADO_IOU_MIN:
                continue
            distancia = float(
                np.linalg.norm(
                    huellas_locales[rostro_a.indice] - huellas_locales[rostro_b.indice]
                )
            )
            if distancia >= config.DUPLICADO_DIST_MAX:
                continue
            area_a = rostro_a.caja[2] * rostro_a.caja[3]
            area_b = rostro_b.caja[2] * rostro_b.caja[3]
            if area_a < area_b:
                rostro_a.aviso = "duplicado"
                break
            rostro_b.aviso = "duplicado"


def _codificar_foto_worker(
    ruta: str,
    cajas: list[tuple[int, int, int, int]],
) -> list[np.ndarray | None]:
    """Codifica todos los rostros de una foto; no persiste resultados."""
    imagen = abrir_imagen(Path(ruta))
    try:
        return calcular_huellas(imagen, cajas)
    finally:
        imagen.close()


def _inicializar_worker() -> None:
    limitar_hilos_nativos()
    precargar_modelo_codificacion()


def _error_codificacion(registro: FotoRegistro, exc: Exception) -> None:
    registro.estado = "error"
    registro.motivo = f"{type(exc).__name__}: {exc}"
    registro.huellas_calculadas = False


def codificar_instancia(
    instancia: Instancia,
    progreso: Callable[[int, int], None] | None = None,
) -> list[FotoRegistro]:
    """Codifica fotos pendientes; reanuda por foto y conserva el progreso válido."""
    modelo_actual = nombre_modelo()
    modelo_guardado = instancia.modelo_huellas()
    if modelo_guardado is not None and modelo_guardado != modelo_actual:
        raise ErrorInstancia(
            f"Esta instancia usa el modelo de huellas '{modelo_guardado}', "
            f"distinto al modelo configurado '{modelo_actual}'."
        )
    if modelo_guardado is None:
        instancia.guardar_modelo_huellas(modelo_actual)

    registros = instancia.almacen.listar_fotos()
    total = len(registros)
    hechas = 0
    logger = instancia.registrador()

    def informar_progreso() -> None:
        nonlocal hechas
        hechas += 1
        if progreso is not None:
            progreso(hechas, total)

    pendientes: list[FotoRegistro] = []
    for registro in registros:
        rostros = [r for r in registro.rostros if r.estado == "mapeado"]
        if not rostros or registro.huellas_calculadas:
            informar_progreso()
            continue

        ruta = instancia.originales / registro.ruta_relativa
        try:
            stat = ruta.stat()
        except OSError as exc:
            _error_codificacion(registro, exc)
            instancia.almacen.guardar_foto(registro)
            logger.error(
                "Error al consultar %s: %s\n%s",
                registro.ruta_relativa,
                registro.motivo,
                traceback.format_exc(),
            )
            informar_progreso()
            continue
        if registro.tamano != stat.st_size or registro.mtime != stat.st_mtime:
            exc = ValueError("La foto cambió después del mapeo; vuelve a ejecutar el mapeo.")
            _error_codificacion(registro, exc)
            instancia.almacen.guardar_foto(registro)
            logger.error(
                "No se codificó %s: %s",
                registro.ruta_relativa,
                registro.motivo,
            )
            informar_progreso()
            continue
        pendientes.append(registro)

    if pendientes:
        precargar_modelo_codificacion()
        limitar_hilos_nativos()
        workers = numero_workers(len(pendientes))

        def guardar_codificacion(
            registro: FotoRegistro,
            resultado: list[np.ndarray | None],
        ) -> None:
            rostros = [r for r in registro.rostros if r.estado == "mapeado"]
            if len(resultado) != len(rostros):
                raise ValueError("Cantidad de huellas inesperada.")

            locales: dict[int, np.ndarray] = {}
            for rostro, vector in zip(rostros, resultado):
                if vector is None:
                    rostro.estado = "fallido"
                    rostro.motivo = "sin_huella"
                    continue
                validar_huella(vector)
                huella = np.asarray(vector, dtype=np.float32)
                instancia.almacen.guardar_huella((registro.foto_id, rostro.indice), huella)
                locales[rostro.indice] = huella

            _marcar_duplicados(registro.rostros, locales)
            registro.estado = (
                "con_fallos"
                if any(rostro.estado == "fallido" for rostro in registro.rostros)
                else "mapeada"
            )
            registro.motivo = None
            registro.huellas_calculadas = True
            instancia.almacen.guardar_foto(registro)

        def manejar_error(registro: FotoRegistro, exc: Exception, detalle: str) -> None:
            _error_codificacion(registro, exc)
            instancia.almacen.guardar_foto(registro)
            logger.error(
                "Error al codificar %s: %s\n%s",
                registro.ruta_relativa,
                registro.motivo,
                detalle,
            )

        if workers == 1:
            _inicializar_worker()
            for registro in pendientes:
                cajas = [r.caja for r in registro.rostros if r.estado == "mapeado"]
                try:
                    resultado = _codificar_foto_worker(
                        str(instancia.originales / registro.ruta_relativa),
                        cajas,
                    )
                except ErrorModelo:
                    raise
                except Exception as exc:
                    manejar_error(registro, exc, traceback.format_exc())
                else:
                    try:
                        guardar_codificacion(registro, resultado)
                    except ValueError as exc:
                        manejar_error(registro, exc, traceback.format_exc())
                informar_progreso()
        else:
            iter_pendientes = iter(pendientes)
            limite_vuelo = workers * 2
            with ProcessPoolExecutor(
                max_workers=workers,
                mp_context=multiprocessing.get_context("spawn"),
                initializer=_inicializar_worker,
            ) as executor:
                futuros = {}
                while len(futuros) < limite_vuelo:
                    try:
                        registro = next(iter_pendientes)
                    except StopIteration:
                        break
                    futuro = executor.submit(
                        _codificar_foto_worker,
                        str(instancia.originales / registro.ruta_relativa),
                        [r.caja for r in registro.rostros if r.estado == "mapeado"],
                    )
                    futuros[futuro] = registro

                while futuros:
                    completados, _ = wait(futuros, return_when=FIRST_COMPLETED)
                    for futuro in completados:
                        registro = futuros.pop(futuro)
                        try:
                            resultado = futuro.result()
                        except ErrorModelo:
                            raise
                        except Exception as exc:
                            manejar_error(registro, exc, traceback.format_exc())
                        else:
                            try:
                                guardar_codificacion(registro, resultado)
                            except ValueError as exc:
                                manejar_error(registro, exc, traceback.format_exc())
                        informar_progreso()
                        try:
                            siguiente = next(iter_pendientes)
                        except StopIteration:
                            continue
                        futuro_siguiente = executor.submit(
                            _codificar_foto_worker,
                            str(instancia.originales / siguiente.ruta_relativa),
                            [r.caja for r in siguiente.rostros if r.estado == "mapeado"],
                        )
                        futuros[futuro_siguiente] = siguiente

    instancia.establecer_estado("codificada")
    return registros
