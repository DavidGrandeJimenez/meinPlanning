import { useCallback, useEffect, useMemo, useState } from 'react'
import { DatosContexto } from './api'
import FormTarea from './components/FormTarea'
import Hoja from './components/Hoja'
import Icono from './components/Icono'
import Ajustes from './pages/Ajustes'
import Calendario from './pages/Calendario'
import Hoy from './pages/Hoy'
import Semana from './pages/Semana'
import Tareas from './pages/Tareas'
import Temario from './pages/Temario'
import { UIContexto } from './ui'

const SECCIONES = [
  { ruta: 'hoy', nombre: 'Hoy', icono: 'hoy' },
  { ruta: 'calendario', nombre: 'Calendario', icono: 'calendario' },
  { ruta: 'tareas', nombre: 'Tareas', icono: 'tareas' },
  { ruta: 'temario', nombre: 'Temario', icono: 'temario' },
  { ruta: 'semana', nombre: 'Semana', icono: 'semana' },
]

function leerRuta() {
  const [seccion = 'hoy', ...resto] = window.location.hash.replace(/^#\/?/, '').split('/')
  return { seccion, parametro: resto.join('/') || null }
}

export default function App() {
  const [ruta, setRuta] = useState(leerRuta)
  const [version, setVersion] = useState(0)
  const [aviso, setAviso] = useState(null)
  const [copia, setCopia] = useState(false)
  const [formulario, setFormulario] = useState(null)

  useEffect(() => {
    const alCambiar = () => {
      setRuta(leerRuta())
      window.scrollTo(0, 0)
    }
    const alConectar = (e) => setCopia(e.detail.copia)
    window.addEventListener('hashchange', alCambiar)
    window.addEventListener('estado-conexion', alConectar)
    return () => {
      window.removeEventListener('hashchange', alCambiar)
      window.removeEventListener('estado-conexion', alConectar)
    }
  }, [])

  useEffect(() => {
    if (!aviso) return undefined
    const t = setTimeout(() => setAviso(null), aviso.error ? 6000 : 2500)
    return () => clearTimeout(t)
  }, [aviso])

  const refrescar = useCallback(() => setVersion((v) => v + 1), [])
  const avisar = useCallback((texto, error = false) => setAviso({ texto, error, id: Date.now() }), [])
  const datos = useMemo(() => ({ version, refrescar, avisar }), [version, refrescar, avisar])
  const ui = useMemo(
    () => ({ abrirFormulario: (tarea = null, defecto = {}) => setFormulario({ tarea, defecto, clave: Date.now() }) }),
    [],
  )

  const Pagina = { hoy: Hoy, calendario: Calendario, tareas: Tareas, temario: Temario, semana: Semana, ajustes: Ajustes }[ruta.seccion] || Hoy
  const tituloForm = formulario?.tarea ? 'Editar' : 'Añadir'

  return (
    <DatosContexto.Provider value={datos}>
      <UIContexto.Provider value={ui}>
        <a className="saltar" href="#contenido">Ir al contenido</a>
        <div className="marco">
          <nav className="navegacion" aria-label="Secciones">
            <span className="marca-app" aria-hidden="true">mp</span>
            <ul>
              {SECCIONES.map((s) => (
                <li key={s.ruta}>
                  <a href={`#/${s.ruta}`} aria-current={ruta.seccion === s.ruta ? 'page' : undefined}>
                    <Icono nombre={s.icono} />
                    <span>{s.nombre}</span>
                  </a>
                </li>
              ))}
              <li className="nav-ajustes">
                <a href="#/ajustes" aria-current={ruta.seccion === 'ajustes' ? 'page' : undefined}>
                  <Icono nombre="ajustes" />
                  <span>Ajustes</span>
                </a>
              </li>
            </ul>
          </nav>
          <main id="contenido" className="contenido">
            {copia && (
              <p className="banda-copia" role="status">
                Sin conexión con la Raspberry Pi. Estás viendo la última copia guardada y no puedes hacer cambios.
              </p>
            )}
            <Pagina parametro={ruta.parametro} />
          </main>
        </div>
        <Hoja abierta={!!formulario} titulo={tituloForm} onCerrar={() => setFormulario(null)}>
          {formulario && (
            <FormTarea
              key={formulario.clave}
              tarea={formulario.tarea}
              defecto={formulario.defecto}
              onListo={() => setFormulario(null)}
            />
          )}
        </Hoja>
        <div className="avisos" aria-live="polite">
          {aviso && (
            <p key={aviso.id} className={aviso.error ? 'aviso error' : 'aviso'} role={aviso.error ? 'alert' : 'status'}>
              {aviso.texto}
            </p>
          )}
        </div>
      </UIContexto.Provider>
    </DatosContexto.Provider>
  )
}
