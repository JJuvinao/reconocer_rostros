(function () {
    var CLAVE = "org_tema";
    var tema = null;
    try {
        var guardado = window.localStorage.getItem(CLAVE);
        if (guardado === "claro" || guardado === "oscuro") {
            tema = guardado;
        }
    } catch (err) {
        tema = null;
    }
    if (!tema) {
        var prefiereOscuro = window.matchMedia &&
            window.matchMedia("(prefers-color-scheme: dark)").matches;
        tema = prefiereOscuro ? "oscuro" : "claro";
    }
    document.documentElement.setAttribute("data-tema", tema);
})();
