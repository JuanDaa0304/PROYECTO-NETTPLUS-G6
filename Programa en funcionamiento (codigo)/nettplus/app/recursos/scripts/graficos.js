/* NettPlus — gráficos SVG livianos y animados (sin librerías externas, funcionan sin internet).
   Uso en las plantillas: <div class="grafico" data-grafico="dona|lineas|barras|barras-dobles|sparkline" data-...>
   Colores por nombre (verde, amarillo, rojo, celeste, azul) tomados del manual de marca. */
(function () {
    "use strict";
    var NS = "http://www.w3.org/2000/svg";
    var COLORES = { verde: "#73B542", amarillo: "#E9C80F", rojo: "#D9534F", celeste: "#4FC3F7", azul: "#5B74C9", morado: "#7E57C2" };

    function color(nombre) { return COLORES[nombre] || nombre || COLORES.azul; }
    function el(nombre, attrs, padre) {
        var n = document.createElementNS(NS, nombre);
        for (var k in attrs) if (attrs.hasOwnProperty(k)) n.setAttribute(k, attrs[k]);
        if (padre) padre.appendChild(n);
        return n;
    }
    function json(nodo, nombre, defecto) {
        try { return JSON.parse(nodo.getAttribute(nombre)); } catch (e) { return defecto; }
    }
    function tip(contenedor) {
        var t = contenedor.querySelector(".grafico-tip");
        if (!t) { t = document.createElement("div"); t.className = "grafico-tip"; contenedor.appendChild(t); }
        return {
            mostrar: function (html, x, y) { t.innerHTML = html; t.style.left = x + "px"; t.style.top = y + "px"; t.classList.add("visible"); },
            ocultar: function () { t.classList.remove("visible"); }
        };
    }
    function escala(max, alto) { return function (v) { return alto - (max ? (v / max) * alto : 0); }; }
    function redondo(max) {
        if (max <= 5) return 5;
        var p = Math.pow(10, Math.floor(Math.log10(max)));
        return Math.ceil(max / p) * p;
    }

    /* ---------------- Dona ---------------- */
    function dona(nodo) {
        var datos = (json(nodo, "data-datos", []) || []).filter(function (d) { return d.valor > 0; });
        var total = datos.reduce(function (s, d) { return s + d.valor; }, 0);
        var envoltura = document.createElement("div"); envoltura.className = "dona";
        var svg = el("svg", { viewBox: "0 0 200 200", role: "img", "aria-label": "Gráfico circular" }, envoltura);
        var r = 78, c = 2 * Math.PI * r, inicio = 0;
        el("circle", { cx: 100, cy: 100, r: r, fill: "none", stroke: "var(--suave)", "stroke-width": 26 }, svg);
        var t = null, leyenda = document.createElement("ul"); leyenda.className = "dona-leyenda";
        var segmentos = [];
        datos.forEach(function (d, i) {
            var largo = total ? (d.valor / total) * c : 0;
            var g = el("g", { "class": "segmento" }, svg);
            var arco = el("circle", {
                cx: 100, cy: 100, r: r, fill: "none", stroke: color(d.color), "stroke-width": 26,
                "stroke-dasharray": largo + " " + (c - largo), "stroke-dashoffset": -inicio,
                transform: "rotate(-90 100 100)", "class": "segmento-arco-base"
            }, g);
            // animación: se dibuja de 0 al largo final
            arco.style.strokeDasharray = "0 " + c;
            setTimeout(function () {
                arco.style.transition = "stroke-dasharray 1s cubic-bezier(.4,0,.2,1)";
                arco.style.strokeDasharray = largo + " " + (c - largo);
            }, 120 + i * 150);
            inicio += largo;
            var pct = total ? Math.round(d.valor * 100 / total) : 0;
            var li = document.createElement("li");
            li.innerHTML = '<i class="cuadro c-' + d.color + '"></i>' + d.etiqueta + '<b>' + d.valor + '</b><small>' + pct + ' %</small>';
            leyenda.appendChild(li);
            segmentos.push({ g: g, li: li });
            function activar(si) {
                envoltura.classList.toggle("enfocada", si);
                g.classList.toggle("activo", si); li.classList.toggle("activo", si);
                centro.textContent = si ? d.valor : nodo.getAttribute("data-centro");
                centroTexto.textContent = si ? d.etiqueta.toLowerCase() : nodo.getAttribute("data-centro-texto");
            }
            [g, li].forEach(function (x) {
                x.addEventListener("mouseenter", function () { activar(true); });
                x.addEventListener("mouseleave", function () { activar(false); });
                if (nodo.dataset.enlace) x.addEventListener("click", function () { window.location = nodo.dataset.enlace; });
            });
        });
        var centro = el("text", { x: 100, y: 102, "text-anchor": "middle", "class": "dona-centro" }, svg);
        centro.textContent = nodo.getAttribute("data-centro") || total;
        var centroTexto = el("text", { x: 100, y: 124, "text-anchor": "middle", "class": "dona-centro-texto" }, svg);
        centroTexto.textContent = nodo.getAttribute("data-centro-texto") || "";
        if (!datos.length) { centro.textContent = "—"; }
        envoltura.appendChild(leyenda);
        nodo.appendChild(envoltura);
    }

    /* ---------------- Líneas ---------------- */
    function lineas(nodo) {
        var etiquetas = json(nodo, "data-etiquetas", []), series = json(nodo, "data-series", []);
        var sufijo = nodo.getAttribute("data-sufijo") || "";
        var W = Math.max(nodo.clientWidth || 600, 320), H = 230, m = { t: 14, r: 14, b: 34, l: 38 };
        var ancho = W - m.l - m.r, alto = H - m.t - m.b;
        var max = parseFloat(nodo.getAttribute("data-max")) || redondo(Math.max.apply(null, [1].concat.apply([], series.map(function (s) { return s.valores; }))));
        var svg = el("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Gráfico de líneas" });
        var g = el("g", { transform: "translate(" + m.l + "," + m.t + ")" }, svg);
        var y = escala(max, alto), n = etiquetas.length;
        var x = function (i) { return n > 1 ? (i * ancho) / (n - 1) : ancho / 2; };
        for (var k = 0; k <= 4; k++) {
            var v = (max / 4) * k, yy = y(v);
            el("line", { x1: 0, x2: ancho, y1: yy, y2: yy, "class": "rejilla-linea" }, g);
            el("text", { x: -8, y: yy + 4, "text-anchor": "end" }, g).textContent = Math.round(v) + sufijo;
        }
        var paso = Math.ceil(n / Math.max(1, Math.floor(ancho / 70)));
        etiquetas.forEach(function (e, i) {
            if (i % paso === 0 || (i === n - 1 && (n - 1) % paso >= paso / 2)) el("text", { x: x(i), y: alto + 22, "text-anchor": "middle" }, g).textContent = e;
        });
        var grupos = [];
        series.forEach(function (s, si) {
            var c = color(s.color), pts = s.valores.map(function (v, i) { return [x(i), y(v || 0)]; });
            var d = pts.map(function (p, i) { return (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1); }).join(" ");
            var gs = el("g", { "class": "serie" }, g);
            var defs = el("defs", {}, svg), id = "deg" + Math.random().toString(36).slice(2);
            var grad = el("linearGradient", { id: id, x1: 0, x2: 0, y1: 0, y2: 1 }, defs);
            el("stop", { offset: "0%", "stop-color": c, "stop-opacity": ".28" }, grad);
            el("stop", { offset: "100%", "stop-color": c, "stop-opacity": "0" }, grad);
            if (pts.length > 1) el("path", { d: d + " L" + pts[pts.length - 1][0] + " " + alto + " L" + pts[0][0] + " " + alto + " Z", fill: "url(#" + id + ")", "class": "area-serie" }, gs);
            var linea = el("path", { d: d, fill: "none", stroke: c, "stroke-width": 2.6, "stroke-linejoin": "round", "stroke-linecap": "round", "class": "linea-serie" }, gs);
            pts.forEach(function (p, i) { var pt = el("circle", { cx: p[0], cy: p[1], r: 3.6, fill: "var(--panel)", stroke: c, "stroke-width": 2, "class": "punto-serie" }, gs); pt.style.setProperty("--i", i); });
            grupos.push(gs);
            requestAnimationFrame(function () { try { linea.style.setProperty("--largo", Math.ceil(linea.getTotalLength())); } catch (e) {} });
        });
        // guía vertical + tooltip
        var guia = el("line", { y1: 0, y2: alto, stroke: "var(--texto-suave)", "stroke-dasharray": "3 3", opacity: 0 }, g);
        var capa = el("rect", { x: 0, y: 0, width: ancho, height: alto, fill: "transparent" }, g);
        var t = tip(nodo);
        capa.addEventListener("mousemove", function (ev) {
            var caja = svg.getBoundingClientRect(), esc = W / caja.width;
            var px = (ev.clientX - caja.left) * esc - m.l;
            var i = Math.max(0, Math.min(n - 1, Math.round(n > 1 ? (px / ancho) * (n - 1) : 0)));
            guia.setAttribute("x1", x(i)); guia.setAttribute("x2", x(i)); guia.setAttribute("opacity", .6);
            var html = "<b>" + etiquetas[i] + "</b>" + series.map(function (s) {
                return '<span style="color:' + color(s.color) + '">●</span> ' + s.nombre + ": " + (s.valores[i] == null ? "—" : s.valores[i] + sufijo);
            }).join("<br>");
            t.mostrar(html, (x(i) + m.l) / esc, (Math.min.apply(null, series.map(function (s) { return y(s.valores[i] || 0); })) + m.t) / esc);
        });
        capa.addEventListener("mouseleave", function () { t.ocultar(); guia.setAttribute("opacity", 0); });
        nodo.appendChild(svg);
        leyenda(nodo, series, grupos);
    }

    function leyenda(nodo, series, grupos) {
        if (series.length < 2) return;
        var l = document.createElement("div"); l.className = "grafico-leyenda";
        series.forEach(function (s, i) {
            var b = document.createElement("button"); b.type = "button";
            b.innerHTML = '<i style="background:' + color(s.color) + '"></i>' + s.nombre;
            b.addEventListener("click", function () {
                var apagada = b.classList.toggle("apagada");
                (grupos[i] || []).forEach ? grupos[i].forEach(function (x) { x.style.display = apagada ? "none" : ""; }) : (grupos[i].style.display = apagada ? "none" : "");
            });
            l.appendChild(b);
        });
        nodo.appendChild(l);
    }

    /* ---------------- Barras ---------------- */
    function barras(nodo, dobles) {
        var etiquetas = json(nodo, "data-etiquetas", []);
        var series = dobles ? json(nodo, "data-series", []) : [{ nombre: "Total", color: "azul", valores: json(nodo, "data-valores", []) }];
        var W = Math.max(nodo.clientWidth || 600, 320), H = 220, m = { t: 22, r: 8, b: 34, l: 32 };
        var ancho = W - m.l - m.r, alto = H - m.t - m.b, n = etiquetas.length || 1;
        var max = redondo(Math.max.apply(null, [1].concat.apply([], series.map(function (s) { return s.valores; }))));
        var svg = el("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Gráfico de barras" });
        var g = el("g", { transform: "translate(" + m.l + "," + m.t + ")" }, svg);
        var y = escala(max, alto), banda = ancho / n, anchoBarra = Math.min(34, (banda * .7) / series.length);
        for (var k = 0; k <= 4; k++) {
            var v = (max / 4) * k;
            el("line", { x1: 0, x2: ancho, y1: y(v), y2: y(v), "class": "rejilla-linea" }, g);
            el("text", { x: -6, y: y(v) + 4, "text-anchor": "end" }, g).textContent = Math.round(v);
        }
        var t = tip(nodo), grupos = series.map(function () { return []; });
        var paso = Math.ceil(n / Math.max(1, Math.floor(ancho / 56)));
        etiquetas.forEach(function (e, i) {
            var cx = banda * i + banda / 2;
            if (i % paso === 0 || (i === n - 1 && (n - 1) % paso >= paso / 2)) el("text", { x: cx, y: alto + 22, "text-anchor": "middle" }, g).textContent = e;
            series.forEach(function (s, si) {
                var v = s.valores[i] || 0, x0 = cx - (anchoBarra * series.length) / 2 + si * anchoBarra;
                var c = dobles ? color(s.color) : (i === n - 1 ? COLORES.verde : "#2E4A9E");
                var r = el("rect", { x: x0 + 1, y: y(v), width: Math.max(anchoBarra - 2, 2), height: Math.max(alto - y(v), 0), rx: 4, fill: c, "class": "barra-svg" }, g);
                r.style.setProperty("--i", i);
                grupos[si].push(r);
                if (!dobles && v) el("text", { x: x0 + anchoBarra / 2, y: y(v) - 6, "text-anchor": "middle", "font-weight": 700 }, g).textContent = v;
                r.addEventListener("mouseenter", function () {
                    var caja = svg.getBoundingClientRect(), esc = W / caja.width;
                    r.setAttribute("opacity", .8);
                    t.mostrar("<b>" + e + "</b>" + s.nombre + ": " + v, (x0 + anchoBarra / 2 + m.l) / esc, (y(v) + m.t) / esc);
                });
                r.addEventListener("mouseleave", function () { r.setAttribute("opacity", 1); t.ocultar(); });
            });
        });
        nodo.appendChild(svg);
        if (dobles) leyenda(nodo, series, grupos);
    }

    /* ---------------- Mini línea de fondo para las tarjetas ---------------- */
    function sparkline(nodo) {
        var valores = json(nodo, "data-valores", []).map(function (v) { return v || 0; });
        if (valores.length < 2) return;
        var W = 200, H = 42, max = Math.max.apply(null, valores) || 1, min = Math.min.apply(null, valores);
        var rango = max - min || 1;
        var pts = valores.map(function (v, i) { return [(i * W) / (valores.length - 1), H - 4 - ((v - min) / rango) * (H - 10)]; });
        var d = pts.map(function (p, i) { return (i ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1); }).join(" ");
        var svg = el("svg", { viewBox: "0 0 " + W + " " + H, preserveAspectRatio: "none", "aria-hidden": "true" });
        el("path", { d: d + " L" + W + " " + H + " L0 " + H + " Z", fill: "color-mix(in srgb, var(--verde) 18%, transparent)", "class": "area-serie" }, svg);
        var l = el("path", { d: d, fill: "none", stroke: COLORES.verde, "stroke-width": 2, "class": "linea-serie", "vector-effect": "non-scaling-stroke" }, svg);
        nodo.appendChild(svg);
        requestAnimationFrame(function () { try { l.style.setProperty("--largo", Math.ceil(l.getTotalLength()) + 20); } catch (e) {} });
    }

    var TIPOS = { dona: dona, lineas: lineas, barras: function (n) { barras(n, false); }, "barras-dobles": function (n) { barras(n, true); }, sparkline: sparkline };

    function dibujar(nodo) {
        if (nodo.dataset.dibujado) return;
        var f = TIPOS[nodo.getAttribute("data-grafico")];
        if (!f) return;
        nodo.dataset.dibujado = "1";
        try { f(nodo); } catch (e) { console.warn("Gráfico no dibujado", e); }
    }

    window.NPGraficos = {
        iniciar: function (raiz) {
            var nodos = (raiz || document).querySelectorAll("[data-grafico]");
            if (!("IntersectionObserver" in window)) { nodos.forEach(dibujar); return; }
            var obs = new IntersectionObserver(function (entradas) {
                entradas.forEach(function (e) { if (e.isIntersecting) { dibujar(e.target); obs.unobserve(e.target); } });
            }, { threshold: 0, rootMargin: "0px 0px 60px 0px" });
            nodos.forEach(function (n) { obs.observe(n); });
        }
    };
})();
