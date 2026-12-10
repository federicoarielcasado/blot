// Entrar con el código de invitación. El mismo código sirve después en otro dispositivo.

import { api, guardarSesion } from "../api.js";
import { capital, el, logo } from "../util.js";

export function pantallaEntrar(raiz, listo) {
  const campo = el("input", { type: "text", class: "codigo-campo", maxlength: 12, autocomplete: "off",
    spellcheck: "false", placeholder: "XXXXXXXX", "aria-label": "Código de invitación" });
  const error = el("div", { class: "error" });
  const boton = el("button", { class: "primario", type: "submit" }, "Entrar");

  async function enviar(ev) {
    ev.preventDefault();
    const codigo = campo.value.trim();
    if (!codigo) return campo.focus();
    boton.disabled = true;
    error.textContent = "";
    try {
      const r = await api("/ingresar", { metodo: "POST", cuerpo: { codigo } });
      guardarSesion(r.token, codigo);
      listo();
    } catch (e) {
      error.textContent = capital(e.message) + ".";
      boton.disabled = false;
      campo.select();
    }
  }

  raiz.replaceChildren(el("div", { class: "portada", style: { "--img": "url(/arte/ilus/lugares/llegada_puerto.webp)" } },
    el("div", { class: "caja" },
      el("div", {}, logo(72)),
      el("div", { class: "lema" }, "INK DOESN'T WASH OUT"),
      el("p", { class: "ambiente suave" }, "El puerto no duerme. Alguien te pasó un código y una dirección."),
      el("form", { onsubmit: enviar },
        el("label", { for: "codigo" }, "Código de invitación"),
        Object.assign(campo, { id: "codigo" }),
        error,
        boton,
      ),
      el("p", { class: "suave", style: { fontSize: "13px", margin: 0 } },
        "Guardá tu código: con el mismo entrás después desde el celular o desde otra computadora."),
    )));
  campo.focus();
}
