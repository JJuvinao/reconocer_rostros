"""Pruebas de la plantilla base compartida (T40)."""

from pathlib import Path
import re

from flask import render_template

from organizador.instancia import Instancia
from web.rutas import crear_app


TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "web" / "templates"


def _render_base(app, paso="carpetas", instancia=None):
    with app.test_request_context("/"):
        app.config["ESTADO_APP"]["instancia"] = instancia
        return render_template("base.html", paso=paso)


def test_base_incluye_pasos_y_boton_de_tema():
    app = crear_app()
    html = _render_base(app, paso="carpetas")

    assert 'data-paleta="azul"' in html
    for nombre in ("Carpetas", "Mapeo", "Revisión", "Organizar", "Corrección", "Terminar"):
        assert nombre in html
    assert 'id="btn-tema"' in html
    assert 'aria-current="step"' in html
    assert "base.css" in html
    assert "tema.css" in html


def test_tema_inicial_no_es_defer():
    app = crear_app()
    html = _render_base(app, paso="carpetas")

    m = re.search(r"<script[^>]*tema-inicial\.js[^>]*>", html)
    assert m is not None, "Falta la etiqueta script de tema-inicial.js"
    assert "defer" not in m.group(0).lower()
    assert "async" not in m.group(0).lower()


def _extraer_pasos(html):
    pasos = {}
    for clase, cuerpo in re.findall(r'<li class="paso ([^"]+)">(.*?)</li>', html, re.S):
        for nombre in ("Carpetas", "Mapeo", "Revisión", "Organizar", "Corrección", "Terminar"):
            if f">{nombre}" in cuerpo:
                pasos[nombre] = (clase, cuerpo)
                break
    return pasos


def test_paso_terminar_solo_activo_si_instancia_terminada(tmp_path):
    app = crear_app()
    orig = tmp_path / "orig"
    orig.mkdir()
    trabajo = tmp_path / "trabajo"
    inst = Instancia.crear(trabajo, orig)

    # Instancia no terminada: Terminar sigue pendiente aunque se pase paso="terminar"
    html_no = _render_base(app, paso="terminar", instancia=inst)
    clase_no, _ = _extraer_pasos(html_no)["Terminar"]
    assert clase_no == "pendiente"

    # Instancia terminada: Terminar está activo cuando se renderiza /final (paso="terminar")
    inst.establecer_estado("terminada")
    html_si = _render_base(app, paso="terminar", instancia=inst)
    clase_si, cuerpo_si = _extraer_pasos(html_si)["Terminar"]
    assert clase_si == "actual"
    assert 'aria-current="step"' in cuerpo_si

    # Si está terminada pero se mira otra pantalla (ej. correccion), Terminar no es actual
    html_otra = _render_base(app, paso="correccion", instancia=inst)
    clase_otra, _ = _extraer_pasos(html_otra)["Terminar"]
    assert clase_otra == "pendiente"


def test_pasos_posteriores_no_son_enlaces():
    app = crear_app()
    html = _render_base(app, paso="revision")
    pasos = _extraer_pasos(html)

    # Carpetas y Mapeo (anteriores) son enlaces <a ...>
    for nombre in ("Carpetas", "Mapeo"):
        clase, cuerpo = pasos[nombre]
        assert clase == "hecho"
        assert '<a class="paso-enlace" href="/">' in cuerpo
    # Revisión es actual
    clase_rev, cuerpo_rev = pasos["Revisión"]
    assert clase_rev == "actual"
    assert 'aria-current="step"' in cuerpo_rev
    # Organizar, Corrección y Terminar son pendientes y NO son <a>
    for nombre in ("Organizar", "Corrección", "Terminar"):
        clase, cuerpo = pasos[nombre]
        assert clase == "pendiente"
        assert "<a " not in cuerpo


def test_no_hay_recursos_externos():
    for tpl in sorted(TEMPLATES_DIR.glob("*.html")):
        contenido = tpl.read_text(encoding="utf-8")
        assert "http://" not in contenido, f"Recurso externo http:// en {tpl.name}"
        assert "https://" not in contenido, f"Recurso externo https:// en {tpl.name}"


def test_no_quedan_hojas_viejas():
    for tpl in sorted(TEMPLATES_DIR.glob("*.html")):
        contenido = tpl.read_text(encoding="utf-8")
        assert "estilo.css" not in contenido, f"Hoja vieja estilo.css referenciada en {tpl.name}"
    assert not (Path(__file__).resolve().parent.parent / "web" / "static" / "css" / "estilo.css").exists()
