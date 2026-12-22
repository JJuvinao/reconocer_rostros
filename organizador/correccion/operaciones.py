"""Operaciones atómicas de revisión y corrección manual sobre fotos/."""

from dataclasses import asdict
from pathlib import Path
import shutil
import unicodedata

from organizador.correccion.estado import (
    EstadoCorreccion,
    Ubicacion,
    cargar,
    es_carpeta_persona,
    guardar,
)
from organizador.instancia import ErrorInstancia, Instancia
from organizador.salida import _ruta_sin_colision


class ArchivoFaltante(ErrorInstancia):
    """Un archivo esperado en fotos/ fue movido o borrado fuera de la aplicación."""


def _verificar_organizada(inst: Instancia) -> None:
    if inst.estado() != "organizada":
        raise ErrorInstancia("La instancia debe estar en estado 'organizada'.")


def _actualizar_informe(inst: Instancia, estado: EstadoCorreccion) -> None:
    informe = inst.leer_informe()
    if informe is None:
        return
    conteo: dict[str, int] = {}
    for u in estado.ubicaciones.values():
        conteo[u.carpeta] = conteo.get(u.carpeta, 0) + 1
    por_carpeta = {
        k: conteo[k]
        for k in sorted(
            conteo.keys(),
            key=lambda c: (0, int(c.split("_")[1])) if c.startswith("persona_") and c.split("_")[1].isdigit() else (1, c),
        )
    }
    informe["por_carpeta"] = por_carpeta
    informe["total_salida"] = len(estado.ubicaciones)
    informe["carpetas_persona"] = sorted({
        u.carpeta
        for u in estado.ubicaciones.values()
        if es_carpeta_persona(estado, u.carpeta)
    })
    inst.guardar_informe(informe)


def _limpiar_si_vacia(
    inst: Instancia,
    carpeta: str,
    estado: EstadoCorreccion,
) -> None:
    if not (es_carpeta_persona(estado, carpeta) or carpeta == "por_organizar"):
        return
    ruta = inst.fotos_dir / carpeta
    if ruta.is_dir() and not any(ruta.iterdir()):
        ruta.rmdir()


def _ejecutar_movimientos(
    inst: Instancia,
    estado: EstadoCorreccion,
    movimientos: list[tuple[str, str, str | None, int | None, str | None]],
) -> list[dict]:
    """Valida todos los orígenes, mueve archivos atómicamente y devuelve el registro de cambios.

    Cada tupla de `movimientos` es:
    (fid, carpeta_destino, nombre_destino_exacto_o_None, nuevo_rostro, nuevo_origen).
    """
    planes: list[tuple[str, Path, Path, str, str | None, int | None, str | None]] = []
    for fid, dest_carpeta, nombre_exacto, nuevo_rostro, nuevo_origen in movimientos:
        u = estado.ubicaciones.get(fid)
        if u is None:
            raise ErrorInstancia(f"Foto desconocida: {fid}")
        origen = inst.fotos_dir / u.carpeta / u.archivo
        if not origen.is_file():
            raise ArchivoFaltante(
                f"No se encontró el archivo '{u.archivo}' en '{u.carpeta}'."
            )
        dest_dir = inst.fotos_dir / dest_carpeta
        planes.append((fid, origen, dest_dir, dest_carpeta, nombre_exacto, nuevo_rostro, nuevo_origen))

    hechos: list[tuple[Path, Path, Ubicacion, str]] = []
    dirs_creados: list[Path] = []
    cambios: list[dict] = []

    try:
        for fid, origen, dest_dir, dest_carpeta, nombre_exacto, nuevo_rostro, nuevo_origen in planes:
            if not dest_dir.exists():
                dest_dir.mkdir(parents=True, exist_ok=True)
                dirs_creados.append(dest_dir)
            destino = (
                dest_dir / nombre_exacto
                if nombre_exacto is not None and not (dest_dir / nombre_exacto).exists()
                else _ruta_sin_colision(dest_dir, origen.name)
            )
            shutil.move(str(origen), str(destino))
            u_antes = estado.ubicaciones[fid]
            hechos.append((origen, destino, u_antes, dest_carpeta))
            cambios.append({
                "fid": fid,
                "antes": asdict(u_antes),
                "despues_carpeta": dest_carpeta,
                "despues_archivo": destino.name,
            })
    except Exception:
        for origen, destino, _, _ in reversed(hechos):
            if destino.is_file():
                origen.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(destino), str(origen))
        for d in reversed(dirs_creados):
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
        raise

    carpetas_origen: set[str] = set()
    for _, _, u_antes, dest_carpeta in hechos:
        carpetas_origen.add(u_antes.carpeta)
        fid = u_antes.foto_id
        # Actualizar ubicación con el nombre real movido
        cambio = next(c for c in cambios if c["fid"] == fid)
        nuevo_rostro_val = next(
            p[5] for p in planes if p[0] == fid
        )
        nuevo_origen_val = next(
            p[6] for p in planes if p[0] == fid
        )
        estado.ubicaciones[fid] = Ubicacion(
            foto_id=fid,
            carpeta=dest_carpeta,
            archivo=cambio["despues_archivo"],
            rostro=nuevo_rostro_val,
            origen=nuevo_origen_val,
        )

    for c in carpetas_origen:
        _limpiar_si_vacia(inst, c, estado)

    return cambios


