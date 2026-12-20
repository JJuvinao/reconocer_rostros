"""Carga centralizada y errores del motor dlib."""

from types import ModuleType


class ErrorModelo(Exception):
    """Error al cargar o inicializar face_recognition/dlib."""


def _importar_face_recognition() -> ModuleType:
    try:
        import face_recognition
    except ImportError as exc:
        raise ErrorModelo(
            "No se pudo importar face_recognition. Instala el motor y, si el error menciona "
            'pkg_resources, ejecuta: pip install "setuptools<81".'
        ) from exc
    return face_recognition


def precargar_modelos_mapeo() -> None:
    _importar_face_recognition()


def precargar_modelo_codificacion() -> None:
    _importar_face_recognition()


def precargar_modelos() -> None:
    precargar_modelos_mapeo()
    precargar_modelo_codificacion()
