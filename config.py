"""Configuración centralizada del organizador de fotos."""

# Criterios de calidad y geometría.
ROSTRO_TAMANO_MIN = 64
BRILLO_MIN = 20
BRILLO_MAX = 235
NITIDEZ_MIN = 50.0
NITIDEZ_LADO = 160
DETECCION_MARGEN = 0.25
DETECCION_IOU_DUPLICADOS = 0.35
DUPLICADO_IOU_MIN = 0.35
EXTENSIONES_VALIDAS = {
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp",
    ".tiff", ".tif", ".avif", ".heic", ".heif",
    ".jfif", ".pjpeg", ".pjp",
}

# Motor dlib / face_recognition.
MOTOR_HUELLAS = "dlib"
MODELO_CODIFICACION = "large"
NUM_JITTERS = 3
DIM_HUELLA = 128
DETECCION_MODELO = "hog"
DETECCION_UPSAMPLE = 1
LADO_MAX_DETECCION = 1600
CALCULAR_PUNTOS = True
NUM_PROCESOS = None

# Umbrales de distancia dlib, pendientes de diagnóstico.
DUPLICADO_DIST_MAX = 0.50  # PROVISIONAL: calibrar con herramientas/diagnostico.py
UMBRAL_PERSONA = 0.50  # PROVISIONAL: calibrar con herramientas/diagnostico.py
UMBRAL_SEGURA = 0.47  # PROVISIONAL: calibrar con herramientas/diagnostico.py
MARGEN_SEGURA = 0.05  # PROVISIONAL: calibrar con herramientas/diagnostico.py
UMBRAL_UNION = 0.60  # PROVISIONAL: calibrar con herramientas/diagnostico.py
UMBRAL_POCO_PARECIDO = 0.55  # PROVISIONAL: calibrar con herramientas/diagnostico.py
TOLERANCIA_INCREMENTAL = 0.58  # PROVISIONAL: calibrar con herramientas/diagnostico.py
MARGEN_INCREMENTAL = 0.05  # PROVISIONAL: calibrar con herramientas/diagnostico.py
MAX_CANDIDATAS = 5

PUERTO = 5000