def sacar(
    inst: Instancia,
    seleccion: list[tuple[str, int | None]],
) -> EstadoCorreccion:
    """Mueve las fotos seleccionadas a por_organizar recordando su origen y rostro."""
    _verificar_organizada(inst)
    if not seleccion:
        raise ErrorInstancia("No hay fotos seleccionadas para sacar.")
    estado = cargar(inst.datos_dir)

    movimientos = []
    vistas: set[str] = set()
    for fid, rostro in seleccion:
        if fid in vistas:
            continue
        vistas.add(fid)
        u = estado.ubicaciones.get(fid)
        if u is None:
            raise ErrorInstancia(f"Foto desconocida: {fid}")
        if u.carpeta == "por_organizar":
            raise ErrorInstancia(f"La foto '{u.archivo}' ya está en por_organizar.")
        movimientos.append((fid, "por_organizar", None, rostro, u.carpeta))

    sig_antes = estado.siguiente_persona
    dist_antes = [list(p) for p in estado.distintas]
    cambios = _ejecutar_movimientos(inst, estado, movimientos)

    estado.version += 1
    estado.historial.append({
        "tipo": "sacar",
        "siguiente_persona_antes": sig_antes,
        "distintas_antes": dist_antes,
        "cambios": cambios,
    })
    guardar(inst.datos_dir, estado)
    _actualizar_informe(inst, estado)
    return estado


def eliminar_sin_rostro(inst: Instancia, foto_id: str) -> EstadoCorreccion:
    """Retira de la salida una foto sin rostro y conserva una copia para deshacer."""
    _verificar_organizada(inst)
    estado = cargar(inst.datos_dir)
    ubicacion = estado.ubicaciones.get(foto_id)
    if ubicacion is None or ubicacion.carpeta != "sin_rostro":
        raise ErrorInstancia("La foto no pertenece a la carpeta sin_rostro.")

    carpeta_sin_rostro = inst.fotos_dir / "sin_rostro"
    origen = carpeta_sin_rostro / ubicacion.archivo
    if (
        carpeta_sin_rostro.is_symlink()
        or origen.is_symlink()
        or origen.resolve().parent != carpeta_sin_rostro.resolve()
        or not origen.is_file()
    ):
        raise ArchivoFaltante(
            f"No se encontró el archivo '{ubicacion.archivo}' en 'sin_rostro'."
        )

    papelera = inst.datos_dir / "papelera_sin_rostro"
    papelera.mkdir(parents=True, exist_ok=True)
    archivo_papelera = _ruta_sin_colision(papelera, f"{foto_id}_{origen.name}")
    shutil.move(str(origen), str(archivo_papelera))

    estado.ubicaciones.pop(foto_id)
    estado.version += 1
    estado.historial.append({
        "tipo": "eliminar_sin_rostro",
        "siguiente_persona_antes": estado.siguiente_persona,
        "distintas_antes": [list(par) for par in estado.distintas],
        "foto_id": foto_id,
        "ubicacion_antes": asdict(ubicacion),
        "archivo_papelera": archivo_papelera.name,
        "cambios": [],
    })
    try:
        guardar(inst.datos_dir, estado)
    except Exception:
        estado.ubicaciones[foto_id] = ubicacion
        estado.version -= 1
        estado.historial.pop()
        shutil.move(str(archivo_papelera), str(origen))
        raise
    _actualizar_informe(inst, estado)
    return estado


