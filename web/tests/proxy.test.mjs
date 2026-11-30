// Pruebas de la función de Pages que reenvía /api a la Pi. Ejecutar: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { onRequest } from '../functions/api/[[path]].js'

const EQUIPO = 'mi-equipo.cloudflareaccess.com'
const AUD = 'aud-de-prueba'
const ENV = {
  API_ORIGIN: 'https://raspberry.tail1234.ts.net',
  API_KEY: 'clave-secreta',
  DOMINIO_WEB: 'mein-planning.pages.dev',
  ACCESS_TEAM: EQUIPO,
  ACCESS_AUD: AUD,
}

const { publicKey, privateKey } = await crypto.subtle.generateKey(
  { name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' },
  true, ['sign', 'verify'],
)
const jwkPublica = { ...(await crypto.subtle.exportKey('jwk', publicKey)), kid: 'clave-1', alg: 'RS256' }
const b64url = (bytes) => Buffer.from(bytes).toString('base64url')

async function token(datos = {}, kid = 'clave-1', clave = privateKey) {
  const cab = b64url(JSON.stringify({ alg: 'RS256', kid, typ: 'JWT' }))
  const cuerpo = b64url(JSON.stringify({
    aud: [AUD], iss: `https://${EQUIPO}`, exp: Math.floor(Date.now() / 1000) + 3600, email: 'yo@ejemplo.com', ...datos,
  }))
  const firma = await crypto.subtle.sign('RSASSA-PKCS1-v1_5', clave, new TextEncoder().encode(`${cab}.${cuerpo}`))
  return `${cab}.${cuerpo}.${b64url(firma)}`
}

let llamadasPi = []
globalThis.fetch = async (destino, init) => {
  const url = String(destino)
  if (url === `https://${EQUIPO}/cdn-cgi/access/certs`) return Response.json({ keys: [jwkPublica] })
  llamadasPi.push({ url, init })
  return Response.json({ ok: true })
}

async function pedir(cabeceras = {}, host = 'mein-planning.pages.dev') {
  llamadasPi = []
  const request = new Request(`https://${host}/api/hoy?fecha=2026-12-01`, { headers: cabeceras })
  return onRequest({ request, env: ENV })
}

test('con token válido reenvía a la Pi con la clave', async () => {
  const r = await pedir({ 'Cf-Access-Jwt-Assertion': await token() })
  assert.equal(r.status, 200)
  assert.equal(llamadasPi.length, 1)
  assert.equal(llamadasPi[0].url, 'https://raspberry.tail1234.ts.net/api/hoy?fecha=2026-12-01')
  assert.equal(llamadasPi[0].init.headers.get('X-Api-Key'), 'clave-secreta')
})

test('sin token no llega a la Pi', async () => {
  const r = await pedir()
  assert.equal(r.status, 401)
  assert.equal(llamadasPi.length, 0)
})

test('token caducado, de otra aplicación, de otro emisor o mal firmado: rechazado', async () => {
  const otraClave = (await crypto.subtle.generateKey(
    { name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' },
    true, ['sign', 'verify'],
  )).privateKey
  const malos = [
    await token({ exp: Math.floor(Date.now() / 1000) - 10 }),
    await token({ aud: ['otra-app'] }),
    await token({ iss: 'https://otro.cloudflareaccess.com' }),
    await token({}, 'clave-1', otraClave),
    await token({}, 'clave-desconocida'),
    'basura',
  ]
  for (const t of malos) {
    const r = await pedir({ 'Cf-Access-Jwt-Assertion': t })
    assert.equal(r.status, 401, t.slice(0, 20))
  }
  assert.equal(llamadasPi.length, 0)
})

test('desde una vista previa de Pages no se reenvía nada', async () => {
  const r = await pedir({ 'Cf-Access-Jwt-Assertion': await token() }, 'abc123.mein-planning.pages.dev')
  assert.equal(r.status, 403)
  assert.equal(llamadasPi.length, 0)
})

test('variables con https:// o barra final también valen', async () => {
  llamadasPi = []
  const env = { ...ENV, ACCESS_TEAM: `https://${EQUIPO}/`, DOMINIO_WEB: 'https://mein-planning.pages.dev/', API_ORIGIN: ENV.API_ORIGIN + '/' }
  const request = new Request('https://mein-planning.pages.dev/api/hoy', { headers: { 'Cf-Access-Jwt-Assertion': await token() } })
  const r = await onRequest({ request, env })
  assert.equal(r.status, 200)
  assert.equal(llamadasPi[0].url, 'https://raspberry.tail1234.ts.net/api/hoy')
})

test('si falta una variable lo dice', async () => {
  const request = new Request('https://mein-planning.pages.dev/api/hoy')
  const r = await onRequest({ request, env: { ...ENV, ACCESS_AUD: '' } })
  assert.equal(r.status, 500)
  assert.match((await r.json()).detail, /ACCESS_AUD/)
})
