"""Punto de entrada del servidor web local."""

import config
from web.rutas import crear_app

if __name__ == "__main__":
    app = crear_app()
    app.run(host="127.0.0.1", port=config.PUERTO, debug=False)
