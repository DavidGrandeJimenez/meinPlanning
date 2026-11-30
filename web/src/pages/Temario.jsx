import { useState } from 'react'
import { api, useAccion, useDatos } from '../api'
import Estado from '../components/Estado'
import Hoja from '../components/Hoja'
import Icono from '../components/Icono'
import { fechaCorta, fechaRelativa, hoyISO, nDias } from '../fechas'

function estadoTema(t, hoy) {
  if (!t.estudiado_fecha) return t.es_siguiente ? { texto: 'Siguiente', clase: 'siguiente' } : { texto: 'Sin estudiar', clase: 'pendiente' }
  const p = t.proximo_repaso
  if (!p) return { texto: `Estudiado el ${fechaCorta(t.estudiado_fecha)}`, clase: 'estudiado' }
  const atrasado = p.fecha_prevista < hoy
  return {
    texto: `Repaso ${p.n} ${atrasado ? `atrasado desde el ${fechaCorta(p.fecha_prevista)}` : fechaRelativa(p.fecha_prevista, hoy)}`,
    clase: atrasado ? 'atrasado' : 'estudiado',
  }
}

export default function Temario() {
  const { datos, error, cargando } = useDatos('/temario')
  const [orden, setOrden] = useState('estudio')
  const [abierto, setAbierto] = useState(null)
  const [nuevo, setNuevo] = useState(false)
  const accion = useAccion()
  const hoy = hoyISO()

  if (!datos) return <Estado error={error} cargando={cargando} />
  const { resumen: r, temas } = datos
  const siguiente = temas.find((t) => t.es_siguiente)
  const ordenados = orden === 'bloque'
    ? [...temas].sort((a, b) => a.bloque - b.bloque || a.numero - b.numero || a.orden - b.orden)
    : temas
  const temaAbierto = abierto && temas.find((t) => t.id === abierto)

  return (
    <div className="temario">
      <header className="cabecera-pagina">
        <h1 className="titulo-pagina">Temario</h1>
        <button type="button" className="boton" onClick={() => setNuevo(true)}>
          <Icono nombre="mas" tam={18} /> Añadir tema
        </button>
      </header>

      <section className="progreso-temario" aria-label="Progreso">
        <p className="cifra">
          <strong>{r.estudiados}</strong> de {r.total} temas estudiados
        </p>
        <p className="nota">
          Faltan {r.pendientes} y quedan {nDias(r.dias_restantes)} hasta el {fechaCorta(r.fecha_objetivo)}: unos {String(r.temas_por_semana).replace('.', ',')} temas por semana.
          {r.repasos_atrasados > 0 && ` Tienes ${r.repasos_atrasados} repasos atrasados.`}
        </p>
        <ul className="bloques">
          {r.por_bloque.map((b) => (
            <li key={b.bloque}>
              <span className="bloque-nombre">Bloque {b.bloque}</span>
              <span className="barra" aria-hidden="true">
                <span style={{ width: `${(b.estudiados / b.total) * 100}%` }} />
              </span>
              <span className="bloque-cifra">{b.estudiados}/{b.total}</span>
            </li>
          ))}
        </ul>
      </section>

      {siguiente && (
        <section className="siguiente-tema" aria-labelledby="sig-t">
          <h2 id="sig-t" className="titulo-seccion">Siguiente tema</h2>
          <p className="siguiente-titulo"><span className="subrayado c-amarillo">{siguiente.titulo}</span></p>
          <p className="nota">Bloque {siguiente.bloque}, tema {siguiente.numero}. Sale cada día en tu rutina hasta que lo marques.</p>
          <button
            type="button"
            className="boton principal"
            onClick={() => accion(() => api('/marcar', { method: 'POST', body: { clave: `tema:${siguiente.id}`, hecho: true } }), 'Tema marcado como estudiado')}
          >
            Marcar como estudiado
          </button>
        </section>
      )}

      <section aria-labelledby="lista-t">
        <div className="cabecera-lista">
          <h2 id="lista-t" className="titulo-seccion">Todos los temas</h2>
          <fieldset className="segmentos pequenos">
            <legend className="oculto">Ordenar</legend>
            {[['estudio', 'Orden de estudio'], ['bloque', 'Por bloque']].map(([v, n]) => (
              <label key={v} className={orden === v ? 'activo' : ''}>
                <input type="radio" name="orden" value={v} checked={orden === v} onChange={() => setOrden(v)} />
                {n}
              </label>
            ))}
          </fieldset>
        </div>
        <ol className="lista-temas">
          {ordenados.map((t) => {
            const e = estadoTema(t, hoy)
            return (
              <li key={t.id} className={`tema ${e.clase}`}>
                <button type="button" className="tema-boton" onClick={() => setAbierto(t.id)}>
                  <span className="tema-codigo">B{t.bloque} T{t.numero}</span>
                  <span className="tema-titulo">{t.titulo}</span>
                  <span className="tema-estado">{e.texto}</span>
                  <span className="tema-repasos" aria-label={`${t.repasos_hechos} repasos hechos`}>
                    {Array.from({ length: Math.min(t.repasos_hechos, 6) }, (_, i) => <span key={i} />)}
                  </span>
                </button>
              </li>
            )
          })}
        </ol>
      </section>

      <Hoja abierta={!!temaAbierto} titulo={temaAbierto?.titulo || ''} onCerrar={() => setAbierto(null)}>
        {temaAbierto && <DetalleTema tema={temaAbierto} onListo={() => setAbierto(null)} />}
      </Hoja>
      <Hoja abierta={nuevo} titulo="Añadir tema" onCerrar={() => setNuevo(false)}>
        {nuevo && <FormTema onListo={() => setNuevo(false)} />}
      </Hoja>
    </div>
  )
}

