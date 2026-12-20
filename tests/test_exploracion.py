import os
from pathlib import Path
import pytest

from organizador.exploracion import ErrorExploracion, crear_carpeta, listar_carpeta


def test_lista_solo_directorios(tmp_path):
    (tmp_path / "carpeta_a").mkdir()
    (tmp_path / "archivo.txt").write_text("hola")
    res = listar_carpeta(str(tmp_path))
    assert [c["nombre"] for c in res["carpetas"]] == ["carpeta_a"]


def test_omite_carpetas_ocultas(tmp_path):
    (tmp_path / ".oculta").mkdir()
    (tmp_path / "visible").mkdir()
    res = listar_carpeta(str(tmp_path))
    assert [c["nombre"] for c in res["carpetas"]] == ["visible"]


def test_orden_sin_distinguir_mayusculas(tmp_path):
    (tmp_path / "zeta").mkdir()
    (tmp_path / "Alfa").mkdir()
    (tmp_path / "beta").mkdir()
    res = listar_carpeta(str(tmp_path))
    assert [c["nombre"] for c in res["carpetas"]] == ["Alfa", "beta", "zeta"]


def test_ruta_vacia_usa_carpeta_personal():
    res1 = listar_carpeta(None)
    res2 = listar_carpeta("")
    home = str(Path.home().resolve())
    assert res1["ruta"] == home
    assert res2["ruta"] == home


def test_ruta_inexistente_404(tmp_path):
    with pytest.raises(ErrorExploracion) as exc:
        listar_carpeta(str(tmp_path / "no_existe"))
    assert exc.value.codigo == 404


def test_ruta_es_archivo_400(tmp_path):
    archivo = tmp_path / "f.txt"
    archivo.write_text("x")
    with pytest.raises(ErrorExploracion) as exc:
        listar_carpeta(str(archivo))
    assert exc.value.codigo == 400


def test_sin_permiso_403(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("No aplica como administrador")
    bloqueada = tmp_path / "bloqueada"
    bloqueada.mkdir()
    bloqueada.chmod(0o000)
    try:
        with pytest.raises(ErrorExploracion) as exc:
            listar_carpeta(str(bloqueada))
        assert exc.value.codigo == 403
    finally:
        bloqueada.chmod(0o755)


def test_padre_de_la_raiz_es_none():
    raiz = Path("/").resolve()
    res = listar_carpeta(str(raiz))
    assert res["padre"] is None


def test_cuenta_fotos_directas_con_extension_en_mayusculas(tmp_path):
    (tmp_path / "a.JPG").write_bytes(b"1")
    (tmp_path / "b.png").write_bytes(b"2")
    (tmp_path / "nota.txt").write_text("3")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "c.jpg").write_bytes(b"4")

    res = listar_carpeta(str(tmp_path))
    assert res["fotos_directas"] == 2


def test_marca_es_instancia(tmp_path):
    assert listar_carpeta(str(tmp_path))["es_instancia"] is False
    (tmp_path / "instancia.json").write_text('{"estado": "creada"}')
    assert listar_carpeta(str(tmp_path))["es_instancia"] is True


def test_crear_carpeta_ok(tmp_path):
    creada = crear_carpeta(str(tmp_path), "Vacaciones 2026_1-A")
    assert Path(creada).is_dir()
    assert Path(creada).name == "Vacaciones 2026_1-A"


@pytest.mark.parametrize("nombre", ["", "..", ".", "a/b", "a\\b", "a" * 101, "mal*nombre"])
def test_crear_carpeta_nombre_invalido_400(tmp_path, nombre):
    with pytest.raises(ErrorExploracion) as exc:
        crear_carpeta(str(tmp_path), nombre)
    assert exc.value.codigo == 400


def test_crear_carpeta_existente_409(tmp_path):
    (tmp_path / "existe").mkdir()
    with pytest.raises(ErrorExploracion) as exc:
        crear_carpeta(str(tmp_path), "existe")
    assert exc.value.codigo == 409
