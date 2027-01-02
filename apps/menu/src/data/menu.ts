export interface DishImage {
  src: string;
  alt: string;
  caption?: string;
  /** True for transparent cutout PNG/WebP items (tamal, refrescos, pay de limón) */
  cutout?: boolean;
}

export interface PriceRow {
  label: string;
  sublabel?: string;
  price?: number;
  /** Used for 2-column matrices like 1 pieza vs Orden (3) */
  priceSingle?: number | null;
  priceOrder?: number | null;
  badge?: string;
  image?: DishImage;
}

export interface MenuCardGroup {
  id: string;
  name: string;
  subtitle?: string;
  description?: string;
  badge?: string;
  badgeTone?: 'gold' | 'green' | 'red' | 'navy';
  images: DishImage[];
  /** 'list' = simple name/price rows; 'dual' = 1 pieza vs Orden (3); 'drinks-grid' = visual product strip + prices; 'extras-grid' = 2-col compact extras */
  layout: 'list' | 'dual' | 'drinks-grid' | 'extras-grid';
  dualHeaders?: [string, string];
  items: PriceRow[];
  includesNote?: string;
  footnote?: string;
}

export interface PozoleFlavor {
  id: 'verde' | 'blanco' | 'rojo';
  name: string;
  shortName: string;
  accent: string;
  badge?: string;
  description: string;
  image: DishImage;
}

export interface PozolePriceRow {
  size: 'Infantil' | 'Regular' | 'Grande';
  puerco: number;
  pollo: number;
}

export interface MenuSectionData {
  id: string;
  number: number;
  title: string;
  shortTitle: string;
  subtitle?: string;
  legalNote?: string;
  groups: MenuCardGroup[];
}

export const RESTAURANT_INFO = {
  name: 'La Hidrocálida Pozolería',
  slogan: 'El verdadero amor sabe a pozole',
  menuUrl: 'https://menu.lahidrocalida.com',
  landingUrl: 'https://lahidrocalida.com',
  hoursDisplay: 'Martes a domingo · 2:00 pm – 11:00 pm',
  hoursShort: 'Mar–Dom · 2:00 pm – 11:00 pm',
  closedDay: 'Lunes cerrado',
  opens: '14:00',
  closes: '23:00',
  phoneDisplay: '449-979-7976',
  phoneE164: '+524499797976',
  whatsappUrl: 'https://wa.me/524499797976',
  uberEatsUrl:
    'https://www.ubereats.com/mx/store/la-hidrocalida-pozoleria/hLgLN0ETUVK5xojJ6Qo8iw',
  mapsUrl: 'https://maps.app.goo.gl/jad9Vj8nURR46d3j6',
  instagramUrl: 'https://www.instagram.com/la_hidrocalida_pozoleria/',
  facebookUrl:
    'https://www.facebook.com/p/La-Hidroc%C3%A1lida-pozoleria-61574562187467/',
  address: {
    street: 'Prol. Gral. Ignacio Zaragoza 501, Valle de las Trojes',
    city: 'Aguascalientes',
    region: 'Aguascalientes',
    postalCode: '20908',
    country: 'MX',
    full: 'Prol. Gral. Ignacio Zaragoza 501, Valle de las Trojes, 20908 Aguascalientes, Ags., México',
  },
  currency: 'MXN',
} as const;

export const POZOLE_DATA = {
  id: 'pozoles',
  number: 1,
  title: 'Pozoles',
  shortTitle: 'Pozoles',
  subtitle: 'Verde · Blanco · Rojo',
  priceNote: 'Mismo precio en los tres sabores',
  includesNote:
    'Incluyen lechuga, orégano, limones, rábanos, cebolla, 3 tostadas y salsas.',
  flavors: [
    {
      id: 'verde',
      name: 'Pozole Verde',
      shortName: 'Verde',
      accent: '#2F6B12',
      badge: 'Favorito de la casa',
      description: 'Caldo de tomatillo y chile poblano, el favorito de la casa.',
      image: {
        src: '/images/menu/pozole-verde.webp',
        alt: 'Pozole Verde con maíz cacahuazintle y carne',
        caption: 'Pozole Verde · Caldo de tomatillo y chile poblano',
      },
    },
    {
      id: 'blanco',
      name: 'Pozole Blanco',
      shortName: 'Blanco',
      accent: '#1A2578',
      description:
        'Caldo claro de maíz cacahuazintle; se sazona en la mesa.',
      image: {
        src: '/images/menu/pozole-blanco.webp',
        alt: 'Pozole Blanco tradicional con maíz cacahuazintle',
        caption: 'Pozole Blanco · Caldo claro tradicional',
      },
    },
    {
      id: 'rojo',
      name: 'Pozole Rojo',
      shortName: 'Rojo',
      accent: '#C0392B',
      description:
        'Caldo de chile guajillo y ancho, con cuerpo y picor suave.',
      image: {
        src: '/images/menu/pozole-rojo.webp',
        alt: 'Pozole Rojo de chile guajillo y ancho',
        caption: 'Pozole Rojo · Chile guajillo y ancho',
      },
    },
  ] satisfies PozoleFlavor[],
  prices: [
    { size: 'Infantil', puerco: 88, pollo: 98 },
    { size: 'Regular', puerco: 108, pollo: 129 },
    { size: 'Grande', puerco: 134, pollo: 149 },
  ] satisfies PozolePriceRow[],
};

