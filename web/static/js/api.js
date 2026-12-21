(function () {
    window.pedirJSON = async function (url, opciones) {
        let resp;
        try {
            resp = await fetch(url, opciones);
        } catch (err) {
            return {
                ok: false,
                status: 0,
                datos: { error: "No se pudo conectar con el servidor." },
            };
        }

        let texto = "";
        try {
            texto = await resp.text();
        } catch (err) {
            return {
                ok: false,
                status: resp.status,
                datos: { error: "No se pudo leer la respuesta del servidor." },
            };
        }

        if (!texto) {
            return { ok: resp.ok, status: resp.status, datos: {} };
        }

        try {
            const datos = JSON.parse(texto);
            return { ok: resp.ok, status: resp.status, datos: datos };
        } catch (err) {
            return {
                ok: false,
                status: resp.status,
                datos: {
                    error: `Respuesta inesperada del servidor (código ${resp.status}).`,
                },
            };
        }
    };
})();
