/* Solo para revisar las maquetas: cambia paleta y tema desde una barrita flotante.
   La app real NO lo necesita (basta con fijar data-paleta y data-tema en <html>).
   Puedes borrar este archivo y la línea <script> de cada página. */
(function () {
  var raiz = document.documentElement;
  var PALETAS = { azul: "Gris azulado", calida: "Cálida", violeta: "Violeta" };
  var TEMAS = { claro: "Claro", oscuro: "Oscuro" };

  function guardado() {
    var h = (location.hash || "").replace("#", "").split("-");
    var p = h[0], t = h[1];
    try {
      p = PALETAS[p] ? p : localStorage.getItem("fx-paleta");
      t = TEMAS[t] ? t : localStorage.getItem("fx-tema");
    } catch (e) {}
    return { p: PALETAS[p] ? p : raiz.dataset.paleta, t: TEMAS[t] ? t : raiz.dataset.tema };
  }

  function aplicar(p, t) {
    raiz.dataset.paleta = p;
    raiz.dataset.tema = t;
    try { localStorage.setItem("fx-paleta", p); localStorage.setItem("fx-tema", t); } catch (e) {}
    history.replaceState(null, "", "#" + p + "-" + t);
    var enlaces = document.querySelectorAll('a[href$=".html"]');
    for (var i = 0; i < enlaces.length; i++) {
      enlaces[i].setAttribute("href", enlaces[i].getAttribute("href").split("#")[0] + "#" + p + "-" + t);
    }
  }

  var estilo = document.createElement("style");
  estilo.textContent =
    ".vp{position:fixed;right:16px;bottom:16px;z-index:200;display:flex;gap:8px;align-items:center;padding:8px 12px;" +
    "background:var(--superficie);color:var(--texto);border:1px solid var(--borde-fuerte);border-radius:12px;box-shadow:var(--sombra-2);font:600 13px/1 var(--fuente-ui)}" +
    ".vp select{min-height:32px;padding:0 8px;border-radius:8px;border:1px solid var(--borde-fuerte);background:var(--superficie-2);color:var(--texto);font:inherit}" +
    ".vp label{display:flex;gap:6px;align-items:center}";
  document.head.appendChild(estilo);

  var s = guardado();
  var barra = document.createElement("div");
  barra.className = "vp";
  barra.innerHTML =
    '<label>Paleta <select id="vp-p"></select></label><label>Tema <select id="vp-t"></select></label>';
  document.body.appendChild(barra);
  var sp = barra.querySelector("#vp-p"), st = barra.querySelector("#vp-t");
  Object.keys(PALETAS).forEach(function (k) { sp.add(new Option(PALETAS[k], k)); });
  Object.keys(TEMAS).forEach(function (k) { st.add(new Option(TEMAS[k], k)); });
  sp.value = s.p; st.value = s.t;
  aplicar(s.p, s.t);
  sp.onchange = st.onchange = function () { aplicar(sp.value, st.value); };
})();
