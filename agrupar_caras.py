import math


TOLERANCIA_DEFECTO = 0.58


def agrupar_caras(resultados, tolerancia=TOLERANCIA_DEFECTO):
    if not math.isfinite(tolerancia) or tolerancia <= 0:
        raise ValueError("La tolerancia debe ser un número positivo y finito")

    grupos = []
    centroides = []

    for resultado in resultados:
        codigo = [float(valor) for valor in resultado["codigo"]]
        if not codigo or not all(math.isfinite(valor) for valor in codigo):
            raise ValueError("Cada cara debe tener una codificación numérica válida")

        if centroides and len(codigo) != len(centroides[0]):
            raise ValueError("Las codificaciones tienen longitudes diferentes")

        distancias = [
            math.dist(codigo, centroide)
            for centroide in centroides
        ]
        grupo_cercano = min(range(len(distancias)), key=distancias.__getitem__) if distancias else None

        if grupo_cercano is None or distancias[grupo_cercano] > tolerancia:
            grupos.append([resultado])
            centroides.append(codigo)
            continue

        grupo = grupos[grupo_cercano]
        centroide = centroides[grupo_cercano]
        cantidad = len(grupo) + 1
        centroides[grupo_cercano] = [
            actual + (nuevo - actual) / cantidad
            for actual, nuevo in zip(centroide, codigo)
        ]
        grupo.append(resultado)

    return grupos