export const MENU_SECTIONS: MenuSectionData[] = [
  {
    id: 'enchiladas-flautas',
    number: 2,
    title: 'Enchiladas y Flautas',
    shortTitle: 'Enchiladas y Flautas',
    groups: [
      {
        id: 'enchiladas-rojas',
        name: 'Enchiladas Rojas',
        subtitle: 'Orden de 4',
        layout: 'list',
        images: [
          {
            src: '/images/menu/enchiladas.webp',
            alt: 'Orden de 4 Enchiladas Rojas con queso, crema, lechuga y cueritos',
            caption: 'Enchiladas Rojas · Orden de 4 con queso, crema, lechuga y cueritos',
          },
        ],
        items: [
          { label: 'Cebolla', price: 77 },
          { label: 'Queso', price: 82 },
          { label: 'Queso con cebolla', price: 88 },
          { label: 'Puerco', price: 93 },
          { label: 'Pollo', price: 103 },
          { label: '½ Orden (2 enchiladas)', price: 57, badge: 'Media orden' },
        ],
        includesNote: 'Elige tu relleno. Incluyen queso, crema, lechuga y cueritos.',
      },
      {
        id: 'flautas',
        name: 'Flautas',
        subtitle: 'Orden de 5',
        layout: 'list',
        images: [
          {
            src: '/images/menu/flautas.webp',
            alt: 'Orden de 5 Flautas doradas con crema, queso y zanahorias curtidas',
            caption: 'Flautas · Orden de 5, puerco o pollo',
          },
        ],
        items: [
          { label: 'Puerco', price: 82 },
          { label: 'Pollo', price: 103 },
          { label: '½ Orden (3 flautas)', price: 57, badge: 'Media orden' },
        ],
        includesNote:
          'Incluyen queso, crema, lechuga, zanahorias curtidas y salsa de jitomate.',
      },
    ],
  },
  {
    id: 'sopes-tacos',
    number: 3,
    title: 'Sopes y Tacos',
    shortTitle: 'Sopes y Tacos',
    groups: [
      {
        id: 'sopes',
        name: 'Sopes',
        subtitle: '1 pieza o Orden (3)',
        layout: 'dual',
        dualHeaders: ['1 pieza', 'Orden (3)'],
        images: [
          {
            src: '/images/menu/sopes.webp',
            alt: 'Sopes artesanales con frijoles refritos, queso, crema y lechuga',
            caption: 'Sopes · Sobre cama de frijoles refritos',
          },
        ],
        items: [
          { label: 'Sencillo', priceSingle: 36, priceOrder: 103 },
          { label: 'Puerco', priceSingle: 44, priceOrder: 113 },
          { label: 'Pollo', priceSingle: 52, priceOrder: 118 },
          { label: 'Chicharrón', priceSingle: 52, priceOrder: 118 },
          {
            label: 'Campechanos',
            sublabel: 'Uno de puerco, uno de pollo y uno de chicharrón',
            priceSingle: null,
            priceOrder: 118,
            badge: 'Surtido',
          },
        ],
        includesNote:
          'Incluyen cama de frijoles refritos, zanahoria curtida, queso, crema, lechuga y salsa de jitomate.',
      },
      {
        id: 'tacos-papa',
        name: 'Tacos de Papa',
        subtitle: 'Orden de 6 taquitos',
        layout: 'list',
        images: [
          {
            src: '/images/menu/tacos-papa.webp',
            alt: 'Tacos dorados de papa con crema, lechuga y zanahoria curtida',
            caption: 'Tacos de Papa · Orden de 6 taquitos crujientes',
          },
        ],
        items: [
          { label: 'Orden de tacos de papa', sublabel: '6 taquitos', price: 72 },
          { label: '½ Orden de tacos de papa', price: 46, badge: 'Media orden' },
          {
            label: 'Orden Mixta',
            sublabel: '3 tacos de papa y 2 flautas',
            price: 82,
            badge: 'Combinada',
          },
        ],
        includesNote:
          'Incluyen queso, zanahoria curtida, crema, lechuga y salsa de jitomate.',
      },
    ],
  },
  {
    id: 'tostadas-tamales-extras',
    number: 4,
    title: 'Tostadas, Tamales y Extras',
    shortTitle: 'Tostadas y Extras',
    groups: [
      {
        id: 'tostadas',
        name: 'Tostadas Preparadas',
        subtitle: '1 pieza o Orden (3)',
        layout: 'dual',
        dualHeaders: ['1 pieza', 'Orden (3)'],
        images: [
          {
            src: '/images/menu/tostadas-1.webp',
            alt: 'Tostadas preparadas con frijoles, crema, queso y lechuga',
            caption: 'Tostadas preparadas · Vista frontal',
          },
          {
            src: '/images/menu/tostadas-2.webp',
            alt: 'Tostadas preparadas, otro ángulo con guarniciones',
            caption: 'Tostadas preparadas · Segundo ángulo',
          },
        ],
        items: [
          { label: 'Sencilla', priceSingle: 31, priceOrder: 72 },
          { label: 'De Cueritos', priceSingle: 36, priceOrder: 93 },
          { label: 'De Puerco', priceSingle: 36, priceOrder: 93 },
          { label: 'De Pollo', priceSingle: 46, priceOrder: 103 },
          { label: 'De Trompa', priceSingle: 46, priceOrder: 103 },
          { label: 'Con ¼ de Pata Curtida', priceSingle: 46, priceOrder: null },
        ],
        includesNote:
          'Incluyen frijoles refritos, zanahoria curtida, queso, crema, lechuga y salsa de jitomate.',
      },
      {
        id: 'tamales',
        name: 'Tamales',
        badge: 'Solo fines de semana',
        badgeTone: 'gold',
        layout: 'list',
        images: [
          {
            src: '/images/menu/tamal.webp',
            alt: 'Tamal tradicional en hoja de maíz',
            caption: 'Tamales verdes y rojos · Disponibles solo fines de semana',
            cutout: true,
          },
        ],
        items: [
          { label: 'Tamal Verde', price: 30 },
          { label: 'Tamal Rojo', price: 30 },
        ],
        includesNote: 'Disponibles únicamente los fines de semana.',
      },
      {
        id: 'extras',
        name: 'Extras',
        subtitle: 'Complementa tu platillo',
        layout: 'extras-grid',
        images: [],
        items: [
          { label: 'Puerco', price: 29 },
          { label: 'Tostadas (4 pz)', price: 12 },
          { label: 'Pollo', price: 34 },
          { label: 'Crema', price: 18 },
          { label: 'Cueritos', price: 34 },
          { label: 'Chiles Jalapeño', price: 24 },
          { label: '¼ Pata Curtida', price: 41 },
          { label: 'Queso Sierra', price: 34 },
          { label: 'Zanahoria Curtida', price: 34 },
          { label: 'Desechables*', price: 6 },
        ],
        footnote: '*Aplica para platillos y bebidas para llevar.',
      },
    ],
  },
  {
    id: 'aguas-refrescos-postres',
    number: 5,
    title: 'Aguas, Refrescos y Postres',
    shortTitle: 'Bebidas y Postres',
    groups: [
      {
        id: 'aguas-frescas',
        name: 'Aguas Frescas',
        subtitle: 'Preparadas a diario',
        layout: 'list',
        images: [
          {
            src: '/images/menu/agua-horchata.webp',
            alt: 'Vaso de agua fresca de horchata',
            caption: 'Agua fresca de Horchata',
          },
          {
            src: '/images/menu/agua-jamaica.webp',
            alt: 'Vaso de agua fresca de jamaica',
            caption: 'Agua fresca de Jamaica',
          },
        ],
        items: [
          { label: 'Horchata', price: 29 },
          { label: 'Jamaica', price: 29 },
          { label: 'Jarra de sabor', price: 103, badge: 'Para compartir' },
        ],
      },
      {
        id: 'refrescos',
        name: 'Refrescos y Agua',
        layout: 'drinks-grid',
        images: [
          {
            src: '/images/menu/coca-regular.webp',
            alt: 'Coca Cola Regular',
            caption: 'Coca Cola Regular',
            cutout: true,
          },
          {
            src: '/images/menu/coca-zero.webp',
            alt: 'Coca Cola Zero',
            caption: 'Coca Cola Zero',
            cutout: true,
          },
          {
            src: '/images/menu/sprite.webp',
            alt: 'Sprite',
            caption: 'Sprite',
            cutout: true,
          },
          {
            src: '/images/menu/agua-mineral.webp',
            alt: 'Agua Mineral Ciel',
            caption: 'Agua Mineral',
            cutout: true,
          },
        ],
        items: [
          {
            label: 'Coca Cola Regular',
            price: 33,
            image: {
              src: '/images/menu/coca-regular.webp',
              alt: 'Coca Cola Regular',
              cutout: true,
            },
          },
          {
            label: 'Coca Cola Zero',
            price: 33,
            image: {
              src: '/images/menu/coca-zero.webp',
              alt: 'Coca Cola Zero',
              cutout: true,
            },
          },
          {
            label: 'Sprite',
            price: 33,
            image: {
              src: '/images/menu/sprite.webp',
              alt: 'Sprite',
              cutout: true,
            },
          },
          {
            label: 'Agua Mineral',
            price: 33,
            image: {
              src: '/images/menu/agua-mineral.webp',
              alt: 'Agua Mineral',
              cutout: true,
            },
          },
          { label: 'Agua natural', price: 26 },
        ],
      },
      {
        id: 'postres',
        name: 'Postres',
        layout: 'list',
        images: [
          {
            src: '/images/menu/pay-limon.webp',
            alt: 'Rebanada de Pay de Limón bañado en chocolate Hershey',
            caption: 'Pay de Limón bañado en chocolate Hershey',
            cutout: true,
          },
        ],
        items: [{ label: 'Pay de Limón', price: 33 }],
        includesNote: 'El pay de limón va bañado en chocolate Hershey.',
      },
    ],
  },
  {
    id: 'cervezas-vinos-clericot',
    number: 6,
    title: 'Cervezas, Vasos, Vinos y Clericot',
    shortTitle: 'Cervezas y Bar',
    legalNote:
      'Bebidas con alcohol solo para mayores de 18 años. Se solicita identificación oficial. Consumo responsable.',
    groups: [
      {
        id: 'cervezas',
        name: 'Cervezas',
        badge: '+18',
        badgeTone: 'navy',
        layout: 'drinks-grid',
        images: [
          {
            src: '/images/menu/cerveza-victoria.webp',
            alt: 'Cerveza Victoria oscura',
            caption: 'Victoria (oscura)',
          },
          {
            src: '/images/menu/cerveza-corona.webp',
            alt: 'Cerveza Corona clara',
            caption: 'Corona (clara)',
          },
          {
            src: '/images/menu/cerveza-modelo-0.webp',
            alt: 'Cerveza Modelo Clara 0% sin alcohol',
            caption: 'Modelo Clara 0% · Sin alcohol',
          },
        ],
        items: [
          {
            label: 'Victoria (oscura)',
            price: 43,
            image: { src: '/images/menu/cerveza-victoria.webp', alt: 'Cerveza Victoria oscura' },
          },
          {
            label: 'Corona (clara)',
            price: 43,
            image: { src: '/images/menu/cerveza-corona.webp', alt: 'Cerveza Corona clara' },
          },
          {
            label: 'Modelo Clara 0%',
            price: 46,
            badge: 'Sin alcohol',
            image: { src: '/images/menu/cerveza-modelo-0.webp', alt: 'Cerveza Modelo Clara 0%' },
          },
        ],
      },
      {
        id: 'vasos-preparados',
        name: 'Vasos Preparados',
        subtitle: 'Con la cerveza de tu elección',
        layout: 'list',
        images: [
          {
            src: '/images/menu/michelada.webp',
            alt: 'Vaso preparado tipo michelada escarchado',
            caption: 'Vasos preparados · Chelada, Michelada o Gringa',
          },
        ],
        items: [
          { label: 'Chelada', price: 42 },
          { label: 'Michelada', price: 40 },
          { label: 'Gringa', price: 45 },
        ],
      },
      {
        id: 'vinos',
        name: 'Vinos',
        subtitle: 'Rosado · Blanco · Tinto',
        layout: 'list',
        images: [],
        items: [{ label: 'Rosado · Blanco · Tinto (botella)', price: 280 }],
      },
      {
        id: 'clericot',
        name: 'Clericot',
        subtitle: 'Copa o Jarra (2 lts)',
        layout: 'list',
        images: [
          {
            src: '/images/menu/clericot-jarra.webp',
            alt: 'Jarra de Clericot de 2 litros con fruta de temporada',
            caption: 'Jarra de Clericot (2 lts)',
          },
          {
            src: '/images/menu/clericot-copa.webp',
            alt: 'Copa de Clericot con fruta fresca y nuez',
            caption: 'Copa de Clericot',
          },
        ],
        items: [
          { label: 'Copa', price: 80 },
          { label: 'Jarra (2 lts)', price: 225, badge: 'Para compartir' },
        ],
        includesNote: 'Vino tinto con fruta picada de temporada y nuez.',
      },
    ],
  },
];

