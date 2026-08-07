# Guía de Lanzamiento SEO: La Hidrocálida Pozolería

Este documento contiene los pasos exactos que el administrador de la cuenta de Google (dueño del perfil del negocio) debe seguir para asegurar que la página web aparezca correctamente en Google y en Google Maps.

---

## 1. Conectar la Página a Google Maps (Google Business Profile)
*Esto hará que aparezca el botón de "Sitio Web" en tu ficha de Google Maps.*

**Tiempo estimado:** 2 minutos.
**Requisito:** Iniciar sesión en Google con el correo que administra el perfil del restaurante.

1. Ve a **Google.com** e inicia sesión con el correo administrador.
2. Escribe en el buscador: `La Hidrocálida Pozolería`. 
3. Te aparecerá un panel de administración exclusivo para ti (solo los dueños lo ven). Haz clic en el botón que dice **"Editar perfil"** (o *Edit Profile*).
4. Desplázate hacia abajo hasta la sección de **Contacto** y busca el campo **Sitio web** (o *Website*).
5. Haz clic en el ícono del lápiz para editar y pega exactamente este enlace: 
   `https://lahidrocalida.com`
6. Haz clic en **Guardar**.
*(Nota: Google puede tardar desde unos minutos hasta un par de horas en reflejar el botón público).*

---

## 2. Indexar la Página en Google (Google Search Console)
*Esto obliga a Google a escanear tu página de inmediato para que salga en los resultados normales de búsqueda, sin tener que esperar semanas.*

**Tiempo estimado:** 10 minutos.
**Requisito:** Acceso al proveedor donde compraste el dominio (ej. GoDaddy, Namecheap, Hostinger) para verificar la propiedad.

1. Entra a **[Google Search Console](https://search.google.com/search-console/about)** y dale clic a "Comenzar ahora".
2. Inicia sesión con la misma cuenta de Google del restaurante.
3. Te aparecerá una pantalla pidiéndote seleccionar el tipo de propiedad. Elige la caja de la **Izquierda (Dominio)**.
4. Escribe `lahidrocalida.com` y dale a Continuar.
5. **Verificación:** Google te dará un código que dice "TXT record" (Registro TXT). Cópialo.
6. Ve a la página donde compraste tu dominio (o a Vercel, si los DNS están apuntados allá), entra a la configuración de DNS, y agrega un nuevo registro de tipo `TXT` pegando el código de Google.
7. Regresa a Google Search Console y presiona **Verificar**.
8. Una vez dentro de tu panel de control, mira el menú lateral izquierdo y haz clic en **Sitemaps**.
9. En la caja que dice "Añadir un nuevo sitemap", pega esto:
   `https://lahidrocalida.com/sitemap-index.xml`
10. Haz clic en **Enviar**.

---

## 3. Google Analytics y Meta Pixel (Para Desarrollador / Agencia)
*Este paso requiere editar el código de la página.*

Una vez que se creen las propiedades en [Google Analytics](https://analytics.google.com/) y Facebook Business Manager, se obtendrán dos códigos (IDs):
- **ID de Medición GA4:** (Formato: `G-XXXXXXXXXX`)
- **ID de Pixel de Meta:** (Formato: numérico `1234567890`)

Estos IDs deberán proporcionarse al equipo de desarrollo para que se inyecten directamente en el código fuente de la página y comiencen a rastrear las visitas.
