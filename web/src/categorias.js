import { duracion, nDias } from './fechas'

// Cada tipo de actividad tiene su fosforito. La paleta está validada para daltonismo
// (claro y oscuro) en el orden amarillo, rosa, azul, naranja, violeta, verde.
export const TIPOS = {
  tema: { nombre: 'Tema nuevo', color: 'amarillo' },
  repaso: { nombre: 'Repaso', color: 'rosa' },
  tarea: { nombre: 'Tarea', color: 'azul' },
  habito: { nombre: 'Cada día', color: 'azul' },
  objetivo: { nombre: 'Objetivo', color: 'naranja' },
  evento: { nombre: 'Evento', color: 'violeta' },
  ocio: { nombre: 'Ocio', color: 'verde' },
  comida: { nombre: 'Comida', color: 'neutro' },
  fijo: { nombre: 'Bloque fijo', color: 'neutro' },
  dormir: { nombre: 'Dormir', color: 'dormir' },
}

// Leyenda: un nombre por color
export const LEYENDA = [
  { color: 'amarillo', nombre: 'Tema nuevo' },
  { color: 'rosa', nombre: 'Repasos' },
  { color: 'azul', nombre: 'Tareas y física' },
  { color: 'naranja', nombre: 'Objetivos' },
  { color: 'violeta', nombre: 'Eventos' },
  { color: 'verde', nombre: 'Ocio' },
  { color: 'neutro', nombre: 'Comidas' },
  { color: 'dormir', nombre: 'Dormir' },
]

export function colorDe(tipo) {
  return (TIPOS[tipo] || TIPOS.fijo).color
}

export const CATEGORIAS = ['oposiciones', 'uni', 'física', 'alicia', 'amigos', 'familia', 'salud', 'casa', 'personal']

/** Texto secundario de un elemento del día, y un aviso aparte si va con retraso. */
export function detalleItem(item) {
  switch (item.tipo) {
    case 'repaso':
      return {
        texto: `Repaso ${item.n}, bloque ${item.bloque} tema ${item.numero}`,
        aviso: item.retraso > 0 ? `${nDias(item.retraso)} de retraso` : null,
      }
    case 'tema':
      return { texto: `Tema nuevo, bloque ${item.bloque} tema ${item.numero}`, aviso: null }
    case 'objetivo': {
      const c = item.cuota
      return {
        texto: `Objetivo: ${c.hecho_dia} de ${c.cuota} ${item.unidad} hoy, quedan ${c.restante_total} en ${nDias(c.dias_restantes)}`,
        aviso: c.dias_restantes <= 3 ? 'Entrega cerca' : null,
      }
    }
    case 'habito':
      return { texto: `Cada día, ${duracion(item.duracion_min)}`, aviso: null }
    default: {
      const partes = (item.detalle || '').split(' · ').filter((p) => !p.startsWith('pospuesta'))
      return {
        texto: ['Tarea', ...partes].join(', '),
        aviso: item.veces_pospuesta ? `Pospuesta ${nDias(item.veces_pospuesta)}` : null,
      }
    }
  }
}
