/* NettPlus — comportamiento de la interfaz (03/12/2026)
   Inicio de sesión animado, tema claro/oscuro, barra lateral contraíble, avisos tipo toast,
   números que cuentan, aparición al hacer scroll, búsqueda Ctrl+K, campanita de alertas,
   carga con progreso, confeti, mapa de calor, recorrido guiado y otros detalles. */
(function () {
    "use strict";
    var raiz = document.documentElement;
    raiz.classList.add("js");
    var reducido = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    function $(s, r) { return (r || document).querySelector(s); }
    function $$(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
    function guardar(k, v) { try { localStorage.setItem(k, v); } catch (e) { } }
    function leer(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
    function escapar(t) { return String(t == null ? "" : t).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }

    /* ================= INICIO DE SESIÓN ================= */
    (function () {
        var boton = $("#ver-clave"), clave = $("#password");
        if (boton && clave) {
            boton.addEventListener("click", function () {
                var mostrar = clave.type === "password";
                clave.type = mostrar ? "text" : "password";
                boton.setAttribute("aria-pressed", mostrar ? "true" : "false");
                boton.setAttribute("aria-label", mostrar ? "Ocultar contraseña" : "Mostrar contraseña");
                boton.title = mostrar ? "Ocultar contraseña" : "Mostrar contraseña";
                boton.classList.toggle("visible", mostrar);
                clave.focus();
            });
            var aviso = $("#aviso-mayus");
            clave.addEventListener("keyup", function (e) { if (aviso && e.getModifierState) aviso.hidden = !e.getModifierState("CapsLock"); });
        }
        var form = $("#form-acceso");
        if (form) form.addEventListener("submit", function () { $("#boton-ingresar").classList.add("cargando"); });
        var caja = $("#acceso-caja");
        if (caja) caja.addEventListener("animationend", function (e) { if (e.animationName === "temblor") caja.classList.remove("temblor"); });

        // Red de fibra: puntos que flotan y se unen con líneas (canvas)
        var lienzo = $("#red-fibra");
        if (!lienzo || reducido) return;
        var ctx = lienzo.getContext("2d"), puntos = [], W = 0, H = 0, raton = { x: -999, y: -999 };
        var escala = window.devicePixelRatio || 1;
        function medir() {
            var r = lienzo.getBoundingClientRect();
            W = r.width; H = r.height;
            lienzo.width = W * escala; lienzo.height = H * escala;
            ctx.setTransform(escala, 0, 0, escala, 0, 0);
            var cantidad = Math.round((W * H) / 11000);
            puntos = [];
            for (var i = 0; i < cantidad; i++) {
                puntos.push({
                    x: Math.random() * W, y: Math.random() * H, vx: (Math.random() - .5) * .35, vy: (Math.random() - .5) * .35,
                    r: Math.random() * 1.6 + .8, c: Math.random() < .15 ? "#FDEA18" : (Math.random() < .4 ? "#73B542" : "#ffffff")
                });
            }
        }
        lienzo.parentElement.addEventListener("mousemove", function (e) { var r = lienzo.getBoundingClientRect(); raton.x = e.clientX - r.left; raton.y = e.clientY - r.top; });
        lienzo.parentElement.addEventListener("mouseleave", function () { raton.x = raton.y = -999; });
        function cuadro() {
            ctx.clearRect(0, 0, W, H);
            for (var i = 0; i < puntos.length; i++) {
                var p = puntos[i];
                p.x += p.vx; p.y += p.vy;
                if (p.x < 0 || p.x > W) p.vx *= -1;
                if (p.y < 0 || p.y > H) p.vy *= -1;
                var dxr = p.x - raton.x, dyr = p.y - raton.y, dr = Math.sqrt(dxr * dxr + dyr * dyr);
                if (dr < 110) { p.x += dxr / dr * .8; p.y += dyr / dr * .8; }
                for (var j = i + 1; j < puntos.length; j++) {
                    var q = puntos[j], dx = p.x - q.x, dy = p.y - q.y, d = dx * dx + dy * dy;
                    if (d < 12000) {
                        ctx.strokeStyle = "rgba(185, 241, 140," + (0.22 * (1 - d / 12000)).toFixed(3) + ")";
                        ctx.lineWidth = 1;
                        ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(q.x, q.y); ctx.stroke();
                    }
                }
                ctx.globalAlpha = .85; ctx.fillStyle = p.c;
                ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2); ctx.fill(); ctx.globalAlpha = 1;
            }
            requestAnimationFrame(cuadro);
        }
        medir(); cuadro();
        window.addEventListener("resize", medir);
    })();

    if (!document.body.classList.contains("con-app")) return; // lo que sigue es solo dentro del sistema

    /* ================= TEMA CLARO / OSCURO ================= */
    (function () {
        var b = $("#cambiar-tema");
        if (!b) return;
        function rotular() { b.setAttribute("aria-label", raiz.dataset.tema === "oscuro" ? "Cambiar a modo claro" : "Cambiar a modo oscuro"); }
        rotular();
        b.addEventListener("click", function () {
            var oscuro = raiz.dataset.tema !== "oscuro";
            if (oscuro) raiz.dataset.tema = "oscuro"; else delete raiz.dataset.tema;
            guardar("np-tema", oscuro ? "oscuro" : "claro");
            rotular();
        });
    })();

    /* ================= BARRA LATERAL ================= */
    (function () {
        var b = $("#contraer"), menu = $("#menu"), ind = $("#menu-indicador");
        if (b) b.addEventListener("click", function () {
            var c = raiz.classList.toggle("lateral-contraida");
            guardar("np-lateral", c ? "contraida" : "abierta");
            b.setAttribute("aria-label", c ? "Expandir menú" : "Contraer menú");
            setTimeout(mover, 260);
        });
        function mover(destino) {
            if (!menu || !ind) return;
            var a = destino || $("a.activo", menu);
            if (!a) { ind.style.height = 0; return; }
            ind.style.transform = "translateY(" + a.offsetTop + "px)";
            ind.style.height = a.offsetHeight + "px";
        }
        mover();
        if (menu) {
            $$("a", menu).forEach(function (a) {
                a.addEventListener("mouseenter", function () { mover(a); });
            });
            menu.addEventListener("mouseleave", function () { mover(); });
        }
        window.addEventListener("resize", function () { mover(); });
    })();

    /* ================= TOASTS ================= */
    $$(".toasts .mensaje").forEach(function (m, i) {
        function cerrar() { m.classList.add("saliendo"); setTimeout(function () { m.remove(); }, 320); }
        var x = $(".mensaje-cerrar", m);
        if (x) x.addEventListener("click", cerrar);
        var restante = 6000 + i * 400, inicio = Date.now(), reloj = setTimeout(cerrar, restante);
        m.addEventListener("mouseenter", function () { clearTimeout(reloj); restante -= Date.now() - inicio; });
        m.addEventListener("mouseleave", function () { inicio = Date.now(); reloj = setTimeout(cerrar, Math.max(restante, 1500)); });
    });

    /* ================= BIENVENIDA ================= */
    (function () {
        var b = $("#bienvenida");
        if (!b) return;
        b.addEventListener("click", function () { b.remove(); });
        setTimeout(function () { if (b.parentNode) b.remove(); }, 2400);
    })();

    /* ================= NÚMEROS QUE CUENTAN ================= */
    function contar(n) {
        var final = parseFloat(String(n.getAttribute("data-contar")).replace(",", "."));
        if (isNaN(final) || reducido) return;
        var decimales = (String(n.getAttribute("data-contar")).split(".")[1] || "").length;
        var dur = 1100, t0 = null;
        function paso(t) {
            if (!t0) t0 = t;
            var p = Math.min((t - t0) / dur, 1), suave = 1 - Math.pow(1 - p, 3);
            n.textContent = (final * suave).toFixed(decimales).replace(/\B(?=(\d{3})+(?!\d))/g, decimales ? "" : ".");
            if (p < 1) requestAnimationFrame(paso);
            else n.textContent = String(n.getAttribute("data-contar")).replace(/\B(?=(\d{3})+(?!\d))/g, decimales ? "" : ".");
        }
        n.textContent = "0";
        requestAnimationFrame(paso);
    }

    /* ================= APARECER AL HACER SCROLL ================= */
    (function () {
        var elementos = $$(".revelar");
        var numeros = $$("[data-contar]");
        if (!("IntersectionObserver" in window) || reducido) {
            elementos.forEach(function (e) { e.classList.add("visible"); });
        } else {
            var obs = new IntersectionObserver(function (entradas) {
                entradas.forEach(function (e) {
                    if (!e.isIntersecting) return;
                    e.target.classList.add("visible");
                    obs.unobserve(e.target);
                });
            }, { threshold: .08, rootMargin: "0px 0px -30px 0px" });
            elementos.forEach(function (e, i) { if (!e.style.getPropertyValue("--i")) e.style.setProperty("--i", i % 6); obs.observe(e); });
            var obsN = new IntersectionObserver(function (entradas) {
                entradas.forEach(function (e) { if (e.isIntersecting) { contar(e.target); obsN.unobserve(e.target); } });
            }, { threshold: .4 });
            numeros.forEach(function (n) { obsN.observe(n); });
        }
        if (window.NPGraficos) window.NPGraficos.iniciar();
    })();

    /* ================= TRANSICIÓN AL CAMBIAR DE PÁGINA ================= */
    document.addEventListener("click", function (e) {
        var a = e.target.closest && e.target.closest("a[href]");
        if (!a || reducido || e.defaultPrevented || e.ctrlKey || e.metaKey || e.shiftKey || a.target || a.hasAttribute("download")) return;
        var url = a.getAttribute("href");
        if (!url || url.charAt(0) === "#" || url.indexOf("/exportar") !== -1 || a.origin !== location.origin) return;
        e.preventDefault();
        document.body.classList.add("saliendo");
        setTimeout(function () { location.href = a.href; }, 160);
    });
    window.addEventListener("pageshow", function () { document.body.classList.remove("saliendo"); });

    /* ================= FILAS QUE ABREN LA FICHA ================= */
    $$("tr[data-href]").forEach(function (tr) {
        tr.addEventListener("click", function (e) { if (!e.target.closest("a, button, input, form")) location.href = tr.dataset.href; });
    });

    /* ================= SELECTS QUE SE ENVÍAN SOLOS ================= */
    $$("select[data-auto-enviar]").forEach(function (s) { s.addEventListener("change", function () { s.form.submit(); }); });

    /* ================= FILTROS QUE SE APLICAN SOLOS =================
       Listas: al elegir. Fechas y texto: tras una pausa corta. Enter: de inmediato. */
    $$("form.filtros").forEach(function (form) {
        if (form.method !== "get") return;
        var espera, clave = "nettplus-foco:" + location.pathname;
        function enviar(campo) {
            clearTimeout(espera);
            try { if (campo.id && campo.type === "text") sessionStorage.setItem(clave, campo.id); } catch (e) { }
            form.submit();
        }
        function enviarLuego(campo) { clearTimeout(espera); espera = setTimeout(function () { enviar(campo); }, 700); }
        $$("select, input", form).forEach(function (campo) {
            if (campo.type === "hidden" || campo.hasAttribute("data-auto-enviar")) return;
            if (campo.tagName === "SELECT") { campo.addEventListener("change", function () {
                // Un periodo de corte reemplaza a las fechas elegidas a mano
                if (campo.name === "periodo" && campo.value) $$("input[type=date]", form).forEach(function (f) { f.value = ""; });
                enviar(campo);
            }); return; }
            campo.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); enviar(campo); } });
            if (campo.type !== "date") { campo.addEventListener("input", function () { enviarLuego(campo); }); return; }
            campo.addEventListener("change", function () {
                if (campo.value && campo.value < "2000") return;   // año a medio escribir
                var periodo = $("[name=periodo]", form), desde = $("[name=desde]", form), hasta = $("[name=hasta]", form);
                if (periodo) periodo.value = "";
                if (desde && hasta && desde.value && hasta.value && desde.value > hasta.value) (campo === desde ? hasta : desde).value = "";
                enviarLuego(campo);
            });
        });
        // Después de buscar, el cursor vuelve al texto para seguir escribiendo
        try {
            var id = sessionStorage.getItem(clave), campo = id && document.getElementById(id);
            sessionStorage.removeItem(clave);
            if (campo && form.contains(campo)) { campo.focus(); campo.setSelectionRange(campo.value.length, campo.value.length); }
        } catch (e) { }
    });

    /* ================= CONFIRMACIONES ================= */
    $$("form[data-confirmar]").forEach(function (f) {
        f.addEventListener("submit", function (e) { if (!window.confirm(f.dataset.confirmar)) e.preventDefault(); });
    });
    $$("form[data-cargando]").forEach(function (f) {
        f.addEventListener("submit", function () { var b = $("button", f); if (b) { b.disabled = true; b.innerHTML = '<span class="girando-mini"></span> Guardando…'; } });
    });

    /* ================= BÚSQUEDA RÁPIDA (Ctrl + K) ================= */
    (function () {
        var modal = $("#modal-busqueda"), entrada = $("#texto-busqueda"), lista = $("#resultados-busqueda"), abrir = $("#abrir-busqueda");
        if (!modal) return;
        var activo = -1, resultados = [], reloj = null, ayuda = lista.innerHTML;
        var ICONOS = { personal: "M9 8.5m-3.5 0a3.5 3.5 0 1 0 7 0a3.5 3.5 0 1 0 -7 0M2.5 20c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5", defecto: "M4 7h16M4 12h16M4 17h10" };
        function mostrar() { modal.hidden = false; entrada.value = ""; lista.innerHTML = ayuda; activo = -1; setTimeout(function () { entrada.focus(); }, 30); }
        function ocultar() { modal.hidden = true; }
        if (abrir) abrir.addEventListener("click", mostrar);
        modal.addEventListener("click", function (e) { if (e.target === modal) ocultar(); });
        document.addEventListener("keydown", function (e) {
            if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); modal.hidden ? mostrar() : ocultar(); }
            else if (e.key === "Escape" && !modal.hidden) ocultar();
        });
        function resaltar(texto, q) {
            var i = texto.toLowerCase().indexOf(q.toLowerCase());
            if (i < 0 || !q) return escapar(texto);
            return escapar(texto.slice(0, i)) + "<mark>" + escapar(texto.slice(i, i + q.length)) + "</mark>" + escapar(texto.slice(i + q.length));
        }
        function pintar(q) {
            if (!resultados.length) { lista.innerHTML = '<p class="modal-ayuda">Sin resultados para «' + escapar(q) + '».</p>'; return; }
            lista.innerHTML = resultados.map(function (r, i) {
                return '<a class="resultado-busqueda' + (i === activo ? " activo" : "") + '" href="' + escapar(r.url) + '"><span class="res-icono"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="' + (ICONOS[r.icono] || ICONOS.defecto) + '"/></svg></span><span><strong>' + resaltar(r.texto, q) + "</strong><small>" + escapar(r.detalle) + '</small></span><span class="res-tipo">' + escapar(r.tipo) + "</span></a>";
            }).join("");
        }
        entrada.addEventListener("input", function () {
            var q = entrada.value.trim();
            clearTimeout(reloj);
            if (!q) { lista.innerHTML = ayuda; resultados = []; return; }
            lista.innerHTML = '<div class="esqueleto-linea"></div><div class="esqueleto-linea corta"></div>';
            reloj = setTimeout(function () {
                fetch(lista.dataset.url + "?q=" + encodeURIComponent(q), { credentials: "same-origin" })
                    .then(function (r) { return r.json(); })
                    .then(function (d) { resultados = d.resultados || []; activo = resultados.length ? 0 : -1; pintar(q); })
                    .catch(function () { lista.innerHTML = '<p class="modal-ayuda">No se pudo buscar. Intenta de nuevo.</p>'; });
            }, 180);
        });
        entrada.addEventListener("keydown", function (e) {
            if (!resultados.length) return;
            if (e.key === "ArrowDown") { e.preventDefault(); activo = (activo + 1) % resultados.length; pintar(entrada.value.trim()); }
            else if (e.key === "ArrowUp") { e.preventDefault(); activo = (activo - 1 + resultados.length) % resultados.length; pintar(entrada.value.trim()); }
            else if (e.key === "Enter" && activo >= 0) { e.preventDefault(); location.href = resultados[activo].url; }
        });
    })();

    /* ================= CAMPANITA DE ALERTAS ================= */
    (function () {
        if (!window.NP || !NP.alertas) return;
        var boton = $("#campana"), panel = $("#panel-alertas"), burbuja = $("#burbuja-alertas"), lista = $("#lista-alertas");
        var contadorMenu = $("[data-contador-alertas]");
        var cargado = false;
        function actualizar(n) {
            [burbuja, contadorMenu].forEach(function (x) { if (!x) return; x.hidden = !n; x.textContent = n > 99 ? "99+" : n; });
            if (n && boton) boton.classList.add("sonar");
        }
        function cargar() {
            return fetch(NP.alertas, { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (d) {
                actualizar(d.nuevas);
                $("#alertas-periodo").textContent = "Corte " + d.periodo;
                if (!d.alertas.length) { lista.innerHTML = '<div class="vacio pequeno">✓ No tienes alertas nuevas.</div>'; return; }
                lista.innerHTML = d.alertas.map(function (a) {
                    return '<a class="alerta-item" href="' + escapar(a.url) + '"><span class="punto-nivel ' + a.nivel + '"></span><span><strong>' + (a.nombres ? escapar(a.nombres) + " · " : "") + escapar(a.titulo) + "</strong><small>" + escapar(a.detalle) + "</small></span></a>";
                }).join("");
                cargado = true;
            }).catch(function () { });
        }
        cargar();
        if (boton) boton.addEventListener("click", function (e) {
            e.stopPropagation();
            var abrir = panel.hidden;
            panel.hidden = !abrir;
            boton.setAttribute("aria-expanded", abrir ? "true" : "false");
            if (abrir && !cargado) cargar();
        });
        document.addEventListener("click", function (e) { if (panel && !panel.hidden && !panel.contains(e.target)) { panel.hidden = true; boton.setAttribute("aria-expanded", "false"); } });
        document.addEventListener("keydown", function (e) { if (e.key === "Escape" && panel && !panel.hidden) panel.hidden = true; });
        var vistas = $("#alertas-vistas");
        if (vistas) vistas.addEventListener("click", function () {
            fetch(NP.vistas, { method: "POST", credentials: "same-origin", headers: { "X-Requested-With": "fetch" } }).then(function () { actualizar(0); cargado = false; cargar(); });
        });
    })();

    /* ================= CARGA DE ARCHIVOS (arrastrar, progreso) ================= */
    (function () {
        var zona = $("#zona-carga"), input = $("#archivo"), etiqueta = $("#archivo-elegido"), form = $("#form-carga");
        if (!zona || !input) return;
        function tamano(b) { return b > 1048576 ? (b / 1048576).toFixed(1) + " MB" : Math.ceil(b / 1024) + " KB"; }
        function mostrar() {
            var f = input.files[0];
            etiqueta.innerHTML = f ? "📄 <strong>" + escapar(f.name) + "</strong> · " + tamano(f.size) : "";
            if (f && f.size > 10 * 1048576) etiqueta.innerHTML += ' <span class="estado mal">supera 10 MB</span>';
        }
        input.addEventListener("change", mostrar);
        ["dragenter", "dragover"].forEach(function (ev) { zona.addEventListener(ev, function (e) { e.preventDefault(); zona.classList.add("arrastrando"); }); });
        ["dragleave", "drop"].forEach(function (ev) { zona.addEventListener(ev, function (e) { e.preventDefault(); zona.classList.remove("arrastrando"); }); });
        zona.addEventListener("drop", function (e) { if (e.dataTransfer.files.length) { input.files = e.dataTransfer.files; mostrar(); } });
        if (!form || !window.XMLHttpRequest || !window.FormData) return;
        form.addEventListener("submit", function (e) {
            if (!input.files.length) return;
            e.preventDefault();
            var progreso = $("#progreso"), relleno = $("#progreso-relleno"), texto = $("#progreso-texto"), boton = $("#boton-cargar");
            progreso.hidden = false; boton.disabled = true;
            var xhr = new XMLHttpRequest();
            xhr.open("POST", form.action || location.href);
            xhr.upload.addEventListener("progress", function (ev) {
                if (!ev.lengthComputable) return;
                var p = Math.round(ev.loaded * 100 / ev.total);
                relleno.style.width = p + "%"; texto.textContent = p < 100 ? "Subiendo… " + p + " %" : "Revisando el archivo…";
            });
            xhr.onload = function () { location.href = xhr.responseURL || location.href; };
            xhr.onerror = function () { form.submit(); };
            xhr.send(new FormData(form));
        });
    })();

    /* ================= CONFETI (carga perfecta) ================= */
    (function () {
        var c = $("[data-confeti]");
        if (!c || reducido) return;
        var lienzo = document.createElement("canvas"); c.appendChild(lienzo);
        var ctx = lienzo.getContext("2d"), W = lienzo.width = innerWidth, H = lienzo.height = innerHeight;
        var colores = ["#73B542", "#FDEA18", "#233A84", "#4FC3F7", "#FF8A65"], piezas = [];
        for (var i = 0; i < 160; i++) piezas.push({
            x: W / 2 + (Math.random() - .5) * 200, y: H * .35, vx: (Math.random() - .5) * 14, vy: Math.random() * -14 - 4,
            r: Math.random() * 6 + 4, c: colores[i % colores.length], g: Math.random() * Math.PI, vg: (Math.random() - .5) * .3
        });
        var t0 = Date.now();
        (function cuadro() {
            ctx.clearRect(0, 0, W, H);
            piezas.forEach(function (p) {
                p.vy += .35; p.vx *= .99; p.x += p.vx; p.y += p.vy; p.g += p.vg;
                ctx.save(); ctx.translate(p.x, p.y); ctx.rotate(p.g); ctx.fillStyle = p.c; ctx.fillRect(-p.r / 2, -p.r / 4, p.r, p.r / 2); ctx.restore();
            });
            if (Date.now() - t0 < 3500) requestAnimationFrame(cuadro); else c.remove();
        })();
    })();

    /* ================= MAPA DE CALOR (carga aparte con esqueleto) ================= */
    (function () {
        var mapa = $("#mapa-calor");
        if (!mapa) return;
        fetch(mapa.dataset.url, { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (d) {
            if (!d.filas.length) { mapa.innerHTML = '<div class="vacio">No hay colaboradores en este corte.</div>'; return; }
            var dias = ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"];
            var cab = d.fechas.map(function (f) {
                var dt = new Date(f + "T12:00:00"), finde = dt.getDay() === 0 || dt.getDay() === 6;
                return '<th class="' + (finde ? "fin-semana" : "") + '" title="' + f + '">' + dias[dt.getDay()].charAt(0).toUpperCase() + "<br>" + f.slice(8, 10) + "</th>";
            }).join("");
            var filas = d.filas.map(function (fila, i) {
                var nombre = fila.url ? '<a href="' + escapar(fila.url) + '">' + escapar(fila.nombre) + "</a>" : escapar(fila.nombre);
                var celdas = fila.celdas.map(function (c, j) {
                    var tipText = d.fechas[j].split("-").reverse().join("/") + " · " + (d.estados[c.e] || c.e) + (c.en ? " · entrada " + c.en : "") + (c.sa ? " · salida " + c.sa : "") + (c.a ? " · " + c.a + " min tarde" : "") + (c.n ? " · " + c.n : "");
                    return '<td><span class="mapa-celda est-' + c.e + '" data-tip="' + escapar(tipText) + '"></span></td>';
                }).join("");
                var t = fila.t;
                return '<tr style="animation-delay:' + Math.min(i * 30, 600) + 'ms"><td class="mapa-nombre">' + nombre + "<small>" + escapar(fila.depto) + "</small></td>" + celdas +
                    '<td class="mapa-total">' + (t.atrasos ? "⏰ " + t.atrasos + " " : "") + (t.faltas ? "✖ " + t.faltas : "") + "</td></tr>";
            }).join("");
            mapa.innerHTML = '<table class="mapa-tabla"><thead><tr><th></th>' + cab + "<th></th></tr></thead><tbody>" + filas + "</tbody></table>";
            // tooltip flotante del mapa
            var tip = document.createElement("div"); tip.className = "grafico-tip"; mapa.style.position = "relative"; mapa.appendChild(tip);
            mapa.addEventListener("mouseover", function (e) {
                var celda = e.target.closest(".mapa-celda"); if (!celda) return;
                var r = celda.getBoundingClientRect(), m = mapa.getBoundingClientRect();
                tip.textContent = celda.dataset.tip; tip.style.left = (r.left - m.left + mapa.scrollLeft + r.width / 2) + "px"; tip.style.top = (r.top - m.top) + "px"; tip.classList.add("visible");
            });
            mapa.addEventListener("mouseout", function (e) { if (e.target.closest(".mapa-celda")) tip.classList.remove("visible"); });
        }).catch(function () { mapa.innerHTML = '<div class="vacio">No se pudo cargar el mapa de calor.</div>'; });
    })();

    /* ================= PERMISOS DE UN ROL ================= */
    (function () {
        var contador = $("#contador-permisos");
        if (!contador) return;
        var casillas = $$('input[name="permisos"]');
        function contarPermisos() { contador.textContent = casillas.filter(function (c) { return c.checked; }).length; }
        casillas.forEach(function (c) { c.addEventListener("change", contarPermisos); });
        $$("[data-marcar]").forEach(function (b) {
            b.addEventListener("click", function () {
                var todos = b.dataset.marcar === "todos";
                casillas.forEach(function (c) { if (!c.disabled) c.checked = todos; });
                contarPermisos();
            });
        });
    })();

    /* ================= FUERZA DE LA CONTRASEÑA ================= */
    (function () {
        var campo = $("input[data-fuerza]"), barra = $("#fuerza");
        if (!campo || !barra) return;
        campo.addEventListener("input", function () {
            var v = campo.value, p = 0;
            if (v.length >= 8) p++; if (v.length >= 12) p++;
            if (/[a-z]/.test(v) && /[A-Z]/.test(v)) p++; if (/\d/.test(v)) p++; if (/[^A-Za-z0-9]/.test(v)) p++;
            var niveles = [["0%", "var(--rojo)", ""], ["25%", "var(--rojo)", "Débil"], ["45%", "#E9C80F", "Aceptable"], ["65%", "#E9C80F", "Buena"], ["85%", "var(--verde)", "Fuerte"], ["100%", "var(--verde)", "Muy fuerte"]];
            var n = niveles[v ? Math.max(p, 1) : 0];
            barra.style.setProperty("--f", n[0]); barra.style.setProperty("--fc", n[1]); $("small", barra).textContent = n[2];
        });
    })();

    /* ================= RECORRIDO GUIADO ================= */
    (function () {
        var pasos = [
            { sel: ".rol-chip", titulo: "Tu menú", texto: "Este es tu rol. El menú de abajo muestra solo las opciones que tu rol tiene permitidas. Puedes contraerlo con la flecha de arriba." },
            { sel: "[data-tour=buscar]", titulo: "Búsqueda rápida", texto: "Encuentra a cualquier colaborador o pantalla. Atajo: Ctrl + K." },
            { sel: "[data-tour=alertas]", titulo: "Alertas", texto: "La campanita avisa de faltas, atrasos, marcaciones incompletas y solicitudes pendientes." },
            { sel: "[data-tour=kpis]", titulo: "Indicadores del corte", texto: "Asistencia, puntualidad, atrasos y faltas, con la flecha que compara con el corte anterior. Toca una tarjeta para ver más." },
            { sel: "[data-tour=carga]", titulo: "Carga de archivos", texto: "Arrastra el Excel de Z-BioTime. Primero verás una vista previa y luego confirmas." },
            { sel: "[data-tour=tema]", titulo: "Modo oscuro", texto: "Cambia entre modo claro y oscuro cuando quieras." }
        ];
        var clave = "np-tour-" + (document.body.dataset.usuario || "");
        var foco, globo, i = 0, visibles = [];
        function cerrar() { if (foco) foco.remove(); if (globo) globo.remove(); foco = globo = null; guardar(clave, "visto"); document.removeEventListener("keydown", teclas); }
        function teclas(e) { if (e.key === "Escape") cerrar(); if (e.key === "ArrowRight") ir(i + 1); if (e.key === "ArrowLeft") ir(i - 1); }
        function ir(n, reintento) {
            if (n >= visibles.length) { cerrar(); return; }
            i = Math.max(0, n);
            var p = visibles[i], el = $(p.sel);
            if (!el) { ir(i + 1); return; }
            var r = el.getBoundingClientRect();
            // Si el elemento no se ve, se desplaza UNA sola vez (antes se repetía sin fin con el menú, que es más alto que la ventana)
            if (!reintento && (r.bottom < 40 || r.top > innerHeight - 40)) {
                el.scrollIntoView({ block: "nearest", behavior: "auto" });
                setTimeout(function () { ir(i, true); }, 60);
                return;
            }
            // Recorta el resaltado a la parte visible del elemento
            var top = Math.max(r.top, 8), bottom = Math.min(r.bottom, innerHeight - 8);
            var left = Math.max(r.left, 4), right = Math.min(r.right, innerWidth - 4);
            foco.style.cssText = "top:" + (top - 6) + "px;left:" + (left - 6) + "px;width:" + (right - left + 12) + "px;height:" + (bottom - top + 12) + "px";
            var gTop = bottom + 14, gLeft = Math.min(Math.max(12, left), innerWidth - 336);
            if (gTop + 200 > innerHeight) gTop = Math.max(12, top - 210);
            if (right - left < 320 && left < 320) { gLeft = right + 16; gTop = Math.min(Math.max(12, top), innerHeight - 230); }
            globo.style.top = gTop + "px"; globo.style.left = gLeft + "px";
            globo.innerHTML = "<h3>✨ " + p.titulo + "</h3><p>" + p.texto + '</p><div class="tour-pie"><div class="tour-puntos">' +
                visibles.map(function (_, k) { return '<i class="' + (k === i ? "activo" : "") + '"></i>'; }).join("") + "</div>" +
                '<button type="button" class="enlace-boton" data-t="saltar">Saltar</button>' +
                (i ? '<button type="button" class="boton secundario pequeno" data-t="atras">Atrás</button>' : "") +
                '<button type="button" class="boton pequeno" data-t="siguiente">' + (i === visibles.length - 1 ? "Listo" : "Siguiente") + "</button></div>";
        }
        function iniciar() {
            visibles = pasos.filter(function (p) { var e = $(p.sel); return e && e.offsetParent !== null; });
            if (!visibles.length) return;
            foco = document.createElement("div"); foco.className = "tour-foco";
            globo = document.createElement("div"); globo.className = "tour-globo"; globo.setAttribute("role", "dialog");
            globo.addEventListener("click", function (e) {
                var t = e.target.dataset.t;
                if (t === "saltar") cerrar(); else if (t === "atras") ir(i - 1); else if (t === "siguiente") ir(i + 1);
            });
            document.body.appendChild(foco); document.body.appendChild(globo);
            document.addEventListener("keydown", teclas);
            window.addEventListener("resize", function () { if (globo) ir(i, true); });
            ir(0);
        }
        $$("#iniciar-tour, [data-iniciar-tour]").forEach(function (b) {
            b.addEventListener("click", function () {
                if (location.pathname !== "/" && !$("[data-tour=kpis]") && b.id === "iniciar-tour") { /* también funciona fuera del inicio */ }
                iniciar();
            });
        });
        // Primera vez: se muestra solo en el inicio, después de la bienvenida
        if (location.pathname === "/" && !leer(clave) && document.body.dataset.tourPendiente === "si") setTimeout(iniciar, $("#bienvenida") ? 2600 : 800);
    })();
})();
