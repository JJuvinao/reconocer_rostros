from organizador.mapeo.cajas import a_dlib, desde_dlib, recortar_caja


def test_conversion_ida_y_vuelta():
    caja = (12, 34, 56, 78)
    assert desde_dlib(a_dlib(caja)) == caja


def test_recortar_caja_a_limites_de_imagen():
    assert recortar_caja((-5, 80, 30, 40), (100, 100)) == (0, 80, 25, 20)
    assert recortar_caja((120, 10, 5, 5), (100, 100)) == (100, 10, 0, 5)
