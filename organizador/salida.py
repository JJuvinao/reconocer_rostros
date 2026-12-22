"""Copia de fotos organizadas a carpetas de salida y verificación de totales."""

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import shutil

from organizador.comparacion.personas import ResultadoComparacion
from organizador.correccion.estado import EstadoCorreccion, Ubicacion, guardar as guardar_ubicaciones
from organizador.instancia import ErrorInstancia, Instancia


@dataclass
class Informe:
    total_entrada: int
    total_salida: int
    por_carpeta: dict[str, int]


def _ruta_sin_colision(carpeta: Path, nombre_archivo: str) -> Path:
    destino = carpeta / nombre_archivo
    if not destino.exists():
        return destino
    stem = Path(nombre_archivo).stem
    suffix = Path(nombre_archivo).suffix
    n = 2
    while True:
        candidato = carpeta / f"{stem}_{n}{suffix}"
        if not candidato.exists():
            return candidato
        n += 1


def _limpiar_copias_previas(instancia: Instancia, copias_path: Path) -> None:
    if not copias_path.exists():
        return
    try:
        rutas = json.loads(copias_path.read_text(encoding="utf-8"))
    except Exception:
        rutas = []
    fotos_root = instancia.fotos_dir.resolve()
    for ruta_str in rutas:
        destino = Path(ruta_str).resolve()
        if fotos_root in destino.parents and destino.is_file():
            destino.unlink()
    copias_path.unlink(missing_ok=True)


def _guardar_copias(copias_path: Path, rutas: list[str]) -> None:
    copias_path.parent.mkdir(parents=True, exist_ok=True)
    copias_path.write_text(
        json.dumps(rutas, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def organizar_salida(instancia: Instancia, resultado: ResultadoComparacion) -> Informe:
    """Copia cada foto a su única carpeta destino sin sobrescribir y verifica totales."""
    if instancia.estado() in ("organizada", "terminada"):
        raise ErrorInstancia("La instancia ya fue organizada o terminada.")

    registros = instancia.almacen.listar_fotos()
    mapa_registros = {r.foto_id: r for r in registros}
    total_entrada = len(registros)

    asignaciones: list[tuple[str, list[str]]] = [
        (f"persona_{pid}", fids)
        for pid, fids in sorted(resultado.por_persona.items())
    ]
    asignaciones.extend([
        ("grupos_sin_coincidencia", resultado.grupos_sin_coincidencia),
        ("sin_rostro", resultado.sin_rostro),
        ("revisar", resultado.revisar),
        ("errores", resultado.errores),
    ])

    total_asignadas = sum(len(fids) for _, fids in asignaciones)
    if total_asignadas != total_entrada:
        raise ValueError(
            f"Totales de comparación no cuadran: entrada={total_entrada}, asignadas={total_asignadas}"
        )

    copias_path = instancia.datos_dir / "copias.json"
    _limpiar_copias_previas(instancia, copias_path)

    por_carpeta: dict[str, int] = {}
    total_salida = 0
    registradas: list[str] = []
    ubicaciones: dict[str, Ubicacion] = {}

    try:
        for nombre_carpeta, foto_ids in asignaciones:
            if not foto_ids:
                continue
            dest_dir = instancia.fotos_dir / nombre_carpeta
            dest_dir.mkdir(parents=True, exist_ok=True)
            copiadas = 0
            for fid in foto_ids:
                reg = mapa_registros.get(fid)
                if reg is None:
                    raise ValueError(f"Registro no encontrado para foto_id={fid}")
                origen = instancia.originales / reg.ruta_relativa
                destino = _ruta_sin_colision(dest_dir, origen.name)
                shutil.copy2(origen, destino)
                registradas.append(str(destino))
                ubicaciones[fid] = Ubicacion(
                    foto_id=fid,
                    carpeta=nombre_carpeta,
                    archivo=destino.name,
                    rostro=resultado.rostro_por_foto.get(fid),
                    origen=None,
                )
                copiadas += 1
                total_salida += 1
                if total_salida % 50 == 0:
                    _guardar_copias(copias_path, registradas)
            por_carpeta[nombre_carpeta] = copiadas
    finally:
        if registradas:
            _guardar_copias(copias_path, registradas)

    if total_entrada != total_salida:
        raise RuntimeError(
            f"Totales no cuadran tras copiar: entrada={total_entrada}, salida={total_salida}"
        )

    siguiente_persona = max(resultado.por_persona.keys(), default=0) + 1
    guardar_ubicaciones(
        instancia.datos_dir,
        EstadoCorreccion(
            version=0,
            siguiente_persona=siguiente_persona,
            ubicaciones=ubicaciones,
            distintas=[],
            historial=[],
        ),
    )

    instancia.establecer_estado("organizada")
    informe = Informe(
        total_entrada=total_entrada,
        total_salida=total_salida,
        por_carpeta=por_carpeta,
    )
    datos_informe = asdict(informe)
    datos_informe["carpetas_persona"] = [
        nombre
        for nombre, foto_ids in asignaciones
        if nombre.startswith("persona_") and foto_ids
    ]
    instancia.guardar_informe(datos_informe)
    return informe
