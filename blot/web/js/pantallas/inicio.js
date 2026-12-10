// Inicio: la organización, lo que está pasando ahora y lo que pide atención.

import { codigoGuardado } from "../api.js";
import { emblemaSvg } from "../emblema.js";
import { ARMAS, IMPREVISTOS, NEGOCIOS, TRABAJOS, retrato } from "../textos.js";
import { duracion, el, fechaCorta, fmt, hora, html, plata } from "../util.js";

export function pantallaInicio(juego) {
  const { jugador: j, temporada: t } = juego.estado;
  const relojes = []; // funciones que se repintan cada segundo

  // --- Portada de la organización
  const portada = el("section", { class: "portada-org", style: { "--img": "url(/arte/ilus/escenas/escena_puerto.webp)" } },
    el("div", { class: "dentro" },
      j.retrato ? el("img", { class: "retrato", src: retrato(j.retrato), alt: "" }) : null,
      el("div", {},
        el("div", { style: { display: "flex", alignItems: "center", gap: "14px" } }, html(emblemaSvg(j.emblema, 58)), el("h1", {}, j.nombre)),
        el("div", { class: "linea" },
          el("span", { class: "chip" }, "Puerto"),
          t?.dia ? el("span", {}, `Día ${t.dia} de ${juego.catalogo.temporada.dias} · cierra el ${fechaCorta(t.cierre)}`) : null,
          j.protegido ? el("span", { class: "chip gris", title: "Nadie puede atacarte mientras dure la protección de novato" }, "Novato protegido") : null),
        el("div", { class: "frase" }, frase(j)),
      )));

  // --- Lo urgente: imprevistos y pelea en curso
  const urgentes = [];
  for (const imp of juego.estado.imprevistos) {
    const tr = j.trabajos.find((x) => x.id === imp.trabajo_id);
    const vence = el("span", { class: "suave" });
    relojes.push(() => { vence.textContent = `Respondé en ${duracion(new Date(imp.vence) - juego.ahora())} · si no, se aplica la opción segura`; });
    urgentes.push(el("section", { class: "tarjeta alerta" },
      el("h2", {}, `Imprevisto · ${IMPREVISTOS[imp.tipo] ?? imp.tipo}`),
      el("div", { class: "fila" },
        el("img", { class: "miniatura", src: `/arte/ilus/imprevistos/imprevisto_${imp.tipo}.webp`, alt: "" }),
        el("div", { class: "cuerpo" }, el("div", { class: "nombre" }, tr ? TRABAJOS[tr.nombre] ?? tr.nombre : "Un trabajo en curso"), vence),
        el("a", { class: "boton", href: "#trabajos" }, "Responder"))));
  }
  if (juego.estado.temporada?.aviso_mitad) {
    urgentes.push(el("section", { class: "tarjeta" }, el("h2", {}, "Mitad de temporada"),
      el("p", { class: "suave" }, `Quedan ${juego.catalogo.temporada.dias - juego.estado.temporada.dia + 1} días. El ranking se congela el ${fechaCorta(juego.estado.temporada.cierre)}.`),
      el("a", { class: "boton", href: "#ranking" }, "Ver el ranking")));
  }
  if (juego.estado.pelea) {
    urgentes.push(el("section", { class: "tarjeta peligro" }, el("h2", {}, "Hay una pelea en curso"),
      el("p", { class: "suave" }, "Mientras dure, no podés hacer otra cosa."), el("a", { class: "boton", href: "#combate" }, "Ir a la pelea")));
  }

  // --- Trabajos
  const enCola = j.trabajos;
  const filasTrabajos = enCola.map((tr) => {
    const nota = el("div", { class: "detalle" });
    const derecha = el("div", { class: "derecha" });
    const barra = el("div");
    relojes.push(() => {
      if (!tr.inicio) {
        nota.textContent = "En espera: arranca cuando haya energía y gente libre";
        derecha.replaceChildren("en cola");
        barra.style.width = "0";
        return;
      }
      const inicio = new Date(tr.inicio).getTime(), fin = new Date(tr.fin).getTime(), ahora = juego.ahora();
      const falta = fin - ahora;
      barra.style.width = Math.min(100, (100 * (ahora - inicio)) / Math.max(1, fin - inicio)) + "%";
      nota.textContent = `${tr.miembros.length === 1 ? "Va el jefe" : `Van ${tr.miembros.length} de la banda`} · termina a las ${hora(tr.fin)}`;
      derecha.replaceChildren(el("strong", {}, falta > 0 ? duracion(falta) : "listo"), falta > 0 ? "restante" : "se cobra solo");
    });
    return el("div", { class: "fila" },
      el("img", { class: "miniatura", src: `/arte/ilus/trabajos/${tr.nombre}.webp`, alt: "" }),
      el("div", { class: "cuerpo" }, el("div", { class: "nombre" }, TRABAJOS[tr.nombre] ?? tr.nombre), nota, el("div", { class: "progreso" }, barra)),
      derecha);
  });
  const trabajos = el("section", { class: "tarjeta" },
    el("h2", {}, "Trabajos", el("small", {}, `${enCola.length} de ${juego.estado.lugares_cola} lugares en la cola`)),
    ...(filasTrabajos.length ? filasTrabajos : [el("div", { class: "vacio" }, "No hay trabajos en marcha. La banda está esperando órdenes.")]),
    el("div", { class: "pie" }, el("a", { class: "boton", href: "#trabajos" }, enCola.length ? "Ver la cola" : "Elegir un trabajo")));

  // --- Negocios
  const filasNegocios = Object.entries(NEGOCIOS).map(([clave, n]) => {
    const neg = j[clave];
    if (!neg) {
      return el("div", { class: "fila" },
        el("img", { class: "miniatura", src: `/arte/ilus/instalaciones/${n.imagen}.webp`, alt: "", style: { opacity: ".35" } }),
        el("div", { class: "cuerpo" }, el("div", { class: "nombre suave" }, n.nombre), el("div", { class: "detalle" }, "Todavía no lo abriste")));
    }
    const guardia = neg.guardia_hasta && new Date(neg.guardia_hasta) > juego.ahora();
    let detalle, derecha;
    if (clave === "deposito") {
      detalle = `Nivel ${neg.nivel} · ${fmt(neg.stock)} cajas guardadas`;
    } else if (clave === "punto_de_venta") {
      detalle = `Nivel ${neg.nivel} · ${fmt(neg.stock)} cajas para vender`;
      derecha = [el("strong", {}, plata(Math.floor(neg.caja))), "sucio en la caja"];
    } else {
      detalle = `Nivel ${neg.nivel} · ${plata(neg.stock)} lavándose`;
      derecha = [el("strong", {}, plata(Math.floor(neg.caja))), "limpio en la caja"];
    }
    return el("div", { class: "fila" },
      el("img", { class: "miniatura", src: `/arte/ilus/instalaciones/${n.imagen}.webp`, alt: "" }),
      el("div", { class: "cuerpo" }, el("div", { class: "nombre" }, n.nombre),
        el("div", { class: "detalle" }, detalle, " · ", guardia ? "con guardia" : "sin guardia")),
      derecha ? el("div", { class: "derecha" }, ...derecha) : null);
  });
  const enCaja = Math.floor(j.punto_de_venta?.caja ?? 0) + Math.floor(j.lavadero?.caja ?? 0);
  const cobrar = el("button", { class: "primario", disabled: enCaja < 1 }, enCaja >= 1 ? `Cobrar las cajas (${plata(enCaja)})` : "Nada para cobrar");
  cobrar.onclick = async () => {
    cobrar.disabled = true;
    await juego.hacer("cobrar", {}, `Cobraste ${plata(enCaja)}.`);
  };
  const negocios = el("section", { class: "tarjeta" }, el("h2", {}, "Negocios"), ...filasNegocios,
    el("div", { class: "pie" }, cobrar, el("a", { class: "boton", href: "#negocios" }, "Ver los negocios")));

  // --- Columna derecha
  const sueltos = 1 + j.secuaces.length;
  const banda = el("section", { class: "tarjeta" },
    el("h2", {}, "Banda", el("small", {}, `${sueltos} de ${juego.estado.lugares_secuaces + 1}`)),
    el("dl", { class: "clave-valor" },
      el("dt", {}, "El jefe"), el("dd", {}, arma(j.equipo["0"])),
      ...j.secuaces.flatMap((s) => [el("dt", {}, s.nombre || `Secuaz ${s.id}`), el("dd", {}, arma(j.equipo[String(s.id)]))])),
    j.candidatos?.length ? el("p", { class: "suave", style: { fontSize: "13px", marginBottom: 0 } },
      `Hoy hay ${j.candidatos.length} candidatos buscando trabajo.`) : null,
    el("div", { class: "pie" }, el("a", { class: "boton", href: "#banda" }, "Ver la banda")));

  const resumen = el("section", { class: "tarjeta" }, el("h2", {}, "Tu organización"),
    el("dl", { class: "clave-valor" },
      el("dt", {}, "Patrimonio"), el("dd", {}, plata(juego.estado.patrimonio)),
      el("dt", {}, "Poderío"), el("dd", {}, fmt(j.poderio)),
      el("dt", {}, "Cuartel"), el("dd", {}, `nivel ${j.cuartel}`),
      el("dt", {}, "Peleas ganadas"), el("dd", {}, fmt(j.peleas.gano ?? 0)),
      el("dt", {}, "Peleas perdidas"), el("dd", {}, fmt(j.peleas.perdio ?? 0))));

  const peleas = el("section", { class: "tarjeta" }, el("h2", {}, "Últimas 24 horas"),
    ...(j.historial.length ? j.historial.slice().reverse().slice(0, 6).map((p) => el("div", { class: "fila" },
      el("div", { class: "cuerpo" },
        el("div", { class: "nombre" }, p.rol === "ataque" ? "Atacaste" : "Te atacaron", p.tipo === "golpe" ? " un negocio" : ""),
        el("div", { class: "detalle" }, `${resultado(p.resultado)} · ${hora(p.cuando)}`)),
      el("div", { class: "derecha" }, el("strong", { style: { color: p.plata >= 0 ? "var(--ok)" : "var(--peligro)" } }, (p.plata >= 0 ? "+" : "−") + plata(Math.abs(p.plata))))))
      : [el("div", { class: "vacio" }, "Ninguna pelea. Por ahora.")]));

  const codigo = codigoGuardado();
  const otro = codigo ? el("section", { class: "tarjeta" }, el("h2", {}, "Otro dispositivo"),
    el("p", { class: "suave", style: { marginTop: 0, fontSize: "14px" } }, "Para jugar también desde el celular, entrá con tu código:"),
    el("div", { class: "dato-grande", style: { letterSpacing: "5px" } }, codigo)) : null;

  const nodo = el("div", { class: "grilla" }, portada,
    el("div", { class: "grilla dos-columnas" },
      el("div", { class: "grilla" }, ...urgentes, trabajos, negocios),
      el("div", { class: "grilla" }, resumen, banda, peleas, otro)));

  const latir = () => relojes.forEach((f) => f());
  latir();
  return { nodo, latir };
}

function resultado(r) {
  return { gano: "ganaste", perdio: "perdiste", escape: "se escaparon", humo: "se cubrieron con humo" }[r] ?? r.replaceAll("_", " ");
}

/** Una línea de ambiente según cómo viene la organización. */
function frase(j) {
  if (!j.trabajos.length && !j.punto_de_venta) return "El depósito junta polvo y cajas. Falta alguien que las mueva.";
  if (j.sucio > 20000) return "Demasiada plata sucia a la vista. En el puerto, eso se nota.";
  if (j.historial.some((p) => p.rol === "defensa")) return "Anoche alguien probó la puerta. Va a volver.";
  return "La niebla baja sobre los galpones. Buen momento para trabajar.";
}

const arma = (clave) => (clave ? (ARMAS[clave] ?? clave).toLowerCase() : "sin arma");
