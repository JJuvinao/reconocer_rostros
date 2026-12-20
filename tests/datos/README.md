# Conjunto de prueba etiquetado

Coloca aquí las fotos de prueba que quieras usar para calibrar (no se suben al
repositorio; están ignoradas en `.gitignore`). Genera una hoja de miniaturas:

```bash
python herramientas/diagnostico.py plantilla /ruta/a/la/instancia ./diagnostico_salida
```

Completa el JSON con una etiqueta por rostro: usa la misma etiqueta para la
misma persona y `null` si no puedes identificarlo. La clave es
`ruta_relativa/indice`, donde el índice aparece debajo de cada miniatura:

```json
{
  "subcarpeta/foto_1.jpg/0": "persona_a",
  "subcarpeta/foto_2.jpg/0": "persona_a",
  "grupo.jpg/1": "persona_b",
  "grupo.jpg/2": null
}
```

Guarda el archivo completado como `etiquetas.json` y pásalo al subcomando
`distancias`. No incluyas datos personales que no quieras usar localmente.
