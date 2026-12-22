# Diagnóstico de comparación facial

La herramienta analiza una instancia codificada y no modifica sus datos. Conserva
las huellas, miniaturas y registros de `_datos/`, por lo que debe ejecutarse
antes de terminar la instancia.

## 1. Crear la hoja para etiquetar

```bash
python herramientas/diagnostico.py plantilla /ruta/a/la/instancia ./diagnostico_salida
```

Se generan `hoja.html` con miniaturas y `etiquetas_plantilla.json`. Abre la hoja
y completa el JSON usando una etiqueta por rostro, con la clave
`ruta_relativa/indice`. Usa el mismo nombre para la misma persona y `null` para
un rostro que no puedas identificar. Guarda el resultado como `etiquetas.json`.

Los archivos de salida son locales y están ignorados por Git.

También puedes usar el apartado **Calibrar parámetros** desde la pantalla de
corrección. Genera allí la hoja y la plantilla, completa el JSON y súbelo para
ver las mismas métricas en la aplicación. La carga se procesa localmente y no
guarda el JSON etiquetado. Los resultados son una guía: no cambian los
parámetros ni reagrupan las fotos existentes.

## 2. Medir distancias y umbrales

```bash
python herramientas/diagnostico.py distancias /ruta/a/la/instancia ./etiquetas.json
```

El informe muestra las distribuciones de distancias entre personas iguales y
distintas, su AUC y un barrido de `0.400` a `0.700` en pasos de `0.025`. Para cada
umbral compara UPGMA con y sin la regla que impide fusionar dos rostros de la
misma foto. Los valores actuales de `config.py` son provisionales y no se cambian
hasta revisar este diagnóstico.

El barrido de la herramienta evalúa candidatos para `UMBRAL_PERSONA`; no
calibra automáticamente los demás valores de `config.py`.
