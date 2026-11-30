import { useState } from 'react'
import { useDatos } from '../api'
import { CATEGORIAS } from '../categorias'
import Estado from '../components/Estado'
import Icono from '../components/Icono'
import { DIAS_CORTOS, fechaCorta, fechaRelativa, hoyISO, sumarDias } from '../fechas'
import { useUI } from '../ui'

const GRUPOS = [
  { tipo: 'tarea', titulo: 'Tareas', color: 'azul', vacio: 'Sin tareas pendientes.' },
  { tipo: 'objetivo', titulo: 'Objetivos', color: 'naranja', vacio: 'Añade un objetivo para repartir un trabajo largo en cuotas diarias.' },
  { tipo: 'habito', titulo: 'Cada día', color: 'azul', vacio: 'Sin hábitos.' },
  { tipo: 'evento', titulo: 'Eventos', color: 'violeta', vacio: 'Sin eventos próximos.' },
]

function meta(t, hoy) {
  switch (t.tipo) {
    case 'tarea': {
      const partes = [t.fecha ? `Para ${fechaRelativa(t.fecha, hoy)}` : 'Sin fecha']
      if (t.fecha_limite) partes.push(`entrega el ${fechaCorta(t.fecha_limite)}`)
      if (t.veces_pospuesta) partes.push(`pospuesta ${t.veces_pospuesta} d`)
      if (t.hecha_fecha) return `Hecha el ${fechaCorta(t.hecha_fecha)}`
      return partes.join(', ')
    }
    case 'objetivo':
      return `${t.cuota_hoy.hecho_total} de ${t.total} ${t.unidad || ''}, hasta el ${fechaCorta(t.fecha_limite)}`
    case 'habito':
      return t.dias_semana?.length === 7 ? `Todos los días, ${t.duracion_min} min` : `${t.dias_semana.map((d) => DIAS_CORTOS[d]).join(' ')}, ${t.duracion_min} min`
    case 'evento': {
      const cuando = `${fechaRelativa(t.fecha, hoy)}${t.hora_inicio ? ` a las ${t.hora_inicio}` : ''}`
      return t.fecha_limite ? `Del ${fechaCorta(t.fecha)} al ${fechaCorta(t.fecha_limite)}` : cuando.charAt(0).toUpperCase() + cuando.slice(1)
    }
    default:
      return ''
  }
}

const MAX_REPASOS = 5

/** Lo de las oposiciones: siguiente tema y repasos de la próxima semana. Se marcan en Hoy y en Temario. */
function Oposiciones({ hoy }) {
  const { datos } = useDatos('/temario')
  if (!datos) return null
  const siguiente = datos.temas.find((t) => t.es_siguiente)
  const limite = sumarDias(hoy, 7)
  const repasos = datos.temas
    .filter((t) => t.proximo_repaso && t.proximo_repaso.fecha_prevista <= limite)
    .sort((a, b) => a.proximo_repaso.fecha_prevista.localeCompare(b.proximo_repaso.fecha_prevista))
  const cuando = (f) => {
    if (f < hoy) return `Atrasado desde ${fechaCorta(f)}`
    const r = fechaRelativa(f, hoy)
    return r.charAt(0).toUpperCase() + r.slice(1)
  }
  return (
    <section aria-labelledby="g-oposiciones">
      <h2 id="g-oposiciones" className="titulo-seccion">Oposiciones</h2>
      <p className="ayuda">Se marcan en Hoy o en Temario. Aquí ves lo que viene en los próximos 7 días.</p>
      <ul className="lista">
        {siguiente && (
          <li className="elemento c-amarillo">
            <a className="elemento-boton" href="#/temario">
              <span className="elemento-titulo">{siguiente.titulo}</span>
              <span className="elemento-meta">Siguiente tema por estudiar, B{siguiente.bloque} T{siguiente.numero}</span>
            </a>
          </li>
        )}
        {repasos.slice(0, MAX_REPASOS).map((t) => (
          <li key={t.id} className="elemento c-rosa">
            <a className="elemento-boton" href="#/temario">
              <span className="elemento-titulo">{t.titulo}</span>
              <span className="elemento-meta">
                {cuando(t.proximo_repaso.fecha_prevista)}, repaso {t.proximo_repaso.n}, B{t.bloque} T{t.numero}
              </span>
            </a>
          </li>
        ))}
      </ul>
      {repasos.length > MAX_REPASOS && (
        <p className="ayuda"><a href="#/temario">Ver los {repasos.length} repasos en Temario</a></p>
      )}
      {!siguiente && !repasos.length && <p className="vacio">Nada de oposiciones en los próximos 7 días.</p>}
    </section>
  )
}

export default function Tareas() {
  const [estado, setEstado] = useState('pendientes')
  const [categoria, setCategoria] = useState('')
  const { datos, error, cargando } = useDatos(`/tareas?estado=${estado}`)
  const { abrirFormulario } = useUI()
  const hoy = hoyISO()
  const lista = (datos || []).filter((t) => !categoria || t.categoria === categoria)
  const categorias = [...new Set([...(datos || []).map((t) => t.categoria), ...CATEGORIAS])]

  return (
    <div className="tareas">
      <header className="cabecera-pagina">
        <h1 className="titulo-pagina">Tareas</h1>
        <button type="button" className="boton principal" onClick={() => abrirFormulario()}>
          <Icono nombre="mas" tam={18} /> Añadir
        </button>
      </header>

      <div className="filtros">
        <fieldset className="segmentos">
          <legend className="oculto">Mostrar</legend>
          {[['pendientes', 'Pendientes'], ['hechas', 'Hechas y pasadas']].map(([v, n]) => (
            <label key={v} className={estado === v ? 'activo' : ''}>
              <input type="radio" name="estado" value={v} checked={estado === v} onChange={() => setEstado(v)} />
              {n}
            </label>
          ))}
        </fieldset>
        <label className="campo en-linea">
          <span>Categoría</span>
          <select value={categoria} onChange={(e) => setCategoria(e.target.value)}>
            <option value="">Todas</option>
            {categorias.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
      </div>

      {!datos && <Estado error={error} cargando={cargando} />}
      {datos && (
        <div className="grupos">
          {estado === 'pendientes' && !categoria && <Oposiciones hoy={hoy} />}
          {GRUPOS.map((g) => {
            const filas = lista.filter((t) => t.tipo === g.tipo)
            if (estado === 'hechas' && !filas.length) return null
            return (
              <section key={g.tipo} aria-labelledby={`g-${g.tipo}`}>
                <h2 id={`g-${g.tipo}`} className="titulo-seccion">{g.titulo}</h2>
                {filas.length === 0 ? (
                  <p className="vacio">{g.vacio}</p>
                ) : (
                  <ul className="lista">
                    {filas.map((t) => (
                      <li key={t.id} className={`elemento c-${g.color}`}>
                        <button type="button" className="elemento-boton" onClick={() => abrirFormulario(t)}>
                          <span className="elemento-titulo">
                            {t.titulo}
                            {t.importante ? <span className="estrella" aria-label="destacado"> ★</span> : null}
                          </span>
                          <span className="elemento-meta">
                            {meta(t, hoy)}
                            {t.categoria !== 'personal' && <span className="categoria">{t.categoria}</span>}
                          </span>
                          {t.tipo === 'objetivo' && (
                            <span className="barra" aria-hidden="true">
                              <span style={{ width: `${Math.min(100, (t.cuota_hoy.hecho_total / t.total) * 100)}%` }} />
                            </span>
                          )}
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}
