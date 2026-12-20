// Listado de postulantes y ficha individual.
import { api, sesion } from "../api.js";
import { actualizarContadores } from "../app.js";
import { activarFilas, activarPlazos, al, avance, avisar, dias, ejecutar, estado, fecha, fechaHora, html, lineaPlazos,
  opciones, pct, pintar, plural, semaforo, tabla, texto, vacio, ventana } from "../ui.js";

// ---------- Listado ----------
export async function verPostulantes(vista, { filtros }) {
  const todos = await api.get("/inscripciones");
  const programas = [...new Map(todos.map((i) => [i.programa_id, i.programa]))];
  const tutores = [...new Set(todos.map((i) => i.tutor || "Sin asignar"))].sort();
  const lista = (pares) => pares.map(([v, t]) => html`<option value="${v}">${t}</option>`);

  pintar(vista, html`<header class="cabeza"><div><h1>Postulantes</h1><p data-total></p></div></header>
    <section class="bloque"><div class="filtros">
      <label>Buscar<input name="buscar" type="search" placeholder="Nombre o correo"></label>
      <label>Programa<select name="programa"><option value="">Todos</option>${lista(programas)}</select></label>
      <label>Riesgo<select name="riesgo"><option value="">Todos</option>${lista(opciones("ALTO", "MEDIO", "BAJO"))}</select></label>
      <label>Estado<select name="estado"><option value="">Todos</option>${lista(opciones("EN_PROCESO", "APROBADO", "NO_APROBADO", "RETIRADO"))}</select></label>
      <label>Tutor<select name="tutor"><option value="">Todos</option>${lista(tutores.map((t) => [t, t]))}</select></label>
    </div><div data-lista></div></section>`);

  const controles = [...vista.querySelectorAll(".filtros [name]")];
  controles.forEach((c) => { c.value = filtros.get(c.name) || ""; });
  const desde = Number(filtros.get("desde") || 0);
  const hasta = Number(filtros.get("hasta") || 100);
  const orden = { ALTO: 0, MEDIO: 1, BAJO: 2, NO_APLICA: 3 };

  const mostrar = () => {
    const f = Object.fromEntries(controles.map((c) => [c.name, c.value]));
    const texto_ = f.buscar.trim().toLowerCase();
    const filas = todos.filter((i) => (!texto_ || `${i.postulante} ${i.email}`.toLowerCase().includes(texto_))
      && (!f.programa || String(i.programa_id) === f.programa) && (!f.riesgo || i.riesgo === f.riesgo)
      && (!f.estado || i.estado === f.estado) && (!f.tutor || (i.tutor || "Sin asignar") === f.tutor)
      && (filtros.has("desde") ? (i.avance > desde || desde === 0) && i.avance <= hasta && i.estado !== "RETIRADO" : true))
      .sort((a, b) => orden[a.riesgo] - orden[b.riesgo] || (a.dias ?? 999) - (b.dias ?? 999));
    vista.querySelector("[data-total]").textContent = `${filas.length} de ${plural(todos.length, "postulante", "postulantes")}`
      + (filtros.has("desde") ? `, con avance entre ${desde} y ${hasta} %` : "");
    const caja = vista.querySelector("[data-lista]");
    pintar(caja, tabla(["Postulante", "Programa", "Riesgo", "Avance", "Próxima entrega", "Tutor", "Estado"], filas.map((i) => ({
      ir: `#/postulantes/${i.id}`,
      celdas: [html`<a href="#/postulantes/${i.id}"><strong>${i.postulante}</strong></a>`, html`${i.programa}<br><span class="suave chico">${i.convocatoria}</span>`,
        html`<span title="${i.motivos.join(". ")}">${semaforo(i.riesgo)}</span>`, avance(i.avance), dias(i.dias),
        i.tutor || html`<span class="suave">Sin asignar</span>`, estado(i.estado)],
    })), "Ningún postulante coincide con los filtros."));
    activarFilas(caja);
  };
  controles.forEach((c) => c.addEventListener("input", mostrar));
  mostrar();
}

