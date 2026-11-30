import { useState } from 'react'
import { useDatos } from '../api'
import Estado from '../components/Estado'
import Icono from '../components/Icono'
import { DIAS, deISO, fechaCorta, hoyISO, lunesDe, sumarDias } from '../fechas'

export default function Semana() {
  const hoy = hoyISO()
  const [lunes, setLunes] = useState(lunesDe(hoy))
  const { datos, error, cargando } = useDatos(`/semana?fecha=${lunes}`)
  const esActual = lunes === lunesDe(hoy)

  return (
    <div className="semana">
      <header className="cabecera-pagina">
        <h1 className="titulo-pagina">
          {esActual ? 'Esta semana' : `Semana del ${fechaCorta(lunes)}`}
        </h1>
        <div className="pasos-dia">
          <button type="button" className="boton-icono" onClick={() => setLunes(sumarDias(lunes, -7))} aria-label="Semana anterior">
            <Icono nombre="izq" />
          </button>
          <button type="button" className="boton-icono" disabled={esActual} onClick={() => setLunes(sumarDias(lunes, 7))} aria-label="Semana siguiente">
            <Icono nombre="der" />
          </button>
        </div>
      </header>

      {!datos || datos.desde !== lunes ? (
        <Estado error={error} cargando={cargando} />
      ) : (
        <Contenido datos={datos} hoy={hoy} />
      )}
    </div>
  )
}

function Contenido({ datos, hoy }) {
  const t = datos.totales
  const cifras = [
    ['amarillo', t.temas, t.temas === 1 ? 'tema nuevo' : 'temas nuevos'],
    ['rosa', t.repasos, t.repasos === 1 ? 'repaso' : 'repasos'],
    ['azul', t.tareas, t.tareas === 1 ? 'tarea' : 'tareas'],
  ]

  return (
    <>
      <section className="cifras-semana" aria-label="Resumen">
        {cifras.map(([c, n, nombre]) => (
          <p key={nombre} className="cifra-semana">
            <span className={`subrayado c-${c}`}>{n}</span> {nombre}
          </p>
        ))}
        {t.habitos.map((h) => (
          <p key={h.titulo} className="cifra-semana">
            <span className="subrayado c-azul">{h.dias}</span> de {h.de} días con {h.titulo.toLowerCase()}
          </p>
        ))}
        {t.objetivos.map((o) => (
          <p key={o.titulo} className="cifra-semana">
            <span className="subrayado c-naranja">{o.cantidad}</span> {o.unidad} de {o.titulo.toLowerCase()}
          </p>
        ))}
      </section>

      {datos.destacados.length > 0 && (
        <section aria-labelledby="dest-t" className="destacados">
          <h2 id="dest-t" className="titulo-seccion">Lo importante</h2>
          <ul>
            {datos.destacados.map((d) => (
              <li key={`${d.fecha}-${d.titulo}`}>
                <span className="estrella" aria-hidden="true">★</span>
                <span className="destacado-titulo">{d.titulo}</span>
                <span className="extra">{DIAS[(deISO(d.fecha).getUTCDay() + 6) % 7]}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section aria-labelledby="dias-t">
        <h2 id="dias-t" className="titulo-seccion">Día a día</h2>
        <ol className="dias-semana-lista">
          {datos.dias.map((d) => {
            const futuro = d.fecha > hoy
            const logros = [
              ...d.temas.map((x) => ['amarillo', `Estudiado ${x.titulo}`]),
              ...d.repasos.map((x) => ['rosa', `Repaso ${x.n} de ${x.titulo}`]),
              ...d.habitos.map((x) => ['azul', x.titulo]),
              ...d.progreso.map((x) => ['naranja', `${x.cantidad} ${x.unidad || ''} de ${x.titulo}`]),
              ...d.objetivos_completados.map((x) => ['naranja', `Objetivo cumplido: ${x.titulo}`]),
              ...d.tareas.map((x) => ['azul', x.titulo]),
              ...d.eventos.map((x) => ['violeta', `${x.titulo}${x.importante ? ' ★' : ''}`]),
            ]
            return (
              <li key={d.fecha} className={`dia-semana${d.fecha === hoy ? ' es-hoy' : ''}${futuro ? ' futuro' : ''}`}>
                <h3>
                  {DIAS[(deISO(d.fecha).getUTCDay() + 6) % 7]} <span className="extra">{fechaCorta(d.fecha)}</span>
                </h3>
                {logros.length ? (
                  <ul>
                    {logros.map(([c, texto], i) => (
                      <li key={i}>
                        <span className={`muestra c-${c}`} aria-hidden="true" />
                        {texto}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="vacio">{futuro ? 'Por llegar.' : 'Nada registrado.'}</p>
                )}
              </li>
            )
          })}
        </ol>
      </section>
    </>
  )
}
