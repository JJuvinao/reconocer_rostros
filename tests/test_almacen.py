import numpy as np
from PIL import Image

import config
from organizador.almacen import Almacen, crear_foto_id
from organizador.modelos_datos import FotoRegistro, RostroRegistro


def test_tres_rostros_tres_huellas(tmp_path):
    almacen = Almacen(tmp_path / "_datos")
    v0 = np.full((config.DIM_HUELLA,), 0.1, dtype=np.float32)
    v1 = np.full((config.DIM_HUELLA,), 0.2, dtype=np.float32)
    v2 = np.full((config.DIM_HUELLA,), 0.3, dtype=np.float32)

    foto_id = crear_foto_id("grupo.jpg")
    almacen.guardar_huella((foto_id, 0), v0)
    almacen.guardar_huella((foto_id, 1), v1)
    almacen.guardar_huella((foto_id, 2), v2)

    assert np.allclose(almacen.cargar_huella((foto_id, 0)), v0)
    assert np.allclose(almacen.cargar_huella((foto_id, 1)), v1)
    assert np.allclose(almacen.cargar_huella((foto_id, 2)), v2)


def test_igual_nombre_distinta_carpeta(tmp_path):
    almacen = Almacen(tmp_path / "_datos")
    id_a = crear_foto_id("a/x.jpg")
    id_b = crear_foto_id("b/x.jpg")
    assert id_a != id_b

    reg_a = FotoRegistro(foto_id=id_a, ruta_relativa="a/x.jpg", estado="sin_rostro", motivo=None, rostros=[])
    reg_b = FotoRegistro(foto_id=id_b, ruta_relativa="b/x.jpg", estado="sin_rostro", motivo=None, rostros=[])
    almacen.guardar_foto(reg_a)
    almacen.guardar_foto(reg_b)

    assert almacen.cargar_foto(id_a).ruta_relativa == "a/x.jpg"
    assert almacen.cargar_foto(id_b).ruta_relativa == "b/x.jpg"
    assert len(almacen.listar_fotos()) == 2


def test_guardar_y_cargar_registro(tmp_path):
    almacen = Almacen(tmp_path / "_datos")
    foto_id = crear_foto_id("sub/foto.jpg")
    registro = FotoRegistro(
        foto_id=foto_id,
        ruta_relativa="sub/foto.jpg",
        estado="con_fallos",
        motivo=None,
        rostros=[
            RostroRegistro(
                indice=0,
                caja=(10, 20, 80, 80),
                puntos=[(12.5, 25.0), (45.0, 26.5)],
                estado="mapeado",
                motivo=None,
            ),
            RostroRegistro(
                indice=1,
                caja=(100, 30, 40, 40),
                puntos=None,
                estado="fallido",
                motivo="muy_pequeno",
            ),
        ],
    )
    almacen.guardar_foto(registro)
    cargado = almacen.cargar_foto(foto_id)
    assert cargado == registro

    ruta_min = almacen.guardar_miniatura((foto_id, 0), Image.new("RGB", (64, 64)))
    assert ruta_min.exists()


def test_borrar_todo_solo_datos(tmp_path):
    datos_dir = tmp_path / "_datos"
    almacen = Almacen(datos_dir)
    almacen.guardar_foto(FotoRegistro(foto_id=crear_foto_id("a.jpg"), ruta_relativa="a.jpg", estado="sin_rostro", motivo=None, rostros=[]))

    externo = tmp_path / "fotos" / "importante.jpg"
    externo.parent.mkdir(parents=True)
    externo.write_bytes(b"original")

    almacen.borrar_todo()
    assert not datos_dir.exists()
    assert externo.exists()
    assert externo.read_bytes() == b"original"


def test_cargar_registro_antiguo_sin_aviso(tmp_path):
    import json

    almacen = Almacen(tmp_path / "_datos")
    almacen._asegurar_directorios()
    fid = crear_foto_id("vieja.jpg")
    (almacen.fotos_dir / f"{fid}.json").write_text(
        json.dumps({
            "foto_id": fid,
            "ruta_relativa": "vieja.jpg",
            "estado": "mapeada",
            "motivo": None,
            "rostros": [
                {
                    "indice": 0,
                    "caja": [1, 2, 80, 80],
                    "puntos": [[10.0, 10.0]],
                    "estado": "mapeado",
                    "motivo": None,
                }
            ],
        }),
        encoding="utf-8",
    )
    reg = almacen.cargar_foto(fid)
    assert reg is not None
    assert reg.rostros[0].aviso is None
