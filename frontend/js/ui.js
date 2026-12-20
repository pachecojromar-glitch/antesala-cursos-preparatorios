// Piezas de interfaz que se repiten en todas las pantallas.

// ---------- Plantillas seguras ----------
// html`...` escapa todo lo que se inserta, así un texto con <script> se muestra y no se ejecuta.
class Seguro { constructor(texto) { this.texto = texto; } toString() { return this.texto; } }
const escapar = (v) => String(v).replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const convertir = (v) => {
  if (v === null || v === undefined || v === false) return "";
  if (Array.isArray(v)) return v.map(convertir).join("");
  return v instanceof Seguro ? v.texto : escapar(v);
};
export const html = (partes, ...valores) =>
  new Seguro(partes.reduce((t, parte, i) => t + parte + (i < valores.length ? convertir(valores[i]) : ""), ""));
export const pintar = (elemento, contenido) => { elemento.innerHTML = convertir(contenido); };
export const al = (raiz, selector, evento, accion) =>
  raiz.querySelectorAll(selector).forEach((e) => e.addEventListener(evento, (ev) => accion(e, ev)));

// ---------- Textos ----------
const TEXTOS = {
  ADMINISTRADOR: "Administrador", COORDINADOR: "Coordinador de programa", TUTOR: "Tutor", POSTULANTE: "Postulante",
  EN_PROCESO: "En proceso", APROBADO: "Aprobado", NO_APROBADO: "No aprobado", RETIRADO: "Retirado",
  ALTO: "Alto", MEDIO: "Medio", BAJO: "Bajo", NO_APLICA: "No aplica",
  APROBADA: "Aprobada", EN_REVISION: "En revisión", PENDIENTE: "Pendiente", RECHAZADA: "Por corregir", VENCIDA: "Vencida",
  LLAMADA: "Llamada telefónica", CORREO: "Correo electrónico", WHATSAPP: "WhatsApp",
  VIDEOCONFERENCIA: "Videoconferencia", PRESENCIAL: "Reunión presencial",
  EFECTIVO: "Contacto efectivo", SIN_RESPUESTA: "Sin respuesta", REPROGRAMADO: "Reprogramado",
  ABIERTO: "Abierto", EN_SEGUIMIENTO: "En seguimiento", CERRADO: "Cerrado",
  ABIERTA: "Abierta", CERRADA: "Cerrada", PROGRAMADA: "Programada", INACTIVA: "Inactiva",
  ACTIVIDAD: "Actividad", PROYECTO: "Proyecto", ENVIADA: "Enviado", SIMULADA: "Simulado", ERROR: "Con error",
  A_TIEMPO: "A tiempo", TARDIA: "Fuera de plazo",
};
export const texto = (clave) => TEXTOS[clave] ?? clave ?? "";
export const opciones = (...claves) => claves.map((c) => [c, texto(c)]);

const aFecha = (v) => new Date(v.length === 10 ? `${v}T00:00:00` : v);
export const fecha = (v) => (v ? aFecha(v).toLocaleDateString("es-EC", { day: "numeric", month: "short", year: "numeric" }) : "");
export const fechaCorta = (v) => aFecha(v).toLocaleDateString("es-EC", { day: "numeric", month: "short" });
export const fechaHora = (v) => (v ? `${fecha(v)}, ${aFecha(v).toLocaleTimeString("es-EC", { hour: "2-digit", minute: "2-digit", hour12: false })}` : "");
export const pct = (v) => (v === null || v === undefined ? "Sin datos" : `${String(v).replace(".", ",")} %`);
export const plural = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;
export function dias(n) {
  if (n === null || n === undefined) return "Nada pendiente";
  if (n < 0) return `Venció hace ${plural(-n, "día", "días")}`;
  return n === 0 ? "Vence hoy" : n === 1 ? "Vence mañana" : `Faltan ${n} días`;
}

