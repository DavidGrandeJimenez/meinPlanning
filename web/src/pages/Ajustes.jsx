import { useState } from 'react'
import { api, useAccion, useDatos } from '../api'
import Estado from '../components/Estado'
import { DIAS, DIAS_CORTOS } from '../fechas'

export default function Ajustes() {
  const { datos, error, cargando } = useDatos('/config')
  if (!datos) return <Estado error={error} cargando={cargando} />
  return <Formulario inicial={datos} />
}

const NUMEROS = [
  ['min_tema_nuevo', 'Tema nuevo (min)'],
  ['min_repaso', 'Cada repaso (min)'],
  ['min_pausa', 'Pausa entre actividades (min)'],
  ['min_ocio', 'Ocio mínimo al día (min)'],
  ['min_aviso_evento', 'Aviso antes de un evento (min)'],
]

function Formulario({ inicial }) {
  const [c, setC] = useState(inicial)
  const accion = useAccion()

  const jornada = (tipo, campo) => (e) =>
    setC({ ...c, jornada: { ...c.jornada, [tipo]: { ...c.jornada[tipo], [campo]: e.target.value } } })
  const bloque = (i, campo, valor) =>
    setC({ ...c, bloques_fijos: c.bloques_fijos.map((b, j) => (j === i ? { ...b, [campo]: valor } : b)) })
  const alternarDia = (i, d) => {
    const dias = c.bloques_fijos[i].dias.includes(d)
      ? c.bloques_fijos[i].dias.filter((x) => x !== d)
      : [...c.bloques_fijos[i].dias, d].sort()
    bloque(i, 'dias', dias)
  }

  async function guardar(e) {
    e.preventDefault()
    const datos = { ...c }
    for (const [k] of NUMEROS) datos[k] = Number(datos[k])
    await accion(() => api('/config', { method: 'PUT', body: datos }), 'Ajustes guardados')
  }

  return (
    <form className="ajustes formulario" onSubmit={guardar}>
      <header className="cabecera-pagina">
        <h1 className="titulo-pagina">Ajustes</h1>
        <button type="submit" className="boton principal">Guardar ajustes</button>
      </header>

      <section aria-labelledby="jornada-t">
        <h2 id="jornada-t" className="titulo-seccion">Cuándo te levantas y te acuestas</h2>
        <p className="nota">Fuera de esta franja la rutina lo marca como dormir.</p>
        {[['laborable', 'De lunes a viernes'], ['finde', 'Sábado y domingo']].map(([tipo, nombre]) => (
          <div key={tipo} className="fila-campos">
            <p className="campo-nombre">{nombre}</p>
            <label className="campo">
              <span>Te levantas</span>
              <input type="time" required value={c.jornada[tipo].inicio} onChange={jornada(tipo, 'inicio')} />
            </label>
            <label className="campo">
              <span>Te acuestas</span>
              <input type="time" required value={c.jornada[tipo].fin} onChange={jornada(tipo, 'fin')} />
            </label>
          </div>
        ))}
      </section>

      <section aria-labelledby="bloques-t">
        <h2 id="bloques-t" className="titulo-seccion">Horas fijas</h2>
        <p className="nota">Comidas, ocio y cualquier franja que la rutina no debe ocupar.</p>
        <ul className="bloques-fijos">
          {c.bloques_fijos.map((b, i) => (
            <li key={i} className={`bloque-fijo c-${b.tipo === 'ocio' ? 'verde' : 'neutro'}`}>
              <div className="fila-campos">
                <label className="campo">
                  <span>Nombre</span>
                  <input required value={b.nombre} onChange={(e) => bloque(i, 'nombre', e.target.value)} />
                </label>
                <label className="campo">
                  <span>Tipo</span>
                  <select value={b.tipo} onChange={(e) => bloque(i, 'tipo', e.target.value)}>
                    <option value="comida">Comida</option>
                    <option value="ocio">Ocio</option>
                    <option value="fijo">Otro</option>
                  </select>
                </label>
                <label className="campo">
                  <span>Desde</span>
                  <input type="time" required value={b.inicio} onChange={(e) => bloque(i, 'inicio', e.target.value)} />
                </label>
                <label className="campo">
                  <span>Hasta</span>
                  <input type="time" required value={b.fin} onChange={(e) => bloque(i, 'fin', e.target.value)} />
                </label>
              </div>
              <fieldset className="dias-semana">
                <legend className="oculto">Días de {b.nombre}</legend>
                {DIAS_CORTOS.map((d, j) => (
                  <label key={d} className={b.dias.includes(j) ? 'activo' : ''} title={DIAS[j]}>
                    <input type="checkbox" checked={b.dias.includes(j)} onChange={() => alternarDia(i, j)} aria-label={DIAS[j]} />
                    {d}
                  </label>
                ))}
                <button
                  type="button"
                  className="enlace peligro-texto"
                  onClick={() => setC({ ...c, bloques_fijos: c.bloques_fijos.filter((_, j) => j !== i) })}
                >
                  Quitar
                </button>
              </fieldset>
            </li>
          ))}
        </ul>
        <button
          type="button"
          className="boton"
          onClick={() => setC({
            ...c,
            bloques_fijos: [...c.bloques_fijos, { nombre: 'Nueva franja', tipo: 'fijo', inicio: '18:00', fin: '19:00', dias: [0, 1, 2, 3, 4, 5, 6] }],
          })}
        >
          Añadir franja
        </button>
      </section>

      <section aria-labelledby="dur-t">
        <h2 id="dur-t" className="titulo-seccion">Duraciones</h2>
        <div className="rejilla-campos">
          {NUMEROS.map(([k, nombre]) => (
            <label key={k} className="campo">
              <span>{nombre}</span>
              <input type="number" min="0" max="1440" required value={c[k]} onChange={(e) => setC({ ...c, [k]: e.target.value })} />
            </label>
          ))}
        </div>
      </section>

      <section aria-labelledby="bot-t">
        <h2 id="bot-t" className="titulo-seccion">Oposiciones y mensajes de Telegram</h2>
        <div className="rejilla-campos">
          <label className="campo">
            <span>Terminar el temario el</span>
            <input type="date" required value={c.fecha_objetivo_temario} onChange={(e) => setC({ ...c, fecha_objetivo_temario: e.target.value })} />
          </label>
          <label className="campo">
            <span>Mensaje de la mañana</span>
            <input type="time" required value={c.hora_mensaje_manana} onChange={(e) => setC({ ...c, hora_mensaje_manana: e.target.value })} />
          </label>
          <label className="campo">
            <span>Resumen del domingo</span>
            <input type="time" required value={c.hora_resumen_semanal} onChange={(e) => setC({ ...c, hora_resumen_semanal: e.target.value })} />
          </label>
        </div>
      </section>
    </form>
  )
}