export const ALL_NAV_SECTIONS = [
  { id: POZOLE_DATA.id, number: POZOLE_DATA.number, label: POZOLE_DATA.shortTitle },
  ...MENU_SECTIONS.map((s) => ({
    id: s.id,
    number: s.number,
    label: s.shortTitle,
  })),
];

export function formatMxn(price: number): string {
  return `$${price}`;
}

/**
 * Generates Schema.org Restaurant + Menu JSON-LD so Google Search, Google Maps
 * and AI assistants can read every item, variant and price in MXN.
 */
export function buildMenuJsonLd() {
  const pozoleSection = {
    '@type': 'MenuSection',
    name: POZOLE_DATA.title,
    description: `${POZOLE_DATA.subtitle}. ${POZOLE_DATA.priceNote}. ${POZOLE_DATA.includesNote}`,
    hasMenuItem: POZOLE_DATA.flavors.map((flavor) => ({
      '@type': 'MenuItem',
      name: flavor.name,
      description: `${flavor.description} ${POZOLE_DATA.includesNote}`,
      image: `${RESTAURANT_INFO.menuUrl}${flavor.image.src}`,
      offers: POZOLE_DATA.prices.flatMap((row) => [
        {
          '@type': 'Offer',
          name: `${flavor.name} ${row.size} de Puerco`,
          price: row.puerco,
          priceCurrency: RESTAURANT_INFO.currency,
        },
        {
          '@type': 'Offer',
          name: `${flavor.name} ${row.size} de Pollo`,
          price: row.pollo,
          priceCurrency: RESTAURANT_INFO.currency,
        },
      ]),
    })),
  };

  const otherSections = MENU_SECTIONS.map((section) => ({
    '@type': 'MenuSection',
    name: section.title,
    hasMenuSection: section.groups.map((group) => ({
      '@type': 'MenuSection',
      name: group.name,
      description: [group.subtitle, group.includesNote, group.footnote]
        .filter(Boolean)
        .join(' '),
      hasMenuItem: group.items.map((item) => {
        const offers = [];
        if (typeof item.price === 'number') {
          offers.push({
            '@type': 'Offer',
            price: item.price,
            priceCurrency: RESTAURANT_INFO.currency,
          });
        } else {
          if (typeof item.priceSingle === 'number') {
            offers.push({
              '@type': 'Offer',
              name: `${item.label} (${group.dualHeaders?.[0] ?? '1 pieza'})`,
              price: item.priceSingle,
              priceCurrency: RESTAURANT_INFO.currency,
            });
          }
          if (typeof item.priceOrder === 'number') {
            offers.push({
              '@type': 'Offer',
              name: `${item.label} (${group.dualHeaders?.[1] ?? 'Orden'})`,
              price: item.priceOrder,
              priceCurrency: RESTAURANT_INFO.currency,
            });
          }
        }

        const imgSrc = item.image?.src ?? group.images[0]?.src;
        return {
          '@type': 'MenuItem',
          name:
            group.layout === 'extras-grid'
              ? `Extra: ${item.label}`
              : `${group.name} — ${item.label}`,
          ...(item.sublabel ? { description: item.sublabel } : {}),
          ...(imgSrc ? { image: `${RESTAURANT_INFO.menuUrl}${imgSrc}` } : {}),
          offers: offers.length === 1 ? offers[0] : offers,
        };
      }),
    })),
  }));

  return {
    '@context': 'https://schema.org',
    '@type': 'Restaurant',
    name: RESTAURANT_INFO.name,
    slogan: RESTAURANT_INFO.slogan,
    url: RESTAURANT_INFO.landingUrl,
    telephone: RESTAURANT_INFO.phoneE164,
    priceRange: '$$',
    servesCuisine: ['Mexicana', 'Pozole', 'Antojitos mexicanos'],
    address: {
      '@type': 'PostalAddress',
      streetAddress: RESTAURANT_INFO.address.street,
      addressLocality: RESTAURANT_INFO.address.city,
      addressRegion: RESTAURANT_INFO.address.region,
      postalCode: RESTAURANT_INFO.address.postalCode,
      addressCountry: RESTAURANT_INFO.address.country,
    },
    openingHoursSpecification: [
      {
        '@type': 'OpeningHoursSpecification',
        dayOfWeek: [
          'Tuesday',
          'Wednesday',
          'Thursday',
          'Friday',
          'Saturday',
          'Sunday',
        ],
        opens: RESTAURANT_INFO.opens,
        closes: RESTAURANT_INFO.closes,
      },
    ],
    hasMenu: {
      '@type': 'Menu',
      name: `Menú Oficial — ${RESTAURANT_INFO.name}`,
      url: RESTAURANT_INFO.menuUrl,
      inLanguage: 'es-MX',
      hasMenuSection: [pozoleSection, ...otherSections],
    },
  };
}

