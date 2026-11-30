# Configurar Cloudflare paso a paso

Cómo queda todo al terminar:

```
Móvil ──► planning.<dominio>  (Pages: la web)          ── protegido con Access: tu email
              │
              └─ /api/...  la función de Pages reenvía ──► api.<dominio>  (túnel a la Pi)
                           añadiendo las claves             ── protegido con Access: solo el service token
                                                                └─► Raspberry Pi 127.0.0.1:8000 (API)
```

En los ejemplos, el dominio es `midominio.com`; cámbialo por el tuyo.

---

## 0. Qué vas a apuntar por el camino

Guárdalo en un gestor de contraseñas a medida que lo generes. Al final, cada valor va en uno de estos dos sitios:

| Valor | De dónde sale | Dónde va |
|---|---|---|
| `API_KEY` | Lo generas tú (paso 1) | `.env` de la Pi **y** secreto de Pages |
| `CF_ACCESS_CLIENT_ID` | Service token de Access (paso 4) | Secreto de Pages |
| `CF_ACCESS_CLIENT_SECRET` | Service token de Access (paso 4); **solo se muestra una vez** | Secreto de Pages |
| `API_ORIGIN` | `https://api.midominio.com` | Variable de Pages |
| `DOMINIO_WEB` | `planning.midominio.com` | Variable de Pages |
| `WEB_URL` | `https://planning.midominio.com` | `.env` de la Pi |
| `BOT_TOKEN`, `ADMIN_CHAT_ID` | BotFather / tu ID de Telegram | `.env` de la Pi |

---

## 1. Generar la API_KEY (en la Pi)

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Pon el resultado en `API_KEY=` del `.env` de la Pi y reinicia la API (`sudo systemctl restart mein-planning-api`).
Si la API está instalada antes de tener la clave, hasta ese momento acepta peticiones sin ella; como solo escucha
en `127.0.0.1`, nadie de fuera llega mientras no exista el túnel.

## 2. Comprar el dominio

1. Entra en <https://dash.cloudflare.com> con la cuenta de siempre (la de `mein-deutsch-lernen`).
2. Menú lateral **Domain Registration → Register Domains**.
3. Busca el nombre, elige la extensión y paga. Cloudflare cobra el precio de coste, sin margen (un `.com` ronda
   los 10 $ al año). Activa la renovación automática.
4. El dominio aparece solo en **Websites** (Cloudflare ya gestiona sus DNS). Espera a que el estado sea **Active**.
   Suele tardar unos minutos.

> Si lo compras en otro registrador: **Websites → Add a domain**, plan **Free**, y cambia en ese registrador
> los *nameservers* por los dos que te indique Cloudflare. Puede tardar hasta 24 h en activarse.

## 3. Activar Zero Trust (una vez por cuenta)

Zero Trust es donde están el túnel y Access.

1. Menú lateral **Zero Trust**.
2. Elige un *team name*, por ejemplo `david-planning`. Será la página de login: `david-planning.cloudflareaccess.com`.
3. Elige el plan **Free** (hasta 50 usuarios). Puede pedirte una tarjeta aunque el coste sea 0 €.
4. En **Settings → Authentication → Login methods** comprueba que está **One-time PIN**. Es el método que
   te manda un código al email para entrar.

## 4. Crear el service token (la llave que usará la web para hablar con la API)

1. **Zero Trust → Access → Service credentials → Service Tokens → Create Service Token**.
   En algunas versiones del panel está en **Access → Service Auth**.
2. Nombre: `mein-planning-pages`. Duración: **Non-expiring**.
3. Copia **Client ID** y **Client Secret** ahora mismo. El *secret* no se vuelve a mostrar; si lo pierdes, crea
   otro token.

## 5. Crear el túnel (Pi ↔ Cloudflare)

1. En la Pi, mira la arquitectura: `uname -m`. Si sale `aarch64`, la versión es **arm64**; si sale `armv7l`, es
   **arm (32 bits)**.
2. **Zero Trust → Networks → Tunnels → Create a tunnel → Cloudflared**.
3. Nombre: `raspberry`.
4. En *Install and run a connector* elige **Debian** y la arquitectura del punto 1. Copia el comando que
   aparece y ejecútalo en la Pi. Es parecido a esto, pero con tu token:
   ```bash
   curl -L --output cloudflared.deb https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64.deb
   sudo dpkg -i cloudflared.deb
   sudo cloudflared service install eyJhIjoi...   # token largo, único para tu túnel
   ```
   Así queda instalado como servicio y arranca solo al encender la Pi.
5. En el panel, el conector debe salir **Connected** (o el estado del túnel, **Healthy**). Pulsa **Next**.
6. Añade el nombre público. El apartado se llama *Public Hostname* o *Published application routes*, según la
   versión del panel:
   - Subdomain: `api`
   - Domain: `midominio.com`
   - Path: vacío
   - Service: Type **HTTP**, URL `127.0.0.1:8000`
7. Guarda. Cloudflare crea el DNS `api.midominio.com` automáticamente.

Comprueba desde el PC (todavía sin Access):
```bash
curl https://api.midominio.com/api/salud
# {"ok":true,"hoy":"..."}
```

## 6. Cerrar la API con Access (solo el service token puede entrar)

Hazlo justo después del túnel.

