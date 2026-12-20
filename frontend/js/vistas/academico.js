// Programas, convocatorias, cursos y actividades.
import { api, sesion } from "../api.js";
import { al, avisar, estado, fecha, html, opciones, pct, pintar, plural, tabla, texto, vacio, ventana } from "../ui.js";

const esCoordinador = () => sesion.usuario.rol === "COORDINADOR";

// ---------- Programas ----------
export async function verProgramas(vista) {
  const programas = await api.get("/programas");
  const editar = esCoordinador();
  const recargar = () => verProgramas(vista);

  pintar(vista, html`<header class="cabeza"><div><h1>Programas</h1><p>Maestrías, convocatorias y cursos que exige cada una.</p></div>
    ${editar ? html`<button class="principal" data-nuevo>Crear programa</button>` : ""}</header>
    ${programas.length ? programas.map((p) => html`<section class="bloque"><div class="titulo-fila"><div><h2>${p.nombre}</h2>
      <p class="suave chico">${p.codigo}. Coordina ${p.coordinador}${p.activo ? "" : ". Inactivo"}</p></div>
      <div class="acciones">${editar ? html`<button data-editar="${p.id}">Editar</button><button data-convocatoria="${p.id}">Crear convocatoria</button>`
        : html`<button data-coordinador="${p.id}">Cambiar coordinador</button>`}</div></div>
      ${p.descripcion ? html`<p>${p.descripcion}</p>` : ""}${p.requisitos ? html`<p class="suave">Requisitos: ${p.requisitos}</p>` : ""}
      ${tabla(["Convocatoria", "Estado", "Fechas", "Mínimo", "Cursos", "Inscritos", ...(editar ? ["Acciones"] : [])], p.convocatorias.map((c) => ({
        celdas: [html`<strong>${c.nombre}</strong>`, estado(c.estado), `${fecha(c.fecha_inicio)} al ${fecha(c.fecha_cierre)}`, pct(c.avance_minimo),
          c.cursos.length ? c.cursos.map((x) => html`<div>${x.nombre} (${pct(x.ponderacion)})</div>`) : html`<span class="suave">Sin cursos: todavía no recibe inscripciones</span>`,
          html`<a href="#/postulantes?programa=${p.id}">${plural(c.inscritos, "postulante", "postulantes")}</a>`,
          ...(editar ? [html`<div class="acciones"><button data-conv-editar="${c.id}">Editar</button><button data-conv-cursos="${c.id}">Cursos</button></div>`] : [])],
      })), "Este programa todavía no tiene convocatorias.")}</section>`)
      : html`<section class="bloque">${vacio(editar ? "Crea tu primer programa para empezar." : "Ningún coordinador ha creado programas.")}</section>`}`);

  const buscar = (id) => programas.find((p) => String(p.id) === id);
  const buscarConv = (id) => programas.flatMap((p) => p.convocatorias).find((c) => String(c.id) === id);

  const formPrograma = (p) => ventana({
    titulo: p ? "Editar programa" : "Crear programa", boton: p ? "Guardar cambios" : "Crear programa",
    campos: [{ n: "codigo", t: "Código", v: p?.codigo, req: true, ayuda: "Letras, números y guiones." }, { n: "nombre", t: "Nombre", v: p?.nombre, req: true },
      { n: "descripcion", t: "Descripción", tipo: "area", v: p?.descripcion }, { n: "requisitos", t: "Requisitos de aprobación", tipo: "area", v: p?.requisitos },
      { n: "activo", t: "Programa activo", tipo: "marca", v: p ? p.activo : true }],
    enviar: async (d) => { await (p ? api.put(`/programas/${p.id}`, d) : api.post("/programas", d)); avisar(p ? "Programa actualizado" : "Programa creado"); recargar(); },
  });
  const formConvocatoria = (programaId, c) => ventana({
    titulo: c ? "Editar convocatoria" : "Crear convocatoria", boton: c ? "Guardar cambios" : "Crear convocatoria",
    campos: [{ n: "nombre", t: "Nombre", v: c?.nombre, req: true }, { n: "avance_minimo", t: "Avance mínimo para aprobar (%)", tipo: "number", v: c?.avance_minimo ?? 80, req: true, atr: 'min="1" max="100"' },
      { n: "fecha_inicio", t: "Fecha de inicio", tipo: "date", v: c?.fecha_inicio, req: true }, { n: "fecha_cierre", t: "Fecha de cierre", tipo: "date", v: c?.fecha_cierre, req: true },
      { n: "requisitos", t: "Requisitos de aprobación", tipo: "area", v: c?.requisitos }, { n: "activo", t: "Convocatoria activa", tipo: "marca", v: c ? c.activo : true }],
    enviar: async (d) => { d.programa_id = Number(programaId); await (c ? api.put(`/convocatorias/${c.id}`, d) : api.post("/convocatorias", d)); avisar(c ? "Convocatoria actualizada" : "Convocatoria creada"); recargar(); },
  });

  vista.querySelector("[data-nuevo]")?.addEventListener("click", () => formPrograma());
  al(vista, "[data-editar]", "click", (b) => formPrograma(buscar(b.dataset.editar)));
  al(vista, "[data-convocatoria]", "click", (b) => formConvocatoria(b.dataset.convocatoria));
  al(vista, "[data-conv-editar]", "click", (b) => { const c = buscarConv(b.dataset.convEditar); formConvocatoria(c.programa_id, c); });
  al(vista, "[data-conv-cursos]", "click", async (b) => {
    const c = buscarConv(b.dataset.convCursos);
    const cursos = await api.get("/cursos");
    if (!cursos.length) return avisar("Primero crea un curso en la sección Cursos", true);
    const peso = Object.fromEntries(c.cursos.map((x) => [x.curso_id, x.ponderacion]));
    ventana({
      titulo: `Cursos de ${c.nombre}`, intro: "Escribe cuánto pesa cada curso en el avance total. Deben sumar 100 %. Deja vacío el que no aplique.", boton: "Guardar cursos",
      campos: cursos.map((x) => ({ n: `curso-${x.id}`, t: `${x.nombre} (%)`, tipo: "number", v: peso[x.id], ancho: true, atr: 'min="1" max="100" step="any"' })),
      enviar: async (d) => {
        const lista = Object.entries(d).filter(([, v]) => v).map(([k, v]) => ({ curso_id: Number(k.split("-")[1]), ponderacion: v }));
        await api.put(`/convocatorias/${c.id}/cursos`, { cursos: lista }); avisar("Cursos guardados"); recargar();
      },
    });
  });
  al(vista, "[data-coordinador]", "click", async (b) => {
    const p = buscar(b.dataset.coordinador);
    const lista = await api.get("/coordinadores");
    ventana({ titulo: "Cambiar coordinador", intro: `El nuevo coordinador verá ${p.nombre} y a sus postulantes.`, boton: "Cambiar coordinador",
      campos: [{ n: "coordinador_id", t: "Coordinador", ancho: true, v: p.coordinador_id, op: lista.map((c) => [c.id, c.nombre]) }],
      enviar: async (d) => { await api.put(`/programas/${p.id}/coordinador`, { coordinador_id: Number(d.coordinador_id) }); avisar("Coordinador cambiado"); recargar(); } });
  });
}

