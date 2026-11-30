import { useState } from 'react'
import { api, useAccion } from '../api'
import { CATEGORIAS } from '../categorias'
import { DIAS_CORTOS, DIAS, hoyISO } from '../fechas'

const TIPOS = [
  { valor: 'tarea', nombre: 'Tarea', ayuda: 'Algo puntual para un día. Si no lo haces, pasa al día siguiente.' },
  { valor: 'objetivo', nombre: 'Objetivo', ayuda: 'Una cantidad con fecha límite. Te dice cuánto toca cada día.' },
  { valor: 'habito', nombre: 'Hábito', ayuda: 'Se repite los días que elijas, como el ejercicio de física.' },
  { valor: 'evento', nombre: 'Evento', ayuda: 'Con fecha y hora: quedadas, citas, planes de Alicia.' },
]

const VACIO = {
  tipo: 'tarea', titulo: '', categoria: 'personal', fecha: '', hora_inicio: '', hora_fin: '',
  fecha_limite: '', duracion_min: 30, total: '', unidad: '', min_por_unidad: '', prioridad: 2,
  importante: false, ocupa: true, notas: '', dias_semana: [0, 1, 2, 3, 4, 5, 6],
}

function inicial(tarea, defecto) {
  const base = { ...VACIO, fecha: hoyISO(), ...defecto }
  if (!tarea) return base
  const v = { ...base }
  for (const k of Object.keys(VACIO)) {
    if (tarea[k] !== null && tarea[k] !== undefined) v[k] = tarea[k]
  }
  v.importante = !!tarea.importante
  v.ocupa = !!tarea.ocupa
  if (!tarea.fecha) v.fecha = ''
  return v
}

function paraEnviar(v) {
  const n = (x) => (x === '' || x === null ? null : Number(x))
  const t = (x) => (x === '' ? null : x)
  const datos = {
    tipo: v.tipo, titulo: v.titulo.trim(), categoria: v.categoria.trim() || 'personal',
    prioridad: Number(v.prioridad), importante: v.importante, ocupa: v.ocupa, notas: t(v.notas),
    fecha: t(v.fecha), fecha_limite: t(v.fecha_limite),
  }
  if (v.tipo === 'tarea') datos.duracion_min = n(v.duracion_min)
  if (v.tipo === 'habito') Object.assign(datos, { duracion_min: n(v.duracion_min), dias_semana: v.dias_semana })
  if (v.tipo === 'objetivo') Object.assign(datos, { total: n(v.total), unidad: t(v.unidad), min_por_unidad: n(v.min_por_unidad) })
  if (v.tipo === 'evento') Object.assign(datos, { hora_inicio: t(v.hora_inicio), hora_fin: t(v.hora_fin) })
  return datos
}

const GUARDADO = { tarea: 'Tarea guardada', objetivo: 'Objetivo guardado', habito: 'Hábito guardado', evento: 'Evento guardado' }

