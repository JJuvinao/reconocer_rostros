(function () {
    const resumenSalida = document.getElementById("resumen-salida");
    const statEntrada = document.getElementById("stat-entrada");
    const statSalida = document.getElementById("stat-salida");
    const statSalidaDesglose = document.getElementById("stat-salida-desglose");
    const statCarpetas = document.getElementById("stat-carpetas");
    const totalTablaSalida = document.getElementById("total-tabla-salida");
    const listaCarpetas = document.getElementById("lista-carpetas");
    const espacioDatos = document.getElementById("espacio-datos");
    const btnPedirTerminar = document.getElementById("btn-pedir-terminar");
    const confirmacion = document.getElementById("confirmacion-terminar");
    const textoConfirmacion = document.getElementById("texto-confirmacion");
    const btnCancelar = document.getElementById("btn-cancelar-terminar");
    const btnConfirmar = document.getElementById("btn-confirmar-terminar");
    const mensajeFinal = document.getElementById("mensaje-final");
    const btnNuevaInstancia = document.getElementById("btn-nueva-instancia");
    const btnRevisar = document.getElementById("btn-revisar");
    const mensajeError = document.getElementById("mensaje-error");

    let bytesALiberar = 0;
    let rutaFotos = "";
    let datosPresentes = true;
    let porOrganizar = 0;

    function formatearTamano(bytes) {
        if (bytes < 1024) {
            return `${bytes} B`;
        }
        if (bytes < 1024 * 1024) {
            return `${(bytes / 1024).toFixed(1)} KB`;
        }
        return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    }

    function mostrarError(texto) {
        mensajeError.textContent = texto;
        mensajeError.classList.remove("oculto");
    }

    function mostrarInforme(informe) {
        const porCarpeta = informe.por_carpeta || {};
        const entradas = Object.entries(porCarpeta);
        const carpetasPersona = new Set(
            informe.carpetas_persona ||
            entradas.map(([carpeta]) => carpeta).filter((carpeta) => carpeta.startsWith("persona_"))
        );
        let enPersonas = 0;
        let cantPersonas = 0;
        let enPorOrganizar = 0;
        let enSinRostro = 0;
        let maxFotos = 1;

        for (const [carpeta, cantidad] of entradas) {
            if (cantidad > maxFotos) {
                maxFotos = cantidad;
            }
            if (carpetasPersona.has(carpeta)) {
                cantPersonas += 1;
                enPersonas += cantidad;
            } else if (carpeta === "por_organizar") {
                enPorOrganizar += cantidad;
            } else if (carpeta === "sin_rostro") {
                enSinRostro += cantidad;
            }
        }

        const totalEntrada = informe.total_entrada || 0;
        const totalSalida = informe.total_salida || 0;

        statEntrada.textContent = String(totalEntrada);
        statSalida.textContent = String(totalSalida);
        statSalidaDesglose.textContent =
            `Fotos de salida (${enPersonas} en personas · ${enPorOrganizar} por organizar · ${enSinRostro} sin rostro)`;
        statCarpetas.textContent = String(cantPersonas);
        totalTablaSalida.textContent = String(totalSalida);
        resumenSalida.textContent =
            "Así quedaron organizadas las fotos. Cada foto está en una sola carpeta.";

        while (listaCarpetas.firstChild) {
            listaCarpetas.removeChild(listaCarpetas.firstChild);
        }

        for (const [carpeta, cantidad] of entradas) {
            const tr = document.createElement("tr");

            const tdNombre = document.createElement("td");
            const spanNombre = document.createElement("span");
            spanNombre.className = "carpeta-nombre";
            spanNombre.textContent = carpeta;
            tdNombre.appendChild(spanNombre);

            const tdBarra = document.createElement("td");
            const divBarra = document.createElement("div");
            divBarra.className = "barra-mini";
            divBarra.setAttribute("aria-hidden", "true");
            const relleno = document.createElement("i");
            const ancho = Math.max(0, Math.min(100, Math.round((cantidad / maxFotos) * 100)));
            relleno.style.width = `${ancho}%`;
            if (carpeta === "por_organizar") {
                relleno.style.background = "var(--aviso)";
            } else if (carpeta === "sin_rostro") {
                relleno.style.background = "var(--borde-fuerte)";
            }
            divBarra.appendChild(relleno);
            tdBarra.appendChild(divBarra);

            const tdNum = document.createElement("td");
            tdNum.className = "num";
            tdNum.textContent = String(cantidad);

            tr.appendChild(tdNombre);
            tr.appendChild(tdBarra);
            tr.appendChild(tdNum);
            listaCarpetas.appendChild(tr);
        }
    }

    function marcarPasoTerminar() {
        const items = document.querySelectorAll(".pasos .paso");
        if (items.length < 6) {
            return;
        }
        for (let i = 0; i < 5; i += 1) {
            items[i].classList.remove("actual", "pendiente");
            items[i].classList.add("hecho");
            const enlace = items[i].querySelector(".paso-enlace");
            if (enlace) {
                enlace.removeAttribute("aria-current");
            }
        }
        items[5].classList.remove("hecho", "pendiente");
        items[5].classList.add("actual");
        const e5 = items[5].querySelector(".paso-enlace");
        if (e5) {
            e5.setAttribute("aria-current", "step");
            e5.removeAttribute("aria-disabled");
        }
    }

    function aplicarEstadoTerminada() {
        espacioDatos.textContent = "Archivos temporales eliminados.";
        btnPedirTerminar.disabled = true;
        if (btnRevisar) {
            btnRevisar.classList.add("oculto");
        }
        mensajeFinal.textContent =
            `Instancia terminada. Los archivos temporales fueron eliminados. Tus fotos organizadas están en ${rutaFotos}.`;
        mensajeFinal.classList.remove("oculto");
        btnNuevaInstancia.classList.remove("oculto");
        marcarPasoTerminar();
    }

    async function cargarFinal() {
        let res = await window.pedirJSON("/api/final");
        if (!res.ok) {
            mostrarError(res.datos.error || "No se pudo cargar el estado final.");
            return;
        }
        let datos = res.datos;

        if (datos.estado === "comparada") {
            const salida = await window.pedirJSON("/api/salida", { method: "POST" });
            if (!salida.ok) {
                mostrarError(salida.datos.error || "Error al copiar las fotos.");
                return;
            }
            mostrarInforme(salida.datos);
            res = await window.pedirJSON("/api/final");
            if (!res.ok) {
                mostrarError(res.datos.error || "No se pudo actualizar el estado final.");
                return;
            }
            datos = res.datos;
        } else if (datos.informe) {
            mostrarInforme(datos.informe);
        }

        bytesALiberar = datos.espacio_datos_bytes || 0;
        rutaFotos = datos.ruta_fotos || "";
        datosPresentes = Boolean(datos.datos_presentes);
        porOrganizar = datos.por_organizar || 0;

        if (datos.estado === "terminada") {
            aplicarEstadoTerminada();
        } else if (!datosPresentes) {
            espacioDatos.textContent =
                "Los archivos temporales ya no existen (¿se borraron a mano?). Puedes terminar la instancia igualmente.";
        } else {
            espacioDatos.textContent = `Archivos temporales en _datos/: ${formatearTamano(bytesALiberar)}`;
        }
    }

    btnPedirTerminar.addEventListener("click", () => {
        const base = datosPresentes
            ? `Se borrará únicamente la carpeta _datos/ y se liberarán ${formatearTamano(bytesALiberar)}. Las fotos organizadas y originales no se tocarán.`
            : "Los archivos temporales ya no existen. Se marcará la instancia como terminada sin tocar tus fotos.";
        const extraRevision = "Después de terminar no podrás usar la revisión.";
        const extraPendientes = porOrganizar > 0
            ? `Te quedan ${porOrganizar} fotos en por_organizar.`
            : "";
        textoConfirmacion.textContent = [base, extraRevision, extraPendientes].filter(Boolean).join(" ");
        confirmacion.classList.remove("oculto");
    });

    btnCancelar.addEventListener("click", () => {
        confirmacion.classList.add("oculto");
    });

    confirmacion.addEventListener("click", (ev) => {
        if (ev.target === confirmacion) {
            confirmacion.classList.add("oculto");
        }
    });

    document.addEventListener("keydown", (ev) => {
        if (ev.key === "Escape" && !confirmacion.classList.contains("oculto")) {
            confirmacion.classList.add("oculto");
        }
    });

    btnConfirmar.addEventListener("click", async () => {
        const { ok, datos } = await window.pedirJSON("/api/terminar", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ confirmado: true }),
        });
        if (!ok) {
            mostrarError(datos.error || "No se pudo terminar la instancia.");
            return;
        }
        confirmacion.classList.add("oculto");
        aplicarEstadoTerminada();
    });

    cargarFinal();
})();
