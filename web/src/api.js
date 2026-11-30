import { createContext, useCallback, useContext, useEffect, useState } from 'react'

export const DatosContexto = createContext({ version: 0, refrescar: () => {}, avisar: () => {} })

export class ErrorApi extends Error {}

function mensajeDeError(datos, estado) {
  let detalle = datos?.detail
  if (Array.isArray(detalle)) {
    detalle = detalle.map((e) => String(e.msg).replace(/^Value error, /, '')).join('. ')
  }
  return detalle || `La API ha respondido con el error ${estado}.`
}

export async function api(ruta, { method = 'GET', body } = {}) {
  let respuesta
  try {
    respuesta = await fetch(`/api${ruta}`, {
      method,
      headers: body !== undefined ? { 'Content-Type': 'application/json' } : {},
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ErrorApi('Sin conexión con la Raspberry Pi. Revisa la conexión y vuelve a intentarlo.')
  }
  window.dispatchEvent(
    new CustomEvent('estado-conexion', { detail: { copia: respuesta.headers.has('X-Desde-Cache') } }),
  )
  if (respuesta.status === 204) return null
  const datos = await respuesta.json().catch(() => null)
  if (!respuesta.ok) throw new ErrorApi(mensajeDeError(datos, respuesta.status))
  return datos
}

/** Carga una ruta de la API; se recarga al refrescar y al volver a la app. */
export function useDatos(ruta) {
  const { version } = useContext(DatosContexto)
  const [estado, setEstado] = useState({ datos: null, error: null, cargando: true })
  const [vuelta, setVuelta] = useState(0)

  useEffect(() => {
    const alVolver = () => document.visibilityState === 'visible' && setVuelta((v) => v + 1)
    document.addEventListener('visibilitychange', alVolver)
    return () => document.removeEventListener('visibilitychange', alVolver)
  }, [])

  useEffect(() => {
    if (!ruta) return undefined
    let vigente = true
    setEstado((e) => ({ ...e, cargando: true }))
    api(ruta)
      .then((datos) => vigente && setEstado({ datos, error: null, cargando: false }))
      .catch((error) => vigente && setEstado((e) => ({ datos: e.datos, error, cargando: false })))
    return () => {
      vigente = false
    }
  }, [ruta, version, vuelta])

  return estado
}

/** Ejecuta una acción contra la API, avisa del resultado y refresca los datos de la pantalla. */
export function useAccion() {
  const { refrescar, avisar } = useContext(DatosContexto)
  return useCallback(
    async (accion, mensajeOk) => {
      try {
        const r = await accion()
        if (mensajeOk) avisar(mensajeOk)
        refrescar()
        return r
      } catch (e) {
        avisar(e.message, true)
        return undefined
      }
    },
    [refrescar, avisar],
  )
}
