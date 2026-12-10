// El emblema de una organización, dibujado en SVG: marco + símbolo (o iniciales) + color + estilo.

import { COLORES } from "./textos.js";

const FONDO = "#121316";

// Marcos en una caja de 100 × 100.
const MARCOS = {
  circulo: '<circle cx="50" cy="50" r="44"/>',
  escudo: '<path d="M50 6 L88 19 V48 C88 70 72 86 50 95 C28 86 12 70 12 48 V19 Z"/>',
  rombo: '<path d="M50 4 L96 50 L50 96 L4 50 Z"/>',
};

// Símbolos en una caja de 24 × 24, dibujados con el color actual.
const SIMBOLOS = {
  estrella: '<path fill="currentColor" d="M12 1.8 L14.9 8.6 L22.3 9.2 L16.7 14 L18.4 21.3 L12 17.4 L5.6 21.3 L7.3 14 L1.7 9.2 L9.1 8.6 Z"/>',
  rayo: '<path fill="currentColor" d="M14.5 1 L4.5 13.5 H11 L9 23 L19.5 9.5 H13 Z"/>',
  pica: '<path fill="currentColor" d="M12 1.5 C9 6 3 9.5 3 14.2 C3 17.3 5.4 19 7.8 19 C9.3 19 10.5 18.3 11.1 17.4 L9.5 22.5 H14.5 L12.9 17.4 C13.5 18.3 14.7 19 16.2 19 C18.6 19 21 17.3 21 14.2 C21 9.5 15 6 12 1.5 Z"/>',
  daga: '<g fill="currentColor"><path d="M12 1 L14.2 5 V14.5 H9.8 V5 Z"/><rect x="6" y="14.5" width="12" height="2.4" rx="1"/><rect x="10.8" y="16.9" width="2.4" height="4.3"/><circle cx="12" cy="22" r="1.5"/></g>',
  ojo: '<g><path fill="currentColor" d="M1 12 C4.5 6 8 4.5 12 4.5 C16 4.5 19.5 6 23 12 C19.5 18 16 19.5 12 19.5 C8 19.5 4.5 18 1 12 Z"/><circle cx="12" cy="12" r="4.3" fill="var(--fondo-emblema)"/><circle cx="12" cy="12" r="2.2" fill="currentColor"/></g>',
  dado: '<g><rect x="2.5" y="2.5" width="19" height="19" rx="4" fill="currentColor"/><g fill="var(--fondo-emblema)"><circle cx="7.6" cy="7.6" r="1.9"/><circle cx="12" cy="12" r="1.9"/><circle cx="16.4" cy="16.4" r="1.9"/></g></g>',
  llave: '<g fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><circle cx="6.5" cy="12" r="4.3"/><path d="M10.8 12 H22 M18 12 V16 M21.5 12 V15"/></g>',
  ancla: '<g fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="4.2" r="2.2"/><path d="M12 6.4 V21.5 M7.5 10 H16.5 M3.5 13.5 C4 18.5 8 21.5 12 21.5 C16 21.5 20 18.5 20.5 13.5 M3.5 13.5 L2 15.5 M3.5 13.5 L5.8 14.5 M20.5 13.5 L22 15.5 M20.5 13.5 L18.2 14.5"/></g>',
};

/**
 * Devuelve el SVG del emblema como texto.
 * @param {{marco, color, estilo, simbolo?, iniciales?}} e
 */
export function emblemaSvg(e, tam = 40) {
  if (!e) return `<svg width="${tam}" height="${tam}" viewBox="0 0 100 100"><circle cx="50" cy="50" r="44" fill="none" stroke="#3a3e44" stroke-width="5" stroke-dasharray="8 7"/></svg>`;
  const color = (COLORES[e.color] || COLORES.hueso).hex;
  const lleno = e.estilo === "lleno";
  const marco = (MARCOS[e.marco] || MARCOS.circulo)
    .replace("/>", lleno ? ` fill="${color}" stroke="${color}" stroke-width="5"/>` : ` fill="${FONDO}" stroke="${color}" stroke-width="6"/>`);
  const tinta = lleno ? FONDO : color;      // el símbolo se recorta sobre el marco lleno
  const fondoSimbolo = lleno ? color : FONDO;
  let centro;
  if (e.iniciales) {
    const largo = e.iniciales.length;
    centro = `<text x="50" y="${e.marco === "escudo" ? 63 : 61}" text-anchor="middle" fill="${tinta}"
      font-family="Bebas Neue, Impact, Arial Narrow, sans-serif" font-size="${largo > 2 ? 34 : 42}" letter-spacing="1">${escapar(e.iniciales)}</text>`;
  } else {
    const escala = e.marco === "rombo" ? 1.65 : 1.9;
    const y = e.marco === "escudo" ? 47 : 50;
    centro = `<g transform="translate(50 ${y}) scale(${escala}) translate(-12 -12)" color="${tinta}" style="--fondo-emblema:${fondoSimbolo}">${SIMBOLOS[e.simbolo] || SIMBOLOS.estrella}</g>`;
  }
  return `<svg width="${tam}" height="${tam}" viewBox="0 0 100 100" role="img" aria-label="emblema">${marco}${centro}</svg>`;
}

function escapar(t) {
  return t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
}
