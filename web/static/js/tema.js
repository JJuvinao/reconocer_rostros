(function () {
    const CLAVE = "org_tema";
    const btn = document.getElementById("btn-tema");
    if (!btn) {
        return;
    }

    function obtenerTema() {
        return document.documentElement.getAttribute("data-tema") === "oscuro" ? "oscuro" : "claro";
    }

    function actualizarBoton(tema) {
        const esOscuro = tema === "oscuro";
        btn.setAttribute("aria-label", esOscuro ? "Cambiar a tema claro" : "Cambiar a tema oscuro");
        btn.setAttribute("title", esOscuro ? "Cambiar a tema claro" : "Cambiar a tema oscuro");
        btn.textContent = esOscuro ? "Tema claro" : "Tema oscuro";
    }

    actualizarBoton(obtenerTema());

    btn.addEventListener("click", () => {
        const nuevo = obtenerTema() === "oscuro" ? "claro" : "oscuro";
        document.documentElement.setAttribute("data-tema", nuevo);
        try {
            window.localStorage.setItem(CLAVE, nuevo);
        } catch (err) {
            // ignorar si localStorage no está disponible
        }
        actualizarBoton(nuevo);
    });
})();
