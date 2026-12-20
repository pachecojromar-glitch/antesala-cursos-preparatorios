// Dashboard ejecutivo. Al hacer clic en una barra se abre la lista de postulantes filtrada.
import { api, sesion } from "../api.js";
import { al, avisar, colorDe, ejecutar, html, icono, pct, pintar, plural, texto } from "../ui.js";

function barras(datos, irA) {
  const mayor = Math.max(1, ...datos.map((d) => d.valor));
  return html`<div class="barras">${datos.map((d) => {
    const interior = html`<span>${d.etiqueta || d.nombre}</span><span class="pista"><span class="relleno ${d.valor ? "" : "cero"}"
      style="width:${(100 * d.valor) / mayor}%;${d.color ? `background:${d.color}` : ""}"></span></span><b>${d.valor}</b>`;
    const detalle = d.detalle || `${d.nombre}: ${d.valor}`;
    return irA ? html`<button class="barra" data-ir="${irA(d)}" title="${detalle}. Ver postulantes">${interior}</button>`
      : html`<div class="barra" title="${detalle}">${interior}</div>`;
  })}</div>`;
}
const conIcono = (clave) => html`<span class="estado">${icono(clave)}${texto(clave)}</span>`;

export async function verPanel(vista, { filtros }) {
  const programa = filtros.get("programa") || "";
  const d = await api.get(`/dashboard${programa ? `?programa_id=${programa}` : ""}`);
  const k = d.indicadores;
  const extra = programa ? `&programa=${programa}` : "";
  const puedeRevisar = sesion.usuario.rol !== "TUTOR";
  const totalPlazos = d.plazos.A_TIEMPO + d.plazos.TARDIA + d.plazos.VENCIDA;

  const tarjetas = [
    [k.total_postulantes, "Postulantes"],
    [k.cursos_activos, "Cursos activos"],
    [k.aprobados, "Postulantes aprobados"],
    [k.en_riesgo, `En riesgo: ${k.riesgo_alto} alto, ${k.riesgo_medio} medio`],
    [pct(k.cumplimiento), "Entregas cumplidas a tiempo"],
    [k.actividades_pendientes, "Actividades pendientes"],
    [k.seguimientos, "Seguimientos realizados"],
    [k.sin_respuesta, "Seguimientos sin respuesta"],
  ];

  pintar(vista, html`<header class="cabeza"><div><h1>Panel</h1><p>Estado de los cursos preparatorios al día de hoy.</p></div>
    <div class="acciones"><label>Programa<select data-programa><option value="">Todos</option>
      ${d.programas.map((p) => html`<option value="${p.id}">${p.nombre}</option>`)}</select></label>
      ${puedeRevisar ? html`<button data-revisar title="Crea las alertas de vencimiento y recalcula el riesgo">Revisar plazos ahora</button>` : ""}</div></header>
    <section class="indicadores" aria-label="Indicadores">${tarjetas.map(([v, t]) =>
      html`<div class="indicador"><strong>${v}</strong><span>${t}</span></div>`)}</section>
    <div class="rejilla">
      <section class="bloque"><h2>Nivel de riesgo</h2>${barras(["ALTO", "MEDIO", "BAJO"].map((n) =>
        ({ nombre: texto(n), etiqueta: conIcono(n), clave: n, valor: d.por_riesgo[n], color: colorDe(n) })), (x) => `#/postulantes?riesgo=${x.clave}${extra}`)}
        <p class="suave chico">Solo postulantes en proceso.</p></section>
      <section class="bloque"><h2>Avance de los postulantes</h2>${barras(d.por_avance, (x) => `#/postulantes?desde=${x.desde}&hasta=${x.hasta}${extra}`)}</section>
      <section class="bloque"><h2>Postulantes por programa</h2>${barras(d.por_programa, (x) => `#/postulantes?programa=${x.id}`)}</section>
      <section class="bloque"><h2>Actividades</h2>${barras(Object.entries(d.actividades).map(([n, valor]) =>
        ({ nombre: texto(n), etiqueta: conIcono(n), valor, color: colorDe(n) })))}</section>
      <section class="bloque"><h2>Cumplimiento de fechas</h2>${totalPlazos ? html`<div class="apilada">
        ${Object.entries(d.plazos).filter(([, v]) => v).map(([n, v]) => html`<i style="flex:${v};background:${colorDe(n)}" title="${texto(n)}: ${v}"></i>`)}</div>
        <ul class="leyenda">${Object.entries(d.plazos).map(([n, v]) => html`<li>${conIcono(n)}<b>${v}</b></li>`)}</ul>`
        : html`<p class="suave">Todavía no hay entregas ni plazos vencidos.</p>`}</section>
      <section class="bloque"><h2>Seguimientos por tutor</h2>${d.por_tutor.length ? barras(d.por_tutor.map((t) =>
        ({ ...t, detalle: `${t.nombre}: ${plural(t.valor, "seguimiento", "seguimientos")}, ${t.sin_respuesta} sin respuesta` })))
        : html`<p class="suave">Todavía no hay seguimientos.</p>`}</section>
    </div>`);

  const selector = vista.querySelector("[data-programa]");
  selector.value = programa;
  selector.onchange = () => { location.hash = `#/panel${selector.value ? `?programa=${selector.value}` : ""}`; };
  al(vista, "[data-ir]", "click", (b) => { location.hash = b.dataset.ir; });
  if (puedeRevisar) {
    const b = vista.querySelector("[data-revisar]");
    b.onclick = () => ejecutar(b, async () => {
      const r = await api.post("/alertas/revisar");
      avisar(r.alertas_creadas ? `Se crearon ${plural(r.alertas_creadas, "alerta nueva", "alertas nuevas")}`
        : "Plazos revisados. No había alertas nuevas que enviar");
    });
  }
}
