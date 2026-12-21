(function () {
    const vistaInicio = document.getElementById("vista-inicio");
    const inputOriginales = document.getElementById("originales");
    const inputRuta = document.getElementById("ruta-instancia");
    const inputReabrir = document.getElementById("ruta-reabrir");
    const btnElegirOriginales = document.getElementById("btn-elegir-originales");
    const btnElegirInstancia = document.getElementById("btn-elegir-instancia");
    const btnNuevaCarpetaTrabajo = document.getElementById("btn-nueva-carpeta-trabajo");
    const btnCrear = document.getElementById("btn-crear");
    const btnAbrir = document.getElementById("btn-abrir");
    const avisoContenido = document.getElementById("aviso-contenido");
    const ayudaEmpezar = document.getElementById("ayuda-empezar");
    const btnCambiarRuta = document.getElementById("btn-cambiar-ruta");
    const btnContinuar = document.getElementById("btn-continuar");
    const panelProgreso = document.getElementById("panel-progreso");
    const barraProgreso = document.getElementById("barra-progreso");
    const barraContenedor = document.getElementById("barra-progreso-contenedor");
    const barraRelleno = document.getElementById("barra-progreso-relleno");
    const textoProgreso = document.getElementById("texto-progreso");
    const textoPorcentaje = document.getElementById("texto-porcentaje");
    const errorProgreso = document.getElementById("error-progreso");
    const origElegida = document.getElementById("orig-elegida");
    const trabElegida = document.getElementById("trab-elegida");
    const mensajeError = document.getElementById("mensaje-error");

    let avisoActivo = false;

    function actualizarBotonCrear() {
        const listo = Boolean(inputOriginales.value.trim() && inputRuta.value.trim());
        btnCrear.disabled = !listo || avisoActivo;
        if (ayudaEmpezar) {
            ayudaEmpezar.classList.toggle("oculto", !avisoActivo);
        }
    }

    function mostrarAvisoContenido(visible) {
        avisoActivo = visible;
        avisoContenido.classList.toggle("oculto", !visible);
        actualizarBotonCrear();
    }

    function mostrarError(texto, enProgreso = false) {
        const target = enProgreso && errorProgreso ? errorProgreso : mensajeError;
        target.textContent = texto;
        target.classList.remove("oculto");
    }

    function limpiarError() {
        mensajeError.textContent = "";
        mensajeError.classList.add("oculto");
        if (errorProgreso) {
            errorProgreso.textContent = "";
            errorProgreso.classList.add("oculto");
        }
    }

    function marcarPasoMapeo() {
        const items = document.querySelectorAll(".pasos .paso");
        if (items.length < 2) {
            return;
        }
        items[0].classList.remove("actual", "pendiente");
        items[0].classList.add("hecho");
        const e0 = items[0].querySelector(".paso-enlace");
        if (e0) {
            e0.removeAttribute("aria-current");
        }
        items[1].classList.remove("hecho", "pendiente");
        items[1].classList.add("actual");
        const e1 = items[1].querySelector(".paso-enlace");
        if (e1) {
            e1.setAttribute("aria-current", "step");
            e1.removeAttribute("aria-disabled");
        }
    }

    function mostrarVistaProgreso() {
        if (vistaInicio) {
            vistaInicio.classList.add("oculto");
        }
        panelProgreso.classList.remove("oculto");
        if (origElegida) {
            origElegida.value = inputOriginales.value;
        }
        if (trabElegida) {
            trabElegida.value = inputRuta.value;
        }
        marcarPasoMapeo();
    }

    async function iniciarMapeo() {
        mostrarVistaProgreso();
        const { ok, datos } = await window.pedirJSON("/api/mapeo/iniciar", { method: "POST" });
        if (!ok) {
            if (vistaInicio) {
                vistaInicio.classList.remove("oculto");
            }
            panelProgreso.classList.add("oculto");
            mostrarError(datos.error || "No se pudo iniciar el mapeo.");
            return;
        }
        const timer = setInterval(async () => {
            const res = await window.pedirJSON("/api/mapeo/estado");
            if (!res.ok) {
                clearInterval(timer);
                mostrarError(res.datos.error || "Error consultando el progreso.", true);
                return;
            }
            const est = res.datos;
            const total = est.total || 0;
            const hechas = est.hechas || 0;
            const max = total > 0 ? total : 1;
            const pct = total > 0 ? Math.min(100, Math.round((hechas / total) * 100)) : 0;

            barraProgreso.max = max;
            barraProgreso.value = hechas;
            if (barraContenedor) {
                barraContenedor.setAttribute("aria-valuemax", String(max));
                barraContenedor.setAttribute("aria-valuenow", String(hechas));
            }
            if (barraRelleno) {
                barraRelleno.style.width = `${pct}%`;
            }
            const etiquetaFase = est.fase === "codificacion"
                ? "Fase 2 de 2: calculando huellas"
                : "Fase 1 de 2: detectando rostros";
            textoProgreso.textContent = `${etiquetaFase} (${hechas}/${total})`;
            if (textoPorcentaje) {
                textoPorcentaje.textContent = `${pct} % completado`;
            }

            if (est.error) {
                clearInterval(timer);
                mostrarError(est.error, true);
            } else if (est.terminado) {
                clearInterval(timer);
                window.location.href = "/revision";
            }
        }, 400);
    }

    async function crearInstancia(continuar) {
        limpiarError();
        mostrarAvisoContenido(false);
        const { ok, status, datos } = await window.pedirJSON("/api/instancia", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                originales: inputOriginales.value,
                ruta: inputRuta.value,
                continuar: continuar,
            }),
        });
        if (status === 409 && datos.estado === "con_contenido") {
            mostrarAvisoContenido(true);
            return;
        }
        if (!ok) {
            mostrarError(datos.error || "Error al crear la instancia.");
            return;
        }
        await iniciarMapeo();
    }

    async function abrirInstanciaPorRuta(ruta) {
        limpiarError();
        const { ok, datos } = await window.pedirJSON("/api/instancia/abrir", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ruta: ruta }),
        });
        if (!ok) {
            mostrarError(datos.error || "No se pudo abrir la instancia.");
            return;
        }
        inputRuta.value = ruta;
        if (datos.estado === "creada" || datos.estado === "mapeada") {
            await iniciarMapeo();
        } else if (datos.estado === "organizada" || datos.estado === "terminada") {
            window.location.href = "/final";
        } else {
            window.location.href = "/revision";
        }
    }

    btnElegirOriginales.addEventListener("click", () => {
        window.abrirSelectorCarpeta(
            "Elegir carpeta de fotos originales",
            inputOriginales.value,
            (ruta) => {
                inputOriginales.value = ruta;
                actualizarBotonCrear();
            }
        );
    });

    btnElegirInstancia.addEventListener("click", () => {
        window.abrirSelectorCarpeta(
            "Elegir carpeta de trabajo",
            inputRuta.value,
            (ruta) => {
                inputRuta.value = ruta;
                mostrarAvisoContenido(false);
                actualizarBotonCrear();
            }
        );
    });

    if (btnNuevaCarpetaTrabajo) {
        btnNuevaCarpetaTrabajo.addEventListener("click", () => {
            window.abrirSelectorCarpeta(
                "Crear carpeta de trabajo",
                inputRuta.value,
                (ruta) => {
                    inputRuta.value = ruta;
                    mostrarAvisoContenido(false);
                    actualizarBotonCrear();
                }
            );
            const btnNueva = document.getElementById("selector-btn-nueva");
            if (btnNueva) {
                btnNueva.click();
            }
        });
    }

    btnCrear.addEventListener("click", () => crearInstancia(false));
    btnContinuar.addEventListener("click", () => crearInstancia(true));
    btnCambiarRuta.addEventListener("click", () => {
        mostrarAvisoContenido(false);
        btnElegirInstancia.click();
    });

    btnAbrir.addEventListener("click", async () => {
        limpiarError();
        const rutaEscrita = inputReabrir ? inputReabrir.value.trim() : "";
        if (rutaEscrita) {
            await abrirInstanciaPorRuta(rutaEscrita);
            return;
        }
        window.abrirSelectorCarpeta(
            "Reabrir instancia existente",
            inputRuta.value,
            async (ruta) => {
                if (inputReabrir) {
                    inputReabrir.value = ruta;
                }
                await abrirInstanciaPorRuta(ruta);
            }
        );
    });

    actualizarBotonCrear();
})();
