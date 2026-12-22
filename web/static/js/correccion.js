(function () {
    const CLAVE_PUNTOS = "corr_ver_puntos";

    const tabMezclas = document.getElementById("tab-mezclas");
    const tabPares = document.getElementById("tab-pares");
    const tabSinRostro = document.getElementById("tab-sin-rostro");
    const tabRevisar = document.getElementById("tab-revisar");
    const vistaMezclas = document.getElementById("vista-mezclas");
    const vistaPares = document.getElementById("vista-pares");
    const vistaSinRostro = document.getElementById("vista-sin-rostro");
    const vistaRevisar = document.getElementById("vista-revisar");
    const conteoMezclas = document.getElementById("conteo-mezclas");
    const conteoPares = document.getElementById("conteo-pares");
    const conteoSinRostro = document.getElementById("conteo-sin-rostro");
    const conteoRevisar = document.getElementById("conteo-revisar");
    const estadoCorr = document.getElementById("estado-corr");
    const avisoCorr = document.getElementById("aviso-corr");
    const avisoCorrTexto = document.getElementById("aviso-corr-texto");
    const errorCorr = document.getElementById("error-corr");
    const chkPuntos = document.getElementById("chk-puntos");
    const btnDeshacer = document.getElementById("btn-deshacer");
    const barraSeleccion = document.getElementById("barra-seleccion");
    const textoSeleccion = document.getElementById("texto-seleccion");
    const btnLimpiarSel = document.getElementById("btn-limpiar-sel");
    const btnMover = document.getElementById("btn-mover-por-organizar");
    const confGrupal = document.getElementById("confirmacion-grupal");
    const textoConfGrupal = document.getElementById("texto-confirmacion-grupal");
    const btnCancelarGrupal = document.getElementById("btn-cancelar-grupal");
    const btnConfirmarGrupal = document.getElementById("btn-confirmar-grupal");
    const seccionOrganizar = document.getElementById("seccion-organizar");
    const conteoPendientes = document.getElementById("conteo-pendientes");
    const bloqueSeguras = document.getElementById("bloque-seguras");
    const listaSeguras = document.getElementById("lista-seguras");
    const btnAceptarSeguras = document.getElementById("btn-aceptar-seguras");
    const bloqueAyuda = document.getElementById("bloque-ayuda");
    const listaAyuda = document.getElementById("lista-ayuda");
    const listaCarpetasCorr = document.getElementById("lista-carpetas-corr");
    const listaSinRostro = document.getElementById("lista-sin-rostro-corr");
    const listaRevisar = document.getElementById("lista-revisar-corr");
    const filtroCarpetaPares = document.getElementById("filtro-carpeta-pares");
    const textoFiltroPares = document.getElementById("texto-filtro-pares");
    const btnParAnterior = document.getElementById("btn-par-anterior");
    const btnParSiguiente = document.getElementById("btn-par-siguiente");
    const listaPares = document.getElementById("lista-pares");
    const selectA = document.getElementById("select-carpeta-a");
    const selectB = document.getElementById("select-carpeta-b");
    const btnJuntarManual = document.getElementById("btn-juntar-manual");
    const confJuntar = document.getElementById("confirmacion-juntar");
    const textoConfJuntar = document.getElementById("texto-confirmacion-juntar");
    const btnCancelarJuntar = document.getElementById("btn-cancelar-juntar");
    const btnConfirmarJuntar = document.getElementById("btn-confirmar-juntar");

    let versionActual = 0;
    let carpetasDatos = [];
    let personasDatos = [];
    let sinRostroDatos = [];
    let revisarDatos = [];
    let paresDatos = [];
    let pendientesCount = 0;
    let filtroParesActual = "";
    let indiceParActual = 0;
    const seleccion = new Map();
    const segurasMarcadas = new Map();

    try {
        chkPuntos.checked = localStorage.getItem(CLAVE_PUNTOS) === "1";
    } catch (err) {
        chkPuntos.checked = false;
    }

    function urlMiniatura(base) {
        if (!base) {
            return "";
        }
        const sep = base.includes("?") ? "&" : "?";
        return `${base}${sep}puntos=${chkPuntos.checked ? "1" : "0"}`;
    }

    function claseNivel(textoParecido) {
        if (textoParecido === "Muy parecido") {
            return "sim-alto";
        }
        if (textoParecido === "Parecido") {
            return "sim-medio";
        }
        if (textoParecido === "Poco parecido") {
            return "sim-bajo";
        }
        return "";
    }

    function abrirFoto(fotoUrl, titulo) {
        if (typeof window.abrirFoto === "function") {
            window.abrirFoto(fotoUrl, titulo);
        }
    }

    chkPuntos.addEventListener("change", () => {
        try {
            localStorage.setItem(CLAVE_PUNTOS, chkPuntos.checked ? "1" : "0");
        } catch (err) {
            // ignorar si localStorage no está disponible
        }
        const imgs = document.querySelectorAll("img[data-miniatura]");
        for (const img of imgs) {
            img.src = urlMiniatura(img.dataset.miniatura);
        }
    });

    function limpiarHijos(el) {
        while (el.firstChild) {
            el.removeChild(el.firstChild);
        }
    }

    function mostrarError(texto) {
        errorCorr.textContent = texto;
        errorCorr.classList.remove("oculto");
    }

    function limpiarError() {
        errorCorr.textContent = "";
        errorCorr.classList.add("oculto");
    }

    function crearEtiquetaParecido(texto) {
        const span = document.createElement("span");
        const clase = claseNivel(texto);
        span.className = clase ? `sim ${clase}` : "chip";
        span.textContent = texto;
        return span;
    }

    function crearImgMiniatura(minUrl, alt) {
        const img = document.createElement("img");
        img.className = "cara";
        img.loading = "lazy";
        img.alt = alt || "Rostro";
        if (minUrl && minUrl.startsWith("/api/miniatura/")) {
            img.dataset.miniatura = minUrl;
            img.src = urlMiniatura(minUrl);
        } else {
            img.src = minUrl || "";
        }
        return img;
    }

    function actualizarBarraSeleccion() {
        const n = seleccion.size;
        textoSeleccion.textContent = `${n} foto${n === 1 ? "" : "s"} seleccionada${n === 1 ? "" : "s"}`;
        btnLimpiarSel.disabled = n === 0;
        btnMover.disabled = n === 0;
        barraSeleccion.classList.toggle("vacia", n === 0);
    }

    function actualizarBotonSeguras() {
        const n = segurasMarcadas.size;
        btnAceptarSeguras.textContent = `Aceptar marcadas (${n})`;
        btnAceptarSeguras.disabled = n === 0;
    }

    function actualizarAvisoTab(esPares) {
        if (esPares && pendientesCount > 0) {
            avisoCorrTexto.textContent =
                "Te conviene resolver primero las mezclas y organizar las pendientes antes de juntar carpetas.";
            avisoCorr.classList.remove("oculto");
        } else {
            avisoCorr.classList.add("oculto");
        }
    }

    tabMezclas.addEventListener("click", () => {
        tabMezclas.setAttribute("aria-selected", "true");
        tabPares.setAttribute("aria-selected", "false");
        tabSinRostro.setAttribute("aria-selected", "false");
        tabRevisar.setAttribute("aria-selected", "false");
        vistaMezclas.classList.remove("oculto");
        vistaPares.classList.add("oculto");
        vistaSinRostro.classList.add("oculto");
        vistaRevisar.classList.add("oculto");
        actualizarAvisoTab(false);
    });

    tabPares.addEventListener("click", () => {
        tabPares.setAttribute("aria-selected", "true");
        tabMezclas.setAttribute("aria-selected", "false");
        tabSinRostro.setAttribute("aria-selected", "false");
        tabRevisar.setAttribute("aria-selected", "false");
        vistaPares.classList.remove("oculto");
        vistaMezclas.classList.add("oculto");
        vistaSinRostro.classList.add("oculto");
        vistaRevisar.classList.add("oculto");
        actualizarAvisoTab(true);
    });

    tabSinRostro.addEventListener("click", () => {
        tabSinRostro.setAttribute("aria-selected", "true");
        tabMezclas.setAttribute("aria-selected", "false");
        tabPares.setAttribute("aria-selected", "false");
        tabRevisar.setAttribute("aria-selected", "false");
        vistaSinRostro.classList.remove("oculto");
        vistaMezclas.classList.add("oculto");
        vistaPares.classList.add("oculto");
        vistaRevisar.classList.add("oculto");
        actualizarAvisoTab(false);
    });

    tabRevisar.addEventListener("click", () => {
        tabRevisar.setAttribute("aria-selected", "true");
        tabMezclas.setAttribute("aria-selected", "false");
        tabPares.setAttribute("aria-selected", "false");
        tabSinRostro.setAttribute("aria-selected", "false");
        vistaRevisar.classList.remove("oculto");
        vistaMezclas.classList.add("oculto");
        vistaPares.classList.add("oculto");
        vistaSinRostro.classList.add("oculto");
        actualizarAvisoTab(false);
    });

    btnLimpiarSel.addEventListener("click", () => {
        seleccion.clear();
        confGrupal.classList.add("oculto");
        for (const label of listaCarpetasCorr.querySelectorAll("label.rostro")) {
            label.classList.remove("sel");
            const input = label.querySelector("input[type='checkbox']");
            if (input) {
                input.checked = false;
            }
        }
        actualizarBarraSeleccion();
    });

    async function enviarAccion(url, cuerpo) {
        limpiarError();
        const { ok, status, datos } = await window.pedirJSON(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(Object.assign({ version: versionActual }, cuerpo)),
        });
        if (!ok) {
            mostrarError(
                status === 409
                    ? datos.error || "Los datos cambiaron; recargando..."
                    : datos.error || "No se pudo completar la operación."
            );
            if (status === 409) {
                await recargarTodo();
            }
            return false;
        }
        seleccion.clear();
        actualizarBarraSeleccion();
        await recargarTodo();
        return true;
    }

    btnMover.addEventListener("click", async () => {
        if (seleccion.size === 0) {
            return;
        }
        const grupales = Array.from(seleccion.values()).filter((f) => f.rostros_en_foto > 1);
        if (grupales.length > 0) {
            textoConfGrupal.textContent =
                `Incluye ${grupales.length} foto${grupales.length === 1 ? "" : "s"} grupal${grupales.length === 1 ? "" : "es"}. ¿Mover la foto entera a por_organizar?`;
            confGrupal.classList.remove("oculto");
            return;
        }
        const payload = Array.from(seleccion.values()).map((f) => ({
            foto_id: f.foto_id,
            rostro: f.rostro,
        }));
        await enviarAccion("/api/correccion/sacar", { seleccion: payload });
    });

    btnCancelarGrupal.addEventListener("click", () => {
        confGrupal.classList.add("oculto");
    });

    btnConfirmarGrupal.addEventListener("click", async () => {
        confGrupal.classList.add("oculto");
        const payload = Array.from(seleccion.values()).map((f) => ({
            foto_id: f.foto_id,
            rostro: f.rostro,
        }));
        await enviarAccion("/api/correccion/sacar", { seleccion: payload });
    });

    btnDeshacer.addEventListener("click", async () => {
        await enviarAccion("/api/correccion/deshacer", {});
    });

    btnAceptarSeguras.addEventListener("click", async () => {
        if (segurasMarcadas.size === 0) {
            return;
        }
        const destinos = {};
        for (const [fid, carpeta] of segurasMarcadas.entries()) {
            destinos[fid] = carpeta;
        }
        await enviarAccion("/api/correccion/reubicar", { destinos: destinos });
    });

    function renderCarpetas() {
        limpiarHijos(listaCarpetasCorr);
        for (const carpeta of carpetasDatos) {
            const details = document.createElement("details");
            details.className = "carpeta";
            details.open = true;

            const summary = document.createElement("summary");
            const nombreSpan = document.createElement("span");
            nombreSpan.className = "carpeta-nombre";
            nombreSpan.textContent = carpeta.nombre;

            const cuentaSpan = document.createElement("span");
            cuentaSpan.className = "carpeta-cuenta";
            cuentaSpan.textContent = `${carpeta.fotos.length} foto${carpeta.fotos.length === 1 ? "" : "s"}`;

            summary.appendChild(nombreSpan);
            summary.appendChild(cuentaSpan);
            details.appendChild(summary);

            const cuerpo = document.createElement("div");
            cuerpo.className = "carpeta-cuerpo";
            if (personasDatos.includes(carpeta.nombre)) {
                const renombrar = document.createElement("div");
                renombrar.className = "renombrar-carpeta";
                const etiquetaRenombre = document.createElement("label");
                etiquetaRenombre.className = "campo";
                const textoRenombre = document.createElement("span");
                textoRenombre.className = "campo-etiqueta";
                textoRenombre.textContent = "Nombre de la carpeta";
                const entradaRenombre = document.createElement("input");
                entradaRenombre.type = "text";
                entradaRenombre.className = "entrada";
                entradaRenombre.maxLength = 80;
                entradaRenombre.value = carpeta.nombre;
                entradaRenombre.setAttribute("aria-label", `Nuevo nombre para ${carpeta.nombre}`);
                etiquetaRenombre.appendChild(textoRenombre);
                etiquetaRenombre.appendChild(entradaRenombre);
                const btnRenombrar = document.createElement("button");
                btnRenombrar.type = "button";
                btnRenombrar.className = "btn btn-secundario";
                btnRenombrar.textContent = "Renombrar carpeta";
                btnRenombrar.addEventListener("click", async () => {
                    await enviarAccion("/api/correccion/renombrar-persona", {
                        carpeta: carpeta.nombre,
                        nuevo_nombre: entradaRenombre.value,
                    });
                });
                renombrar.appendChild(etiquetaRenombre);
                renombrar.appendChild(btnRenombrar);
                cuerpo.appendChild(renombrar);
            }
            const rejilla = document.createElement("div");
            rejilla.className = "rejilla-rostros";

            for (const foto of carpeta.fotos) {
                const label = document.createElement("label");
                label.className = seleccion.has(foto.foto_id) ? "rostro sel" : "rostro";

                const chk = document.createElement("input");
                chk.type = "checkbox";
                chk.checked = seleccion.has(foto.foto_id);
                chk.setAttribute("aria-label", `Seleccionar ${foto.nombre || foto.foto_id}`);
                chk.addEventListener("change", () => {
                    if (chk.checked) {
                        seleccion.set(foto.foto_id, foto);
                        label.classList.add("sel");
                    } else {
                        seleccion.delete(foto.foto_id);
                        label.classList.remove("sel");
                    }
                    actualizarBarraSeleccion();
                });

                const casilla = document.createElement("span");
                casilla.className = "rostro-casilla";
                casilla.setAttribute("aria-hidden", "true");

                const img = crearImgMiniatura(foto.miniatura_url, foto.nombre || foto.foto_id);

                const pie = document.createElement("div");
                pie.className = "rostro-pie";

                const nombreFoto = document.createElement("span");
                nombreFoto.className = "rostro-nombre";
                nombreFoto.textContent = foto.nombre || foto.foto_id;
                pie.appendChild(nombreFoto);

                if (foto.parecido) {
                    pie.appendChild(crearEtiquetaParecido(foto.parecido));
                }

                const btnVer = document.createElement("button");
                btnVer.type = "button";
                btnVer.className = "btn btn-secundario btn-ver";
                btnVer.textContent = "Ver foto";
                btnVer.addEventListener("click", (ev) => {
                    ev.preventDefault();
                    ev.stopPropagation();
                    abrirFoto(foto.foto_url, foto.nombre || foto.foto_id);
                });
                pie.appendChild(btnVer);

                label.appendChild(chk);
                label.appendChild(casilla);
                label.appendChild(img);
                label.appendChild(pie);
                rejilla.appendChild(label);
            }

            cuerpo.appendChild(rejilla);
            details.appendChild(cuerpo);
            listaCarpetasCorr.appendChild(details);
        }
    }

    function renderSinRostro() {
        limpiarHijos(listaSinRostro);
        conteoSinRostro.textContent = String(sinRostroDatos.length);
        if (sinRostroDatos.length === 0) {
            const vacio = document.createElement("p");
            vacio.className = "ayuda";
            vacio.textContent = "No hay fotos en la carpeta sin_rostro.";
            listaSinRostro.appendChild(vacio);
            return;
        }

        for (const foto of sinRostroDatos) {
            const tarjeta = document.createElement("article");
            tarjeta.className = "sin-rostro-tarjeta";

            const imagen = document.createElement("img");
            imagen.className = "sin-rostro-imagen";
            imagen.loading = "lazy";
            imagen.src = foto.foto_url;
            imagen.alt = foto.nombre || "Foto sin rostro";
            tarjeta.appendChild(imagen);

            const nombre = document.createElement("p");
            nombre.className = "sin-rostro-nombre";
            nombre.textContent = foto.nombre || foto.foto_id;
            tarjeta.appendChild(nombre);

            const etiqueta = document.createElement("label");
            etiqueta.className = "campo";
            const texto = document.createElement("span");
            texto.className = "campo-etiqueta";
            texto.textContent = "Mover a carpeta de persona";
            etiqueta.appendChild(texto);

            const selector = document.createElement("select");
            selector.className = "selector";
            selector.setAttribute("aria-label", `Carpeta destino para ${foto.nombre || foto.foto_id}`);
            const opcionInicial = document.createElement("option");
            opcionInicial.value = "";
            opcionInicial.textContent =
                personasDatos.length > 0 ? "Selecciona una carpeta" : "No hay carpetas de personas";
            selector.appendChild(opcionInicial);
            for (const persona of personasDatos) {
                const opcion = document.createElement("option");
                opcion.value = persona;
                opcion.textContent = persona;
                selector.appendChild(opcion);
            }
            selector.disabled = personasDatos.length === 0;
            etiqueta.appendChild(selector);
            tarjeta.appendChild(etiqueta);

            const acciones = document.createElement("div");
            acciones.className = "sin-rostro-acciones";

            const btnMoverSinRostro = document.createElement("button");
            btnMoverSinRostro.type = "button";
            btnMoverSinRostro.className = "btn btn-primario";
            btnMoverSinRostro.textContent = "Ubicar foto";
            btnMoverSinRostro.disabled = true;
            selector.addEventListener("change", () => {
                btnMoverSinRostro.disabled = !selector.value;
            });
            btnMoverSinRostro.addEventListener("click", async () => {
                if (!selector.value) {
                    return;
                }
                await enviarAccion("/api/correccion/sin-rostro/reubicar", {
                    foto_id: foto.foto_id,
                    destino: selector.value,
                });
            });
            acciones.appendChild(btnMoverSinRostro);

            const btnEliminar = document.createElement("button");
            btnEliminar.type = "button";
            btnEliminar.className = "btn btn-peligro-borde";
            btnEliminar.textContent = "Eliminar copia";
            btnEliminar.addEventListener("click", async () => {
                const confirmado = window.confirm(
                    `¿Quitar "${foto.nombre || foto.foto_id}" de la salida? ` +
                    "El original se conserva y puedes deshacer esta acción."
                );
                if (!confirmado) {
                    return;
                }
                await enviarAccion("/api/correccion/sin-rostro/eliminar", {
                    foto_id: foto.foto_id,
                });
            });
            acciones.appendChild(btnEliminar);
            tarjeta.appendChild(acciones);
            listaSinRostro.appendChild(tarjeta);
        }
    }

    function renderRevisar() {
        limpiarHijos(listaRevisar);
        conteoRevisar.textContent = String(revisarDatos.length);
        if (revisarDatos.length === 0) {
            const vacio = document.createElement("p");
            vacio.className = "ayuda";
            vacio.textContent = "No hay fotos en la carpeta revisar.";
            listaRevisar.appendChild(vacio);
            return;
        }

        for (const foto of revisarDatos) {
            const tarjeta = document.createElement("article");
            tarjeta.className = "sin-rostro-tarjeta";
            const imagen = document.createElement("img");
            imagen.className = "sin-rostro-imagen";
            imagen.loading = "lazy";
            imagen.src = foto.foto_url;
            imagen.alt = foto.nombre || "Foto por revisar";
            tarjeta.appendChild(imagen);

            const nombre = document.createElement("p");
            nombre.className = "sin-rostro-nombre";
            nombre.textContent = foto.nombre || foto.foto_id;
            tarjeta.appendChild(nombre);

            const etiqueta = document.createElement("label");
            etiqueta.className = "campo";
            const texto = document.createElement("span");
            texto.className = "campo-etiqueta";
            texto.textContent = "Mover a carpeta de persona";
            etiqueta.appendChild(texto);

            const selector = document.createElement("select");
            selector.className = "selector";
            selector.setAttribute("aria-label", `Carpeta destino para ${foto.nombre || foto.foto_id}`);
            const opcionInicial = document.createElement("option");
            opcionInicial.value = "";
            opcionInicial.textContent =
                personasDatos.length > 0 ? "Selecciona una carpeta" : "No hay carpetas de personas";
            selector.appendChild(opcionInicial);
            for (const persona of personasDatos) {
                const opcion = document.createElement("option");
                opcion.value = persona;
                opcion.textContent = persona;
                selector.appendChild(opcion);
            }
            selector.disabled = personasDatos.length === 0;
            etiqueta.appendChild(selector);
            tarjeta.appendChild(etiqueta);

            const btnMoverRevisar = document.createElement("button");
            btnMoverRevisar.type = "button";
            btnMoverRevisar.className = "btn btn-primario";
            btnMoverRevisar.textContent = "Ubicar foto";
            btnMoverRevisar.disabled = true;
            selector.addEventListener("change", () => {
                btnMoverRevisar.disabled = !selector.value;
            });
            btnMoverRevisar.addEventListener("click", async () => {
                if (!selector.value) {
                    return;
                }
                await enviarAccion("/api/correccion/revisar/reubicar", {
                    foto_id: foto.foto_id,
                    destino: selector.value,
                });
            });
            tarjeta.appendChild(btnMoverRevisar);
            listaRevisar.appendChild(tarjeta);
        }
    }

    function renderPropuestas(propuestas) {
        pendientesCount = propuestas.length;
        conteoPendientes.textContent = String(pendientesCount);
        conteoMezclas.textContent = String(pendientesCount);

        if (pendientesCount === 0) {
            seccionOrganizar.classList.add("oculto");
            return;
        }
        seccionOrganizar.classList.remove("oculto");

        const seguras = propuestas.filter((p) => p.segura && p.candidatas.length > 0);
        const ayuda = propuestas.filter((p) => !p.segura || p.candidatas.length === 0);

        segurasMarcadas.clear();
        limpiarHijos(listaSeguras);
        if (seguras.length > 0) {
            bloqueSeguras.classList.remove("oculto");
            for (const p of seguras) {
                const cand = p.candidatas[0];
                segurasMarcadas.set(p.foto_id, cand.carpeta);

                const li = document.createElement("li");
                li.className = "coinc";

                const chk = document.createElement("input");
                chk.type = "checkbox";
                chk.checked = true;
                chk.setAttribute("aria-label", `Aceptar ${p.nombre || p.foto_id} en ${cand.carpeta}`);
                chk.addEventListener("change", () => {
                    if (chk.checked) {
                        segurasMarcadas.set(p.foto_id, cand.carpeta);
                    } else {
                        segurasMarcadas.delete(p.foto_id);
                    }
                    actualizarBotonSeguras();
                });

                const imgOrigen = crearImgMiniatura(p.miniatura_url, p.nombre || p.foto_id);
                const flecha = document.createElement("span");
                flecha.className = "flecha";
                flecha.setAttribute("aria-hidden", "true");
                flecha.textContent = "→";
                const imgDest = crearImgMiniatura(cand.miniatura_url, cand.carpeta);

                const detalle = document.createElement("div");
                detalle.className = "detalle";
                const b = document.createElement("b");
                b.textContent = cand.carpeta;
                const nom = document.createElement("span");
                nom.className = "foto-nombre";
                nom.textContent = p.nombre || p.foto_id;
                detalle.appendChild(b);
                detalle.appendChild(nom);
                if (cand.parecido) {
                    detalle.appendChild(crearEtiquetaParecido(cand.parecido));
                }

                li.appendChild(chk);
                li.appendChild(imgOrigen);
                li.appendChild(flecha);
                li.appendChild(imgDest);
                li.appendChild(detalle);
                listaSeguras.appendChild(li);
            }
        } else {
            bloqueSeguras.classList.add("oculto");
        }
        actualizarBotonSeguras();

        limpiarHijos(listaAyuda);
        if (ayuda.length > 0) {
            bloqueAyuda.classList.remove("oculto");
            for (const p of ayuda) {
                const caso = document.createElement("article");
                caso.className = "ayuda-caso";

                const origen = document.createElement("div");
                origen.className = "ayuda-origen";
                origen.appendChild(crearImgMiniatura(p.miniatura_url, p.nombre || p.foto_id));
                const nom = document.createElement("p");
                nom.className = "foto-nombre";
                nom.textContent = p.nombre || p.foto_id;
                origen.appendChild(nom);
                const btnVer = document.createElement("button");
                btnVer.type = "button";
                btnVer.className = "btn btn-secundario btn-chico";
                btnVer.textContent = "Ver foto";
                btnVer.addEventListener("click", () => abrirFoto(p.foto_url, p.nombre || p.foto_id));
                origen.appendChild(btnVer);

                const contCands = document.createElement("div");
                contCands.className = "ayuda-candidatos";

                if (p.candidatas.length > 0) {
                    const rejillaCands = document.createElement("div");
                    rejillaCands.className = "candidatos";
                    for (const c of p.candidatas) {
                        const btnC = document.createElement("button");
                        btnC.type = "button";
                        btnC.className = "candidato";
                        btnC.appendChild(crearImgMiniatura(c.miniatura_url, c.carpeta));
                        const nombreC = document.createElement("span");
                        nombreC.className = "rostro-nombre";
                        nombreC.textContent = c.carpeta;
                        btnC.appendChild(nombreC);
                        if (c.parecido) {
                            btnC.appendChild(crearEtiquetaParecido(c.parecido));
                        }
                        btnC.addEventListener("click", async () => {
                            const destinos = {};
                            destinos[p.foto_id] = c.carpeta;
                            await enviarAccion("/api/correccion/reubicar", { destinos: destinos });
                        });
                        rejillaCands.appendChild(btnC);
                    }
                    contCands.appendChild(rejillaCands);
                } else {
                    const vacio = document.createElement("p");
                    vacio.className = "ayuda";
                    vacio.textContent = "No se encontraron carpetas parecidas.";
                    contCands.appendChild(vacio);
                }

                const acciones = document.createElement("div");
                acciones.className = "ayuda-acciones";
                const btnNueva = document.createElement("button");
                btnNueva.type = "button";
                btnNueva.className = "btn btn-secundario";
                btnNueva.textContent = "Persona nueva";
                btnNueva.addEventListener("click", async () => {
                    const destinos = {};
                    destinos[p.foto_id] = null;
                    await enviarAccion("/api/correccion/reubicar", { destinos: destinos });
                });
                const btnDejar = document.createElement("button");
                btnDejar.type = "button";
                btnDejar.className = "btn btn-texto";
                btnDejar.textContent = "Dejar pendiente";
                btnDejar.addEventListener("click", () => {
                    caso.classList.add("oculto");
                });
                acciones.appendChild(btnNueva);
                acciones.appendChild(btnDejar);
                contCands.appendChild(acciones);

                caso.appendChild(origen);
                caso.appendChild(contCands);
                listaAyuda.appendChild(caso);
            }
        } else {
            bloqueAyuda.classList.add("oculto");
        }
    }

    function actualizarSelectoresCarpetas() {
        const nombres = carpetasDatos.map((c) => c.nombre);
        const previoFiltro = filtroParesActual;
        limpiarHijos(filtroCarpetaPares);
        const optTodas = document.createElement("option");
        optTodas.value = "";
        optTodas.textContent = "Todas las carpetas";
        filtroCarpetaPares.appendChild(optTodas);

        limpiarHijos(selectA);
        limpiarHijos(selectB);

        for (const c of carpetasDatos) {
            const texto = `${c.nombre} (${c.fotos.length} foto${c.fotos.length === 1 ? "" : "s"})`;

            const optF = document.createElement("option");
            optF.value = c.nombre;
            optF.textContent = texto;
            filtroCarpetaPares.appendChild(optF);

            const optA = document.createElement("option");
            optA.value = c.nombre;
            optA.textContent = texto;
            selectA.appendChild(optA);

            const optB = document.createElement("option");
            optB.value = c.nombre;
            optB.textContent = texto;
            selectB.appendChild(optB);
        }

        if (nombres.includes(previoFiltro)) {
            filtroCarpetaPares.value = previoFiltro;
        } else {
            filtroParesActual = "";
            filtroCarpetaPares.value = "";
        }
    }

    function obtenerParesVisibles() {
        if (!filtroParesActual) {
            return paresDatos;
        }
        return paresDatos
            .filter((p) => p.a === filtroParesActual || p.b === filtroParesActual)
            .map((p) => {
                if (p.b === filtroParesActual) {
                    return {
                        a: p.b,
                        b: p.a,
                        parecido: p.parecido,
                        muestras_a: p.muestras_b,
                        muestras_b: p.muestras_a,
                    };
                }
                return p;
            });
    }

    function renderPares() {
        conteoPares.textContent = String(paresDatos.length);
        const visibles = obtenerParesVisibles();
        limpiarHijos(listaPares);

        if (visibles.length === 0) {
            textoFiltroPares.textContent = "0 pares";
            btnParAnterior.disabled = true;
            btnParSiguiente.disabled = true;
            const estado = document.createElement("div");
            estado.className = "estado";
            const h3 = document.createElement("h3");
            h3.textContent = "No hay pares sugeridos por el momento.";
            estado.appendChild(h3);
            listaPares.appendChild(estado);
            return;
        }

        if (indiceParActual >= visibles.length) {
            indiceParActual = 0;
        }
        if (indiceParActual < 0) {
            indiceParActual = visibles.length - 1;
        }

        textoFiltroPares.textContent = `Mostrando ${indiceParActual + 1} de ${visibles.length} pares`;
        btnParAnterior.disabled = visibles.length <= 1;
        btnParSiguiente.disabled = visibles.length <= 1;

        const par = visibles[indiceParActual];
        const card = document.createElement("article");
        card.className = "par";

        const cab = document.createElement("div");
        cab.className = "par-cab";
        const h2 = document.createElement("h2");
        const spanA = document.createElement("span");
        spanA.className = "nombres";
        spanA.textContent = par.a;
        const sep = document.createElement("span");
        sep.className = "sep";
        sep.textContent = " y ";
        const spanB = document.createElement("span");
        spanB.className = "nombres";
        spanB.textContent = par.b;
        h2.appendChild(spanA);
        h2.appendChild(sep);
        h2.appendChild(spanB);
        cab.appendChild(h2);
        if (par.parecido) {
            cab.appendChild(crearEtiquetaParecido(par.parecido));
        }

        const grupos = document.createElement("div");
        grupos.className = "par-grupos";

        function construirLado(nombre, muestras) {
            const lado = document.createElement("div");
            lado.className = "par-grupo";
            const h3 = document.createElement("h3");
            h3.textContent = nombre;
            const caras = document.createElement("div");
            caras.className = "par-caras";
            for (const m of muestras) {
                const wrap = document.createElement("div");
                wrap.className = "rostro-fijo";
                const img = crearImgMiniatura(m.miniatura_url, m.nombre || m.foto_id);
                img.addEventListener("click", () => abrirFoto(m.foto_url, m.nombre || m.foto_id));
                wrap.appendChild(img);
                caras.appendChild(wrap);
            }
            lado.appendChild(h3);
            lado.appendChild(caras);
            return lado;
        }

        const vs = document.createElement("div");
        vs.className = "par-vs";
        vs.textContent = "vs";

        grupos.appendChild(construirLado(par.a, par.muestras_a));
        grupos.appendChild(vs);
        grupos.appendChild(construirLado(par.b, par.muestras_b));

        const acciones = document.createElement("div");
        acciones.className = "par-acciones";
        const btnMisma = document.createElement("button");
        btnMisma.type = "button";
        btnMisma.className = "btn btn-primario";
        btnMisma.textContent = "Son la misma";
        btnMisma.addEventListener("click", async () => {
            await enviarAccion("/api/correccion/juntar", { a: par.a, b: par.b });
        });
        const btnDistinta = document.createElement("button");
        btnDistinta.type = "button";
        btnDistinta.className = "btn btn-secundario";
        btnDistinta.textContent = "Son distintas";
        btnDistinta.addEventListener("click", async () => {
            await enviarAccion("/api/correccion/distintas", { a: par.a, b: par.b });
        });
        const btnDespues = document.createElement("button");
        btnDespues.type = "button";
        btnDespues.className = "btn btn-texto";
        btnDespues.textContent = "Después";
        btnDespues.addEventListener("click", () => {
            indiceParActual += 1;
            if (indiceParActual >= visibles.length) {
                indiceParActual = 0;
            }
            renderPares();
        });

        acciones.appendChild(btnMisma);
        acciones.appendChild(btnDistinta);
        acciones.appendChild(btnDespues);

        card.appendChild(cab);
        card.appendChild(grupos);
        card.appendChild(acciones);
        listaPares.appendChild(card);
    }

    filtroCarpetaPares.addEventListener("change", () => {
        filtroParesActual = filtroCarpetaPares.value;
        indiceParActual = 0;
        renderPares();
    });

    btnParAnterior.addEventListener("click", () => {
        const visibles = obtenerParesVisibles();
        if (visibles.length === 0) {
            return;
        }
        indiceParActual -= 1;
        if (indiceParActual < 0) {
            indiceParActual = visibles.length - 1;
        }
        renderPares();
    });

    btnParSiguiente.addEventListener("click", () => {
        const visibles = obtenerParesVisibles();
        if (visibles.length === 0) {
            return;
        }
        indiceParActual += 1;
        if (indiceParActual >= visibles.length) {
            indiceParActual = 0;
        }
        renderPares();
    });

    document.addEventListener("keydown", (ev) => {
        if (vistaPares.classList.contains("oculto")) {
            return;
        }
        const tag = ev.target && ev.target.tagName ? ev.target.tagName.toLowerCase() : "";
        if (tag === "input" || tag === "select" || tag === "textarea") {
            return;
        }
        const visibles = obtenerParesVisibles();
        if (visibles.length <= 1) {
            return;
        }
        if (ev.key === "ArrowLeft") {
            indiceParActual -= 1;
            if (indiceParActual < 0) {
                indiceParActual = visibles.length - 1;
            }
            renderPares();
        } else if (ev.key === "ArrowRight") {
            indiceParActual += 1;
            if (indiceParActual >= visibles.length) {
                indiceParActual = 0;
            }
            renderPares();
        }
    });

    btnJuntarManual.addEventListener("click", () => {
        const a = selectA.value;
        const b = selectB.value;
        if (!a || !b || a === b) {
            mostrarError("Elige dos carpetas distintas para juntar.");
            return;
        }
        limpiarError();
        textoConfJuntar.textContent =
            `Se unirán ${a} y ${b} en una sola carpeta. Puedes deshacerlo con el botón Deshacer.`;
        confJuntar.classList.remove("oculto");
    });

    btnCancelarJuntar.addEventListener("click", () => {
        confJuntar.classList.add("oculto");
    });

    btnConfirmarJuntar.addEventListener("click", async () => {
        const a = selectA.value;
        const b = selectB.value;
        confJuntar.classList.add("oculto");
        await enviarAccion("/api/correccion/juntar", { a: a, b: b });
    });

    async function recargarTodo() {
        limpiarError();
        const [rEst, rProp, rPares] = await Promise.all([
            window.pedirJSON("/api/correccion"),
            window.pedirJSON("/api/correccion/propuestas"),
            window.pedirJSON("/api/correccion/pares"),
        ]);

        if (!rEst.ok) {
            mostrarError(rEst.datos.error || "No se pudo cargar la corrección.");
            return;
        }

        versionActual = rEst.datos.version;
        estadoCorr.textContent = `Versión ${versionActual}`;
        btnDeshacer.disabled = !rEst.datos.puede_deshacer;
        carpetasDatos = rEst.datos.carpetas || [];
        personasDatos = rEst.datos.personas || [];
        sinRostroDatos = rEst.datos.sin_rostro || [];
        revisarDatos = rEst.datos.revisar || [];
        renderCarpetas();
        renderSinRostro();
        renderRevisar();
        actualizarSelectoresCarpetas();

        if (rProp.ok) {
            renderPropuestas(rProp.datos.propuestas || []);
        }
        if (rPares.ok) {
            paresDatos = rPares.datos.pares || [];
            renderPares();
        }
        actualizarAvisoTab(!vistaPares.classList.contains("oculto"));
    }

    recargarTodo();
})();
