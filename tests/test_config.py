import numpy as np
import config
from organizador.mapeo.calidad import evaluar_calidad


def test_config_se_usa(monkeypatch):
    # Crear un recorte 50x50 con nitidez y brillo válidos
    rng = np.random.default_rng(7)
    recorte = rng.integers(80, 180, size=(50, 50, 3), dtype=np.uint8)

    monkeypatch.setattr(config, "ROSTRO_TAMANO_MIN", 64)
    assert evaluar_calidad(recorte) == "muy_pequeno"

    monkeypatch.setattr(config, "ROSTRO_TAMANO_MIN", 40)
    assert evaluar_calidad(recorte) is None
