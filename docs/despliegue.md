# Publicar la web y conectarla con la Raspberry Pi

Sin dominio propio: la web va en la dirección gratuita de Cloudflare Pages y la API de la Pi se publica con
Tailscale Funnel.

```
Móvil ──► mein-planning.pages.dev        (Cloudflare Pages: la web)
            │  Cloudflare Access: solo entra tu email
            │
            └─ /api/...  la función de Pages comprueba tu sesión de Access
                         y reenvía a la Pi añadiendo la API_KEY
                                   │
                                   ▼
               https://raspberry.tailXXXX.ts.net   (Tailscale Funnel, HTTPS)
                                   │
                                   ▼
               Raspberry Pi 127.0.0.1:8000  (API; sin API_KEY correcta no responde)
```

¿Por qué no Cloudflare Tunnel? Un túnel con dirección fija necesita un dominio propio en Cloudflare. Sin
dominio, Tailscale Funnel da una dirección HTTPS fija gratis y tampoco hay que abrir puertos del router.

---

## 0. Qué vas a apuntar por el camino

| Valor | De dónde sale | Dónde va |
|---|---|---|
| `API_KEY` | La generas tú (paso 1) | `.env` de la Pi **y** secreto de Pages |
| `API_ORIGIN` | Dirección de Tailscale Funnel (paso 2) | Variable de Pages |
| `DOMINIO_WEB` | `mein-planning.pages.dev` (la que te dé Pages, paso 4) | Variable de Pages |
| `ACCESS_TEAM` | `<tu-equipo>.cloudflareaccess.com` (paso 3) | Variable de Pages |
| `ACCESS_AUD` | *Application Audience (AUD) Tag* (paso 5) | Variable de Pages |
| `WEB_URL` | `https://mein-planning.pages.dev` | `.env` de la Pi |
| `BOT_TOKEN`, `ADMIN_CHAT_ID` | BotFather / tu ID de Telegram | `.env` de la Pi |

---

## 1. La API_KEY (en la Pi)

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
nano ~/projects/mein-planning/.env        # API_KEY=<lo que ha salido>
sudo systemctl restart mein-planning-api
```

Sin `API_KEY` la API no responde (devuelve "Falta API_KEY"). Es a propósito, porque va a estar en internet.

## 2. Publicar la API con Tailscale Funnel (en la Pi)

1. Crea una cuenta gratuita en <https://login.tailscale.com>. Puedes entrar con Google o GitHub.
2. Instala Tailscale en la Pi y conéctala a tu cuenta:
   ```bash
   curl -fsSL https://tailscale.com/install.sh | sh
   sudo tailscale up
   ```
   Imprime un enlace: ábrelo en el navegador del PC y autoriza la Pi.
3. Publica la API:
   ```bash
   sudo tailscale funnel --bg 8000
   ```
   La primera vez te dirá que Funnel no está activado y te dará un enlace: ábrelo y acepta (activa HTTPS y
   Funnel en tu cuenta). Vuelve a ejecutar el comando. Esta vez responde algo así:
   ```
   Available on the internet:
   https://raspberry.tail1234.ts.net/
   |-- / proxy http://127.0.0.1:8000
   ```
   Esa dirección, **sin la barra final**, es tu `API_ORIGIN`. El nombre de la máquina sale del *hostname* de la
   Pi. `--bg` deja la configuración guardada y vuelve sola al reiniciar la Pi.
4. Comprueba desde el PC o con los datos del móvil:
   ```bash
   curl https://raspberry.tail1234.ts.net/api/salud
   # {"ok":true,"hoy":"..."}
   curl https://raspberry.tail1234.ts.net/api/hoy
   # {"detail":"Clave de API incorrecta"}: bien, sin la clave no se ve nada
   ```

Para ver o quitar la publicación: `tailscale funnel status`, `sudo tailscale funnel --bg 8000 off`.

## 3. Activar Zero Trust en Cloudflare (una vez por cuenta)

Zero Trust es donde está Access, el login por email.

1. En <https://dash.cloudflare.com> (la misma cuenta que `mein-deutsch-lernen`), menú lateral **Zero Trust**.
2. Elige un *team name*, por ejemplo `david-planning`. Tu `ACCESS_TEAM` será entonces
   `david-planning.cloudflareaccess.com`. Si ya tenías Zero Trust, el nombre está en **Settings → Custom Pages**
   (*Team domain*).
3. Plan **Free**. Puede pedirte una tarjeta aunque el coste sea 0 €.
4. **Settings → Authentication → Login methods**: comprueba que está **One-time PIN**, el código por email.

## 4. Crear el proyecto de Pages

1. **Workers & Pages → Create**. Si te ofrece crear un *Worker*, busca la pestaña **Pages** o el enlace
   *Looking to deploy Pages?* y elige **Connect to Git**.
2. Selecciona el repositorio **meinPlanning** (autoriza GitHub si te lo pide).
3. Configuración:
   - Project name: `mein-planning`. Si el nombre está cogido, Cloudflare añade un sufijo; usa la dirección que te dé.
   - Production branch: `main`
   - Framework preset: **None**
   - Build command: `npm run build`
   - Build output directory: `dist`
   - **Root directory (advanced)**: `web`
4. Variables para **Production** (ahora o luego en **Settings → Variables and Secrets**):

   | Nombre | Tipo | Valor |
   |---|---|---|
   | `API_ORIGIN` | Text | `https://raspberry.tail1234.ts.net` |
   | `DOMINIO_WEB` | Text | `mein-planning.pages.dev` |
   | `ACCESS_TEAM` | Text | `david-planning.cloudflareaccess.com` |
   | `API_KEY` | **Secret** | la del paso 1 |

   `ACCESS_AUD` se añade en el paso 5, cuando exista la aplicación de Access.
