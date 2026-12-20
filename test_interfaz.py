import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import interfaz
from agrupar_caras import TOLERANCIA_DEFECTO
from PIL import Image


class InterfazTests(unittest.TestCase):
    def setUp(self):
        self.client = interfaz.app.test_client()
        with interfaz.estado_lock:
            interfaz.estado.update({
                "carpeta": None,
                "fotos": [],
                "procesando": False,
                "progreso_actual": 0,
                "progreso_total": 0,
                "log": [],
                "resultados": [],
                "terminado": False,
                "error": None,
            })
            interfaz.estado.pop("log_ultimo", None)
            interfaz.estado.pop("total_caras", None)

    def test_select_process_and_export_photo(self):
        with tempfile.TemporaryDirectory() as tmp:
            photo = Path(tmp) / "foto.jpg"
            photo.touch()
            image = object()
            encode_faces = Mock(return_value=[[0.125] * 128])
            with (
                patch.dict(sys.modules, {
                    "face_recognition": SimpleNamespace(
                        load_image_file=lambda _path: image,
                        face_locations=lambda _img: [(1, 2, 3, 4)],
                        face_encodings=encode_faces,
                    )
                }),
            ):
                selected = self.client.post("/seleccionar", json={"ruta": tmp})
                self.assertEqual(selected.status_code, 200)
                self.assertEqual(selected.json["num_fotos"], 1)

                started = self.client.post("/iniciar")
                self.assertEqual(started.status_code, 200)

                deadline = time.monotonic() + 3
                while time.monotonic() < deadline:
                    status = self.client.get("/estado").json
                    if status["terminado"] or status["error"]:
                        break
                    time.sleep(0.01)

                self.assertTrue(status["terminado"], status["error"])
                self.assertEqual(status["total_caras"], 1)
                encode_faces.assert_called_once_with(
                    image,
                    [(1, 2, 3, 4)],
                    num_jitters=3,
                    model="large",
                )
                exported = self.client.get("/exportar")
                self.assertEqual(exported.status_code, 200)
                self.assertIn(b"Foto: " + str(photo).encode(), exported.data)

    def test_rejects_non_object_json(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Agrupar caras", page.data)
        self.assertIn(b'<details id="detalles-resultados" open>', page.data)
        response = self.client.post("/seleccionar", json=["not", "an", "object"])
        self.assertEqual(response.status_code, 400)

    def test_folder_picker_uses_zenity_when_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            completed = SimpleNamespace(returncode=0, stdout=tmp, stderr="")
            with (
                patch.object(interfaz.shutil, "which", side_effect=lambda name: (
                    "/usr/bin/zenity" if name == "zenity" else None
                )),
                patch.object(interfaz.subprocess, "run", return_value=completed) as run,
            ):
                response = self.client.get("/elegir_carpeta")

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json, {"ok": True, "ruta": tmp})
            run.assert_called_once_with(
                [
                    "/usr/bin/zenity",
                    "--file-selection",
                    "--directory",
                    "--title=Selecciona una carpeta de fotos",
                ],
                capture_output=True,
                text=True,
                check=False,
            )

    def test_groups_similar_faces_and_serves_thumbnails(self):
        with tempfile.TemporaryDirectory() as tmp:
            results = []
            detections = (
                (1, [0.0] * 128),
                (2, [0.01] * 128),
                (3, [1.0] * 128),
                (1, [1.0] * 128),
                (1, [2.0] * 128),
            )
            for number, (photo_number, encoding) in enumerate(detections, 1):
                photo = Path(tmp) / f"foto{photo_number}.jpg"
                if not photo.exists():
                    Image.new("RGB", (80, 80), "white").save(photo)
                results.append({
                    "numero": number,
                    "foto": str(photo),
                    "ubicacion": [10, 40, 40, 10],
                    "codigo": encoding,
                })

            with interfaz.estado_lock:
                interfaz.estado["resultados"] = results

            response = self.client.post("/agrupar")
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json["ok"])
            self.assertEqual(response.json["tolerancia"], TOLERANCIA_DEFECTO)
            self.assertEqual(len(response.json["grupos"]), 2)
            self.assertEqual([grupo["numero"] for grupo in response.json["grupos"]], [1, 2])
            self.assertEqual(response.json["grupos"][0]["num_fotos"], 2)
            self.assertEqual(response.json["grupos"][1]["num_fotos"], 1)
            self.assertEqual(
                response.json["grupos"][1]["fotos"][0]["nombre"],
                "foto3.jpg",
            )

            thumbnail = self.client.get("/miniatura/1")
            self.assertEqual(thumbnail.status_code, 200)
            self.assertEqual(thumbnail.mimetype, "image/jpeg")
