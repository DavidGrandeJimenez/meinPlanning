import { useEffect, useRef } from 'react'
import Icono from './Icono'

/** Panel modal: sube desde abajo en el móvil y aparece centrado en pantallas grandes. */
export default function Hoja({ abierta, titulo, onCerrar, children }) {
  const ref = useRef(null)

  useEffect(() => {
    const dialogo = ref.current
    if (!dialogo) return
    if (abierta && !dialogo.open) dialogo.showModal()
    if (!abierta && dialogo.open) dialogo.close()
  }, [abierta])

  return (
    <dialog
      ref={ref}
      className="hoja"
      aria-labelledby="hoja-titulo"
      onCancel={(e) => {
        e.preventDefault()
        onCerrar()
      }}
      onClick={(e) => e.target === ref.current && onCerrar()}
    >
      {abierta && (
        <div className="hoja-contenido">
          <header className="hoja-cabecera">
            <h2 id="hoja-titulo">{titulo}</h2>
            <button type="button" className="boton-icono" onClick={onCerrar} aria-label="Cerrar">
              <Icono nombre="cerrar" />
            </button>
          </header>
          {children}
        </div>
      )}
    </dialog>
  )
}
