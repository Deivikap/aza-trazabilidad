(function () {
  "use strict";

  function readJson(id) {
    var el = document.getElementById(id);
    if (!el) return null;
    try {
      return JSON.parse(el.textContent);
    } catch (_) {
      return null;
    }
  }

  function setupCanvas(canvas, heightPx) {
    var dpr = window.devicePixelRatio || 1;
    var width = Math.max(canvas.parentElement ? canvas.parentElement.clientWidth : 480, 240);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(heightPx * dpr);
    var ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, width, heightPx);
    return { ctx: ctx, w: width, h: heightPx };
  }

  function isDark() {
    return document.documentElement.getAttribute("data-theme") === "dark";
  }

  function themeColors() {
    return isDark()
      ? { txt: "#e2e8f0", muted: "#94a3b8", grid: "#24344d", track: "#1e293b", border: "#334155", line: "#60a5fa" }
      : { txt: "#212529", muted: "#495057", grid: "#e9ecef", track: "#f1f5f9", border: "#cbd5e1", line: "#0e4d92" };
  }

  function drawEmpty(ctx, w, h, msg) {
    ctx.fillStyle = themeColors().muted;
    ctx.font = "13px system-ui, -apple-system, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(msg || "Sin datos para graficar", w / 2, h / 2);
  }

  function drawPolar(canvas) {
    var data = readJson(canvas.dataset.source);
    var c = setupCanvas(canvas, 236);
    var ctx = c.ctx, w = c.w, h = c.h;
    ctx.fillStyle = "#0b1220";
    ctx.fillRect(0, 0, w, h);
    if (!data) {
      ctx.fillStyle = "#94a3b8";
      ctx.font = "13px system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText("Sin lectura angular activa", w / 2, h / 2);
      return;
    }

    var cx = w / 2;
    var cy = h / 2 + 4;
    var r = Math.min(w, h) * 0.37;

    // Convierte desviación angular (en grados respecto a 0° en la cima del círculo)
    // Amplifica visualmente desviaciones pequeñas (±5° -> ±90° en dial) para lectura precisa de planta
    var escala = 18; // 1° real = 18° visuales en el dial polar (5° = 90°)
    function radOf(deg) {
      var clamped = Math.max(-9.5, Math.min(9.5, deg));
      return ((clamped * escala - 90) * Math.PI) / 180;
    }

    // Círculo exterior y anillos de referencia
    ctx.strokeStyle = "#334155";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, Math.PI * 2);
    ctx.stroke();

    ctx.strokeStyle = "#1e293b";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.arc(cx, cy, r * 0.6, 0, Math.PI * 2);
    ctx.stroke();

    // Sector verde de tolerancia permitida
    var aMin = radOf(data.tol_min);
    var aMax = radOf(data.tol_max);
    ctx.fillStyle = "rgba(122, 184, 0, 0.25)";
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, r, aMin, aMax);
    ctx.closePath();
    ctx.fill();

    ctx.strokeStyle = "#7ab800";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(cx, cy, r, aMin, aMax);
    ctx.stroke();

    // Ejes cardinales
    ctx.strokeStyle = "#475569";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(cx - r, cy);
    ctx.lineTo(cx + r, cy);
    ctx.moveTo(cx, cy - r);
    ctx.lineTo(cx, cy + r);
    ctx.stroke();

    // Etiquetas cardinales
    ctx.fillStyle = "#cbd5e1";
    ctx.font = "600 11px system-ui, sans-serif";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("0° (Ideal)", cx, cy - r - 12);
    ctx.fillText("+5°", cx + r + 18, cy);
    ctx.fillText("-5°", cx - r - 18, cy);
    ctx.fillText("±10°", cx, cy + r + 12);

    // Línea punteada del ángulo ideal de la receta
    var aIdeal = radOf(data.ideal || 0);
    ctx.save();
    ctx.setLineDash([4, 3]);
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.cos(aIdeal) * r, cy + Math.sin(aIdeal) * r);
    ctx.stroke();
    ctx.restore();

    // Vector del ángulo medido por la cámara
    var aMed = radOf(data.angulo);
    var px = cx + Math.cos(aMed) * r;
    var py = cy + Math.sin(aMed) * r;
    var colorVec = data.estado === "RECHAZADO" ? "#ef4444" : (data.estado === "SIN_RECETA" ? "#f59e0b" : "#22c55e");

    ctx.strokeStyle = colorVec;
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(px, py);
    ctx.stroke();

    ctx.fillStyle = colorVec;
    ctx.beginPath();
    ctx.arc(px, py, 6, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 1.5;
    ctx.stroke();

    // Centro
    ctx.fillStyle = "#e2e8f0";
    ctx.beginPath();
    ctx.arc(cx, cy, 4, 0, Math.PI * 2);
    ctx.fill();

    // Lectura destacada en esquina superior izquierda
    ctx.fillStyle = colorVec;
    ctx.font = "700 14px system-ui, sans-serif";
    ctx.textAlign = "left";
    ctx.textBaseline = "top";
    ctx.fillText(data.angulo.toFixed(3) + "°", 10, 8);
    ctx.fillStyle = "#94a3b8";
    ctx.font = "11px system-ui, sans-serif";
    ctx.fillText("Tol: " + data.tol_min + "° a " + data.tol_max + "°", 10, 26);
  }

  function drawEstados(canvas) {
    var data = readJson(canvas.dataset.source);
    var c = setupCanvas(canvas, 200);
    var ctx = c.ctx, w = c.w, h = c.h;
    if (!data) return drawEmpty(ctx, w, h);
    var total = (data.aprobadas || 0) + (data.rechazadas || 0) + (data.sin_receta || 0);
    if (total === 0) return drawEmpty(ctx, w, h, "Sin inspecciones registradas");

    var tc = themeColors();
    var rows = [
      { label: "[OK] Aprobado", val: data.aprobadas || 0, color: "#1d6e2e", bg: isDark() ? "#142e1d" : "#e8f5e9" },
      { label: "[!] Rechazado", val: data.rechazadas || 0, color: "#b71c1c", bg: isDark() ? "#38161a" : "#fdecea" },
      { label: "Sin receta", val: data.sin_receta || 0, color: "#b45309", bg: isDark() ? "#332810" : "#fff8e1" }
    ];
    var left = 115, right = 74, barW = Math.max(w - left - right, 80);
    var top = 26, rowH = 52;

    rows.forEach(function (r, idx) {
      var y = top + idx * rowH;
      var pct = Math.round((r.val * 1000) / total) / 10;
      var fillW = Math.round((r.val / total) * barW);

      ctx.fillStyle = tc.txt;
      ctx.font = "600 12px system-ui, -apple-system, sans-serif";
      ctx.textAlign = "right";
      ctx.textBaseline = "middle";
      ctx.fillText(r.label, left - 10, y + 14);

      ctx.fillStyle = r.bg;
      ctx.fillRect(left, y, barW, 28);
      ctx.strokeStyle = tc.border;
      ctx.strokeRect(left, y, barW, 28);

      if (fillW > 0) {
        ctx.fillStyle = r.color;
        ctx.fillRect(left, y, Math.max(fillW, 4), 28);
      }

      ctx.fillStyle = tc.txt;
      ctx.font = "600 12px system-ui, -apple-system, sans-serif";
      ctx.textAlign = "left";
      ctx.fillText(r.val + " (" + pct + "%)", left + barW + 8, y + 14);
    });
  }

  function drawAngulo(canvas) {
    var pts = readJson(canvas.dataset.source);
    var c = setupCanvas(canvas, 220);
    var ctx = c.ctx, w = c.w, h = c.h;
    if (!pts || !pts.length) return drawEmpty(ctx, w, h, "Sin mediciones angulares");

    var pad = { l: 48, r: 18, t: 20, b: 36 };
    var pw = w - pad.l - pad.r;
    var ph = h - pad.t - pad.b;

    var vals = pts.map(function (p) { return p.angulo; });
    pts.forEach(function (p) {
      if (p.min !== null && p.min !== undefined) vals.push(p.min);
      if (p.max !== null && p.max !== undefined) vals.push(p.max);
    });
    var minV = Math.min.apply(null, vals);
    var maxV = Math.max.apply(null, vals);
    if (minV === maxV) { minV -= 1; maxV += 1; }
    var margin = (maxV - minV) * 0.12;
    minV -= margin;
    maxV += margin;

    function xOf(i) {
      if (pts.length === 1) return pad.l + pw / 2;
      return pad.l + (i / (pts.length - 1)) * pw;
    }
    function yOf(v) {
      return pad.t + ((maxV - v) / (maxV - minV)) * ph;
    }

    var tc = themeColors();
    ctx.strokeStyle = tc.grid;
    ctx.lineWidth = 1;
    ctx.fillStyle = tc.muted;
    ctx.font = "11px system-ui, -apple-system, sans-serif";
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    for (var g = 0; g <= 4; g++) {
      var v = minV + ((maxV - minV) * g) / 4;
      var yg = yOf(v);
      ctx.beginPath();
      ctx.moveTo(pad.l, yg);
      ctx.lineTo(w - pad.r, yg);
      ctx.stroke();
      ctx.fillText(v.toFixed(1) + "°", pad.l - 6, yg);
    }

    var ref = null;
    for (var k = pts.length - 1; k >= 0; k--) {
      if (pts[k].min !== null && pts[k].max !== null) { ref = pts[k]; break; }
    }
    if (ref) {
      ctx.save();
      ctx.setLineDash([5, 4]);
      ctx.strokeStyle = tc.muted;
      ctx.lineWidth = 1;
      [ref.min, ref.max].forEach(function (lim) {
        var yl = yOf(lim);
        ctx.beginPath();
        ctx.moveTo(pad.l, yl);
        ctx.lineTo(w - pad.r, yl);
        ctx.stroke();
      });
      ctx.restore();
    }

    ctx.strokeStyle = tc.line;
    ctx.lineWidth = 2;
    ctx.beginPath();
    pts.forEach(function (p, i) {
      var x = xOf(i), y = yOf(p.angulo);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();

    pts.forEach(function (p, i) {
      var x = xOf(i), y = yOf(p.angulo);
      ctx.fillStyle = p.estado === "RECHAZADO" ? "#ef4444" : (p.estado === "SIN_RECETA" ? "#f59e0b" : "#22c55e");
      ctx.beginPath();
      ctx.arc(x, y, 4, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 1;
      ctx.stroke();
    });

    ctx.fillStyle = tc.muted;
    ctx.font = "11px system-ui, -apple-system, sans-serif";
    ctx.textBaseline = "top";
    var idxs = pts.length <= 3 ? pts.map(function (_, i) { return i; }) : [0, Math.floor((pts.length - 1) / 2), pts.length - 1];
    idxs.forEach(function (i) {
      ctx.textAlign = i === 0 ? "left" : (i === pts.length - 1 ? "right" : "center");
      ctx.fillText(pts[i].hora, xOf(i), h - pad.b + 8);
    });
  }

  function drawTurnos(canvas) {
    var rows = readJson(canvas.dataset.source);
    var c = setupCanvas(canvas, 200);
    var ctx = c.ctx, w = c.w, h = c.h;
    if (!rows || !rows.length) return drawEmpty(ctx, w, h, "Sin datos por turno");

    var pad = { l: 42, r: 16, t: 42, b: 34 };
    var pw = w - pad.l - pad.r;
    var ph = h - pad.t - pad.b;
    var maxVal = Math.max.apply(null, rows.map(function (r) { return r.total; }).concat([1]));

    var tc = themeColors();
    ctx.font = "11px system-ui, -apple-system, sans-serif";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillStyle = tc.line; ctx.fillRect(pad.l, 8, 12, 10);
    ctx.fillStyle = tc.txt; ctx.fillText("Total", pad.l + 16, 13);
    ctx.fillStyle = "#c62828"; ctx.fillRect(pad.l + 64, 8, 12, 10);
    ctx.fillStyle = tc.txt; ctx.fillText("Rechazadas", pad.l + 80, 13);

    var groupW = pw / rows.length;
    var barW = Math.min(34, groupW * 0.32);

    rows.forEach(function (r, idx) {
      var cx = pad.l + idx * groupW + groupW / 2;
      var hTot = (r.total / maxVal) * ph;
      var hRec = (r.rechazadas / maxVal) * ph;
      var yBase = pad.t + ph;

      ctx.fillStyle = tc.line;
      ctx.fillRect(cx - barW - 2, yBase - hTot, barW, hTot);
      ctx.fillStyle = "#c62828";
      ctx.fillRect(cx + 2, yBase - hRec, barW, hRec);

      ctx.fillStyle = tc.txt;
      ctx.font = "600 11px system-ui, -apple-system, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "bottom";
      ctx.fillText(String(r.total), cx - barW / 2 - 2, yBase - hTot - 3);
      ctx.fillText(String(r.rechazadas), cx + barW / 2 + 2, yBase - hRec - 3);

      ctx.fillStyle = tc.muted;
      ctx.font = "11px system-ui, -apple-system, sans-serif";
      ctx.textBaseline = "top";
      ctx.fillText(r.turno, cx, yBase + 8);
    });
  }

  function drawTendencia(canvas) {
    var rows = readJson(canvas.dataset.source);
    var c = setupCanvas(canvas, 200);
    var ctx = c.ctx, w = c.w, h = c.h;
    if (!rows || !rows.length) return drawEmpty(ctx, w, h, "Sin tendencia diaria disponible");

    var pad = { l: 44, r: 20, t: 38, b: 34 };
    var pw = w - pad.l - pad.r;
    var ph = h - pad.t - pad.b;
    var maxPct = Math.max.apply(null, rows.map(function (r) { return r.pct_rechazo; }).concat([25]));

    var tc = themeColors();
    ctx.font = "11px system-ui, -apple-system, sans-serif";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillStyle = "rgba(183, 28, 28, 0.72)"; ctx.fillRect(pad.l, 8, 12, 10);
    ctx.fillStyle = tc.txt; ctx.fillText("% Rechazo diario", pad.l + 16, 13);
    ctx.fillStyle = tc.line; ctx.fillRect(pad.l + 128, 8, 12, 10);
    ctx.fillStyle = tc.txt; ctx.fillText("Desv. prom. (°)", pad.l + 144, 13);

    var slotW = pw / rows.length;
    var barW = Math.min(30, slotW * 0.5);
    var yBase = pad.t + ph;

    // Barras de % rechazo
    rows.forEach(function (r, idx) {
      var cx = pad.l + idx * slotW + slotW / 2;
      var bh = (r.pct_rechazo / maxPct) * ph;
      ctx.fillStyle = "rgba(183, 28, 28, 0.72)";
      ctx.fillRect(cx - barW / 2, yBase - bh, barW, bh);

      ctx.fillStyle = tc.txt;
      ctx.font = "600 10px system-ui, sans-serif";
      ctx.textAlign = "center";
      ctx.textBaseline = "bottom";
      ctx.fillText(r.pct_rechazo + "%", cx, yBase - bh - 3);

      ctx.fillStyle = tc.muted;
      ctx.font = "11px system-ui, sans-serif";
      ctx.textBaseline = "top";
      ctx.fillText(r.dia, cx, yBase + 8);
    });

    // Línea de desviación promedio
    var maxDesv = Math.max.apply(null, rows.map(function (r) { return r.desv_prom; }).concat([1.5]));
    ctx.strokeStyle = tc.line;
    ctx.lineWidth = 2;
    ctx.beginPath();
    rows.forEach(function (r, idx) {
      var cx = pad.l + idx * slotW + slotW / 2;
      var y = yBase - (r.desv_prom / maxDesv) * ph * 0.85;
      if (idx === 0) ctx.moveTo(cx, y);
      else ctx.lineTo(cx, y);
    });
    ctx.stroke();

    rows.forEach(function (r, idx) {
      var cx = pad.l + idx * slotW + slotW / 2;
      var y = yBase - (r.desv_prom / maxDesv) * ph * 0.85;
      ctx.fillStyle = tc.line;
      ctx.beginPath();
      ctx.arc(cx, y, 3.5, 0, Math.PI * 2);
      ctx.fill();
    });
  }

  function drawEfectividad(canvas) {
    var rows = readJson(canvas.dataset.source);
    var rowCount = rows ? rows.length : 0;
    var hPx = Math.max(190, 44 + rowCount * 52);
    var c = setupCanvas(canvas, hPx);
    var ctx = c.ctx, w = c.w, h = c.h;
    if (!rows || !rows.length) return drawEmpty(ctx, w, h, "Sin datos en el período seleccionado");

    var tc = themeColors();
    var left = 125, right = 92, barW = Math.max(w - left - right, 80);
    var top = 24, rowH = 52;
    rows.forEach(function (r, idx) {
      var y = top + idx * rowH;
      var pct = r.efectividad || 0;
      var fillW = Math.round((pct / 100) * barW);
      var color = pct >= 85 ? "#1d6e2e" : (pct >= 65 ? "#b45309" : "#b71c1c");

      ctx.fillStyle = tc.txt;
      ctx.font = "600 12px system-ui, -apple-system, sans-serif";
      ctx.textAlign = "right";
      ctx.textBaseline = "middle";
      ctx.fillText(r.etiqueta || r.turno, left - 10, y + 14);

      ctx.fillStyle = tc.track;
      ctx.fillRect(left, y, barW, 28);
      ctx.strokeStyle = tc.border;
      ctx.strokeRect(left, y, barW, 28);

      if (fillW > 0) {
        ctx.fillStyle = color;
        ctx.fillRect(left, y, Math.max(fillW, 4), 28);
      }

      ctx.fillStyle = tc.txt;
      ctx.font = "600 12px system-ui, -apple-system, sans-serif";
      ctx.textAlign = "left";
      ctx.fillText(pct + "% (" + r.aprobadas + "/" + r.total + ")", left + barW + 8, y + 14);
    });
  }

  function renderAll() {
    document.querySelectorAll("canvas[data-chart='polar']").forEach(drawPolar);
    document.querySelectorAll("canvas[data-chart='estados']").forEach(drawEstados);
    document.querySelectorAll("canvas[data-chart='angulo']").forEach(drawAngulo);
    document.querySelectorAll("canvas[data-chart='turnos']").forEach(drawTurnos);
    document.querySelectorAll("canvas[data-chart='tendencia']").forEach(drawTendencia);
    document.querySelectorAll("canvas[data-chart='efectividad']").forEach(drawEfectividad);
    document.querySelectorAll("canvas[data-chart='operadores']").forEach(drawEfectividad);
  }

  function applyTheme(theme) {
    var dark = theme === "dark";
    if (dark) document.documentElement.setAttribute("data-theme", "dark");
    else document.documentElement.removeAttribute("data-theme");
    document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
      btn.textContent = dark ? (btn.classList.contains("btn-link") ? "Modo claro" : "Claro")
                             : (btn.classList.contains("btn-link") ? "Modo oscuro" : "Oscuro");
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    var saved = null;
    try { saved = window.localStorage.getItem("aza_theme"); } catch (_) { saved = null; }
    applyTheme(saved === "dark" ? "dark" : "light");
    renderAll();

    document.querySelectorAll("[data-theme-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var next = isDark() ? "light" : "dark";
        try { window.localStorage.setItem("aza_theme", next); } catch (_) {}
        applyTheme(next);
        renderAll();
      });
    });

    document.querySelectorAll("[data-print-report]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        window.print();
      });
    });

    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
      form.addEventListener("submit", function (ev) {
        if (!window.confirm(form.dataset.confirm)) {
          ev.preventDefault();
        }
      });
    });
  });

  window.addEventListener("resize", renderAll);
})();
