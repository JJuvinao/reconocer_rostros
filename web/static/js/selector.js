(function () {
    const modal = document.getElementById("modal-selector");
    const tituloModal = document.getElementById("selector-titulo");
    const selectRaiz = document.getElementById("selector-raiz");
    const btnInicio = document.getElementById("selector-btn-inicio");
    const btnSubir = document.getElementById("selector-btn-subir");
    const rutaActualEl = document.getElementById("selector-ruta-actual");
    const listaEl = document.getElementById("selector-lista");
    const apoyoEl = document.getElementById("selector-apoyo");
    const errorEl = document.getElementById("selector-error");
    const btnNueva = document.getElementById("selector-btn-nueva");
    const cajaNueva = document.getElementById("selector-nueva-caja");
    const inputNueva = document.getElementById("selector-input-nueva");
    const btnCrearNueva = document.getElementById("selector-btn-crear-nueva");
    const btnSeleccionar = document.getElementById("selector-btn-seleccionar");
    const btnCancelar = document.getElementById("selector-btn-cancelar");

    let rutaActual = "";
    let rutaPadre = null;
    let alSeleccionar = null;

    function mostrarError(texto) {
        errorEl.textContent = texto;
        errorEl.classList.remove("oculto");
    }

    function limpiarError() {
        errorEl.textContent = "";
        errorEl.classList.add("oculto");
    }

    async function cargarCarpeta(ruta) {
        limpiarError();
        const url = ruta ? `/api/carpetas?ruta=${encodeURIComponent(ruta)}` : "/api/carpetas";
        const { ok, datos } = await window.pedirJSON(url);
        if (!ok) {
            mostrarError(datos.error || "No se pudo abrir la carpeta.");
            return;
        }

        rutaActual = datos.ruta;
        rutaPadre = datos.padre;
        rutaActualEl.textContent = rutaActual;
        btnSubir.disabled = rutaPadre === null;

        if (datos.raices && datos.raices.length > 1) {
            while (selectRaiz.firstChild) {
                selectRaiz.removeChild(selectRaiz.firstChild);
            }
            for (const raiz of datos.raices) {
                const opt = document.createElement("option");
                opt.value = raiz;
                opt.textContent = raiz;
                selectRaiz.appendChild(opt);
            }
            selectRaiz.classList.remove("oculto");
        } else {
            selectRaiz.classList.add("oculto");
        }

        while (listaEl.firstChild) {
            listaEl.removeChild(listaEl.firstChild);
        }

        if (datos.carpetas.length === 0) {
            const vacio = document.createElement("p");
            vacio.className = "selector-apoyo";
            vacio.textContent = "No hay subcarpetas.";
            listaEl.appendChild(vacio);
        } else {
            for (const carpeta of datos.carpetas) {
                const btn = document.createElement("button");
                btn.type = "button";
                btn.className = "selector-item";
                btn.textContent = carpeta.nombre;
                btn.addEventListener("click", () => cargarCarpeta(carpeta.ruta));
                listaEl.appendChild(btn);
            }
        }

        const partes = [`${datos.fotos_directas} fotos en esta carpeta`];
        if (datos.es_instancia) {
            partes.push("Contiene una instancia del organizador");
        }
        apoyoEl.textContent = partes.join(" · ");
    }

    function cerrar() {
        modal.classList.add("oculto");
        cajaNueva.classList.add("oculto");
        inputNueva.value = "";
        alSeleccionar = null;
    }

    window.abrirSelectorCarpeta = function (titulo, rutaInicial, callback) {
        tituloModal.textContent = titulo;
        alSeleccionar = callback;
        cajaNueva.classList.add("oculto");
        inputNueva.value = "";
        modal.classList.remove("oculto");
        cargarCarpeta(rutaInicial || "");
    };

    btnInicio.addEventListener("click", () => cargarCarpeta(""));
    btnSubir.addEventListener("click", () => {
        if (rutaPadre !== null) {
            cargarCarpeta(rutaPadre);
        }
    });
    selectRaiz.addEventListener("change", () => cargarCarpeta(selectRaiz.value));

    btnNueva.addEventListener("click", () => {
        cajaNueva.classList.toggle("oculto");
        if (!cajaNueva.classList.contains("oculto")) {
            inputNueva.focus();
        }
    });

    btnCrearNueva.addEventListener("click", async () => {
        limpiarError();
        const nombre = inputNueva.value;
        const { ok, datos } = await window.pedirJSON("/api/carpetas/crear", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ruta_padre: rutaActual, nombre: nombre }),
        });
        if (!ok) {
            mostrarError(datos.error || "No se pudo crear la carpeta.");
            return;
        }
        cajaNueva.classList.add("oculto");
        inputNueva.value = "";
        await cargarCarpeta(datos.ruta);
    });

    btnSeleccionar.addEventListener("click", () => {
        const elegida = rutaActual;
        const cb = alSeleccionar;
        cerrar();
        if (cb) {
            cb(elegida);
        }
    });

    btnCancelar.addEventListener("click", cerrar);
    document.addEventListener("keydown", (ev) => {
        if (ev.key === "Escape" && !modal.classList.contains("oculto")) {
            cerrar();
        }
    });
})();
