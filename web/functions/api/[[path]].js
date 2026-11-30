// Cloudflare Pages Function: reenvía /api/* a la API de la Raspberry Pi (publicada con Tailscale Funnel).
// El navegador solo habla con la web; la clave de la API se queda aquí.
//
// Antes de reenviar comprueba el token que Cloudflare Access añade a cada petición de alguien que ha
// entrado con su email (cabecera Cf-Access-Jwt-Assertion): firma, audiencia, emisor y caducidad.
// Así, aunque Access estuviera mal configurado, nadie sin login llega a tus datos.
//
// Variables del proyecto de Pages:
//   API_ORIGIN    https://raspberry.tailXXXX.ts.net   (dirección de Tailscale Funnel)
//   API_KEY       la misma que en el .env de la Pi     (secreto)
//   DOMINIO_WEB   mein-planning.pages.dev
//   ACCESS_TEAM   tu-equipo.cloudflareaccess.com
//   ACCESS_AUD    "Application Audience (AUD) Tag" de la aplicación de Access de la web

const DECODIFICADOR = new TextDecoder()
let certificados = { claves: null, hasta: 0 }

function base64url(texto) {
  const b64 = texto.replace(/-/g, '+').replace(/_/g, '/')
  const relleno = b64.length % 4 ? '='.repeat(4 - (b64.length % 4)) : ''
  return Uint8Array.from(atob(b64 + relleno), (c) => c.charCodeAt(0))
}

async function clavesAccess(equipo, recargar = false) {
  if (!recargar && certificados.claves && Date.now() < certificados.hasta) return certificados.claves
  const respuesta = await fetch(`https://${equipo}/cdn-cgi/access/certs`)
  const { keys } = await respuesta.json()
  certificados = { claves: keys, hasta: Date.now() + 60 * 60 * 1000 }
  return keys
}

/** true si la petición trae un token de Access válido para esta aplicación. */
export async function accesoValido(request, env) {
  const token = request.headers.get('Cf-Access-Jwt-Assertion')
  if (!token || !env.ACCESS_TEAM || !env.ACCESS_AUD) return false
  const partes = token.split('.')
  if (partes.length !== 3) return false
  const [cabecera64, datos64, firma64] = partes

  let cabecera
  let datos
  try {
    cabecera = JSON.parse(DECODIFICADOR.decode(base64url(cabecera64)))
    datos = JSON.parse(DECODIFICADOR.decode(base64url(datos64)))
  } catch {
    return false
  }
  if (cabecera.alg !== 'RS256') return false
  const ahora = Date.now() / 1000
  if (!datos.exp || datos.exp < ahora) return false
  if (datos.nbf && datos.nbf > ahora + 60) return false
  if (datos.iss !== `https://${env.ACCESS_TEAM}`) return false
  const audiencias = Array.isArray(datos.aud) ? datos.aud : [datos.aud]
  if (!audiencias.includes(env.ACCESS_AUD)) return false

  let jwk = (await clavesAccess(env.ACCESS_TEAM)).find((k) => k.kid === cabecera.kid)
  if (!jwk) jwk = (await clavesAccess(env.ACCESS_TEAM, true)).find((k) => k.kid === cabecera.kid) // rotación de claves
  if (!jwk) return false
  const clave = await crypto.subtle.importKey(
    'jwk', jwk, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify'],
  )
  return crypto.subtle.verify(
    'RSASSA-PKCS1-v1_5', clave, base64url(firma64), new TextEncoder().encode(`${cabecera64}.${datos64}`),
  )
}

const error = (estado, detalle) => Response.json({ detail: detalle }, { status: estado })

/** Quita https:// y barras finales que se cuelan al copiar las variables. */
function limpiarEnv(env) {
  const host = (v) => (v || '').trim().replace(/^https?:\/\//, '').replace(/\/+$/, '')
  return {
    ...env,
    ACCESS_TEAM: host(env.ACCESS_TEAM),
    ACCESS_AUD: (env.ACCESS_AUD || '').trim(),
    DOMINIO_WEB: host(env.DOMINIO_WEB),
    API_ORIGIN: (env.API_ORIGIN || '').trim().replace(/\/+$/, ''),
    API_KEY: (env.API_KEY || '').trim(),
  }
}

export async function onRequest(contexto) {
  try {
    return await reenviar({ ...contexto, env: limpiarEnv(contexto.env) })
  } catch (e) {
    return error(500, `Error en la función de Pages: ${e?.message || e}`)
  }
}

async function reenviar({ request, env }) {
  const url = new URL(request.url)
  const faltan = ['API_ORIGIN', 'API_KEY', 'DOMINIO_WEB', 'ACCESS_TEAM', 'ACCESS_AUD'].filter((n) => !env[n])
  if (faltan.length) return error(500, `Faltan variables en Cloudflare Pages: ${faltan.join(', ')}. Añádelas y vuelve a desplegar.`)
  if (!/^https:\/\/[^/]+$/.test(env.API_ORIGIN)) {
    return error(500, `API_ORIGIN debe ser como https://raspberry.tailXXXX.ts.net (ahora vale "${env.API_ORIGIN}").`)
  }

  // Las vistas previas (<hash>.mein-planning.pages.dev) no reenvían nada a la Pi
  if (!env.DOMINIO_WEB || url.hostname !== env.DOMINIO_WEB) {
    return Response.json({ detail: 'Abre la web desde su dirección principal.' }, { status: 403 })
  }
  let valido
  try {
    valido = await accesoValido(request, env)
  } catch (e) {
    return error(500, `No se han podido leer las claves de Access de ${env.ACCESS_TEAM}. Revisa ACCESS_TEAM (debe ser tu-equipo.cloudflareaccess.com). ${e?.message || ''}`)
  }
  if (!valido) {
    return Response.json({ detail: 'Sesión no válida. Recarga la página y vuelve a entrar con tu email.' }, { status: 401 })
  }

  const destino = new URL(url.pathname + url.search, env.API_ORIGIN)
  const cabeceras = new Headers()
  for (const nombre of ['content-type', 'accept']) {
    const valor = request.headers.get(nombre)
    if (valor) cabeceras.set(nombre, valor)
  }
  cabeceras.set('X-Api-Key', env.API_KEY || '')

  const conCuerpo = !['GET', 'HEAD'].includes(request.method)
  try {
    const respuesta = await fetch(destino, {
      method: request.method,
      headers: cabeceras,
      body: conCuerpo ? await request.arrayBuffer() : undefined,
      redirect: 'manual',
    })
    if (respuesta.status >= 500 && !(respuesta.headers.get('content-type') || '').includes('json')) {
      return error(502, `La API de la Raspberry Pi ha fallado (error ${respuesta.status}). Mira el registro en la Pi: journalctl -u mein-planning-api -n 50`)
    }
    const salida = new Response(respuesta.body, respuesta)
    salida.headers.set('Cache-Control', 'no-store')
    return salida
  } catch {
    return Response.json(
      { detail: 'La Raspberry Pi no responde. Comprueba que está encendida y que Tailscale está activo.' },
      { status: 502 },
    )
  }
}