// ---------- Cursos y actividades ----------
export async function verCursos(vista) {
  const cursos = await api.get("/cursos");
  const editar = esCoordinador();
  const recargar = () => verCursos(vista);

  pintar(vista, html`<header class="cabeza"><div><h1>Cursos</h1><p>Cursos preparatorios con sus actividades, pesos y fechas límite.</p></div>
    ${editar ? html`<button class="principal" data-nuevo>Crear curso</button>` : ""}</header>
    ${cursos.length ? cursos.map((c) => html`<section class="bloque"><div class="titulo-fila"><div><h2>${c.nombre}</h2>
      <p class="suave chico">${c.codigo}, ${c.horas} horas, del ${fecha(c.fecha_inicio)} al ${fecha(c.fecha_fin)}. Se aprueba con ${pct(c.avance_minimo)}${c.activo ? "" : ". Inactivo"}</p></div>
      ${editar ? html`<div class="acciones"><button data-editar="${c.id}">Editar</button><button data-actividad="${c.id}">Agregar actividad</button></div>` : ""}</div>
      ${c.convocatorias.length ? html`<p class="suave chico">Asignado a: ${c.convocatorias.join("; ")}</p>` : ""}
      ${c.actividades.length && Math.abs(c.suma_ponderacion - 100) > 0.01 ? html`<p class="chico" style="margin-top:6px">Las actividades suman ${pct(c.suma_ponderacion)}. Completa hasta 100 %.</p>` : ""}
      ${tabla(["Actividad", "Tipo", "Peso", "Fecha límite", "Obligatoria", ...(editar ? ["Acciones"] : [])], c.actividades.map((a) => ({
        celdas: [html`<strong>${a.nombre}</strong>`, texto(a.tipo), pct(a.ponderacion), fecha(a.fecha_limite), a.obligatoria ? "Sí" : "No",
          ...(editar ? [html`<div class="acciones"><button data-act-editar="${a.id}">Editar</button><button class="peligro" data-act-borrar="${a.id}">Eliminar</button></div>`] : [])],
      })), "Este curso todavía no tiene actividades.")}</section>`) : html`<section class="bloque">${vacio("Todavía no hay cursos.")}</section>`}`);

  if (!editar) return;
  const formCurso = (c) => ventana({
    titulo: c ? "Editar curso" : "Crear curso", boton: c ? "Guardar cambios" : "Crear curso",
    campos: [{ n: "codigo", t: "Código", v: c?.codigo, req: true, ayuda: "Letras, números y guiones." }, { n: "nombre", t: "Nombre", v: c?.nombre, req: true },
      { n: "horas", t: "Horas", tipo: "number", v: c?.horas ?? 20, req: true, atr: 'min="1" max="1000"' }, { n: "avance_minimo", t: "Avance mínimo para aprobar (%)", tipo: "number", v: c?.avance_minimo ?? 70, req: true, atr: 'min="1" max="100"' },
      { n: "fecha_inicio", t: "Fecha de inicio", tipo: "date", v: c?.fecha_inicio, req: true }, { n: "fecha_fin", t: "Fecha de fin", tipo: "date", v: c?.fecha_fin, req: true },
      { n: "descripcion", t: "Descripción", tipo: "area", v: c?.descripcion }, { n: "requisitos", t: "Requisitos de aprobación", tipo: "area", v: c?.requisitos },
      { n: "activo", t: "Curso activo", tipo: "marca", v: c ? c.activo : true }],
    enviar: async (d) => { await (c ? api.put(`/cursos/${c.id}`, d) : api.post("/cursos", d)); avisar(c ? "Curso actualizado" : "Curso creado"); recargar(); },
  });
  const formActividad = (curso, a) => ventana({
    titulo: a ? "Editar actividad" : `Agregar actividad a ${curso.nombre}`, boton: a ? "Guardar cambios" : "Agregar actividad",
    campos: [{ n: "nombre", t: "Nombre", v: a?.nombre, req: true, ancho: true }, { n: "tipo", t: "Tipo", v: a?.tipo, op: opciones("ACTIVIDAD", "PROYECTO") },
      { n: "ponderacion", t: "Peso en el curso (%)", tipo: "number", v: a?.ponderacion ?? Math.max(0, 100 - curso.suma_ponderacion), req: true, atr: 'min="1" max="100" step="any"' },
      { n: "fecha_limite", t: "Fecha límite", tipo: "date", v: a?.fecha_limite, req: true, atr: `min="${curso.fecha_inicio}" max="${curso.fecha_fin}"` },
      { n: "descripcion", t: "Indicaciones", tipo: "area", v: a?.descripcion }, { n: "obligatoria", t: "Es obligatoria para aprobar el curso", tipo: "marca", v: a ? a.obligatoria : true }],
    enviar: async (d) => { await (a ? api.put(`/actividades/${a.id}`, d) : api.post(`/cursos/${curso.id}/actividades`, d)); avisar(a ? "Actividad actualizada" : "Actividad agregada"); recargar(); },
  });
  const buscarActividad = (id) => {
    const curso = cursos.find((c) => c.actividades.some((a) => String(a.id) === id));
    return [curso, curso.actividades.find((a) => String(a.id) === id)];
  };
  vista.querySelector("[data-nuevo]").onclick = () => formCurso();
  al(vista, "[data-editar]", "click", (b) => formCurso(cursos.find((c) => String(c.id) === b.dataset.editar)));
  al(vista, "[data-actividad]", "click", (b) => formActividad(cursos.find((c) => String(c.id) === b.dataset.actividad)));
  al(vista, "[data-act-editar]", "click", (b) => formActividad(...buscarActividad(b.dataset.actEditar)));
  al(vista, "[data-act-borrar]", "click", (b) => {
    const [, a] = buscarActividad(b.dataset.actBorrar);
    ventana({ titulo: `Eliminar «${a.nombre}»`, intro: "Solo se puede eliminar si nadie ha entregado evidencias.", campos: [], boton: "Eliminar actividad",
      enviar: async () => { await api.borrar(`/actividades/${a.id}`); avisar("Actividad eliminada"); recargar(); } });
  });
}
