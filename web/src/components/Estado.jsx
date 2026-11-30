/** Lo que se ve mientras carga una pantalla o si la API no responde. */
export default function Estado({ error, cargando }) {
  if (error) {
    return (
      <div className="estado" role="alert">
        <p className="estado-titulo">No se han podido cargar los datos</p>
        <p>{error.message}</p>
        <button type="button" className="boton" onClick={() => window.location.reload()}>
          Reintentar
        </button>
      </div>
    )
  }
  if (cargando) return <p className="estado cargando">Cargando…</p>
  return null
}