// ---------- Estados con icono ----------
const FORMAS = {
  ok: (c) => `<circle cx="8" cy="8" r="8" fill="${c}"/><path d="M4.5 8.3l2.4 2.4 4.6-5" fill="none" stroke="#fff" stroke-width="2"/>`,
  mal: (c) => `<path d="M8 .5l8 14.5H0z" fill="${c}"/><path d="M8 5.5v4.5M8 11.4v1.6" stroke="#fff" stroke-width="1.8"/>`,
  medio: (c) => `<path d="M8 0l8 8-8 8-8-8z" fill="${c}"/><path d="M8 4v5M8 10.4v1.6" stroke="#2b1d00" stroke-width="1.8"/>`,
  reloj: (c) => `<circle cx="8" cy="8" r="8" fill="${c}"/><path d="M8 4v4.3l2.8 1.6" fill="none" stroke="#fff" stroke-width="1.8"/>`,
  vacio: (c) => `<circle cx="8" cy="8" r="6.8" fill="#fff" stroke="${c}" stroke-width="2.4"/>`,
  corregir: (c) => `<rect width="16" height="16" rx="3" fill="${c}"/><path d="M4.8 4.8l6.4 6.4M11.2 4.8l-6.4 6.4" stroke="#2b1200" stroke-width="1.8"/>`,
};
const ICONOS = {
  APROBADA: ["ok", "--bajo"], APROBADO: ["ok", "--bajo"], A_TIEMPO: ["ok", "--bajo"], ENVIADA: ["ok", "--bajo"],
  BAJO: ["ok", "--bajo"], MEDIO: ["medio", "--medio"], ALTO: ["mal", "--alto"], VENCIDA: ["mal", "--alto"],
  NO_APROBADO: ["mal", "--alto"], ERROR: ["mal", "--alto"], SIN_RESPUESTA: ["mal", "--alto"],
  EN_REVISION: ["reloj", "--revision"], EN_PROCESO: ["reloj", "--revision"], TARDIA: ["medio", "--medio"],
  RECHAZADA: ["corregir", "--corregir"], ABIERTA: ["ok", "--bajo"], EFECTIVO: ["ok", "--bajo"],
};
export function icono(clave) {
  const [forma, color] = ICONOS[clave] || ["vacio", "--neutro"];
  return new Seguro(`<svg viewBox="0 0 16 16" aria-hidden="true">${FORMAS[forma](`var(${color})`)}</svg>`);
}
export const colorDe = (clave) => `var(${(ICONOS[clave] || [0, "--neutro"])[1]})`;
export const estado = (clave) => html`<span class="estado">${icono(clave)}${texto(clave)}</span>`;
export const semaforo = (nivel) => html`<span class="estado semaforo ${nivel}">${icono(nivel)}${texto(nivel)}</span>`;
export const avance = (v) => html`<div class="avance"><span class="via"><i style="width:${v}%"></i></span><b>${pct(v)}</b></div>`;
export const vacio = (mensaje) => html`<p class="vacio">${mensaje}</p>`;

// ---------- Tabla: en el celular cada fila se vuelve una tarjeta ----------
export function tabla(columnas, filas, siVacia = "No hay registros.") {
  if (!filas.length) return vacio(siVacia);
  return html`<div class="envoltura"><table class="tabla">
    <thead><tr>${columnas.map((c) => html`<th scope="col">${c}</th>`)}</tr></thead>
    <tbody>${filas.map((f) => html`<tr class="${f.ir ? "ir" : ""}" data-ir="${f.ir || ""}">
      ${f.celdas.map((c, i) => html`<td data-l="${columnas[i]}"><div>${c}</div></td>`)}</tr>`)}</tbody></table></div>`;
}
export const activarFilas = (raiz) =>
  al(raiz, "tr.ir", "click", (f, ev) => { if (!ev.target.closest("a,button")) location.hash = f.dataset.ir; });

// ---------- Línea de plazos ----------
export function lineaPlazos(ficha) {
  const acts = ficha.actividades;
  if (!acts.length) return "";
  const t = (v) => aFecha(v.slice(0, 10)).getTime();
  const ahora = new Date().setHours(0, 0, 0, 0);
  const inicio = t(ficha.fecha_inscripcion);
  const fin = Math.max(ahora, ...acts.map((a) => t(a.fecha_limite)));
  const desde = Math.min(inicio, ...acts.map((a) => t(a.fecha_limite)));
  const pos = (v) => (fin === desde ? 50 : (100 * (v - desde)) / (fin - desde));
  return html`<div class="plazos" role="group" aria-label="Línea de plazos">
    <div class="eje"></div><div class="pasado" style="width:calc(${pos(ahora)}% + 10px)"></div>
    <div class="hoy" style="left:${pos(ahora)}%"><span>Hoy</span></div>
    ${acts.map((a, i) => html`<button type="button" class="hito ${i % 2 ? "abajo" : "arriba"}" style="left:${pos(t(a.fecha_limite))}%"
      data-actividad="${a.id}" title="${a.nombre}: ${texto(a.estado)}" aria-label="${a.nombre}, ${fecha(a.fecha_limite)}, ${texto(a.estado)}">
      ${icono(a.estado)}<span>${fechaCorta(a.fecha_limite)}</span></button>`)}</div>`;
}
export function activarPlazos(raiz) {
  al(raiz, ".hito", "click", (b) => {
    const destino = raiz.querySelector(`#actividad-${b.dataset.actividad}`);
    if (!destino) return;
    raiz.querySelectorAll(".resaltada").forEach((e) => e.classList.remove("resaltada"));
    destino.classList.add("resaltada");
    destino.scrollIntoView({ block: "center", behavior: "smooth" });
  });
}

