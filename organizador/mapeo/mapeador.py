"""Mapeo de fotos con workers por proceso y persistencia en el proceso principal."""

from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from io import BytesIO
import multiprocessing
from pathlib import Path
import traceback
from typing import Callable

import numpy as np
from PIL import Image

import config
from organizador.almacen import Almacen, crear_foto_id
from organizador.instancia import Instancia
from organizador.mapeo.calidad import evaluar_calidad
from organizador.mapeo.detector import detectar_rostros
from organizador.mapeo.imagen import abrir_imagen, ampliar_caja, listar_fotos, recortar_rostro
from organizador.mapeo.modelos import ErrorModelo, precargar_modelos_mapeo
from organizador.mapeo.puntos import detectar_puntos
from organizador.mapeo.procesos import limitar_hilos_nativos, numero_workers
from organizador.modelos_datos import FotoRegistro, RostroRegistro


def _error_foto(
    ruta_relativa: str,
    tamano: int | None,
    mtime: float | None,
    exc: Exception,
) -> FotoRegistro:
    return FotoRegistro(
        foto_id=crear_foto_id(ruta_relativa),
        ruta_relativa=ruta_relativa,
        estado="error",
        motivo=f"{type(exc).__name__}: {exc}",
        rostros=[],
        huellas_calculadas=True,
        tamano=tamano,
        mtime=mtime,
    )


def _mapear_foto_worker(
    ruta: str,
    ruta_relativa: str,
    tamano: int,
    mtime: float,
) -> tuple[FotoRegistro, dict[int, bytes], str | None]:
    """Analiza una foto sin escribir en disco y devuelve miniaturas serializables."""
    foto_id = crear_foto_id(ruta_relativa)
    miniaturas: dict[int, bytes] = {}
    imagen: Image.Image | None = None
    try:
        imagen = abrir_imagen(Path(ruta))
        cajas = detectar_rostros(imagen)
        if not cajas:
            return (
                FotoRegistro(
                    foto_id=foto_id,
                    ruta_relativa=ruta_relativa,
                    estado="sin_rostro",
                    motivo=None,
                    rostros=[],
                    huellas_calculadas=True,
                    tamano=tamano,
                    mtime=mtime,
                ),
                miniaturas,
                None,
            )

        rostros: list[RostroRegistro] = []
        tiene_mapeados = False
        tiene_fallos = False
        for indice, caja in enumerate(cajas):
            caja_ampliada = ampliar_caja(caja, imagen.size)
            recorte = recortar_rostro(imagen, caja_ampliada)
            recorte_np = np.asarray(recorte)
            motivo = evaluar_calidad(recorte_np)
            puntos = None
            aviso = None
            if motivo is None:
                tiene_mapeados = True
                if config.CALCULAR_PUNTOS:
                    puntos = detectar_puntos(imagen, caja_ampliada, caja)
                    if puntos is None:
                        aviso = "sin_puntos"
            else:
                tiene_fallos = True

            buffer = BytesIO()
            recorte.save(buffer, format="JPEG")
            miniaturas[indice] = buffer.getvalue()
            rostros.append(
                RostroRegistro(
                    indice=indice,
                    caja=caja,
                    puntos=puntos,
                    estado="mapeado" if motivo is None else "fallido",
                    motivo=motivo,
                    aviso=aviso,
                )
            )

        registro = FotoRegistro(
            foto_id=foto_id,
            ruta_relativa=ruta_relativa,
            estado="con_fallos" if tiene_fallos else "mapeada",
            motivo=None,
            rostros=rostros,
            huellas_calculadas=not tiene_mapeados,
            tamano=tamano,
            mtime=mtime,
        )
        return registro, miniaturas, None
    except ErrorModelo:
        raise
    except Exception as exc:
        return _error_foto(ruta_relativa, tamano, mtime, exc), {}, traceback.format_exc()
    finally:
        if imagen is not None:
            imagen.close()


def _guardar_resultado(
    almacen: Almacen,
    resultado: tuple[FotoRegistro, dict[int, bytes], str | None],
) -> FotoRegistro:
    registro, miniaturas, _ = resultado
    for indice, contenido in miniaturas.items():
        almacen.guardar_miniatura_bytes((registro.foto_id, indice), contenido)
    almacen.guardar_foto(registro)
    return registro


def mapear_foto(ruta: Path, ruta_relativa: str, almacen: Almacen) -> FotoRegistro:
    """Mapea una foto individual y persiste el resultado."""
    stat = Path(ruta).stat()
    resultado = _mapear_foto_worker(
        str(ruta),
        ruta_relativa,
        stat.st_size,
        stat.st_mtime,
    )
    registro = _guardar_resultado(almacen, resultado)
    return registro


