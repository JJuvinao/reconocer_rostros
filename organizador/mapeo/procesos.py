"""Utilidades compartidas para workers de visión."""

import os

import config


def limitar_hilos_nativos() -> None:
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"


def numero_workers(cantidad: int) -> int:
    configurados = config.NUM_PROCESOS
    if configurados is None:
        configurados = max(1, (os.cpu_count() or 1) - 1)
    if configurados < 1:
        raise ValueError("NUM_PROCESOS debe ser al menos 1.")
    return min(configurados, cantidad)
