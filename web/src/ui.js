import { createContext, useContext } from 'react'

export const UIContexto = createContext({ abrirFormulario: () => {} })
export const useUI = () => useContext(UIContexto)

export function ir(seccion, parametro) {
  window.location.hash = parametro ? `/${seccion}/${parametro}` : `/${seccion}`
}
