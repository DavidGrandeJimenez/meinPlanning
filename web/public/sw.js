// Service worker: permite instalar la web como app y verla sin conexión (solo lectura).
// - Páginas y archivos: se sirven de la red y se guarda copia; sin red, la copia.
// - GET /api/...: red primero; sin conexión con la Pi, la última respuesta guardada,
//   marcada con la cabecera X-Desde-Cache para que la web avise.
// - Cambios (POST, PUT, DELETE): siempre a la red; sin conexión fallan y la web lo dice.
const CACHE = 'mein-planning-v2'

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(['/', '/manifest.webmanifest', '/iconos/icono.svg'])))
  self.skipWaiting()
})

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((claves) => Promise.all(claves.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  )
})

async function redYCopia(peticion, clave = peticion) {
  const cache = await caches.open(CACHE)
  try {
    const respuesta = await fetch(peticion)
    if (respuesta.ok) cache.put(clave, respuesta.clone())
    return respuesta
  } catch (error) {
    const copia = await cache.match(clave)
    if (!copia) throw error
    return copia
  }
}

async function apiConCopia(peticion) {
  const cache = await caches.open(CACHE)
  let fallo = null
  try {
    const respuesta = await fetch(peticion)
    if (respuesta.ok) cache.put(peticion, respuesta.clone())
    // 502 = la función de Pages no llega a la Pi: mejor la copia que un error
    if (respuesta.status !== 502) return respuesta
    fallo = respuesta
  } catch {
    // sin red: se intenta la copia
  }
  const copia = await cache.match(peticion)
  // Sin copia, el error de la función (dice qué falla) es más útil que uno genérico
  if (!copia) return fallo || Response.json({ detail: 'Sin conexión a internet y sin copia guardada de esta pantalla.' }, { status: 503 })
  const cabeceras = new Headers(copia.headers)
  cabeceras.set('X-Desde-Cache', '1')
  return new Response(copia.body, { status: copia.status, headers: cabeceras })
}

self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url)
  if (e.request.method !== 'GET' || url.origin !== self.location.origin) return
  if (url.pathname.startsWith('/api/')) {
    e.respondWith(apiConCopia(e.request))
  } else if (e.request.mode === 'navigate') {
    e.respondWith(redYCopia(e.request, '/'))
  } else {
    e.respondWith(redYCopia(e.request))
  }
})