// ---------- Piezas de la ficha (también las usa el portal del postulante) ----------
export function bloqueCursos(f) {
  return html`<section class="bloque"><h2>Cursos asignados</h2>${tabla(["Curso", "Peso", "Avance", "Mínimo", "Resultado"],
    f.cursos.map((c) => ({ celdas: [html`<strong>${c.nombre}</strong>${c.requisitos ? html`<br><span class="suave chico">${c.requisitos}</span>` : ""}`,
      pct(c.peso), avance(c.avance), pct(c.avance_minimo), estado(c.aprobado ? "APROBADO" : "EN_PROCESO")] })))}</section>`;
}

export function entrega(e, acciones) {
  return html`<div class="entrega"><div class="titulo-fila" style="margin:0"><button type="button" class="enlace" data-archivo="${e.id}">${e.archivo}</button>${estado(e.estado === "PENDIENTE" ? "EN_REVISION" : e.estado)}</div>
    <span class="suave">Versión ${e.version}, cargada el ${fechaHora(e.fecha_carga)}${e.revisor ? `. Revisó ${e.revisor} el ${fechaHora(e.fecha_revision)}` : ""}</span>
    ${e.comentario ? html`<span>Comentario: ${e.comentario}</span>` : ""}
    ${e.observaciones ? html`<span class="${e.estado === "RECHAZADA" ? "nota" : ""}">Observaciones: ${e.observaciones}</span>` : ""}
    ${acciones || ""}</div>`;
}

export function actividad(a, accionesDe, lateral) {
  return html`<article class="actividad" id="actividad-${a.id}"><div><h3>${a.nombre}</h3>
    <p class="suave chico">${texto(a.tipo)} de ${a.curso}, vale ${pct(a.ponderacion)} del curso${a.obligatoria ? "" : ", opcional"}</p>
    ${a.descripcion ? html`<p class="chico">${a.descripcion}</p>` : ""}</div>
    <div class="lado">${estado(a.estado)}<span class="chico suave">${fecha(a.fecha_limite)}${["APROBADA", "EN_REVISION"].includes(a.estado)
      ? `, entregada ${a.plazo === "TARDIA" ? "fuera de plazo" : "a tiempo"}` : `. ${dias(a.dias)}`}</span>${lateral ? lateral(a) : ""}</div>
    ${[...a.evidencias].reverse().map((e) => entrega(e, accionesDe?.(e)))}</article>`;
}

export const activarArchivos = (raiz) =>
  al(raiz, "[data-archivo]", "click", (b) => ejecutar(b, () => api.descargar(`/evidencias/${b.dataset.archivo}/archivo`)));

export function revisarEvidencia(id, nombre, alTerminar) {
  const abrir = (decision) => ventana({
    titulo: decision === "APROBADA" ? `Aprobar «${nombre}»` : `Rechazar «${nombre}»`,
    intro: decision === "APROBADA" ? "La actividad sumará al avance del postulante." : "El postulante recibirá el motivo y podrá cargar otra versión.",
    boton: decision === "APROBADA" ? "Aprobar" : "Rechazar",
    campos: [{ n: "observaciones", t: "Observaciones", tipo: "area", req: decision === "RECHAZADA" }],
    enviar: async (d) => {
      const r = await api.put(`/evidencias/${id}/revision`, { estado: decision, ...d });
      avisar(r.estado_inscripcion === "APROBADO" ? "Evidencia aprobada. El postulante completó su proceso" : decision === "APROBADA" ? "Evidencia aprobada" : "Evidencia rechazada");
      actualizarContadores();
      alTerminar();
    },
  });
  return abrir;
}