def mapear_instancia(
    instancia: Instancia,
    progreso: Callable[[int, int], None] | None = None,
) -> list[FotoRegistro]:
    """Mapea fotos pendientes; workers procesan y el proceso principal persiste."""
    precargar_modelos_mapeo()
    rutas = listar_fotos(instancia.originales)
    total = len(rutas)
    resultados: dict[str, FotoRegistro] = {}
    pendientes: list[tuple[Path, str, int, float]] = []
    hechos = 0
    logger = instancia.registrador()
    fotos_actuales = {
        crear_foto_id(ruta.relative_to(instancia.originales).as_posix())
        for ruta in rutas
    }
    for registro in instancia.almacen.listar_fotos():
        if registro.foto_id not in fotos_actuales:
            instancia.almacen.borrar_foto(registro.foto_id)

    def informar_progreso() -> None:
        nonlocal hechos
        hechos += 1
        if progreso is not None:
            progreso(hechos, total)

    for ruta in rutas:
        ruta_relativa = ruta.relative_to(instancia.originales).as_posix()
        foto_id = crear_foto_id(ruta_relativa)
        try:
            stat = ruta.stat()
        except OSError as exc:
            registro = _error_foto(ruta_relativa, None, None, exc)
            instancia.almacen.borrar_foto(foto_id)
            instancia.almacen.guardar_foto(registro)
            logger.error(
                "Error al consultar %s: %s\n%s",
                ruta_relativa,
                registro.motivo,
                traceback.format_exc(),
            )
            resultados[foto_id] = registro
            informar_progreso()
            continue

        existente = instancia.almacen.cargar_foto(foto_id)
        if (
            existente is not None
            and existente.estado != "error"
            and existente.tamano == stat.st_size
            and existente.mtime == stat.st_mtime
        ):
            resultados[foto_id] = existente
            informar_progreso()
            continue

        instancia.almacen.borrar_foto(foto_id)
        pendientes.append((ruta, ruta_relativa, stat.st_size, stat.st_mtime))

    def procesar_resultado(
        resultado: tuple[FotoRegistro, dict[int, bytes], str | None],
    ) -> None:
        registro, _, detalle = resultado
        _guardar_resultado(instancia.almacen, resultado)
        resultados[registro.foto_id] = registro
        if detalle is not None:
            logger.error(
                "Error al mapear %s: %s\n%s",
                registro.ruta_relativa,
                registro.motivo,
                detalle,
            )
        informar_progreso()

    if pendientes:
        limitar_hilos_nativos()
        workers = numero_workers(len(pendientes))
        if workers == 1:
            precargar_modelos_mapeo()
            for ruta, ruta_relativa, tamano, mtime in pendientes:
                procesar_resultado(
                    _mapear_foto_worker(str(ruta), ruta_relativa, tamano, mtime)
                )
        else:
            limite_vuelo = workers * 2
            iter_pendientes = iter(pendientes)
            with ProcessPoolExecutor(
                max_workers=workers,
                mp_context=multiprocessing.get_context("spawn"),
                initializer=limitar_hilos_nativos,
            ) as executor:
                futuros = {}
                while len(futuros) < limite_vuelo:
                    try:
                        ruta, ruta_relativa, tamano, mtime = next(iter_pendientes)
                    except StopIteration:
                        break
                    futuro = executor.submit(
                        _mapear_foto_worker,
                        str(ruta),
                        ruta_relativa,
                        tamano,
                        mtime,
                    )
                    futuros[futuro] = (ruta_relativa, tamano, mtime)

                while futuros:
                    completados, _ = wait(futuros, return_when=FIRST_COMPLETED)
                    for futuro in completados:
                        ruta_relativa, tamano, mtime = futuros.pop(futuro)
                        try:
                            resultado = futuro.result()
                        except ErrorModelo:
                            raise
                        except Exception as exc:
                            detalle = traceback.format_exc()
                            resultado = (
                                _error_foto(ruta_relativa, tamano, mtime, exc),
                                {},
                                detalle,
                            )
                        procesar_resultado(resultado)
                        try:
                            ruta, siguiente_relativa, siguiente_tamano, siguiente_mtime = next(
                                iter_pendientes
                            )
                        except StopIteration:
                            continue
                        siguiente = executor.submit(
                            _mapear_foto_worker,
                            str(ruta),
                            siguiente_relativa,
                            siguiente_tamano,
                            siguiente_mtime,
                        )
                        futuros[siguiente] = (
                            siguiente_relativa,
                            siguiente_tamano,
                            siguiente_mtime,
                        )

    instancia.establecer_estado("mapeada")
    return [resultados[crear_foto_id(r.relative_to(instancia.originales).as_posix())] for r in rutas]