// ---------- Avisos ----------
export function avisar(mensaje, mal = false) {
  const caja = document.createElement("div");
  caja.className = `aviso${mal ? " mal" : ""}`;
  caja.textContent = mensaje;
  document.getElementById("avisos").append(caja);
  setTimeout(() => caja.remove(), mal ? 7000 : 4000);
}
// Ejecuta una acción de un botón: lo bloquea mientras trabaja y muestra el error si falla.
export async function ejecutar(boton, accion, exito) {
  boton.disabled = true;
  try {
    await accion();
    if (exito) avisar(exito);
  } catch (e) {
    avisar(e.message, true);
  } finally {
    boton.disabled = false;
  }
}

// ---------- Formularios en ventana ----------
// campos: [{ n: nombre, t: etiqueta, tipo, op: opciones, v: valor, req, ayuda, ancho, atr }]
export function campo(c) {
  const id = `c-${c.n}`;
  const req = c.req ? new Seguro("required") : "";
  const atr = new Seguro(c.atr || "");
  const ayuda = c.ayuda ? html`<span class="ayuda">${c.ayuda}</span>` : "";
  const clase = c.ancho || c.tipo === "area" ? "ancho" : "";
  if (c.tipo === "marca") {
    return html`<label class="marca ancho"><input type="checkbox" name="${c.n}" ${c.v ? new Seguro("checked") : ""} ${req}><span>${c.t}${ayuda}</span></label>`;
  }
  let control;
  if (c.tipo === "area") control = html`<textarea id="${id}" name="${c.n}" ${req} ${atr}>${c.v ?? ""}</textarea>`;
  else if (c.op) {
    control = html`<select id="${id}" name="${c.n}" ${req}>${c.op.map(([v, t]) =>
      html`<option value="${v}" ${String(v) === String(c.v ?? "") ? new Seguro("selected") : ""}>${t}</option>`)}</select>`;
  } else control = html`<input id="${id}" name="${c.n}" type="${c.tipo || "text"}" value="${c.v ?? ""}" ${req} ${atr}>`;
  return html`<div class="${clase}"><label for="${id}">${c.t}${c.req || c.op || c.tipo === "file" ? "" : html`<span class="suave"> (opcional)</span>`}</label>${control}${ayuda}</div>`;
}

export function leer(form) {
  const datos = {};
  for (const e of form.elements) {
    if (!e.name) continue;
    if (e.type === "checkbox") datos[e.name] = e.checked;
    else if (e.type === "number") datos[e.name] = e.value === "" ? null : Number(e.value);
    else if (e.type !== "file") datos[e.name] = e.value;
  }
  return datos;
}

export function ventana({ titulo, intro, campos, boton = "Guardar", enviar }) {
  const d = document.createElement("dialog");
  d.setAttribute("aria-label", titulo);
  pintar(d, html`<form method="dialog"><h2>${titulo}</h2>${intro ? html`<p class="suave">${intro}</p>` : ""}
    <div class="campos">${campos.map(campo)}</div><p class="error" role="alert" hidden></p>
    <div class="pie-dialogo"><button type="button" data-cerrar>Cancelar</button><button class="principal">${boton}</button></div></form>`);
  document.body.append(d);
  const form = d.querySelector("form");
  const error = d.querySelector(".error");
  d.querySelector("[data-cerrar]").onclick = () => d.close();
  d.onclose = () => d.remove();
  form.onsubmit = async (ev) => {
    ev.preventDefault();
    const b = form.querySelector(".principal");
    b.disabled = true;
    error.hidden = true;
    try {
      await enviar(leer(form), form);
      d.close();
    } catch (e) {
      error.textContent = e.message;
      error.hidden = false;
      b.disabled = false;
    }
  };
  d.showModal();
  return d;
}
