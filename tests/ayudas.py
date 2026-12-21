"""Ayudas para evaluar la calidad de agrupación contra etiquetas reales."""


def evaluar_agrupacion(
    personas: dict[str | int, list[str]],
    etiquetas: dict[str, list[str]],
) -> dict[str, int]:
    """Calcula cuántos grupos mezclan personas reales y cuántas personas se reparten en varios grupos."""
    grupos_mezclados = 0
    grupos_por_persona: dict[str, set[str | int]] = {}

    for grupo_id, rutas in personas.items():
        conjuntos = [set(etiquetas[r]) for r in rutas if r in etiquetas and etiquetas[r]]
        if len(conjuntos) >= 2:
            comun = set.intersection(*conjuntos)
            if not comun:
                grupos_mezclados += 1

        for r in rutas:
            for nombre in etiquetas.get(r, []):
                grupos_por_persona.setdefault(nombre, set()).add(grupo_id)

    personas_repartidas = sum(
        1 for grupos in grupos_por_persona.values() if len(grupos) > 1
    )
    return {
        "grupos_mezclados": grupos_mezclados,
        "personas_repartidas": personas_repartidas,
    }
