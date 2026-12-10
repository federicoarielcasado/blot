// Los nombres que ve el jugador. Los números están en el catálogo del servidor.

export const TRABAJOS = {
  cobrar_deuda: "Cobrar una deuda",
  robar_muelle: "Robar en el muelle",
  vender_baul: "Vender desde el baúl",
  extorsionar: "Extorsionar a un comerciante",
  traslado_nocturno: "Traslado nocturno",
  robar_auto: "Robar un auto",
  asaltar_camion: "Asaltar un camión",
  abrir_contenedor: "Abrir un contenedor",
  deposito_fiscal: "Entrar al depósito fiscal",
};

export const NEGOCIOS = {
  deposito: { nombre: "Depósito", imagen: "deposito", unidad: "cajas" },
  punto_de_venta: { nombre: "Punto de venta", imagen: "punto_venta", unidad: "cajas" },
  lavadero: { nombre: "Lavadero", imagen: "lavadero", unidad: "pesos" },
};

export const IMPREVISTOS = {
  patrullero: "Pasa un patrullero",
  sereno: "Aparece el sereno",
  porton: "El portón está trabado",
  perro: "Hay un perro",
  testigo: "Alguien vio todo",
  camion: "El camión no arranca",
};

export const OBJETOS = {
  venda: "Venda", bomba_humo: "Bomba de humo", adrenalina: "Adrenalina",
  sobre: "Sobre", ganzua: "Ganzúa", libreta: "Libreta", taladro: "Taladro", tableta: "Tableta",
};

export const COLORES = {
  hueso: { nombre: "Hueso", hex: "#EDEAE4" },
  verde_agua: { nombre: "Verde agua", hex: "#4FB3BF" },
  ocre: { nombre: "Ocre", hex: "#D1A04A" },
  ladrillo: { nombre: "Ladrillo", hex: "#E06A5E" },
  magenta: { nombre: "Magenta", hex: "#D06BB5" },
  musgo: { nombre: "Musgo", hex: "#8FB36B" },
  acero: { nombre: "Acero", hex: "#7C95C9" },
  lila: { nombre: "Lila", hex: "#A68BD6" },
};

export const MARCOS = { circulo: "Círculo", escudo: "Escudo", rombo: "Rombo" };
export const SIMBOLOS = {
  ancla: "Ancla", llave: "Llave", dado: "Dado", pica: "Pica",
  daga: "Daga", estrella: "Estrella", rayo: "Rayo", ojo: "Ojo",
};

export const PESTANAS = [
  ["inicio", "Inicio"], ["trabajos", "Trabajos"], ["combate", "Combate"], ["negocios", "Negocios"],
  ["banda", "Banda"], ["mercado", "Mercado"], ["inventario", "Inventario"], ["ranking", "Ranking"],
];

/** Ruta de la ilustración del retrato, sea del jugador, de un líder de la IA o de un secuaz. */
export function retrato(clave) {
  if (!clave) return null;
  const carpeta = clave.startsWith("lider") ? "retratos_lideres"
    : clave.startsWith("secuaz") ? "retratos_secuaces" : "retratos_jugador";
  return `/arte/ilus/${carpeta}/${clave}.webp`;
}

export const ARMAS = {
  navaja: "Navaja", cuchillo: "Cuchillo", pistola: "Pistola", pistola_silenciada: "Pistola silenciada",
  escopeta_recortada: "Escopeta recortada", escopeta_bombeo: "Escopeta de bombeo",
  subfusil: "Subfusil", subfusil_silenciado: "Subfusil silenciado",
};

/** Nombre de cualquier cosa del inventario. */
export const articulo = (clave) => ARMAS[clave] ?? OBJETOS[clave] ?? clave;

/** Imagen de cualquier cosa del inventario. */
export function imagenArticulo(clave) {
  if (clave in ARMAS) return `/arte/ilus/armas/${clave}.webp`;
  if (clave === "taladro" || clave === "tableta") return `/arte/ilus/herramientas/${clave}.webp`;
  return `/arte/ilus/objetos/${clave === "bomba_humo" ? "humo" : clave}.webp`;
}