// ---------- Ficha ----------
export async function verFicha(vista, { id }) {
  const [f, historial] = await Promise.all([api.get(`/inscripciones/${id}`), api.get(`/inscripciones/${id}/historial`)]);
  const rol = sesion.usuario.rol;
  const puedeRevisar = ["COORDINADOR", "TUTOR"].includes(rol) && f.estado === "EN_PROCESO";
  const recargar = () => verFicha(vista, { id });
  const activa = vista.dataset.pestana || "actividades";
  const p = f.perfil;

  const botones = (e) => (puedeRevisar && e.estado === "PENDIENTE" ? html`<div class="acciones">
    <button class="principal" data-revisar="APROBADA" data-id="${e.id}">Aprobar</button>
    <button class="peligro" data-revisar="RECHAZADA" data-id="${e.id}">Rechazar</button></div>` : "");

  pintar(vista, html`<p><a href="#/postulantes">Postulantes</a></p>
    <header class="cabeza"><div><h1>${f.postulante}</h1><p>${f.programa}, ${f.convocatoria}</p></div>
      <div class="acciones">${rol === "TUTOR" && f.estado === "EN_PROCESO" ? html`<button class="principal" data-seguimiento>Registrar seguimiento</button>` : ""}
      ${rol === "COORDINADOR" ? html`<button data-tutor>Asignar tutor</button><button data-estado>Cambiar estado</button>` : ""}
      <button data-pdf>Reporte PDF</button></div></header>
    <section class="bloque"><div class="rejilla"><div>
      <p style="margin-bottom:8px">${semaforo(f.riesgo)}</p>
      <ul style="margin:0;padding-left:18px">${f.motivos.map((m) => html`<li>${m}</li>`)}</ul></div>
      <dl class="pares"><dt>Avance</dt><dd>${avance(f.avance)}</dd><dt>Mínimo</dt><dd>${pct(f.avance_minimo)}</dd>
        <dt>A tiempo</dt><dd>${pct(f.cumplimiento)}</dd><dt>Próximo plazo</dt><dd>${dias(f.dias)}</dd></dl>
      <dl class="pares"><dt>Estado</dt><dd>${estado(f.estado)}</dd><dt>Tutor</dt><dd>${f.tutor || "Sin asignar"}</dd>
        <dt>Inscripción</dt><dd>${fecha(f.fecha_inscripcion)}</dd><dt>Cierre</dt><dd>${fecha(f.fecha_cierre)}</dd></dl></div></section>
    <section class="bloque"><h2>Línea de plazos</h2>${lineaPlazos(f) || vacio("Los cursos todavía no tienen actividades.")}</section>
    <div class="pestanas" role="tablist">${[["actividades", `Actividades (${f.actividades.length})`], ["seguimientos", `Seguimientos (${f.seguimientos})`],
      ["historial", "Historial"], ["datos", "Datos personales"]].map(([c, t]) =>
      html`<button role="tab" data-pestana="${c}" aria-selected="${c === activa}">${t}</button>`)}</div>
    <div data-panel="actividades">${bloqueCursos(f)}<section class="bloque"><h2>Actividades y evidencias</h2>
      ${f.actividades.length ? f.actividades.map((a) => actividad(a, botones)) : vacio("Sin actividades.")}</section></div>
    <div data-panel="seguimientos"><section class="bloque"><h2>Seguimientos</h2>${f.detalle_seguimientos.length
      ? [...f.detalle_seguimientos].reverse().map((s) => bloqueSeguimiento(s, rol === "TUTOR")) : vacio("Todavía no hay seguimientos de este postulante.")}</section></div>
    <div data-panel="historial"><section class="bloque"><div class="titulo-fila"><h2>Historial</h2><div class="acciones">
      <button data-traza="pdf">Trazabilidad PDF</button><button data-traza="xlsx">Trazabilidad Excel</button></div></div>
      <ol class="historial">${historial.map((h) => html`<li class="${h.rol ? "" : "sistema"}"><span class="suave chico">${fechaHora(h.fecha_hora)}. ${h.usuario}${h.rol ? `, ${texto(h.rol).toLowerCase()}` : ""}</span><br>${h.detalle}</li>`)}</ol></section></div>
    <div data-panel="datos"><section class="bloque"><h2>Datos personales</h2><dl class="pares"><dt>Identificación</dt><dd>${p.identificacion}</dd>
      <dt>Correo</dt><dd>${p.email}</dd><dt>Teléfono</dt><dd>${p.telefono}</dd><dt>Ciudad</dt><dd>${p.ciudad}</dd><dt>Dirección</dt><dd>${p.direccion || "Sin registrar"}</dd>
      <dt>Título de grado</dt><dd>${p.titulo_grado || "Sin registrar"}</dd><dt>Universidad</dt><dd>${p.universidad || "Sin registrar"}</dd></dl></section></div>`);

  const abrirPestana = (clave) => {
    vista.dataset.pestana = clave;
    vista.querySelectorAll("[data-panel]").forEach((e) => { e.hidden = e.dataset.panel !== clave; });
    vista.querySelectorAll("[role=tab]").forEach((e) => e.setAttribute("aria-selected", e.dataset.pestana === clave));
  };
  abrirPestana(activa);
  al(vista, "[role=tab]", "click", (b) => abrirPestana(b.dataset.pestana));
  al(vista, ".hito", "click", () => abrirPestana("actividades"));
  activarPlazos(vista);
  activarArchivos(vista);

  al(vista, "[data-revisar]", "click", (b) => {
    const a = f.actividades.find((x) => x.evidencias.some((e) => String(e.id) === b.dataset.id));
    revisarEvidencia(b.dataset.id, a.nombre, recargar)(b.dataset.revisar);
  });
  al(vista, "[data-adjunto]", "click", (b) => ejecutar(b, () => api.descargar(`/seguimientos/${b.dataset.adjunto}/archivo`)));
  al(vista, "[data-caso]", "change", (s) => ejecutar(s, async () => { await api.put(`/seguimientos/${s.dataset.caso}/estado`, { estado_caso: s.value }); recargar(); }, "Estado del caso actualizado"));
  al(vista, "[data-traza]", "click", (b) => ejecutar(b, () => api.descargar(`/reportes/trazabilidad?formato=${b.dataset.traza}&inscripcion_id=${id}`), "Informe descargado"));
  const pdf = vista.querySelector("[data-pdf]");
  pdf.onclick = () => ejecutar(pdf, () => api.descargar(`/reportes/postulante/${id}`), "Reporte descargado");

  vista.querySelector("[data-seguimiento]")?.addEventListener("click", () => nuevoSeguimiento(f, () => { vista.dataset.pestana = "seguimientos"; recargar(); }));
  vista.querySelector("[data-tutor]")?.addEventListener("click", async () => {
    const tutores = await api.get("/tutores");
    ventana({ titulo: "Asignar tutor", campos: [{ n: "tutor_id", t: "Tutor", ancho: true, v: f.tutor_id, op: [["", "Sin asignar"], ...tutores.map((t) => [t.id, t.nombre])] }],
      boton: "Asignar tutor", enviar: async (d) => { await api.put(`/inscripciones/${id}/tutor`, { tutor_id: d.tutor_id ? Number(d.tutor_id) : null }); avisar("Tutor asignado"); recargar(); } });
  });
  vista.querySelector("[data-estado]")?.addEventListener("click", () => ventana({
    titulo: "Cambiar estado", intro: "El cambio queda en el historial con tu nombre y el motivo.", boton: "Cambiar estado",
    campos: [{ n: "estado", t: "Estado nuevo", ancho: true, op: opciones("EN_PROCESO", "APROBADO", "NO_APROBADO", "RETIRADO").filter(([v]) => v !== f.estado) },
      { n: "motivo", t: "Motivo", tipo: "area", req: true }],
    enviar: async (d) => { await api.put(`/inscripciones/${id}/estado`, d); avisar("Estado actualizado"); recargar(); },
  }));
}

