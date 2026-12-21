from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context


def codificar_foto(ruta_foto):
    import face_recognition

    imagen = face_recognition.load_image_file(str(ruta_foto))
    ubicaciones = face_recognition.face_locations(imagen)
    codigos = face_recognition.face_encodings(
        imagen,
        ubicaciones,
        num_jitters=3,
        model="large",
    )

    return [
        {
            "ubicacion": list(ubicacion),
            "codigo": codigo.tolist() if hasattr(codigo, "tolist") else list(codigo),
        }
        for ubicacion, codigo in zip(ubicaciones, codigos)
    ]


def codificar_fotos_en_paralelo(rutas_fotos, max_workers=2):
    if max_workers < 1:
        raise ValueError("max_workers debe ser al menos 1")
    if not rutas_fotos:
        return

    with ProcessPoolExecutor(
        max_workers=min(max_workers, len(rutas_fotos)),
        mp_context=get_context("spawn"),
        initializer=_limitar_hilos_nativos,
    ) as executor:
        yield from executor.map(codificar_foto, rutas_fotos)


def _limitar_hilos_nativos():
    import os

    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"