5. **Save and Deploy**.

## 5. Cerrar la web con Access (solo tu email)

1. **Zero Trust → Access → Applications → Add an application → Self-hosted**.
2. Nombre: `Mein Planning`. **Session duration: 1 month**, para que no te pida el código cada día.
3. *Public hostname* (o *Application domain*): escribe `mein-planning.pages.dev` entero en el campo de dominio,
   con el subdominio vacío.
   > Si no te deja usar `pages.dev`: en el proyecto de Pages ve a **Settings → General → Access policy →
   > Enable access policy**. Eso crea una aplicación de Access para las vistas previas; ábrela en
   > **Access → Applications → Edit** y añade el hostname `mein-planning.pages.dev`.
4. Policy:
   - Policy name: `Yo`
   - **Action: Allow**
   - Include → Selector **Emails** → tu email.
5. Login methods: **One-time PIN**. Guarda.
6. Abre la aplicación recién creada y copia el **Application Audience (AUD) Tag** (en *Overview* o
   *Basic information*). Es una cadena larga de letras y números.
7. En Pages: **Settings → Variables and Secrets → Add** → `ACCESS_AUD` (Text) con ese valor.
8. **Deployments → ⋯ (último despliegue) → Retry deployment**: las variables solo se aplican al volver a desplegar.

**Comprobación importante:** abre `https://mein-planning.pages.dev` en una ventana de incógnito. Debe salir la
pantalla de Cloudflare pidiendo tu email. Pon el código que te llega y debes ver la web con tus datos.

Si en incógnito entras **sin** que te pida el email, Access no está cubriendo la dirección. Aun así no se ven
datos: la función rechaza las peticiones sin sesión de Access y la web muestra "Sesión no válida". Revisa el
paso 5.3.

## 6. Terminar en la Pi

```bash
nano ~/projects/mein-planning/.env      # WEB_URL=https://mein-planning.pages.dev
sudo systemctl restart mein-planning-bot
```

## 7. Instalar en Android

Abre `https://mein-planning.pages.dev` en Chrome, entra con el código y elige **⋮ → Instalar aplicación**
(o *Añadir a pantalla de inicio*).

Si no aparece *Instalar aplicación*, es que Chrome no puede leer el manifiesto a través de Access. Crea otra
aplicación de Access solo para el nombre y los iconos de la app, donde no hay datos:

1. **Access → Applications → Add an application → Self-hosted**, nombre `Mein Planning (iconos)`.
2. Dos hostnames: `mein-planning.pages.dev` con path `manifest.webmanifest`, y `mein-planning.pages.dev` con path `iconos`.
3. Policy con **Action: Bypass** e Include **Everyone**.

Access aplica la aplicación con la ruta más concreta, así que el resto de la web sigue pidiendo tu email.

---

## Si algo falla

| Mensaje en la web | Causa probable |
|---|---|
| "La Raspberry Pi no responde" | Pi apagada, `mein-planning-api` parado (`systemctl status mein-planning-api`) o Funnel desactivado (`tailscale funnel status`). |
| "Clave de API incorrecta" | `API_KEY` distinta en Pages y en el `.env` de la Pi, o no reiniciaste la API tras cambiarla. |
| "Falta API_KEY en el .env de la Raspberry Pi" | Eso mismo: pon `API_KEY` y reinicia la API. |
| "Sesión no válida" | Ha caducado la sesión de Access (recarga y vuelve a poner el código), o `ACCESS_TEAM`/`ACCESS_AUD` mal copiados en Pages, o no redesplegaste después de añadirlos. |
| "Abre la web desde su dirección principal" | Estás en una vista previa (`<algo>.mein-planning.pages.dev`), o `DOMINIO_WEB` no coincide con la dirección real. |
| Cambié una variable de Pages y no hace nada | Hay que volver a desplegar (paso 5.8). |

## Si más adelante compras un dominio

Se puede cambiar Funnel por Cloudflare Tunnel y poner Access también delante de la API. La web no cambia: solo
`API_ORIGIN` y `DOMINIO_WEB`.
