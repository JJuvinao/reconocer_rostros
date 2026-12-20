import subprocess
from pathlib import Path
import face_recognition

EXTENSIONES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}

def elegir_carpeta():
    r = subprocess.run(
        ["kdialog", "--getexistingdirectory", str(Path.home()),
         "--title", "Selecciona la carpeta de fotos"],
        capture_output=True, text=True
    )
    ruta = r.stdout.strip()
    return Path(ruta) if r.returncode == 0 and ruta else None

def listar_fotos(carpeta):
    return sorted(p for p in carpeta.rglob("*") if p.suffix.lower() in EXTENSIONES)

def procesar(fotos):
    caras = []
    for i, foto in enumerate(fotos, 1):
        print(f"[{i}/{len(fotos)}] {foto.name}")
        img = face_recognition.load_image_file(foto)
        ubicaciones = face_recognition.face_locations(img)
        codigos = face_recognition.face_encodings(img, ubicaciones)
        for ub, cod in zip(ubicaciones, codigos):
            caras.append({"foto": str(foto), "ubicacion": ub, "codigo": cod})
    return caras

if __name__ == "__main__":
    carpeta = elegir_carpeta()
    if carpeta is None:
        print("No seleccionaste ninguna carpeta.")
        raise SystemExit

    fotos = listar_fotos(carpeta)
    print(f"{len(fotos)} fotos encontradas en {carpeta}")
    caras = procesar(fotos)
    print(f"Caras encontradas: {len(caras)}")