import { useMemo, useState } from 'react'
import { colorDe, LEYENDA, TIPOS } from '../categorias'

const C = 160 // centro
const R = 122 // radio del trazo
const ANCHO = 30
const HUECO = 2.5 // minutos de separación entre trazos

function punto(min, r) {
  const a = (min / 1440) * 2 * Math.PI - Math.PI / 2
  return [C + r * Math.cos(a), C + r * Math.sin(a)]
}

function arco(ini, fin) {
  const a = ini + HUECO
  const b = fin - HUECO
  if (b <= a) return null
  const [x1, y1] = punto(a, R)
  const [x2, y2] = punto(b, R)
  return `M${x1.toFixed(2)} ${y1.toFixed(2)} A${R} ${R} 0 ${b - a > 720 ? 1 : 0} 1 ${x2.toFixed(2)} ${y2.toFixed(2)}`
}

function rango(s) {
  return `de ${s.inicio} a ${s.fin}`
}

/**
 * Esfera de 24 h: medianoche arriba, mediodía abajo. Cada franja es un trazo de fosforito.
 * Al pasar por encima (o tocar) una franja, el centro muestra cuál es; si no, lo que toca ahora.
 */
export default function Dial({ segmentos, ahora }) {
  const [foco, setFoco] = useState(null)

  const actual = useMemo(() => {
    if (ahora == null) return null
    const conClave = segmentos.filter((s) => s.clave)
    return (
      segmentos.find((s) => s.ini_min <= ahora && ahora < s.fin_min && s.tipo !== 'dormir') ||
      conClave.find((s) => s.ini_min >= ahora) ||
      null
    )
  }, [segmentos, ahora])

  const mostrado = foco || actual
  let antetitulo = ''
  if (mostrado) {
    if (foco) antetitulo = `${mostrado.inicio} – ${mostrado.fin}`
    else if (mostrado.ini_min <= ahora) antetitulo = `Ahora, hasta las ${mostrado.fin}`
    else antetitulo = `A las ${mostrado.inicio}`
  }

  const presentes = new Set(segmentos.map((s) => colorDe(s.tipo)))
  const [hx1, hy1] = ahora != null ? punto(ahora, R - ANCHO / 2 - 8) : [0, 0]
  const [hx2, hy2] = ahora != null ? punto(ahora, R + ANCHO / 2 + 6) : [0, 0]

  return (
    <figure className="dial">
      <div className="dial-esfera">
        <svg viewBox="-12 -12 344 344" role="img" aria-label="Rutina del día en 24 horas">
          <defs>
            <pattern id="trama" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <line x1="0" y1="0" x2="0" y2="6" className="trama-linea" />
            </pattern>
          </defs>
          <circle cx={C} cy={C} r={R} className="dial-pista" />
          {Array.from({ length: 24 }, (_, h) => {
            const mayor = h % 6 === 0
            const [x1, y1] = punto(h * 60, R + ANCHO / 2 + 3)
            const [x2, y2] = punto(h * 60, R + ANCHO / 2 + (mayor ? 10 : 6))
            return <line key={h} x1={x1} y1={y1} x2={x2} y2={y2} className={mayor ? 'marca mayor' : 'marca'} />
          })}
          {[0, 6, 12, 18].map((h) => {
            const [x, y] = punto(h * 60, R + ANCHO / 2 + 21)
            return (
              <text key={h} x={x} y={y} className="dial-hora" textAnchor="middle" dominantBaseline="central">
                {h}
              </text>
            )
          })}
          {segmentos.map((s, i) => {
            const d = arco(s.ini_min, s.fin_min)
            if (!d) return null
            const color = colorDe(s.tipo)
            const nombre = TIPOS[s.tipo]?.nombre || s.titulo
            return (
              <path
                key={`${s.ini_min}-${s.clave || s.titulo}`}
                d={d}
                pathLength="1"
                className={`trazo c-${color}${foco === s ? ' activo' : ''}`}
                style={{ animationDelay: `${i * 35}ms` }}
                tabIndex={s.tipo === 'dormir' ? -1 : 0}
                aria-label={`${s.titulo === nombre ? nombre : `${nombre}: ${s.titulo}`}, ${rango(s)}`}
                onPointerEnter={() => setFoco(s)}
                onPointerLeave={() => setFoco(null)}
                onFocus={() => setFoco(s)}
                onBlur={() => setFoco(null)}
                onClick={() => setFoco(foco === s ? null : s)}
              />
            )
          })}
          {ahora != null && (
            <g className="aguja" aria-hidden="true">
              <line x1={hx1} y1={hy1} x2={hx2} y2={hy2} />
              <circle cx={hx2} cy={hy2} r="3.5" />
            </g>
          )}
        </svg>
        <div className="dial-centro" aria-live="polite">
          {mostrado ? (
            <>
              <p className="dial-cuando">{antetitulo}</p>
              <p className="dial-que">{mostrado.titulo}</p>
              {mostrado.titulo !== TIPOS[mostrado.tipo]?.nombre && (
                <p className="dial-tipo">
                  <span className={`muestra c-${colorDe(mostrado.tipo)}`} aria-hidden="true" />
                  {TIPOS[mostrado.tipo]?.nombre}
                </p>
              )}
            </>
          ) : (
            <p className="dial-cuando">Nada más por hoy</p>
          )}
        </div>
      </div>
      <figcaption className="leyenda">
        {LEYENDA.filter((l) => presentes.has(l.color)).map((l) => (
          <span key={l.color}>
            <span className={`muestra c-${l.color}`} aria-hidden="true" />
            {l.nombre}
          </span>
        ))}
      </figcaption>
    </figure>
  )
}