1. **Zero Trust → Access → Applications → Add an application → Self-hosted**.
2. Nombre: `Mein Planning API`. Session duration: la que venga por defecto.
3. Public hostname: subdomain `api`, domain `midominio.com`, path vacío.
4. **Policies → Add a policy** (o *Create new policy*):
   - Policy name: `Solo la web`
   - **Action: Service Auth**. Es importante: con *Allow* te pediría el login por email y la web no podría llamar.
   - Include → Selector **Service Token** → Value `mein-planning-pages`.
5. En *Login methods* no hace falta marcar nada. Guarda.

Comprueba desde el PC:
```bash
curl -i https://api.midominio.com/api/salud
# Ahora responde 302/403: Access lo bloquea. Bien.

curl https://api.midominio.com/api/salud \
  -H "CF-Access-Client-Id: <CLIENT_ID>" \
  -H "CF-Access-Client-Secret: <CLIENT_SECRET>"
# {"ok":true,...}: con el token entra.
```

## 7. Publicar la web en Pages

1. **Workers & Pages → Create**. Si te ofrece crear un *Worker*, busca la pestaña **Pages** o el enlace
   *Looking to deploy Pages?* y elige **Connect to Git**.
2. Autoriza GitHub si te lo pide y selecciona el repositorio **meinPlanning**.
3. *Set up builds and deployments*:
   - Project name: `mein-planning`. Será también `mein-planning.pages.dev`.
   - Production branch: `main`
   - Framework preset: **None**
   - Build command: `npm run build`
   - Build output directory: `dist`
   - **Root directory (advanced)**: `web`
4. En el mismo formulario (o luego en **Settings → Variables and Secrets**), añade para **Production**:

   | Nombre | Tipo | Valor |
   |---|---|---|
   | `API_ORIGIN` | Text | `https://api.midominio.com` |
   | `DOMINIO_WEB` | Text | `planning.midominio.com` |
   | `API_KEY` | **Secret** | la del paso 1 |
   | `CF_ACCESS_CLIENT_ID` | **Secret** | la del paso 4 |
   | `CF_ACCESS_CLIENT_SECRET` | **Secret** | la del paso 4 |

5. **Save and Deploy**. La versión de Node la fija `web/.node-version`.
6. Si añades o cambias variables después del primer despliegue, entra en **Deployments → ⋯ → Retry deployment**.
   Las variables solo se aplican en un despliegue nuevo.

## 8. Dominio propio para la web

1. En el proyecto de Pages: **Custom domains → Set up a custom domain**.
2. Escribe `planning.midominio.com` → **Activate domain**. Como el dominio está en la misma cuenta, el DNS se
   crea solo. Tarda unos minutos en pasar a **Active**.

## 9. Cerrar la web con Access (solo tu email)

1. **Zero Trust → Access → Applications → Add an application → Self-hosted**.
2. Nombre: `Mein Planning`. **Session duration: 1 month**, para que no te pida el código cada día.
3. Public hostname: subdomain `planning`, domain `midominio.com`.
   - Añade un segundo hostname (*Add public hostname*): `mein-planning.pages.dev`. Así también queda cerrada la
     dirección de Pages. Si el panel no te deja, no pasa nada: la función de la web ya se niega a reenviar a la Pi
     lo que no llegue por `planning.midominio.com` (variable `DOMINIO_WEB`).
4. Policy:
   - Policy name: `Yo`
   - **Action: Allow**
   - Include → Selector **Emails** → tu email.
5. Login methods: **One-time PIN**. Guarda.

Comprueba: abre `https://planning.midominio.com`. Debe salir la pantalla de Cloudflare pidiendo tu email; te
llega un código, lo pones y entras en la web con tus datos.

## 10. Terminar en la Pi

```bash
nano ~/projects/mein-planning/.env      # WEB_URL=https://planning.midominio.com
sudo systemctl restart mein-planning-bot
```

## 11. Instalar en Android

Abre `https://planning.midominio.com` en Chrome, entra con el código y elige **⋮ → Instalar aplicación**
(o *Añadir a pantalla de inicio*).

Si no aparece *Instalar aplicación*, es que Chrome no puede leer el manifiesto a través de Access. Para
arreglarlo, crea otra aplicación de Access solo para el nombre y los iconos de la app (no hay datos ahí):

1. **Access → Applications → Add an application → Self-hosted**, nombre `Mein Planning (iconos)`.
2. Dos public hostnames: `planning.midominio.com` con path `manifest.webmanifest`, y `planning.midominio.com`
   con path `iconos`.
3. Policy con **Action: Bypass** e Include **Everyone**.

Access aplica la aplicación con la ruta más concreta, así que el resto de la web sigue pidiendo tu email.

---

## Si algo falla

| Síntoma | Causa probable |
|---|---|
| La web dice "La Raspberry Pi no responde" | Pi apagada, servicio `mein-planning-api` parado (`systemctl status mein-planning-api`) o túnel caído (`systemctl status cloudflared`). |
| "Cloudflare Access ha rechazado la petición" | `CF_ACCESS_CLIENT_ID` o `CF_ACCESS_CLIENT_SECRET` mal copiados en Pages, o la política de la API no es *Service Auth* con ese token. |
| "Clave de API incorrecta" | `API_KEY` distinta en Pages y en el `.env` de la Pi (o no reiniciaste la API tras cambiarla). |
| "Abre la web desde su dominio" | Estás en `mein-planning.pages.dev` o falta `DOMINIO_WEB` en Pages. |
| Cambié una variable de Pages y no hace nada | Hay que volver a desplegar (paso 7.6). |
| La app sale con la banda amarilla "Sin conexión" aunque haya internet | Ha caducado la sesión de Access: recarga la página y vuelve a poner el código. |
