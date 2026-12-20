"""Almacenamiento persistente en _datos/ usando JSON, .npy y miniaturas JPEG."""

from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
from PIL import Image

from organizador.modelos_datos import FotoRegistro, RostroId, RostroRegistro


def crear_foto_id(ruta_relativa: str) -> str:
    """Genera un identificador SHA-1 hexadecimal a partir de la ruta relativa."""
    normalizada = ruta_relativa.replace("\\", "/")
    return hashlib.sha1(normalizada.encode("utf-8")).hexdigest()


class Almacen:
    """Gestiona los archivos temporales de una instancia dentro de _datos/."""

    def __init__(self, datos_dir: Path):
        self.datos_dir = Path(datos_dir)
        self.fotos_dir = self.datos_dir / "fotos"
        self.huellas_dir = self.datos_dir / "huellas"
        self.miniaturas_dir = self.datos_dir / "miniaturas"

    def _asegurar_directorios(self) -> None:
        self.fotos_dir.mkdir(parents=True, exist_ok=True)
        self.huellas_dir.mkdir(parents=True, exist_ok=True)
        self.miniaturas_dir.mkdir(parents=True, exist_ok=True)

    def guardar_foto(self, registro: FotoRegistro) -> None:
        self._asegurar_directorios()
        ruta = self.fotos_dir / f"{registro.foto_id}.json"
        ruta.write_text(
            json.dumps(asdict(registro), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def cargar_foto(self, foto_id: str) -> FotoRegistro | None:
        ruta = self.fotos_dir / f"{foto_id}.json"
        if not ruta.exists():
            return None
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        rostros = [
            RostroRegistro(
                indice=int(r["indice"]),
                caja=(int(r["caja"][0]), int(r["caja"][1]), int(r["caja"][2]), int(r["caja"][3])),
                puntos=[(float(p[0]), float(p[1])) for p in r["puntos"]]
                if r["puntos"] is not None
                else None,
                estado=r["estado"],
                motivo=r["motivo"],
                aviso=r.get("aviso"),
            )
            for r in datos["rostros"]
        ]
        return FotoRegistro(
            foto_id=datos["foto_id"],
            ruta_relativa=datos["ruta_relativa"],
            estado=datos["estado"],
            motivo=datos["motivo"],
            rostros=rostros,
            huellas_calculadas=bool(datos.get("huellas_calculadas", False)),
            tamano=datos.get("tamano"),
            mtime=datos.get("mtime"),
        )

    def listar_fotos(self) -> list[FotoRegistro]:
        if not self.fotos_dir.exists():
            return []
        registros: list[FotoRegistro] = []
        for ruta in sorted(self.fotos_dir.glob("*.json")):
            reg = self.cargar_foto(ruta.stem)
            if reg is not None:
                registros.append(reg)
        return registros

    def guardar_huella(self, rostro: RostroId, vector: np.ndarray) -> None:
        self._asegurar_directorios()
        foto_id, indice = rostro
        ruta = self.huellas_dir / f"{foto_id}_{indice}.npy"
        np.save(ruta, np.asarray(vector, dtype=np.float32))

    def cargar_huella(self, rostro: RostroId) -> np.ndarray:
        foto_id, indice = rostro
        ruta = self.huellas_dir / f"{foto_id}_{indice}.npy"
        return np.load(ruta, allow_pickle=False)

    def tiene_huella(self, rostro: RostroId) -> bool:
        foto_id, indice = rostro
        return (self.huellas_dir / f"{foto_id}_{indice}.npy").exists()

    def guardar_miniatura(self, rostro: RostroId, imagen: Image.Image) -> Path:
        self._asegurar_directorios()
        foto_id, indice = rostro
        ruta = self.miniaturas_dir / f"{foto_id}_{indice}.jpg"
        imagen.convert("RGB").save(ruta, format="JPEG")
        return ruta

    def guardar_miniatura_bytes(self, rostro: RostroId, contenido: bytes) -> Path:
        self._asegurar_directorios()
        foto_id, indice = rostro
        ruta = self.miniaturas_dir / f"{foto_id}_{indice}.jpg"
        ruta.write_bytes(contenido)
        return ruta

    def ruta_miniatura(self, rostro: RostroId) -> Path:
        foto_id, indice = rostro
        return self.miniaturas_dir / f"{foto_id}_{indice}.jpg"

    def borrar_foto(self, foto_id: str) -> None:
        for directorio, patron in (
            (self.fotos_dir, f"{foto_id}.json"),
            (self.huellas_dir, f"{foto_id}_*.npy"),
            (self.miniaturas_dir, f"{foto_id}_*.jpg"),
        ):
            for ruta in directorio.glob(patron):
                if ruta.is_file():
                    ruta.unlink()

    def borrar_todo(self) -> None:
        if self.datos_dir.exists():
            shutil.rmtree(self.datos_dir)