export function bloqueSeguimiento(s, editable = false, responder = null) {
  return html`<article class="seguimiento"><div class="titulo-fila" style="margin:0"><h3>Seguimiento n.º ${s.numero}</h3>${estado(s.resultado)}</div>
    <span class="suave chico">${fechaHora(s.fecha_hora)}, ${texto(s.tipo_contacto)} con ${s.tutor}</span>
    ${s.observaciones ? html`<p>${s.observaciones}</p>` : ""}
    <dl class="pares">${[["Compromisos", s.compromisos], ["Recomendaciones", s.recomendaciones],
      ["Próxima acción", s.proxima_accion && `${s.proxima_accion}${s.fecha_proxima ? ` (${fecha(s.fecha_proxima)})` : ""}`],
      ["Respuesta", s.respuesta_postulante && `${s.respuesta_postulante} (${fechaHora(s.fecha_respuesta)})`]]
      .filter(([, v]) => v).map(([t, v]) => html`<dt>${t}</dt><dd>${v}</dd>`)}
      ${s.archivo && !responder ? html`<dt>Adjunto</dt><dd><button class="enlace" data-adjunto="${s.id}">${s.archivo}</button></dd>` : ""}
      <dt>Caso</dt><dd>${editable ? html`<select data-caso="${s.id}" aria-label="Estado del caso" style="width:auto;margin:0">${opciones("ABIERTO", "EN_SEGUIMIENTO", "CERRADO").map(([v, t]) =>
        v === s.estado_caso ? html`<option value="${v}" selected>${t}</option>` : html`<option value="${v}">${t}</option>`)}</select>` : texto(s.estado_caso)}</dd></dl>
    ${responder && !s.respuesta_postulante ? html`<div><button data-responder="${s.id}">Responder</button></div>` : ""}</article>`;
}

