from web.rutas import crear_app


def test_host_ajeno_devuelve_403(tmp_path):
    app = crear_app()
    cliente = app.test_client()
    resp = cliente.get(
        f"/api/carpetas?ruta={tmp_path}",
        headers={"Host": "atacante.example.com:5000"},
    )
    assert resp.status_code == 403


def test_api_carpetas_respuestas_json(tmp_path):
    (tmp_path / "sub").mkdir()
    app = crear_app()
    cliente = app.test_client()

    resp = cliente.get(f"/api/carpetas?ruta={tmp_path}")
    assert resp.status_code == 200
    datos = resp.get_json()
    assert datos["ruta"] == str(tmp_path.resolve())
    assert [c["nombre"] for c in datos["carpetas"]] == ["sub"]

    resp_crear = cliente.post(
        "/api/carpetas/crear",
        json={"ruta_padre": str(tmp_path), "nombre": "nueva"},
    )
    assert resp_crear.status_code == 201
    assert (tmp_path / "nueva").is_dir()

    resp_404 = cliente.get(f"/api/carpetas?ruta={tmp_path / 'no_existe'}")
    assert resp_404.status_code == 404
    assert "error" in resp_404.get_json()
