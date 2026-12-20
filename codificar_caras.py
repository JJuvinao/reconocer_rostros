def codificar_foto(ruta_foto):
    import face_recognition

    imagen = face_recognition.load_image_file(str(ruta_foto))
    ubicaciones = face_recognition.face_locations(imagen)
    codigos = face_recognition.face_encodings(
        imagen,
        ubicaciones,
        num_jitters=3,
        model="large",
    )

    return [
        {
            "ubicacion": list(ubicacion),
            "codigo": codigo.tolist() if hasattr(codigo, "tolist") else list(codigo),
        }
        for ubicacion, codigo in zip(ubicaciones, codigos)
    ]
