import { useEffect, useState } from 'react'
import { api, useAccion, useDatos } from '../api'
import { colorDe, detalleItem, TIPOS } from '../categorias'
import Check from '../components/Check'
import Dial from '../components/Dial'
import Estado from '../components/Estado'
import Hoja from '../components/Hoja'
import Icono from '../components/Icono'
import { ahoraMin, duracion, fechaCorta, fechaLarga, hoyISO, nDias, sumarDias } from '../fechas'
import { ir, useUI } from '../ui'

export default function Hoy({ parametro }) {
  const hoy = hoyISO()
  const fecha = parametro && parametro > hoy ? parametro : hoy
  const { datos, error, cargando } = useDatos(`/hoy?fecha=${fecha}`)
  const [ahora, setAhora] = useState(ahoraMin)
  const [abierto, setAbierto] = useState(null)
  const accion = useAccion()
  const { abrirFormulario } = useUI()

  useEffect(() => {
    const t = setInterval(() => setAhora(ahoraMin()), 30000)
    return () => clearInterval(t)
  }, [])

  if (!datos || datos.fecha !== fecha) return <Estado error={error} cargando={cargando} />

  const { items, rutina, temario, empezar_con: empezarCon, es_hoy: esHoy, max_repasos: maxRepasos } = datos
  const porClave = Object.fromEntries(items.map((i) => [i.clave, i]))
  const pendientes = items.filter((i) => !i.hecho)
  const hechos = items.filter((i) => i.hecho)
  const filas = rutina.segmentos.filter((s) => s.tipo !== 'dormir')

  // Para elegir con qué empezar, los repasos van juntos en una sola opción
  const repasosPendientes = pendientes.filter((i) => i.tipo === 'repaso')
  const opciones = [
    ...pendientes.filter((i) => i.tipo !== 'repaso' && i.duracion_min > 0),
    ...(repasosPendientes.length ? [{ clave: 'tipo:repaso', tipo: 'repaso', titulo: `Repasos (${repasosPendientes.length})` }] : []),
  ]
  const nombreInicio = empezarCon === 'tipo:repaso' ? 'los repasos' : porClave[empezarCon]?.titulo

  const marcar = (clave, hecho) =>
    accion(() => api('/marcar', { method: 'POST', body: { clave, hecho } }), hecho ? 'Hecho' : 'Desmarcado')
  const elegir = (clave) =>
    accion(() => api(`/dias/${fecha}/empezar`, { method: 'PUT', body: { clave } }))
  const editar = async (id) => {
    const tarea = await accion(() => api(`/tareas/${id}`))
    if (tarea) abrirFormulario(tarea)
  }

  return (
    <div className="hoy">
      <div className="hoy-izq">
        <header className="cabecera-dia">
          <div className="pasos-dia">
            <button
              type="button"
              className="boton-icono"
              disabled={fecha === hoy}
              onClick={() => ir('hoy', sumarDias(fecha, -1) === hoy ? null : sumarDias(fecha, -1))}
              aria-label="Día anterior"
            >
              <Icono nombre="izq" />
            </button>
            <button type="button" className="boton-icono" onClick={() => ir('hoy', sumarDias(fecha, 1))} aria-label="Día siguiente">
              <Icono nombre="der" />
            </button>
          </div>
          <h1 className="titulo-dia">{fechaLarga(fecha)}</h1>
          <p className="resumen-dia">
            {esHoy ? '' : <><a href="#/hoy">Volver a hoy</a>. </>}
            Te quedan {temario.pendientes} temas y {nDias(temario.dias_restantes)} hasta el {fechaCorta(temario.fecha_objetivo)}.
          </p>
        </header>
        <Dial segmentos={rutina.segmentos} ahora={esHoy ? ahora : null} />
      </div>

      <div className="hoy-der">
        {esHoy && !empezarCon && opciones.length > 0 && (
          <section className="empezar" aria-labelledby="empezar-t">
            <h2 id="empezar-t" className="titulo-seccion">¿Con qué empiezas?</h2>
            <div className="opciones">
              {opciones.map((o) => (
                <button key={o.clave} type="button" className={`opcion c-${colorDe(o.tipo)}`} onClick={() => elegir(o.clave)}>
                  {o.titulo}
                </button>
              ))}
            </div>
          </section>
        )}
        {esHoy && empezarCon && nombreInicio && (
          <p className="empiezas">
            Empiezas con <strong>{nombreInicio}</strong>.{' '}
            <button type="button" className="enlace" onClick={() => elegir(null)}>Cambiar</button>
          </p>
        )}

        <section aria-labelledby="rutina-t">
          <h2 id="rutina-t" className="titulo-seccion">
            {esHoy ? 'Lo que queda de hoy' : 'Rutina prevista'}
          </h2>
          {rutina.todo_el_dia.length > 0 && (
            <ul className="agenda">
              {rutina.todo_el_dia.map((ev) => (
                <li key={ev.id} className="fila c-violeta">
                  <span className="hora">{ev.hora_inicio || 'Todo el día'}</span>
                  <div className="cuerpo">
                    <button type="button" className="titulo-fila" onClick={() => editar(ev.id)}>
                      {ev.titulo}
                    </button>
                    <p className="detalle">{ev.ocupa ? 'Evento' : 'No te ocupa tiempo'}</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
          <ul className="agenda">
            {filas.map((s) => {
              const item = s.clave ? porClave[s.clave] : null
              const color = colorDe(s.tipo)
              const pasado = esHoy && s.fin_min <= ahora
              const enCurso = esHoy && s.ini_min <= ahora && ahora < s.fin_min
              const d = item ? detalleItem(item) : null
              return (
                <li
                  key={`${s.ini_min}-${s.clave || s.titulo}`}
                  className={`fila c-${color}${item ? ' accionable' : ' fija'}${pasado ? ' pasada' : ''}${enCurso ? ' en-curso' : ''}`}
                >
                  <span className="hora">
                    {s.inicio}
                    <span className="hora-fin">{s.fin}</span>
                  </span>
                  <div className="cuerpo">
                    {item || s.evento_id ? (
                      <button
                        type="button"
                        className="titulo-fila"
                        onClick={() => (item ? setAbierto(item) : editar(s.evento_id))}
                      >
                        {item ? <span className="marcador">{s.titulo}</span> : s.titulo}
                        {s.importante && <span className="estrella" aria-label="destacado"> ★</span>}
                      </button>
                    ) : (
                      <span className="titulo-fila">{s.titulo}</span>
                    )}
                    {item && (
                      <p className="detalle">
                        {d.texto}
                        {s.parte && `. Parte ${s.parte.replace('/', ' de ')}`}
                        {d.aviso && <>. <span className="retraso">{d.aviso}</span></>}
                      </p>
                    )}
                  </div>
                  {item && esHoy && (
                    <Check hecho={item.hecho} color={color} etiqueta={`Hecho: ${item.titulo}`} onCambio={(h) => marcar(item.clave, h)} />
                  )}
                </li>
              )
            })}
          </ul>
          {filas.every((s) => !s.clave) && pendientes.length === 0 && (
            <p className="vacio">No queda nada pendiente. El resto del día es tuyo.</p>
          )}
        </section>

        {rutina.sin_hueco.length > 0 && (
          <section aria-labelledby="sinhueco-t">
            <h2 id="sinhueco-t" className="titulo-seccion">No cabe hoy</h2>
            <p className="nota">Sigue pendiente. Si no lo haces, mañana vuelve a salir.</p>
            <ul className="agenda compacta">
              {rutina.sin_hueco.map((item) => (
                <li key={item.clave} className={`fila c-${colorDe(item.tipo)} accionable`}>
                  <span className="hora">{duracion(item.min_sin_hueco)}</span>
                  <div className="cuerpo">
                    <button type="button" className="titulo-fila" onClick={() => setAbierto(item)}>
                      <span className="marcador">{item.titulo}</span>
                    </button>
                    <p className="detalle">
                      {TIPOS[item.tipo].nombre}
                      {item.min_sin_hueco < item.duracion_min && `. Faltan ${duracion(item.min_sin_hueco)}`}
                    </p>
                  </div>
                  {esHoy && <Check hecho={false} color={colorDe(item.tipo)} etiqueta={`Hecho: ${item.titulo}`} onCambio={(h) => marcar(item.clave, h)} />}
                </li>
              ))}
            </ul>
          </section>
        )}

        {esHoy && hechos.length > 0 && (
          <section aria-labelledby="hechos-t">
            <h2 id="hechos-t" className="titulo-seccion">Hecho hoy</h2>
            <ul className="agenda compacta">
              {hechos.map((item) => (
                <li key={item.clave} className={`fila c-${colorDe(item.tipo)} hecha`}>
                  <span className="hora">{TIPOS[item.tipo].nombre}</span>
                  <div className="cuerpo">
                    <span className="titulo-fila">{item.titulo}</span>
                  </div>
                  <Check hecho color={colorDe(item.tipo)} etiqueta={`Hecho: ${item.titulo}`} onCambio={(h) => marcar(item.clave, h)} />
                </li>
              ))}
            </ul>
          </section>
        )}

        <AjustarDia key={`${fecha}-${maxRepasos}`} fecha={fecha} maxRepasos={maxRepasos} />
      </div>

      <Hoja abierta={!!abierto} titulo={abierto?.titulo || ''} onCerrar={() => setAbierto(null)}>
        {abierto && (
          <DetalleItem
            item={abierto}
            esHoy={esHoy}
            fecha={fecha}
            onEditar={(id) => { setAbierto(null); editar(id) }}
            onEmpezar={() => { elegir(abierto.clave); setAbierto(null) }}
            onListo={() => setAbierto(null)}
          />
        )}
      </Hoja>
    </div>
  )
}

function AjustarDia({ fecha, maxRepasos }) {
  const [valor, setValor] = useState(maxRepasos ?? '')
  const accion = useAccion()
  const guardar = (max) =>
    accion(
      () => api(`/dias/${fecha}/limite-repasos`, { method: 'PUT', body: { max_repasos: max } }),
      max === null ? 'Límite quitado' : 'Límite guardado',
    )

  return (
    <details className="ajustar-dia">
      <summary>Ajustar este día</summary>
      <form
        className="fila-campos"
        onSubmit={(e) => {
          e.preventDefault()
          guardar(valor === '' ? null : Number(valor))
        }}
      >
        <label className="campo corto">
          <span>Máximo de repasos</span>
          <input type="number" min="0" value={valor} onChange={(e) => setValor(e.target.value)} placeholder="Sin límite" />
        </label>
        <button type="submit" className="boton">Guardar límite</button>
        {maxRepasos !== null && (
          <button type="button" className="boton" onClick={() => { setValor(''); guardar(null) }}>Quitar límite</button>
        )}
      </form>
      <p className="nota">Solo afecta a este día. Salen primero los repasos más atrasados y el resto espera a los días siguientes.</p>
    </details>
  )
}

function DetalleItem({ item, esHoy, fecha, onEditar, onEmpezar, onListo }) {
  const accion = useAccion()
  const [cantidad, setCantidad] = useState(item.cuota?.hecho_dia ?? 0)
  const [nuevaFecha, setNuevaFecha] = useState(sumarDias(fecha, 1))
  const [, id] = item.clave.split(':')
  const d = detalleItem(item)

  return (
    <div className="detalle-item">
      <p className={`etiqueta-tipo c-${colorDe(item.tipo)}`}>
        <span className={`muestra c-${colorDe(item.tipo)}`} aria-hidden="true" />
        {TIPOS[item.tipo].nombre}, {duracion(item.duracion_min || 0)}
      </p>
      <p>{d.texto}{d.aviso && <>. <span className="retraso">{d.aviso}</span></>}</p>

      {item.tipo === 'objetivo' && esHoy && (
        <form
          className="fila-campos"
          onSubmit={async (e) => {
            e.preventDefault()
            const r = await accion(() => api(`/objetivos/${id}/progreso`, { method: 'POST', body: { cantidad: Number(cantidad) } }), 'Progreso guardado')
            if (r) onListo()
          }}
        >
          <label className="campo corto">
            <span>{item.unidad} hechos hoy</span>
            <input type="number" min="0" value={cantidad} onChange={(e) => setCantidad(e.target.value)} />
          </label>
          <button type="submit" className="boton principal">Guardar progreso</button>
        </form>
      )}

      {item.tipo === 'repaso' && (
        <form
          className="fila-campos"
          onSubmit={async (e) => {
            e.preventDefault()
            const r = await accion(() => api(`/repasos/${id}`, { method: 'PUT', body: { fecha_prevista: nuevaFecha } }), 'Repaso movido')
            if (r) onListo()
          }}
        >
          <label className="campo corto">
            <span>Mover a otro día</span>
            <input type="date" min={hoyISO()} value={nuevaFecha} onChange={(e) => setNuevaFecha(e.target.value)} />
          </label>
          <button type="submit" className="boton">Mover repaso</button>
        </form>
      )}

      <div className="acciones">
        {item.tipo === 'tema' && <a className="boton" href="#/temario" onClick={onListo}>Ver en el temario</a>}
        {['tarea', 'objetivo', 'habito'].includes(item.tipo) && (
          <button type="button" className="boton" onClick={() => onEditar(id)}>Editar</button>
        )}
        {esHoy && !item.hecho && (
          <button type="button" className="boton principal" onClick={onEmpezar}>Empezar con esto</button>
        )}
      </div>
    </div>
  )
}