/**
 * Generates clean Markdown for /llms.txt so AI agents can read the complete menu
 * in a single lightweight request.
 */
export function buildLlmsTxt(): string {
  const lines: string[] = [
    `# ${RESTAURANT_INFO.name} — Menú Digital Oficial`,
    '',
    `> ${RESTAURANT_INFO.slogan}`,
    '',
    `- **Menú web:** ${RESTAURANT_INFO.menuUrl}`,
    `- **Sitio oficial:** ${RESTAURANT_INFO.landingUrl}`,
    `- **Horario:** ${RESTAURANT_INFO.hoursDisplay} (${RESTAURANT_INFO.closedDay})`,
    `- **WhatsApp / Teléfono:** ${RESTAURANT_INFO.phoneDisplay} (${RESTAURANT_INFO.whatsappUrl})`,
    `- **Dirección:** ${RESTAURANT_INFO.address.full}`,
    `- **Uber Eats:** ${RESTAURANT_INFO.uberEatsUrl}`,
    `- **Moneda:** Pesos mexicanos (MXN)`,
    `- **Feed JSON:** ${RESTAURANT_INFO.menuUrl}/menu.json`,
    '',
    `## 1. ${POZOLE_DATA.title} (${POZOLE_DATA.subtitle})`,
    '',
    POZOLE_DATA.priceNote + '.',
    '',
    ...POZOLE_DATA.flavors.map((f) => `- **${f.name}:** ${f.description}`),
    '',
    '| Tamaño | Puerco | Pollo |',
    '| --- | --- | --- |',
    ...POZOLE_DATA.prices.map(
      (r) => `| ${r.size} | $${r.puerco} MXN | $${r.pollo} MXN |`,
    ),
    '',
    `_${POZOLE_DATA.includesNote}_`,
    '',
  ];

  for (const section of MENU_SECTIONS) {
    lines.push(`## ${section.number}. ${section.title}`, '');
    for (const group of section.groups) {
      const heading = [group.name, group.subtitle, group.badge]
        .filter(Boolean)
        .join(' · ');
      lines.push(`### ${heading}`, '');
      for (const item of group.items) {
        if (typeof item.price === 'number') {
          const extra = item.sublabel ? ` (${item.sublabel})` : '';
          lines.push(`- ${item.label}${extra}: $${item.price} MXN`);
        } else {
          const [h1, h2] = group.dualHeaders ?? ['1 pieza', 'Orden (3)'];
          const p1 =
            typeof item.priceSingle === 'number' ? `$${item.priceSingle} MXN` : '—';
          const p2 =
            typeof item.priceOrder === 'number' ? `$${item.priceOrder} MXN` : '—';
          const extra = item.sublabel ? ` (${item.sublabel})` : '';
          lines.push(`- ${item.label}${extra}: ${h1} ${p1} | ${h2} ${p2}`);
        }
      }
      if (group.includesNote) lines.push('', `_${group.includesNote}_`);
      if (group.footnote) lines.push('', `_${group.footnote}_`);
      lines.push('');
    }
    if (section.legalNote) {
      lines.push(`> ${section.legalNote}`, '');
    }
  }

  return lines.join('\n');
}