/** Crear o editar. `tarea` = la existente (o null), `defecto` = valores iniciales al crear. */
export default function FormTarea({ tarea, defecto, onListo }) {
  const [v, setV] = useState(() => inicial(tarea, defecto))
  const [confirmarBorrado, setConfirmarBorrado] = useState(false)
  const accion = useAccion()
  const cambiar = (campo) => (e) => setV({ ...v, [campo]: e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const tipo = TIPOS.find((t) => t.valor === v.tipo)

  async function guardar(e) {
    e.preventDefault()
    const datos = paraEnviar(v)
    const r = await accion(
      () => (tarea ? api(`/tareas/${tarea.id}`, { method: 'PUT', body: datos }) : api('/tareas', { method: 'POST', body: datos })),
      GUARDADO[v.tipo],
    )
    if (r) onListo()
  }

  async function borrar() {
    const r = await accion(() => api(`/tareas/${tarea.id}`, { method: 'DELETE' }).then(() => true), 'Borrado')
    if (r) onListo()
  }

  function alternarDia(d) {
    const dias = v.dias_semana.includes(d) ? v.dias_semana.filter((x) => x !== d) : [...v.dias_semana, d].sort()
    setV({ ...v, dias_semana: dias })
  }

  return (
    <form className="formulario" onSubmit={guardar}>
      {/* Al editar se ve el tipo pero no se cambia: cada tipo guarda datos distintos */}
      <fieldset className={`segmentos${tarea ? ' bloqueado' : ''}`} disabled={!!tarea}>
        <legend className="oculto">{tarea ? 'Tipo' : 'Qué quieres añadir'}</legend>
        {TIPOS.map((t) => (
          <label key={t.valor} className={v.tipo === t.valor ? 'activo' : ''}>
            <input type="radio" name="tipo" value={t.valor} checked={v.tipo === t.valor} onChange={cambiar('tipo')} />
            {t.nombre}
          </label>
        ))}
      </fieldset>
      <p className="ayuda">
        {tipo.ayuda}
        {tarea && ' El tipo no se puede cambiar: para otro tipo, bórralo y créalo de nuevo.'}
      </p>

      <label className="campo">
        <span>Título</span>
        <input required maxLength={200} value={v.titulo} onChange={cambiar('titulo')} autoFocus={!tarea} />
      </label>

      {v.tipo === 'tarea' && (
        <div className="fila-campos">
          <label className="campo">
            <span>Día</span>
            <input type="date" value={v.fecha} onChange={cambiar('fecha')} />
          </label>
          <label className="campo">
            <span>Duración (min)</span>
            <input type="number" min="5" max="1440" step="5" value={v.duracion_min} onChange={cambiar('duracion_min')} />
          </label>
          <label className="campo">
            <span>Fecha límite</span>
            <input type="date" value={v.fecha_limite} onChange={cambiar('fecha_limite')} />
          </label>
        </div>
      )}

      {v.tipo === 'objetivo' && (
        <>
          <div className="fila-campos">
            <label className="campo">
              <span>Cantidad total</span>
              <input type="number" min="1" required value={v.total} onChange={cambiar('total')} />
            </label>
            <label className="campo">
              <span>Unidad</span>
              <input placeholder="horas, ejercicios…" value={v.unidad} onChange={cambiar('unidad')} />
            </label>
            <label className="campo">
              <span>Minutos por unidad</span>
              <input type="number" min="1" max="1440" value={v.min_por_unidad} onChange={cambiar('min_por_unidad')} />
            </label>
          </div>
          <div className="fila-campos">
            <label className="campo">
              <span>Desde</span>
              <input type="date" value={v.fecha} onChange={cambiar('fecha')} />
            </label>
            <label className="campo">
              <span>Fecha límite</span>
              <input type="date" required value={v.fecha_limite} onChange={cambiar('fecha_limite')} />
            </label>
          </div>
        </>
      )}

      {v.tipo === 'habito' && (
        <>
          <fieldset className="dias-semana">
            <legend>Días</legend>
            {DIAS_CORTOS.map((d, i) => (
              <label key={d} className={v.dias_semana.includes(i) ? 'activo' : ''} title={DIAS[i]}>
                <input type="checkbox" checked={v.dias_semana.includes(i)} onChange={() => alternarDia(i)} aria-label={DIAS[i]} />
                {d}
              </label>
            ))}
          </fieldset>
          <label className="campo corto">
            <span>Duración (min)</span>
            <input type="number" min="5" max="1440" step="5" value={v.duracion_min} onChange={cambiar('duracion_min')} />
          </label>
        </>
      )}

      {v.tipo === 'evento' && (
        <>
          <div className="fila-campos">
            <label className="campo">
              <span>Día</span>
              <input type="date" required value={v.fecha} onChange={cambiar('fecha')} />
            </label>
            <label className="campo">
              <span>Desde</span>
              <input type="time" value={v.hora_inicio || ''} onChange={cambiar('hora_inicio')} />
            </label>
            <label className="campo">
              <span>Hasta</span>
              <input type="time" value={v.hora_fin || ''} onChange={cambiar('hora_fin')} />
            </label>
          </div>
          <label className="campo corto">
            <span>Último día, si dura varios</span>
            <input type="date" value={v.fecha_limite} onChange={cambiar('fecha_limite')} />
          </label>
          <label className="interruptor">
            <input type="checkbox" checked={v.ocupa} onChange={cambiar('ocupa')} />
            <span>Me ocupa tiempo. Desmárcalo si es un plan de Alicia sin ti: saldrá en el calendario sin quitarte horas.</span>
          </label>
        </>
      )}

      <div className="fila-campos">
        <label className="campo">
          <span>Categoría</span>
          <input list="categorias" value={v.categoria} onChange={cambiar('categoria')} />
          <datalist id="categorias">
            {CATEGORIAS.map((c) => <option key={c} value={c} />)}
          </datalist>
        </label>
        {v.tipo !== 'evento' && (
          <label className="campo">
            <span>Prioridad</span>
            <select value={v.prioridad} onChange={cambiar('prioridad')}>
              <option value="1">Baja</option>
              <option value="2">Normal</option>
              <option value="3">Alta</option>
            </select>
          </label>
        )}
      </div>

      {(v.tipo === 'evento' || v.tipo === 'tarea') && (
        <label className="interruptor">
          <input type="checkbox" checked={v.importante} onChange={cambiar('importante')} />
          <span>Destacar en el historial de la semana</span>
        </label>
      )}

      <label className="campo">
        <span>Notas</span>
        <textarea rows="2" maxLength={2000} value={v.notas || ''} onChange={cambiar('notas')} />
      </label>

      <div className="acciones">
        {tarea && !confirmarBorrado && (
          <button type="button" className="boton peligro-texto" onClick={() => setConfirmarBorrado(true)}>
            Borrar
          </button>
        )}
        {tarea && confirmarBorrado && (
          <button type="button" className="boton peligro" onClick={borrar}>
            Sí, borrar
          </button>
        )}
        <button type="submit" className="boton principal">
          Guardar
        </button>
      </div>
    </form>
  )
}
