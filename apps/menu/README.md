# La Hidrocálida Pozolería — Menú Digital

Menú digital interactivo oficial de **La Hidrocálida Pozolería** (Aguascalientes, México), hospedado en `https://menu.lahidrocalida.com`.

## Stack

- **Framework:** Astro 6 (SSG para SEO y agentes de IA) + Vue 3 (islas interactivas)
- **SEO & Agentes:** HTML pre-renderizado completo, Schema.org `Restaurant` + `Menu` JSON-LD, `sitemap-index.xml`, `/llms.txt` y `/menu.json` generados desde la misma fuente de datos (`src/data/menu.ts`)
- **Estilos:** Tokens CSS fieles a la línea visual V8 Beige (`Anton` + `Montserrat`)
- **Assets:** Fotografías reales optimizadas a WebP en `public/images/menu/`

## Comandos

```bash
# Desde la raíz del monorepo
pnpm --filter lahidrocalida-menu dev      # http://localhost:4322
pnpm --filter lahidrocalida-menu build    # Genera dist/ estático
pnpm --filter lahidrocalida-menu preview  # Previsualiza dist/
```

## Estructura

```text
apps/menu/
├── public/
│   ├── images/menu/   # Fotos WebP optimizadas
│   └── robots.txt
└── src/
    ├── components/    # MenuHero, MenuExperience, PozoleShowcase, MenuCategorySection, DishModal, MenuFooter
    ├── data/menu.ts   # Fuente única de platillos, precios, JSON-LD y llms.txt
    ├── layouts/       # MenuLayout.astro
    ├── pages/         # index.astro, llms.txt.ts, menu.json.ts
    └── styles/        # tokens.css
```
