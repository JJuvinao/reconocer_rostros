(function () {
    const error = document.getElementById("diagnostico-error");
    const estado = document.getElementById("diagnostico-estado");
    const enlaces = document.getElementById("enlaces-plantilla");
    const btnPlantilla = document.getElementById("btn-generar-plantilla");
    const form = document.getElementById("form-diagnostico");
    const btnAnalizar = document.getElementById("btn-analizar");
    const enlaceDescargar = document.getElementById("btn-descargar-resultados");
    const resultados = document.getElementById("resultado-diagnostico");

    function mostrarError(mensaje) {
        error.textContent = mensaje;
        error.classList.remove("oculto");
        estado.classList.add("oculto");
    }

    function mostrarEstado(mensaje) {
        estado.textContent = mensaje;
        estado.classList.remove("oculto");
        error.classList.add("oculto");
    }

    function formatoNumero(valor) {
        return Number(valor).toFixed(3);
    }

    function renderDistribucion(elemento, datos) {
        const filas = [
            ["Pares", datos.count],
            ["Mínimo", formatoNumero(datos.min)],
            ["Percentil 5", formatoNumero(datos.p5)],
            ["Mediana", formatoNumero(datos.p50)],
            ["Percentil 95", formatoNumero(datos.p95)],
            ["Máximo", formatoNumero(datos.max)],
        ];
        while (elemento.firstChild) {
            elemento.removeChild(elemento.firstChild);
        }
        for (const [etiqueta, valor] of filas) {
            const fila = document.createElement("p");
            fila.textContent = `${etiqueta}: ${valor}`;
            elemento.appendChild(fila);
        }
    }

    btnPlantilla.addEventListener("click", async () => {
        btnPlantilla.disabled = true;
        resultados.classList.add("oculto");
        mostrarEstado("Generando la hoja de rostros y la plantilla...");
        const { ok, datos } = await window.pedirJSON("/api/diagnostico/plantilla", {
            method: "POST",
        });
        btnPlantilla.disabled = false;
        if (!ok) {
            mostrarError(datos.error || "No se pudo generar la plantilla.");
            return;
        }
        document.getElementById("enlace-hoja").href = datos.hoja_url;
        document.getElementById("enlace-etiquetas").href = datos.etiquetas_url;
        document.getElementById("conteo-rostros").textContent =
            `${datos.rostros} rostro${datos.rostros === 1 ? "" : "s"} en la plantilla`;
        enlaces.classList.remove("oculto");
        mostrarEstado(
            datos.rostros > 0
                ? "Plantilla generada. Revisa la hoja, completa el JSON y cárgalo en el paso 2."
                : "La plantilla no contiene rostros codificados para etiquetar."
        );
    });

    form.addEventListener("submit", async (evento) => {
        evento.preventDefault();
        if (!form.reportValidity()) {
            return;
        }
        btnAnalizar.disabled = true;
        resultados.classList.add("oculto");
        mostrarEstado("Analizando las distancias entre las etiquetas...");
        const cuerpo = new FormData(form);
        const { ok, datos } = await window.pedirJSON("/api/diagnostico/analizar", {
            method: "POST",
            body: cuerpo,
        });
        btnAnalizar.disabled = false;
        if (!ok) {
            mostrarError(datos.error || "No se pudo analizar el archivo.");
            return;
        }

        enlaceDescargar.href = datos.descarga_url;
        document.getElementById("resumen-diagnostico").textContent =
            `Rostros etiquetados: ${datos.rostros_etiquetados} · ` +
            `Personas distintas: ${datos.personas_etiquetadas}`;
        document.getElementById("auc-diagnostico").textContent = datos.distribuciones.auc === null
            ? "AUC: no calculable; se necesitan pares de la misma persona y de personas distintas."
            : `AUC: ${formatoNumero(datos.distribuciones.auc)}`;
        renderDistribucion(
            document.getElementById("distancias-misma"),
            datos.distribuciones.mismo
        );
        renderDistribucion(
            document.getElementById("distancias-distinta"),
            datos.distribuciones.distinto
        );

        const tbody = document.getElementById("filas-barrido");
        while (tbody.firstChild) {
            tbody.removeChild(tbody.firstChild);
        }
        for (const fila of datos.barrido) {
            const tr = document.createElement("tr");
            const valores = [
                formatoNumero(fila.umbral),
                fila.con_regla.personas_obtenidas,
                fila.con_regla.repartidas,
                fila.con_regla.mezcladas,
                fila.sin_regla.personas_obtenidas,
                fila.sin_regla.repartidas,
                fila.sin_regla.mezcladas,
            ];
            for (const valor of valores) {
                const td = document.createElement("td");
                td.textContent = String(valor);
                tr.appendChild(td);
            }
            tbody.appendChild(tr);
        }
        resultados.classList.remove("oculto");
        mostrarEstado("Análisis listo. No se modificaron los parámetros ni la organización existente.");
    });
})();
