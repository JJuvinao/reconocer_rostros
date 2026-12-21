(function () {
    const CLAVE_PUNTOS = "rev_ver_puntos";
    const MOTIVOS = {
        muy_pequeno: "Rostro muy pequeño",
        borroso: "Borroso",
        oscuro: "Muy oscuro",
        sobreexpuesto: "Sobreexpuesto",
        sin_puntos: "Sin puntos faciales",
        sin_huella: "Sin huella facial",
    };

    const chkPuntos = document.getElementById("chk-puntos-rev");
    const panelPerdidos = document.getElementById("panel-datos-perdidos");
    const btnVolverMapear = document.getElementById("btn-volver-mapear");
    const progresoRemapeo = document.getElementById("progreso-remapeo");
    const mensajeError = document.getElementById("mensaje-error");

    // Encendido por defecto en revisión del mapeo
    if (chkPuntos) {
        try {
            const guardado = window.localStorage.getItem(CLAVE_PUNTOS);
            chkPuntos.checked = guardado === null ? true : guardado === "1";
        } catch (err) {
            chkPuntos.checked = true;
        }
    }

    function urlMiniatura(base) {
        if (!base) {
            return "";
        }
        const sep = base.includes("?") ? "&" : "?";
        const conPuntos = chkPuntos ? chkPuntos.checked : true;
        return `${base}${sep}puntos=${conPuntos ? "1" : "0"}`;
    }

    if (chkPuntos) {
        chkPuntos.addEventListener("change", () => {
            try {
                window.localStorage.setItem(CLAVE_PUNTOS, chkPuntos.checked ? "1" : "0");
            } catch (err) {
                // ignorar si localStorage no está disponible
            }
            const imgs = document.querySelectorAll("img[data-miniatura]");
            for (const img of imgs) {
                img.src = urlMiniatura(img.dataset.miniatura);
            }
        });
    }

    function mostrarError(texto) {
        mensajeError.textContent = texto;
        mensajeError.classList.remove("oculto");
    }

    function mostrarDatosPerdidos() {
        panelPerdidos.classList.remove("oculto");
    }

    function crearTarjetaFoto(foto) {
        const tarjeta = document.createElement("article");
        const tieneFallo = foto.estado === "error" || foto.estado === "sin_rostro" || foto.estado === "con_fallos";
        tarjeta.className = tieneFallo ? "rev-foto-tarjeta fallo" : "rev-foto-tarjeta";
        tarjeta.tabIndex = 0;
        tarjeta.setAttribute("role", "button");
        const nombreMostrar = foto.nombre || foto.ruta_relativa;
        tarjeta.setAttribute("aria-label", `Ver foto ${nombreMostrar}`);

        const abrir = () => {
            if (typeof window.abrirFoto === "function" && foto.foto_url) {
                window.abrirFoto(foto.foto_url, nombreMostrar);
            }
        };
        tarjeta.addEventListener("click", abrir);
        tarjeta.addEventListener("keydown", (ev) => {
            if (ev.key === "Enter" || ev.key === " ") {
                ev.preventDefault();
                abrir();
            }
        });

        const nombre = document.createElement("p");
        nombre.className = "foto-nombre";
        nombre.textContent = nombreMostrar;
        tarjeta.appendChild(nombre);

        if (foto.estado === "error" || foto.estado === "sin_rostro") {
            const detalle = document.createElement("p");
            detalle.className = "motivo";
            detalle.textContent =
                foto.estado === "sin_rostro"
                    ? "No se detectaron rostros"
                    : `Error: ${foto.motivo || "No se pudo abrir"}`;
            tarjeta.appendChild(detalle);
            return tarjeta;
        }

        const contMiniaturas = document.createElement("div");
        contMiniaturas.className = "rev-miniaturas";

        for (const rostro of foto.rostros) {
            const item = document.createElement("div");
            item.className =
                rostro.estado === "fallido"
                    ? "rev-rostro rev-rostro-fallido"
                    : "rev-rostro";

            const img = document.createElement("img");
            img.className = "cara";
            img.loading = "lazy";
            img.dataset.miniatura = rostro.miniatura_url;
            img.src = urlMiniatura(rostro.miniatura_url);
            img.alt = nombreMostrar;
            item.appendChild(img);

            if (rostro.estado === "fallido") {
                const span = document.createElement("span");
                span.className = "motivo";
                span.textContent = MOTIVOS[rostro.motivo] || rostro.motivo || "Fallido";
                item.appendChild(span);
            } else if (rostro.aviso === "sin_puntos") {
                const span = document.createElement("span");
                span.className = "chip";
                span.textContent = "sin puntos";
                item.appendChild(span);
            } else if (rostro.aviso === "duplicado") {
                const span = document.createElement("span");
                span.className = "chip";
                span.textContent = "duplicado (excluido)";
                item.appendChild(span);
            }

            contMiniaturas.appendChild(item);
        }

        tarjeta.appendChild(contMiniaturas);
        return tarjeta;
    }

    function renderLista(contenedor, fotos) {
        while (contenedor.firstChild) {
            contenedor.removeChild(contenedor.firstChild);
        }
        if (fotos.length === 0) {
            const vacio = document.createElement("p");
            vacio.className = "ayuda";
            vacio.textContent = "Sin fotos en esta sección.";
            contenedor.appendChild(vacio);
            return;
        }
        for (const foto of fotos) {
            contenedor.appendChild(crearTarjetaFoto(foto));
        }
    }

    async function cargarRevision() {
        const { ok, datos } = await window.pedirJSON("/api/revision");
        if (!ok) {
            if (datos.codigo === "datos_perdidos") {
                mostrarDatosPerdidos();
                return;
            }
            mostrarError(datos.error || "No se pudo cargar la revisión.");
            return;
        }

        const r = datos.resumen;
        const problemas = (r.fallidas_grupales || 0) + (r.fallidas_individuales || 0) + (r.sin_rostro_o_error || 0);
        const totalRostros = r.rostros || 0;

        document.getElementById("stat-total").textContent = String(r.total);
        document.getElementById("stat-bien").textContent = String(r.bien);
        document.getElementById("stat-problemas").textContent = String(problemas);
        document.getElementById("stat-rostros").textContent = String(totalRostros);

        document.getElementById("resumen-texto").textContent =
            `Total: ${r.total} fotos · Correctas: ${r.bien} · Con problemas: ${problemas} · Rostros encontrados: ${totalRostros}`;

        document.getElementById("conteo-bien").textContent = String(r.bien);
        document.getElementById("conteo-grupales").textContent = String(r.fallidas_grupales);
        document.getElementById("conteo-individuales").textContent = String(r.fallidas_individuales);
        document.getElementById("conteo-sin-rostro").textContent = String(r.sin_rostro_o_error);

        renderLista(document.getElementById("lista-bien"), datos.bien);
        renderLista(document.getElementById("lista-grupales"), datos.fallidas_grupales);
        renderLista(document.getElementById("lista-individuales"), datos.fallidas_individuales);
        renderLista(document.getElementById("lista-sin-rostro"), datos.sin_rostro_o_error);
    }

    document
        .getElementById("btn-continuar-comparacion")
        .addEventListener("click", async () => {
            const { ok, datos } = await window.pedirJSON("/api/comparacion/iniciar", {
                method: "POST",
            });
            if (!ok) {
                if (datos.codigo === "datos_perdidos") {
                    mostrarDatosPerdidos();
                    return;
                }
                mostrarError(datos.error || "No se pudo iniciar la comparación.");
                return;
            }
            window.location.href = "/final";
        });

    btnVolverMapear.addEventListener("click", async () => {
        btnVolverMapear.disabled = true;
        const reinicio = await window.pedirJSON("/api/instancia/reiniciar-mapeo", {
            method: "POST",
        });
        if (!reinicio.ok) {
            mostrarError(reinicio.datos.error || "No se pudo reiniciar el mapeo.");
            btnVolverMapear.disabled = false;
            return;
        }
        const inicio = await window.pedirJSON("/api/mapeo/iniciar", { method: "POST" });
        if (!inicio.ok) {
            mostrarError(inicio.datos.error || "No se pudo relanzar el mapeo.");
            btnVolverMapear.disabled = false;
            return;
        }
        progresoRemapeo.classList.remove("oculto");
        const timer = setInterval(async () => {
            const est = await window.pedirJSON("/api/mapeo/estado");
            if (!est.ok) {
                clearInterval(timer);
                mostrarError(est.datos.error || "Error consultando el mapeo.");
                return;
            }
            progresoRemapeo.textContent =
                `${est.datos.hechas || 0} de ${est.datos.total || 0} fotos procesadas`;
            if (est.datos.error) {
                clearInterval(timer);
                mostrarError(est.datos.error);
            } else if (est.datos.terminado) {
                clearInterval(timer);
                window.location.reload();
            }
        }, 400);
    });

    cargarRevision();
})();
