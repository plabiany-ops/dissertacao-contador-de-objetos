/* Landing da dissertação: slider trajetórias×vetores, contadores,
   barras animadas e copiar citação. Sem dependências externas. */
(function () {
  "use strict";

  var slider = document.getElementById("slider-dissertacao");
  if (slider) {
    var entrada = slider.querySelector('input[type="range"]');
    var aplicar = function () {
      slider.style.setProperty("--pos", entrada.value + "%");
    };
    entrada.addEventListener("input", aplicar);
    aplicar();
  }

  var barras = document.getElementById("barras-resultado");
  if (barras) {
    var animar = function () {
      barras.querySelectorAll(".contador").forEach(function (el) {
        var alvo = parseFloat(el.getAttribute("data-contador"));
        var decimais = parseInt(el.getAttribute("data-decimais") || "0", 10);
        var reduz = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        var formatar = function (v) { return v.toFixed(decimais).replace(".", ","); };
        if (reduz) { el.textContent = formatar(alvo); return; }
        var inicio = null, duracao = 1300;
        var passo = function (t) {
          if (inicio === null) inicio = t;
          var p = Math.min((t - inicio) / duracao, 1);
          el.textContent = formatar(alvo * (1 - Math.pow(1 - p, 3)));
          if (p < 1) requestAnimationFrame(passo);
        };
        requestAnimationFrame(passo);
      });
      barras.querySelectorAll(".d-preenchida").forEach(function (el) {
        el.style.setProperty("--largura", el.getAttribute("data-largura") + "%");
      });
      barras.classList.add("ativada");
    };
    if ("IntersectionObserver" in window) {
      var obs = new IntersectionObserver(function (entradas) {
        entradas.forEach(function (e) {
          if (e.isIntersecting) { animar(); obs.disconnect(); }
        });
      }, { threshold: 0.3 });
      obs.observe(barras);
    } else {
      animar();
    }
  }

  var botao = document.getElementById("btn-copiar-citacao");
  var citacao = document.getElementById("citacao-dissertacao");
  if (botao && citacao) {
    botao.addEventListener("click", function () {
      var texto = citacao.innerText.trim();
      var ok = function () {
        botao.textContent = "Copiado!";
        setTimeout(function () { botao.textContent = "Copiar citação (BibTeX)"; }, 2200);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(texto).then(ok, function () {
          botao.textContent = "Selecione e copie abaixo";
        });
      } else {
        botao.textContent = "Selecione e copie abaixo";
      }
    });
  }
})();