def renombrar_persona(
    inst: Instancia,
    carpeta: str,
    nuevo_nombre: str,
) -> EstadoCorreccion:
    """Renombra una carpeta de persona sin perder su identidad en la corrección."""
    _verificar_organizada(inst)
    estado = cargar(inst.datos_dir)
    nuevo_nombre = unicodedata.normalize("NFC", nuevo_nombre).strip()
    if (
        not nuevo_nombre
        or len(nuevo_nombre) > 80
        or nuevo_nombre in {".", ".."}
        or "/" in nuevo_nombre
        or "\\" in nuevo_nombre
        or any(unicodedata.category(caracter) == "Cc" for caracter in nuevo_nombre)
    ):
        raise ErrorInstancia("El nombre debe ser una carpeta válida de hasta 80 caracteres.")
    if not es_carpeta_persona(estado, carpeta):
        raise ErrorInstancia("Solo se pueden renombrar carpetas de personas.")
    if nuevo_nombre == carpeta:
        raise ErrorInstancia("El nombre nuevo debe ser diferente al actual.")
    reservado = {
        "sin_rostro",
        "revisar",
        "por_organizar",
        "grupos_sin_coincidencia",
        "errores",
        "papelera_sin_rostro",
    }
    if nuevo_nombre.casefold() in reservado:
        raise ErrorInstancia("Ese nombre está reservado por el organizador.")
    if any(
        u.carpeta.casefold() == nuevo_nombre.casefold()
        for u in estado.ubicaciones.values()
        if u.carpeta != carpeta
    ):
        raise ErrorInstancia("Ya existe otra carpeta con ese nombre.")

    raiz_fotos = inst.fotos_dir.resolve()
    origen = inst.fotos_dir / carpeta
    destino = inst.fotos_dir / nuevo_nombre
    if (
        inst.fotos_dir.is_symlink()
        or origen.is_symlink()
        or origen.resolve().parent != raiz_fotos
        or not origen.is_dir()
    ):
        raise ArchivoFaltante(f"No se encontró la carpeta '{carpeta}'.")
    if destino.exists() or destino.is_symlink():
        raise ErrorInstancia("Ya existe un archivo o carpeta con ese nombre.")

    distintas_antes = [list(par) for par in estado.distintas]
    origen.rename(destino)
    for ubicacion in estado.ubicaciones.values():
        if ubicacion.carpeta == carpeta:
            ubicacion.carpeta = nuevo_nombre
    estado.carpetas_persona.discard(carpeta)
    estado.carpetas_persona.add(nuevo_nombre)
    estado.distintas = [
        tuple(sorted(nuevo_nombre if nombre == carpeta else nombre for nombre in par))
        for par in estado.distintas
    ]
    estado.version += 1
    estado.historial.append({
        "tipo": "renombrar_persona",
        "siguiente_persona_antes": estado.siguiente_persona,
        "distintas_antes": distintas_antes,
        "origen": carpeta,
        "destino": nuevo_nombre,
        "cambios": [],
    })
    try:
        guardar(inst.datos_dir, estado)
    except Exception:
        estado.version -= 1
        estado.historial.pop()
        for ubicacion in estado.ubicaciones.values():
            if ubicacion.carpeta == nuevo_nombre:
                ubicacion.carpeta = carpeta
        estado.carpetas_persona.discard(nuevo_nombre)
        estado.carpetas_persona.add(carpeta)
        estado.distintas = [(par[0], par[1]) for par in distintas_antes]
        destino.rename(origen)
        raise
    _actualizar_informe(inst, estado)
    return estado