function nuevoSeguimiento(f, alTerminar) {
  ventana({
    titulo: `Seguimiento a ${f.postulante}`, intro: "La fecha, la hora, el número y tu nombre se registran solos.", boton: "Registrar seguimiento",
    campos: [
      { n: "tipo_contacto", t: "Medio de contacto", op: opciones("LLAMADA", "CORREO", "WHATSAPP", "VIDEOCONFERENCIA", "PRESENCIAL") },
      { n: "resultado", t: "Resultado", op: opciones("EFECTIVO", "SIN_RESPUESTA", "REPROGRAMADO") },
      { n: "observaciones", t: "Observaciones", tipo: "area", req: true, ayuda: "Nota interna: el postulante no la ve." },
      { n: "respuesta_postulante", t: "Respuesta del postulante", tipo: "area", ayuda: "Si la dejas vacía, él puede responder desde su cuenta." },
      { n: "compromisos", t: "Compromisos adquiridos", tipo: "area" },
      { n: "recomendaciones", t: "Recomendaciones", tipo: "area" },
      { n: "proxima_accion", t: "Próxima acción" },
      { n: "fecha_proxima", t: "Fecha de la próxima acción", tipo: "date" },
      { n: "estado_caso", t: "Estado del caso", op: opciones("ABIERTO", "EN_SEGUIMIENTO", "CERRADO") },
      { n: "archivo", t: "Evidencia del contacto (opcional)", tipo: "file", atr: 'accept=".pdf,.docx,.xlsx,.pptx,.zip,.png,.jpg,.jpeg"' },
    ],
    enviar: async (d, form) => {
      const datos = new FormData();
      Object.entries(d).forEach(([k, v]) => { if (v) datos.append(k, v); });
      const archivo = form.elements.archivo.files[0];
      if (archivo) datos.append("archivo", archivo);
      await api.post(`/inscripciones/${f.id}/seguimientos`, datos);
      avisar("Seguimiento registrado");
      alTerminar();
    },
  });
}