function DetalleTema({ tema, onListo }) {
  const accion = useAccion()
  const [editando, setEditando] = useState(false)
  const [borrar, setBorrar] = useState(false)
  const marcar = (clave, hecho, ok) => accion(() => api('/marcar', { method: 'POST', body: { clave, hecho } }), ok)

  if (editando) return <FormTema tema={tema} onListo={onListo} />

  return (
    <div className="detalle-tema">
      <p className="nota">Bloque {tema.bloque}, tema {tema.numero}.</p>
      {tema.estudiado_fecha ? (
        <ol className="historial-repasos">
          <li className="hecho">Estudiado el {fechaCorta(tema.estudiado_fecha)}</li>
          {tema.repasos.map((r) => (
            <li key={r.id} className={r.hecho_fecha ? 'hecho' : 'pendiente'}>
              <span>
                Repaso {r.n}: {r.hecho_fecha ? `hecho el ${fechaCorta(r.hecho_fecha)}` : `previsto el ${fechaCorta(r.fecha_prevista)}`}
              </span>
              {r.hecho_fecha && r.id === tema.repasos.filter((x) => x.hecho_fecha).at(-1)?.id && (
                <button type="button" className="enlace" onClick={() => marcar(`repaso:${r.id}`, false, 'Repaso desmarcado')}>
                  Desmarcar
                </button>
              )}
            </li>
          ))}
        </ol>
      ) : (
        <p>Aún sin estudiar.</p>
      )}
      <div className="acciones">
        {!tema.estudiado_fecha && (
          <button type="button" className="boton principal" onClick={() => marcar(`tema:${tema.id}`, true, 'Tema marcado como estudiado')}>
            Marcar como estudiado hoy
          </button>
        )}
        {tema.estudiado_fecha && tema.repasos_hechos === 0 && (
          <button type="button" className="boton" onClick={() => marcar(`tema:${tema.id}`, false, 'Tema desmarcado')}>
            Desmarcar estudiado
          </button>
        )}
        <button type="button" className="boton" onClick={() => setEditando(true)}>Editar</button>
        {!borrar ? (
          <button type="button" className="boton peligro-texto" onClick={() => setBorrar(true)}>Borrar</button>
        ) : (
          <button
            type="button"
            className="boton peligro"
            onClick={async () => {
              await accion(() => api(`/temas/${tema.id}`, { method: 'DELETE' }).then(() => true), 'Tema borrado')
              onListo()
            }}
          >
            Sí, borrar con sus repasos
          </button>
        )}
      </div>
    </div>
  )
}

function FormTema({ tema, onListo }) {
  const accion = useAccion()
  const [v, setV] = useState({ bloque: tema?.bloque || 1, numero: tema?.numero || 1, titulo: tema?.titulo || '' })
  const cambiar = (c) => (e) => setV({ ...v, [c]: e.target.value })

  return (
    <form
      className="formulario"
      onSubmit={async (e) => {
        e.preventDefault()
        const body = { bloque: Number(v.bloque), numero: Number(v.numero), titulo: v.titulo.trim() }
        const r = await accion(
          () => (tema ? api(`/temas/${tema.id}`, { method: 'PUT', body }) : api('/temas', { method: 'POST', body })),
          'Tema guardado',
        )
        if (r) onListo()
      }}
    >
      <label className="campo">
        <span>Título</span>
        <input required value={v.titulo} onChange={cambiar('titulo')} />
      </label>
      <div className="fila-campos">
        <label className="campo">
          <span>Bloque</span>
          <select value={v.bloque} onChange={cambiar('bloque')}>
            {[1, 2, 3, 4].map((b) => <option key={b} value={b}>{b}</option>)}
          </select>
        </label>
        <label className="campo">
          <span>Número de tema</span>
          <input type="number" min="1" required value={v.numero} onChange={cambiar('numero')} />
        </label>
      </div>
      {!tema && <p className="nota">Se añade al final del orden de estudio.</p>}
      <div className="acciones">
        <button type="submit" className="boton principal">Guardar</button>
      </div>
    </form>
  )
}
