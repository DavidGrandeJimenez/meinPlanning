import { useState } from 'react'
import { api, useAccion, useDatos } from '../api'
import Estado from '../components/Estado'
import Icono from '../components/Icono'
import { DIAS_CORTOS, MESES, deISO, fechaLarga, hoyISO, lunesDe, sumarDias } from '../fechas'
import { ir, useUI } from '../ui'

function primeroDeMes(s) {
  return `${s.slice(0, 7)}-01`
}

function mesSiguiente(s, n) {
  const f = deISO(primeroDeMes(s))
  f.setUTCMonth(f.getUTCMonth() + n)
  return f.toISOString().slice(0, 10)
}

export default function Calendario() {
  const hoy = hoyISO()
  const [mes, setMes] = useState(primeroDeMes(hoy))
  const [elegido, setElegido] = useState(hoy)
  const desde = lunesDe(mes)
  const hasta = sumarDias(desde, 41)
  const { datos, error, cargando } = useDatos(`/calendario?desde=${desde}&hasta=${hasta}`)
  const { abrirFormulario } = useUI()
  const accion = useAccion()
  const f = deISO(mes)

  const editar = async (id) => {
    const tarea = await accion(() => api(`/tareas/${id}`))
    if (tarea) abrirFormulario(tarea)
  }

  const dias = Array.from({ length: 42 }, (_, i) => sumarDias(desde, i))
  const info = datos?.[elegido]

  return (
    <div className="calendario">
      <header className="cabecera-pagina">
        <h1 className="titulo-pagina">
          {MESES[f.getUTCMonth()]} <span className="anio">{f.getUTCFullYear()}</span>
        </h1>
        <div className="pasos-dia">
          <button type="button" className="boton-icono" onClick={() => setMes(mesSiguiente(mes, -1))} aria-label="Mes anterior">
            <Icono nombre="izq" />
          </button>
          <button type="button" className="boton-icono" onClick={() => setMes(mesSiguiente(mes, 1))} aria-label="Mes siguiente">
            <Icono nombre="der" />
          </button>
        </div>
      </header>

      <div className="calendario-cuerpo">
        <div>
          <div className="mes" role="grid" aria-label={`${MESES[f.getUTCMonth()]} ${f.getUTCFullYear()}`}>
            {DIAS_CORTOS.map((d) => (
              <span key={d} className="mes-cabecera" role="columnheader">{d}</span>
            ))}
            {dias.map((d) => {
              const k = datos?.[d]
              const fuera = d.slice(0, 7) !== mes.slice(0, 7)
              const marcas = k
                ? [
                    k.eventos.length && ['violeta', `${k.eventos.length} eventos`],
                    k.entregas.length && ['naranja', `${k.entregas.length} entregas`],
                    k.temas.length && ['amarillo', 'tema nuevo'],
                    k.repasos.length && ['rosa', `${k.repasos.length} repasos`],
                    k.tareas.length && ['azul', `${k.tareas.length} tareas`],
                  ].filter(Boolean)
                : []
              return (
                <button
                  key={d}
                  type="button"
                  role="gridcell"
                  className={`dia${fuera ? ' fuera' : ''}${d === hoy ? ' es-hoy' : ''}${d === elegido ? ' elegido' : ''}`}
                  aria-selected={d === elegido}
                  aria-label={`${fechaLarga(d)}${marcas.length ? `: ${marcas.map((m) => m[1]).join(', ')}` : ''}`}
                  onClick={() => setElegido(d)}
                >
                  <span className="dia-num">{deISO(d).getUTCDate()}</span>
                  <span className="dia-marcas" aria-hidden="true">
                    {marcas.map(([c]) => <span key={c} className={`marca-dia c-${c}`} />)}
                  </span>
                </button>
              )
            })}
          </div>
          {!datos && <Estado error={error} cargando={cargando} />}
        </div>

        <section className="dia-detalle" aria-labelledby="dia-t">
          <h2 id="dia-t" className="titulo-seccion">{fechaLarga(elegido)}</h2>
          {info ? (
            <>
              <ListaDia titulo="Eventos" color="violeta" filas={info.eventos.map((e) => ({
                clave: e.id,
                texto: e.titulo,
                extra: [e.hora_inicio && `${e.hora_inicio}${e.hora_fin ? `–${e.hora_fin}` : ''}`, !e.ocupa && 'no te ocupa'].filter(Boolean).join(', '),
                estrella: !!e.importante,
                onClick: () => editar(e.id),
              }))} />
              <ListaDia titulo="Entregas" color="naranja" filas={info.entregas.map((e) => ({
                clave: e.id, texto: e.titulo, extra: e.hecha_fecha ? 'hecha' : '', onClick: () => editar(e.id),
              }))} />
              <ListaDia titulo="Tema nuevo" color="amarillo" filas={info.temas.map((t) => ({
                clave: t.titulo, texto: t.titulo, extra: t.hecho ? 'estudiado' : 'siguiente',
              }))} />
              <ListaDia titulo="Repasos" color="rosa" filas={info.repasos.map((r) => ({
                clave: `${r.titulo}-${r.n}`, texto: r.titulo, extra: `repaso ${r.n}${r.hecho ? ', hecho' : ''}`,
              }))} />
              <ListaDia titulo="Tareas" color="azul" filas={info.tareas.map((t) => ({
                clave: t.id, texto: t.titulo, extra: t.hecha_fecha ? 'hecha' : '', onClick: () => editar(t.id),
              }))} />
              {Object.values(info).every((v) => v.length === 0) && <p className="vacio">Día libre.</p>}
            </>
          ) : null}
          <div className="acciones">
            {elegido >= hoy && (
              <button type="button" className="boton" onClick={() => ir('hoy', elegido === hoy ? null : elegido)}>
                Ver la rutina
              </button>
            )}
            <button type="button" className="boton principal" onClick={() => abrirFormulario(null, { tipo: 'evento', fecha: elegido })}>
              Añadir evento
            </button>
          </div>
        </section>
      </div>
    </div>
  )
}

function ListaDia({ titulo, color, filas }) {
  if (!filas.length) return null
  return (
    <div className="lista-dia">
      <h3>{titulo}</h3>
      <ul>
        {filas.map((f) => (
          <li key={f.clave} className={`c-${color}`}>
            <span className={`muestra c-${color}`} aria-hidden="true" />
            {f.onClick ? (
              <button type="button" className="enlace-fila" onClick={f.onClick}>{f.texto}</button>
            ) : (
              <span>{f.texto}</span>
            )}
            {f.estrella && <span className="estrella" aria-label="destacado"> ★</span>}
            {f.extra && <span className="extra">{f.extra}</span>}
          </li>
        ))}
      </ul>
    </div>
  )
}