def reubicar(
    inst: Instancia,
    destinos: dict[str, str | None],
) -> EstadoCorreccion:
    """Reubica fotos desde por_organizar a una carpeta existente o a una persona nueva (None)."""
    _verificar_organizada(inst)
    if not destinos:
        raise ErrorInstancia("No hay destinos indicados para reubicar.")
    estado = cargar(inst.datos_dir)
    sig_antes = estado.siguiente_persona
    dist_antes = [list(p) for p in estado.distintas]

    carpetas_existentes = {u.carpeta for u in estado.ubicaciones.values()}
    movimientos = []
    for fid, destino in destinos.items():
        u = estado.ubicaciones.get(fid)
        if u is None:
            raise ErrorInstancia(f"Foto desconocida: {fid}")
        if destino is None:
            carpeta_dest = f"persona_{estado.siguiente_persona}"
            estado.siguiente_persona += 1
        else:
            if destino not in carpetas_existentes and not destino.startswith("persona_"):
                raise ErrorInstancia(f"Carpeta de destino inválida: {destino}")
            carpeta_dest = destino
        movimientos.append((fid, carpeta_dest, None, u.rostro, None))

    try:
        cambios = _ejecutar_movimientos(inst, estado, movimientos)
    except Exception:
        estado.siguiente_persona = sig_antes
        raise

    estado.version += 1
    estado.historial.append({
        "tipo": "reubicar",
        "siguiente_persona_antes": sig_antes,
        "distintas_antes": dist_antes,
        "cambios": cambios,
    })
    guardar(inst.datos_dir, estado)
    _actualizar_informe(inst, estado)
    return estado


def juntar(inst: Instancia, a: str, b: str) -> EstadoCorreccion:
    """Junta dos carpetas pasando las fotos de la menor a la de más fotos."""
    _verificar_organizada(inst)
    if a == b:
        raise ErrorInstancia("No se puede juntar una carpeta consigo misma.")
    estado = cargar(inst.datos_dir)

    fotos_a = [u for u in estado.ubicaciones.values() if u.carpeta == a]
    fotos_b = [u for u in estado.ubicaciones.values() if u.carpeta == b]
    if not fotos_a or not fotos_b:
        raise ErrorInstancia("Ambas carpetas deben existir y tener al menos una foto.")

    if len(fotos_a) >= len(fotos_b):
        destino, origen_carpeta, a_mover = a, b, fotos_b
    else:
        destino, origen_carpeta, a_mover = b, a, fotos_a

    sig_antes = estado.siguiente_persona
    dist_antes = [list(p) for p in estado.distintas]
    movimientos = [
        (u.foto_id, destino, None, u.rostro, u.origen)
        for u in sorted(a_mover, key=lambda x: x.foto_id)
    ]
    cambios = _ejecutar_movimientos(inst, estado, movimientos)

    estado.version += 1
    estado.historial.append({
        "tipo": "juntar",
        "origen": origen_carpeta,
        "destino": destino,
        "siguiente_persona_antes": sig_antes,
        "distintas_antes": dist_antes,
        "cambios": cambios,
    })
    guardar(inst.datos_dir, estado)
    _actualizar_informe(inst, estado)
    return estado


