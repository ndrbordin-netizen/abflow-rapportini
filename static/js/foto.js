/* Compressione delle foto sul telefono prima dell'invio (lato lungo max 1600 px). */
(function () {
  "use strict";

  function caricaImmagine(file) {
    if (window.createImageBitmap) {
      return createImageBitmap(file, { imageOrientation: "from-image" }).catch(function () {
        return caricaConTag(file);
      });
    }
    return caricaConTag(file);
  }

  function caricaConTag(file) {
    return new Promise(function (ok, ko) {
      var url = URL.createObjectURL(file);
      var img = new Image();
      img.onload = function () { URL.revokeObjectURL(url); ok(img); };
      img.onerror = function () { URL.revokeObjectURL(url); ko(new Error("Immagine non leggibile")); };
      img.src = url;
    });
  }

  window.comprimiFoto = function (file, latoMax, qualita) {
    latoMax = latoMax || 1600;
    qualita = qualita || 0.82;
    return caricaImmagine(file).then(function (img) {
      var w = img.width, h = img.height;
      var scala = Math.min(1, latoMax / Math.max(w, h));
      var canvas = document.createElement("canvas");
      canvas.width = Math.round(w * scala);
      canvas.height = Math.round(h * scala);
      var ctx = canvas.getContext("2d");
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      if (img.close) img.close();
      return new Promise(function (ok, ko) {
        canvas.toBlob(function (blob) {
          if (blob) ok(blob); else ko(new Error("Compressione non riuscita"));
        }, "image/jpeg", qualita);
      });
    });
  };
})();
