// Cloudflare Pages Function: reenvía /api/* a la API de la Raspberry Pi por el túnel.
// El navegador solo habla con el dominio de la web; las claves se quedan aquí.
// Variables del proyecto de Pages:
//   API_ORIGIN              https://api.tudominio.com
//   API_KEY                 la misma que en el .env de la Pi
//   CF_ACCESS_CLIENT_ID     service token de Cloudflare Access
//   CF_ACCESS_CLIENT_SECRET
//   DOMINIO_WEB             planning.tudominio.com (el único protegido con Access)
export async function onRequest({ request, env }) {
  const url = new URL(request.url)

  // La web también se publica en <proyecto>.pages.dev, que no pasa por Access.
  // Solo se reenvía a la Pi lo que llega por el dominio protegido.
  if (!env.DOMINIO_WEB || url.hostname !== env.DOMINIO_WEB) {
    return Response.json({ detail: 'Abre la web desde su dominio.' }, { status: 403 })
  }

  const destino = new URL(url.pathname + url.search, env.API_ORIGIN)

  const cabeceras = new Headers()
  for (const nombre of ['content-type', 'accept']) {
    const valor = request.headers.get(nombre)
    if (valor) cabeceras.set(nombre, valor)
  }
  cabeceras.set('X-Api-Key', env.API_KEY || '')
  if (env.CF_ACCESS_CLIENT_ID) {
    cabeceras.set('CF-Access-Client-Id', env.CF_ACCESS_CLIENT_ID)
    cabeceras.set('CF-Access-Client-Secret', env.CF_ACCESS_CLIENT_SECRET)
  }

  const conCuerpo = !['GET', 'HEAD'].includes(request.method)
  try {
    const respuesta = await fetch(destino, {
      method: request.method,
      headers: cabeceras,
      body: conCuerpo ? await request.arrayBuffer() : undefined,
      redirect: 'manual',
    })
    // Si Access rechaza el token responde con una redirección a su login: mejor un error claro
    if (respuesta.status >= 300 && respuesta.status < 400) {
      return Response.json(
        { detail: 'Cloudflare Access ha rechazado la petición. Revisa el service token en Pages.' },
        { status: 502 },
      )
    }
    const salida = new Response(respuesta.body, respuesta)
    salida.headers.set('Cache-Control', 'no-store')
    return salida
  } catch {
    return Response.json(
      { detail: 'La Raspberry Pi no responde. Comprueba que está encendida y que el túnel está activo.' },
      { status: 502 },
    )
  }
}
