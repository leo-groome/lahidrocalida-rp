# La Hidrocálida Pozolería — Landing Page

Sitio web y landing page oficial para **La Hidrocálida Pozolería** en Aguascalientes, México. Construido con arquitectura moderna, enfoque en rendimiento, SEO y alta conversión.

---

## 🛠️ Ecosistema Técnico (Stack)

* **Framework:** Astro 4.x (Static Site Generation / SSG)
* **Estilos:** CSS nativo con variables de sistema de diseño (Tokens en `:root`)
* **Animaciones & Interactividad:** Data attributes para scroll reveals, parallax y micro-interacciones
* **Imágenes & Media:** Formato **WebP** optimizado mediante script propio (`optimize_image.py`)
* **Package Manager:** `pnpm`

---

## 📁 Estructura del Proyecto

```text
lahidrocalida-landing/
├── public/
│   └── real-images/
│       ├── Platillos/
│       ├── imagenes-Lugares/
│       │   ├── ImagenCocina.webp  # Foto real de la cocina (Nuestra Historia)
│       │   └── ImagenMesas.webp   # Foto real del comedor (Visítanos)
│       ├── PozoleRojo2.webp
│       └── ...
├── src/
│   ├── components/
│   │   ├── Hero.astro
│   │   ├── Navbar.astro
│   │   ├── SectionHistoria.astro  # Sección "Nuestra Historia" con foto real de la cocina
│   │   ├── SectionPlatillos.astro # Menú y platillos
│   │   ├── SectionReviews.astro   # Muro de reseñas reales de Google
│   │   └── SectionUbicacion.astro # Información de contacto, horario, foto del comedor y mapa
│   ├── layouts/
│   │   └── BaseLayout.astro
│   └── pages/
│       └── index.astro
├── optimize_image.py              # Script en Python (Pillow) para recortar, comprimir y generar WebP
├── astro.config.mjs
└── package.json
```

---

## ⚡ Optimización de Imágenes (`optimize_image.py`)

El proyecto cuenta con una herramienta en Python para optimizar fotografías del restaurante a WebP antes de subirlas al sitio:

```bash
# Ejemplo: Optimizar foto para sección con aspecto 16:9
python3 optimize_image.py --input public/real-images/imagenes-Lugares/mi-foto.jpg --output public/real-images/imagenes-Lugares/mi-foto.webp --aspect 16:9 --width 1000 --quality 85
```

---

## 🚀 Comandos de Desarrollo

```bash
# Instalar dependencias
pnpm install

# Servidor de desarrollo
pnpm dev

# Compilar para producción
pnpm build

# Previsualizar build de producción
pnpm preview
```

---

## 🌐 Despliegue

Gestionado automáticamente mediante CI/CD al hacer push a la rama `main` en GitHub.