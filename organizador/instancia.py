"""Gestión del ciclo de vida de una instancia de organización."""

import json
import logging
from pathlib import Path
import shutil
from typing import Literal

from organizador.almacen import Almacen

EstadoRuta = Literal[
    "ok",
    "con_contenido",
    "instancia_existente",
    "datos_ajenos",
    "dentro_de_originales",
]
EstadoInstancia = Literal["creada", "mapeada", "codificada", "comparada", "organizada", "terminada"]

_MARCADOR = ".organizador"
_ARCHIVO_META = "instancia.json"


class ErrorInstancia(Exception):
    """Error base para operaciones inválidas sobre una instancia."""


class RutaConContenido(ErrorInstancia):
    """La carpeta de destino ya tiene contenido previo."""


class RutaInvalida(ErrorInstancia):
    """La ruta de destino no es válida para crear una instancia."""


def validar_ruta(originales: Path, ruta: Path) -> EstadoRuta:
    """Valida si `ruta` puede alojar una nueva instancia respecto a `originales`."""
    orig_res = Path(originales).resolve()
    ruta_res = Path(ruta).resolve()

    if ruta_res == orig_res or orig_res in ruta_res.parents:
        return "dentro_de_originales"

    datos_dir = ruta_res / "_datos"
    if datos_dir.exists():
        if (datos_dir / _MARCADOR).exists() and (ruta_res / _ARCHIVO_META).exists():
            return "instancia_existente"
        return "datos_ajenos"

    if ruta_res.exists() and any(ruta_res.iterdir()):
        return "con_contenido"

    return "ok"


class Instancia:
    """Representa un trabajo de organización con rutas a originales, fotos/ y _datos/."""

    def __init__(self, originales: Path, ruta: Path):
        self.originales = Path(originales).resolve()
        self.ruta = Path(ruta).resolve()
        self.fotos_dir = self.ruta / "fotos"
        self.datos_dir = self.ruta / "_datos"
        self.almacen = Almacen(self.datos_dir)

    @property
    def _meta_path(self) -> Path:
        return self.ruta / _ARCHIVO_META

    @classmethod
    def crear(
        cls,
        originales: Path,
        ruta: Path,
        continuar_con_contenido: bool = False,
    ) -> "Instancia":
        estado_ruta = validar_ruta(originales, ruta)
        if estado_ruta == "dentro_de_originales":
            raise RutaInvalida("La ruta de la instancia no puede estar dentro de originales.")
        if estado_ruta == "datos_ajenos":
            raise RutaInvalida("La carpeta ya contiene un directorio _datos/ ajeno al organizador.")
        if estado_ruta == "instancia_existente":
            raise RutaInvalida("Ya existe una instancia en esa ruta; ábrela en lugar de crearla.")
        if estado_ruta == "con_contenido" and not continuar_con_contenido:
            raise RutaConContenido("La carpeta de destino ya contiene archivos.")

        inst = cls(originales, ruta)
        inst.ruta.mkdir(parents=True, exist_ok=True)
        inst.fotos_dir.mkdir(parents=True, exist_ok=True)
        inst.datos_dir.mkdir(parents=True, exist_ok=True)
        (inst.datos_dir / _MARCADOR).write_text("organizador_fotos\n", encoding="utf-8")
        inst._escribir_meta("creada", reiniciar=True)
        return inst

    @classmethod
    def abrir(cls, ruta: Path) -> "Instancia":
        ruta_res = Path(ruta).resolve()
        meta_path = ruta_res / _ARCHIVO_META
        if not meta_path.exists():
            raise RutaInvalida("No existe instancia.json en la ruta indicada.")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        inst = cls(Path(meta["originales"]), ruta_res)
        if meta.get("estado") != "terminada" and not (inst.datos_dir / _MARCADOR).exists():
            raise RutaInvalida("Falta el marcador _datos/.organizador en la instancia.")
        return inst

    def _leer_meta(self) -> dict:
        return json.loads(self._meta_path.read_text(encoding="utf-8"))

    def _escribir_meta(self, estado: EstadoInstancia, reiniciar: bool = False) -> None:
        datos: dict = {}
        if not reiniciar and self._meta_path.exists():
            try:
                datos = json.loads(self._meta_path.read_text(encoding="utf-8"))
            except Exception:
                datos = {}
        datos["originales"] = str(self.originales)
        datos["estado"] = estado
        self._meta_path.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def guardar_informe(self, informe: dict) -> None:
        datos = self._leer_meta() if self._meta_path.exists() else {
            "originales": str(self.originales),
            "estado": "creada",
        }
        datos["informe"] = informe
        self._meta_path.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def leer_informe(self) -> dict | None:
        if not self._meta_path.exists():
            return None
        return self._leer_meta().get("informe")

    def modelo_huellas(self) -> str | None:
        if not self._meta_path.exists():
            return None
        return self._leer_meta().get("modelo_huellas")

    def guardar_modelo_huellas(self, modelo: str) -> None:
        datos = self._leer_meta() if self._meta_path.exists() else {
            "originales": str(self.originales),
            "estado": "creada",
        }
        datos["modelo_huellas"] = modelo
        self._meta_path.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def estado(self) -> EstadoInstancia:
        return self._leer_meta()["estado"]

    def establecer_estado(self, nuevo_estado: EstadoInstancia) -> None:
        self._escribir_meta(nuevo_estado)

    def datos_disponibles(self) -> bool:
        return (self.datos_dir / _MARCADOR).exists()

    def reiniciar_mapeo(self) -> None:
        if self.estado() in ("organizada", "terminada"):
            raise ErrorInstancia("No se puede reiniciar el mapeo de una instancia organizada o terminada.")
        self.datos_dir.mkdir(parents=True, exist_ok=True)
        (self.datos_dir / _MARCADOR).write_text("organizador_fotos\n", encoding="utf-8")
        for directorio in (self.almacen.fotos_dir, self.almacen.huellas_dir, self.almacen.miniaturas_dir):
            if directorio.exists():
                shutil.rmtree(directorio)
        datos = self._leer_meta()
        datos.pop("modelo_huellas", None)
        datos.pop("informe", None)
        self._meta_path.write_text(
            json.dumps(datos, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self._escribir_meta("creada")

    def registrador(self) -> logging.Logger:
        self.datos_dir.mkdir(parents=True, exist_ok=True)
        logger = logging.getLogger(f"organizador.{self.ruta}")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        ruta_log = (self.datos_dir / "organizador.log").resolve()
        if not any(
            isinstance(handler, logging.FileHandler)
            and Path(handler.baseFilename).resolve() == ruta_log
            for handler in logger.handlers
        ):
            handler = logging.FileHandler(ruta_log, encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            logger.addHandler(handler)
        return logger

    def terminar(self, confirmado: bool) -> None:
        if not confirmado:
            raise ErrorInstancia("Se requiere confirmación para terminar la instancia.")
        if self.estado() != "organizada":
            raise ErrorInstancia("No se puede terminar una instancia cuya copia no está completa.")
        if self.datos_dir.exists():
            if not self.datos_disponibles():
                raise ErrorInstancia(
                    "Falta el marcador de seguridad en _datos/; no se borrará la carpeta por seguridad."
                )
            self.almacen.borrar_todo()
        self._escribir_meta("terminada")
