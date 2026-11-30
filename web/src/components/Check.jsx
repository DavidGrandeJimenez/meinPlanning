/** Casilla redonda para marcar algo como hecho. */
export default function Check({ hecho, onCambio, etiqueta, color }) {
  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={hecho}
      aria-label={etiqueta}
      className={`check c-${color || 'azul'}`}
      onClick={() => onCambio(!hecho)}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="12" cy="12" r="9.5" />
        {hecho && <path d="m7.5 12.5 3 3 6-6.5" />}
      </svg>
    </button>
  )
}
