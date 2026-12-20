// Bandeja de evidencias, reportes y notificaciones.
import { api, sesion } from "../api.js";
import { actualizarContadores } from "../app.js";
import { al, ejecutar, estado, fecha, fechaHora, html, opciones, pintar, tabla, vacio } from "../ui.js";
import { activarArchivos, revisarEvidencia } from "./postulantes.js";

export async function verEvidencias(vista) {
  const lista = await api.get("/evidencias");
  pintar(vista, html`<header class="cabeza"><div><h1>Evidencias por revisar</h1><p>De la más antigua a la más reciente.</p></div></header>
    <section class="bloque">${tabla(["Postulante", "Actividad", "Archivo", "Cargada", "Acciones"], lista.map((e) => ({
      celdas: [html`<a href="#/postulantes/${e.inscripcion_id}"><strong>${e.postulante}</strong></a><br><span class="suave chico">${e.programa}</span>`,
        html`${e.actividad}<br><span class="suave chico">${e.curso}, límite ${fecha(e.fecha_limite)}</span>`,
        html`<button class="enlace" data-archivo="${e.id}">${e.archivo}</button>${e.comentario ? html`<br><span class="chico">${e.comentario}</span>` : ""}`, fechaHora(e.fecha_carga),
        html`<div class="acciones"><button class="principal" data-decidir="APROBADA" data-id="${e.id}">Aprobar</button><button class="peligro" data-decidir="RECHAZADA" data-id="${e.id}">Rechazar</button></div>`],
    })), "No hay evidencias esperando revisión.")}</section>`);
  activarArchivos(vista);
  al(vista, "[data-decidir]", "click", (b) => {
    const e = lista.find((x) => String(x.id) === b.dataset.id);
    revisarEvidencia(e.id, e.actividad, () => verEvidencias(vista))(b.dataset.decidir);
  });
}

export async function verReportes(vista) {
  const inscripciones = await api.get("/inscripciones");
  const programas = [...new Map(inscripciones.map((i) => [i.programa_id, i.programa]))];
  const lista = (pares) => pares.map(([v, t]) => html`<option value="${v}">${t}</option>`);
  const personas = lista(inscripciones.map((i) => [i.id, `${i.postulante}, ${i.programa}`]));
  const botones = html`<div class="acciones"><button class="principal" value="xlsx">Descargar Excel</button><button class="principal" value="pdf">Descargar PDF</button></div>`;

  pintar(vista, html`<header class="cabeza"><div><h1>Reportes</h1><p>Se generan con los datos de este momento e incluyen quién los descargó y con qué filtros.</p></div></header>
    ${inscripciones.length ? "" : html`<p class="bloque">Todavía no tienes postulantes, así que los reportes saldrán vacíos.</p>`}
    <div class="rejilla">
    <form class="bloque" data-ruta="/reportes/matriz"><h2>Matriz consolidada</h2><p class="suave">Una fila por postulante con avance, plazos, tutor y riesgo.</p>
      <div class="filtros" style="margin-top:12px"><label>Programa<select name="programa_id"><option value="">Todos</option>${lista(programas)}</select></label>
      <label>Riesgo<select name="riesgo"><option value="">Todos</option>${lista(opciones("ALTO", "MEDIO", "BAJO"))}</select></label>
      <label>Estado<select name="estado"><option value="">Todos</option>${lista(opciones("EN_PROCESO", "APROBADO", "NO_APROBADO", "RETIRADO"))}</select></label></div>${botones}</form>
    <form class="bloque" data-ruta="/reportes/trazabilidad"><h2>Informe de trazabilidad</h2><p class="suave">Seguimientos y acciones: quién hizo qué y cuándo.</p>
      <div class="filtros" style="margin-top:12px"><label>Postulante<select name="inscripcion_id"><option value="">Todos</option>${personas}</select></label>
      <label>Desde<input type="date" name="desde"></label><label>Hasta<input type="date" name="hasta"></label></div>${botones}</form>
    <form class="bloque" data-ruta="/reportes/postulante"><h2>Reporte individual</h2><p class="suave">Expediente completo de un postulante.</p>
      <div class="filtros" style="margin-top:12px"><label>Postulante<select name="id" required><option value="">Elige uno</option>${personas}</select></label></div>
      <div class="acciones"><button class="principal" value="pdf">Descargar PDF</button></div></form></div>`);

  al(vista, "form", "submit", (form, ev) => {
    ev.preventDefault();
    const datos = new URLSearchParams([...new FormData(form)].filter(([, v]) => v));
    let ruta = `${form.dataset.ruta}/${datos.get("id")}`;
    if (!datos.has("id")) { datos.set("formato", ev.submitter.value); ruta = `${form.dataset.ruta}?${datos}`; }
    ejecutar(ev.submitter, () => api.descargar(ruta), "Reporte descargado");
  });
}

export async function verNotificaciones(vista, { filtros }) {
  const equipo = sesion.usuario.rol !== "POSTULANTE";
  const todas = equipo && (filtros.has("todas") || sesion.usuario.rol === "ADMINISTRADOR");
  const lista = await api.get(`/notificaciones${todas ? "?todas=true" : ""}`);
  pintar(vista, html`<header class="cabeza"><div><h1>Notificaciones</h1><p>${todas ? "Correos enviados a los postulantes y al equipo." : "Mensajes que el sistema te envió por correo."}</p></div>
    ${equipo && sesion.usuario.rol !== "ADMINISTRADOR" ? html`<a class="boton" href="${todas ? "#/notificaciones" : "#/notificaciones?todas=1"}">${todas ? "Ver solo las mías" : "Ver las de mis postulantes"}</a>` : ""}</header>
    <section class="bloque">${lista.length ? lista.map((n) => html`<article class="seguimiento"><div class="titulo-fila" style="margin:0"><h3>${n.asunto}</h3>${estado(n.estado)}</div>
      <span class="suave chico">${fechaHora(n.creada_en)}${todas ? `, para ${n.para}` : ""}</span>
      <p style="white-space:pre-line">${n.cuerpo.split("\n\n").slice(1, -2).join("\n")}</p>${n.error ? html`<p class="error">${n.error}</p>` : ""}</article>`)
      : vacio("No hay notificaciones.")}</section>`);
  if (!todas && lista.some((n) => !n.leida)) { await api.put("/notificaciones/leidas"); actualizarContadores(); }
}
