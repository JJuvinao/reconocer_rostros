(function () {
    function asegurarDialogo() {
        let dialog = document.getElementById("modal-foto");
        if (dialog) {
            return dialog;
        }
        dialog = document.createElement("dialog");
        dialog.id = "modal-foto";
        dialog.className = "modal-dialog modal-grande";
        dialog.setAttribute("aria-labelledby", "modal-foto-titulo");

        const cab = document.createElement("div");
        cab.className = "modal-cab";
        const titulo = document.createElement("h2");
        titulo.id = "modal-foto-titulo";
        titulo.className = "foto-nombre";
        const btnCerrar = document.createElement("button");
        btnCerrar.id = "btn-cerrar-modal-foto";
        btnCerrar.type = "button";
        btnCerrar.className = "btn btn-secundario";
        btnCerrar.textContent = "Cerrar";
        cab.appendChild(titulo);
        cab.appendChild(btnCerrar);

        const cuerpo = document.createElement("div");
        cuerpo.className = "modal-cuerpo visor";
        const estado = document.createElement("p");
        estado.id = "modal-foto-estado";
        estado.className = "oculto";
        const img = document.createElement("img");
        img.id = "modal-foto-img";
        img.alt = "Foto completa";
        cuerpo.appendChild(estado);
        cuerpo.appendChild(img);

        dialog.appendChild(cab);
        dialog.appendChild(cuerpo);
        document.body.appendChild(dialog);
        return dialog;
    }

    function conectarDialogo(dialog) {
        if (dialog.dataset.conectado === "1") {
            return;
        }
        dialog.dataset.conectado = "1";
        const btnCerrar = dialog.querySelector("#btn-cerrar-modal-foto");
        function cerrar() {
            if (dialog.open && typeof dialog.close === "function") {
                dialog.close();
            }
        }
        if (btnCerrar) {
            btnCerrar.addEventListener("click", cerrar);
        }
        dialog.addEventListener("click", (ev) => {
            if (ev.target === dialog) {
                cerrar();
            }
        });
    }

    window.abrirFoto = function abrirFoto(fotoUrl, titulo) {
        const dialog = asegurarDialogo();
        conectarDialogo(dialog);
        const modalFotoTitulo = dialog.querySelector("#modal-foto-titulo");
        const modalFotoEstado = dialog.querySelector("#modal-foto-estado");
        const modalFotoImg = dialog.querySelector("#modal-foto-img");

        modalFotoTitulo.textContent = titulo || "Foto";
        modalFotoEstado.textContent = "Cargando foto...";
        modalFotoEstado.classList.remove("oculto");
        modalFotoImg.classList.add("oculto");
        modalFotoImg.onload = () => {
            modalFotoEstado.classList.add("oculto");
            modalFotoImg.classList.remove("oculto");
        };
        modalFotoImg.onerror = () => {
            modalFotoEstado.textContent = "No se pudo cargar la foto.";
            modalFotoEstado.classList.remove("oculto");
            modalFotoImg.classList.add("oculto");
        };
        modalFotoImg.src = fotoUrl;
        if (!dialog.open && typeof dialog.showModal === "function") {
            dialog.showModal();
        }
    };
})();
