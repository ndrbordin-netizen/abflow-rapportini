/* Riquadro per la firma con dito o pennino (Pointer Events). */
(function () {
  "use strict";

  function PadFirma(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
    this.tratti = 0;
    this.disegnando = false;
    var self = this;
    this.adatta();
    window.addEventListener("resize", function () { if (!self.tratti) self.adatta(); });
    canvas.addEventListener("pointerdown", function (e) { self.inizio(e); });
    canvas.addEventListener("pointermove", function (e) { self.muovi(e); });
    ["pointerup", "pointerleave", "pointercancel"].forEach(function (t) {
      canvas.addEventListener(t, function () { self.disegnando = false; });
    });
  }

  PadFirma.prototype.adatta = function () {
    var rapporto = Math.max(window.devicePixelRatio || 1, 1);
    var r = this.canvas.getBoundingClientRect();
    this.canvas.width = Math.round(r.width * rapporto);
    this.canvas.height = Math.round(r.height * rapporto);
    this.ctx.setTransform(rapporto, 0, 0, rapporto, 0, 0);
    this.ctx.lineWidth = 2.5;
    this.ctx.lineCap = "round";
    this.ctx.lineJoin = "round";
    this.ctx.strokeStyle = "#111827";
  };

  PadFirma.prototype.punto = function (e) {
    var r = this.canvas.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  };

  PadFirma.prototype.inizio = function (e) {
    e.preventDefault();
    this.canvas.setPointerCapture && this.canvas.setPointerCapture(e.pointerId);
    this.disegnando = true;
    this.ultimo = this.punto(e);
    this.ctx.beginPath();
    this.ctx.arc(this.ultimo.x, this.ultimo.y, 1.2, 0, Math.PI * 2);
    this.ctx.fillStyle = "#111827";
    this.ctx.fill();
    this.tratti++;
  };

  PadFirma.prototype.muovi = function (e) {
    if (!this.disegnando) return;
    e.preventDefault();
    var p = this.punto(e);
    this.ctx.beginPath();
    this.ctx.moveTo(this.ultimo.x, this.ultimo.y);
    this.ctx.lineTo(p.x, p.y);
    this.ctx.stroke();
    this.ultimo = p;
  };

  PadFirma.prototype.vuota = function () { return this.tratti === 0; };

  PadFirma.prototype.pulisci = function () {
    this.ctx.save();
    this.ctx.setTransform(1, 0, 0, 1, 0, 0);
    this.ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    this.ctx.restore();
    this.tratti = 0;
  };

  PadFirma.prototype.blob = function () {
    var canvas = this.canvas;
    return new Promise(function (ok) { canvas.toBlob(ok, "image/png"); });
  };

  window.PadFirma = PadFirma;
})();
