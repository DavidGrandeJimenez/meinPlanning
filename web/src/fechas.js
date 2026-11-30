export const ZONA = 'Europe/Madrid'

export const DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']
export const DIAS_CORTOS = ['L', 'M', 'X', 'J', 'V', 'S', 'D']
export const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto',
  'septiembre', 'octubre', 'noviembre', 'diciembre']

export function hoyISO() {
  return new Intl.DateTimeFormat('en-CA', { timeZone: ZONA }).format(new Date())
}

export function ahoraMin() {
  const t = new Intl.DateTimeFormat('en-GB', {
    timeZone: ZONA, hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
  }).format(new Date())
  const [h, m] = t.split(':').map(Number)
  return h * 60 + m
}

export function deISO(s) {
  const [a, m, d] = s.split('-').map(Number)
  return new Date(Date.UTC(a, m - 1, d))
}

export function aISO(fecha) {
  return fecha.toISOString().slice(0, 10)
}

export function sumarDias(s, n) {
  const f = deISO(s)
  f.setUTCDate(f.getUTCDate() + n)
  return aISO(f)
}

export function diasEntre(desde, hasta) {
  return Math.round((deISO(hasta) - deISO(desde)) / 86400000)
}

/** 0 = lunes ... 6 = domingo */
export function diaSemana(s) {
  return (deISO(s).getUTCDay() + 6) % 7
}

export function lunesDe(s) {
  return sumarDias(s, -diaSemana(s))
}

export function fechaLarga(s) {
  const f = deISO(s)
  return `${DIAS[diaSemana(s)]} ${f.getUTCDate()} de ${MESES[f.getUTCMonth()]}`
}

export function fechaCorta(s) {
  const f = deISO(s)
  return `${f.getUTCDate()} ${MESES[f.getUTCMonth()].slice(0, 3)}`
}

export function fechaRelativa(s, hoy = hoyISO()) {
  const d = diasEntre(hoy, s)
  if (d === 0) return 'hoy'
  if (d === 1) return 'mañana'
  if (d === -1) return 'ayer'
  if (d > 1 && d < 7) return `el ${DIAS[diaSemana(s)]}`
  return `el ${fechaCorta(s)}`
}

export function nDias(n) {
  return `${n} ${n === 1 ? 'día' : 'días'}`
}

export function duracion(min) {
  if (min < 60) return `${min} min`
  const h = Math.floor(min / 60)
  const m = min % 60
  return m ? `${h} h ${m} min` : `${h} h`
}