def marcar_distintas(inst: Instancia, a: str, b: str) -> EstadoCorreccion:
    """Marca un par de carpetas como personas distintas para no volver a sugerirlo."""
    _verificar_organizada(inst)
    if a == b:
        raise ErrorInstancia("Las carpetas deben ser distintas.")
    estado = cargar(inst.datos_dir)
    sig_antes = estado.siguiente_persona
    dist_antes = [list(p) for p in estado.distintas]

    par = tuple(sorted((a, b)))
    if par not in estado.distintas:
        estado.distintas.append(par)

    estado.version += 1
    estado.historial.append({
        "tipo": "marcar_distintas",
        "siguiente_persona_antes": sig_antes,
        "distintas_antes": dist_antes,
        "cambios": [],
    })
    guardar(inst.datos_dir, estado)
    return estado


def deshacer(inst: Instancia) -> EstadoCorreccion:
    """Revierte la última operación registrada en el historial."""
    _verificar_organizada(inst)
    estado = cargar(inst.datos_dir)
    if not estado.historial:
        raise ErrorInstancia("No hay operaciones para deshacer.")

    entrada = estado.historial.pop()
    cambios = entrada.get("cambios", [])
    if entrada.get("tipo") == "eliminar_sin_rostro":
        foto_id = entrada["foto_id"]
        ubicacion = Ubicacion(**entrada["ubicacion_antes"])
        papelera = inst.datos_dir / "papelera_sin_rostro"
        archivo_papelera = papelera / entrada["archivo_papelera"]
        if (
            archivo_papelera.is_symlink()
            or archivo_papelera.resolve().parent != papelera.resolve()
            or not archivo_papelera.is_file()
        ):
            raise ArchivoFaltante("No se encontró la copia temporal para deshacer.")
        carpeta_sin_rostro = inst.fotos_dir / "sin_rostro"
        if inst.fotos_dir.is_symlink() or carpeta_sin_rostro.is_symlink():
            raise ErrorInstancia("La carpeta sin_rostro no es segura para restaurar.")
        carpeta_sin_rostro.mkdir(parents=True, exist_ok=True)
        destino = _ruta_sin_colision(carpeta_sin_rostro, ubicacion.archivo)
        shutil.move(str(archivo_papelera), str(destino))
        ubicacion.archivo = destino.name
        estado.ubicaciones[foto_id] = ubicacion
    elif entrada.get("tipo") == "renombrar_persona":
        origen_nombre = entrada["origen"]
        destino_nombre = entrada["destino"]
        carpeta_actual = inst.fotos_dir / destino_nombre
        carpeta_anterior = inst.fotos_dir / origen_nombre
        if (
            inst.fotos_dir.is_symlink()
            or carpeta_actual.is_symlink()
            or not carpeta_actual.is_dir()
            or carpeta_anterior.exists()
            or carpeta_anterior.is_symlink()
        ):
            raise ArchivoFaltante("No se puede restaurar el nombre anterior de la carpeta.")
        carpeta_actual.rename(carpeta_anterior)
        for ubicacion in estado.ubicaciones.values():
            if ubicacion.carpeta == destino_nombre:
                ubicacion.carpeta = origen_nombre
        estado.carpetas_persona.discard(destino_nombre)
        estado.carpetas_persona.add(origen_nombre)
    elif cambios:
        movimientos = [
            (
                c["fid"],
                c["antes"]["carpeta"],
                c["antes"]["archivo"],
                c["antes"]["rostro"],
                c["antes"]["origen"],
            )
            for c in reversed(cambios)
        ]
        _ejecutar_movimientos(inst, estado, movimientos)

    estado.siguiente_persona = int(entrada["siguiente_persona_antes"])
    estado.distintas = [(p[0], p[1]) for p in entrada["distintas_antes"]]
    estado.version += 1
    guardar(inst.datos_dir, estado)
    _actualizar_informe(inst, estado)
    return estado
