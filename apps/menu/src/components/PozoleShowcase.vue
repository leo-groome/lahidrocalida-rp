<script setup lang="ts">
import { computed, ref } from 'vue';
import { formatMxn, POZOLE_DATA, type PozoleFlavor } from '../data/menu';
import type { ModalPayload } from './DishModal.vue';

const props = defineProps<{
  searchQuery?: string;
}>();

const emit = defineEmits<{
  (e: 'open-modal', payload: ModalPayload): void;
}>();

const activeFlavorId = ref<PozoleFlavor['id']>('verde');
const selectedProtein = ref<'all' | 'puerco' | 'pollo'>('all');

const activeFlavor = computed(
  () =>
    POZOLE_DATA.flavors.find((f) => f.id === activeFlavorId.value) ??
    POZOLE_DATA.flavors[0],
);

const matchesSearch = computed(() => {
  const q = (props.searchQuery ?? '').trim().toLowerCase();
  if (!q) return true;
  const hay = [
    POZOLE_DATA.title,
    POZOLE_DATA.subtitle,
    POZOLE_DATA.includesNote,
    'puerco pollo infantil regular grande',
    ...POZOLE_DATA.flavors.map((f) => `${f.name} ${f.description}`),
  ]
    .join(' ')
    .toLowerCase();
  return hay.includes(q);
});

function openPozoleModal(flavorIndex?: number) {
  const idx =
    typeof flavorIndex === 'number'
      ? flavorIndex
      : POZOLE_DATA.flavors.findIndex((f) => f.id === activeFlavorId.value);
  const flavor = POZOLE_DATA.flavors[idx] ?? activeFlavor.value;

  emit('open-modal', {
    sectionLabel: `${POZOLE_DATA.number} · ${POZOLE_DATA.title}`,
    title: flavor.name,
    subtitle: POZOLE_DATA.subtitle,
    description: flavor.description,
    badge: flavor.badge,
    accent: flavor.accent,
    images: POZOLE_DATA.flavors.map((f) => f.image),
    initialImageIndex: Math.max(0, idx),
    includesNote: POZOLE_DATA.includesNote,
    pozoleMatrix: {
      priceNote: POZOLE_DATA.priceNote,
      rows: POZOLE_DATA.prices,
    },
  });
}
</script>

<template>
  <section
    v-show="matchesSearch"
    :id="POZOLE_DATA.id"
    class="menu-section"
    aria-labelledby="heading-pozoles"
  >
    <div class="section-banner">
      <div class="section-banner__num" aria-hidden="true">{{ POZOLE_DATA.number }}</div>
      <div class="section-banner__bar">
        <h2 id="heading-pozoles" class="section-banner__title">{{ POZOLE_DATA.title }}</h2>
        <span class="section-banner__sub">{{ POZOLE_DATA.subtitle }}</span>
      </div>
    </div>

    <div class="pozole-layout">
      <!-- Featured interactive flavor showcase -->
      <article class="pozole-hero">
        <div class="flavor-tabs" role="tablist" aria-label="Sabores de pozole">
          <button
            v-for="flavor in POZOLE_DATA.flavors"
            :key="flavor.id"
            type="button"
            role="tab"
            :aria-selected="activeFlavorId === flavor.id"
            class="flavor-tab"
            :class="{ 'flavor-tab--active': activeFlavorId === flavor.id }"
            :style="{ '--flavor-accent': flavor.accent }"
            @click="activeFlavorId = flavor.id"
          >
            <span class="flavor-tab__dot" aria-hidden="true"></span>
            <span>{{ flavor.shortName }}</span>
            <span v-if="flavor.badge" class="flavor-tab__star" title="Favorito de la casa">★</span>
          </button>
        </div>

        <div class="pozole-stage">
          <button
            type="button"
            class="pozole-photo-btn"
            :aria-label="`Agrandar foto de ${activeFlavor.name}`"
            @click="openPozoleModal()"
          >
            <img
              :src="activeFlavor.image.src"
              :alt="activeFlavor.image.alt"
              width="600"
              height="600"
              class="pozole-photo"
              loading="eager"
            />
            <span class="zoom-chip">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.3-4.3" />
                <path d="M11 8v6M8 11h6" />
              </svg>
              Agrandar foto
            </span>
          </button>

          <div class="pozole-info">
            <span
              v-if="activeFlavor.badge"
              class="pozole-badge"
              :style="{ background: activeFlavor.accent }"
            >
              ★ {{ activeFlavor.badge }}
            </span>
            <h3
              class="pozole-info__name"
              :style="{ color: activeFlavor.accent }"
            >
              {{ activeFlavor.name }}
            </h3>
            <p class="pozole-info__desc">{{ activeFlavor.description }}</p>

            <button
              type="button"
              class="detail-link"
              @click="openPozoleModal()"
            >
              Ver galería de los 3 sabores →
            </button>
          </div>
        </div>

        <!-- Always-rendered 3-flavor comparison strip (interactive + full SEO HTML) -->
        <div class="flavor-mini-grid">
          <button
            v-for="(flavor, idx) in POZOLE_DATA.flavors"
            :key="flavor.id"
            type="button"
            class="flavor-mini"
            :class="{ 'flavor-mini--active': activeFlavorId === flavor.id }"
            :style="{ '--flavor-accent': flavor.accent }"
            @click="activeFlavorId = flavor.id"
          >
            <img
              :src="flavor.image.src"
              :alt="flavor.image.alt"
              width="72"
              height="72"
              class="flavor-mini__img"
              loading="lazy"
            />
            <div class="flavor-mini__text">
              <strong class="flavor-mini__name">{{ flavor.shortName }}</strong>
              <span class="flavor-mini__desc">{{ flavor.description }}</span>
            </div>
            <span
              class="flavor-mini__zoom"
              title="Ver foto en grande"
              @click.stop="openPozoleModal(idx)"
            >
              +
            </span>
          </button>
        </div>
      </article>

      <!-- Price matrix card -->
      <aside class="pozole-pricing">
        <div class="pricing-header">
          <div>
            <h3 class="pricing-title">Precios</h3>
            <p class="pricing-note">{{ POZOLE_DATA.priceNote }}</p>
          </div>

          <div class="protein-switch" role="group" aria-label="Resaltar proteína">
            <button
              type="button"
              class="protein-pill"
              :class="{ 'protein-pill--active': selectedProtein === 'all' }"
              @click="selectedProtein = 'all'"
            >
              Todos
            </button>
            <button
              type="button"
              class="protein-pill"
              :class="{ 'protein-pill--active': selectedProtein === 'puerco' }"
              @click="selectedProtein = 'puerco'"
            >
              Puerco
            </button>
            <button
              type="button"
              class="protein-pill"
              :class="{ 'protein-pill--active': selectedProtein === 'pollo' }"
              @click="selectedProtein = 'pollo'"
            >
              Pollo
            </button>
          </div>
        </div>

        <table class="price-matrix">
          <thead>
            <tr>
              <th>Tamaño</th>
              <th
                class="num"
                :class="{
                  'col-focus': selectedProtein === 'puerco',
                  'col-dim': selectedProtein === 'pollo',
                }"
              >
                Puerco
              </th>
              <th
                class="num"
                :class="{
                  'col-focus': selectedProtein === 'pollo',
                  'col-dim': selectedProtein === 'puerco',
                }"
              >
                Pollo
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in POZOLE_DATA.prices" :key="row.size">
              <td class="size-cell">{{ row.size }}</td>
              <td
                class="num price-cell"
                :class="{
                  'col-focus': selectedProtein === 'puerco',
                  'col-dim': selectedProtein === 'pollo',
                }"
              >
                {{ formatMxn(row.puerco) }}
              </td>
              <td
                class="num price-cell"
                :class="{
                  'col-focus': selectedProtein === 'pollo',
                  'col-dim': selectedProtein === 'puerco',
                }"
              >
                {{ formatMxn(row.pollo) }}
              </td>
            </tr>
          </tbody>
        </table>

        <div class="includes-callout">
          <span class="includes-callout__label">Incluye:</span>
          {{ POZOLE_DATA.includesNote }}
        </div>
      </aside>
    </div>
  </section>
</template>

<style scoped>
.menu-section {
  scroll-margin-top: 90px;
  margin-bottom: 40px;
}

.section-banner {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}

.section-banner__num {
  width: 46px;
  height: 46px;
  flex-shrink: 0;
  border-radius: 50%;
  background: var(--gold);
  color: var(--navy);
  font-family: var(--font-display);
  font-size: 1.55rem;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: var(--shadow-badge);
}

.section-banner__bar {
  flex: 1;
  min-width: 0;
  background: var(--navy);
  color: var(--surface-white);
  border-radius: var(--radius-md);
  padding: 12px 18px;
  box-shadow: var(--shadow-block);
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.section-banner__title {
  font-family: var(--font-display);
  font-size: clamp(1.55rem, 4.5vw, 2.15rem);
  font-weight: 400;
  line-height: 1.05;
  letter-spacing: 0.02em;
}

.section-banner__sub {
  font-size: 0.875rem;
  font-weight: 700;
  color: var(--gold);
}

.pozole-layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 18px;
}

@media (min-width: 820px) {
  .pozole-layout {
    grid-template-columns: 1.25fr 0.75fr;
    align-items: start;
  }
}

.pozole-hero,
.pozole-pricing {
  background: var(--surface-card);
  border-radius: var(--radius-lg);
  padding: 18px;
  box-shadow: var(--shadow-card);
  border: 1px solid rgba(26, 37, 120, 0.08);
}

.flavor-tabs {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
  margin-bottom: 16px;
}

.flavor-tab {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 10px 8px;
  border-radius: 12px;
  font-size: 0.875rem;
  font-weight: 800;
  color: var(--ink);
  background: var(--surface-soft);
  border: 2px solid transparent;
  transition: all var(--transition-fast);
}

.flavor-tab:hover {
  border-color: color-mix(in srgb, var(--flavor-accent) 45%, transparent);
}

.flavor-tab--active {
  background: var(--flavor-accent);
  color: var(--surface-white);
  box-shadow: 0 6px 14px color-mix(in srgb, var(--flavor-accent) 32%, transparent);
}

.flavor-tab__dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--flavor-accent);
}

.flavor-tab--active .flavor-tab__dot {
  background: var(--surface-white);
}

.flavor-tab__star {
  color: var(--gold);
  font-size: 0.85rem;
}

.pozole-stage {
  display: grid;
  grid-template-columns: 1fr;
  gap: 16px;
  align-items: center;
}

@media (min-width: 560px) {
  .pozole-stage {
    grid-template-columns: 230px 1fr;
  }
}

.pozole-photo-btn {
  position: relative;
  display: block;
  width: 100%;
  aspect-ratio: 4 / 3;
  border-radius: 18px;
  overflow: hidden;
  border: 4px solid var(--surface-white);
  box-shadow: var(--shadow-photo);
}

@media (min-width: 560px) {
  .pozole-photo-btn {
    aspect-ratio: 1 / 1;
  }
}

.pozole-photo {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 350ms var(--ease-out);
}

.pozole-photo-btn:hover .pozole-photo {
  transform: scale(1.04);
}

.zoom-chip {
  position: absolute;
  bottom: 10px;
  right: 10px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  background: rgba(26, 37, 120, 0.88);
  color: var(--surface-white);
  font-size: 0.72rem;
  font-weight: 700;
  padding: 5px 10px;
  border-radius: var(--radius-pill);
  backdrop-filter: blur(4px);
}

.pozole-badge {
  display: inline-block;
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0.04em;
  color: var(--surface-white);
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  margin-bottom: 6px;
}

.pozole-info__name {
  font-family: var(--font-display);
  font-size: clamp(1.85rem, 5vw, 2.5rem);
  font-weight: 400;
  line-height: 1.02;
}

.pozole-info__desc {
  margin-top: 8px;
  font-size: 0.95rem;
  color: var(--ink-muted);
  font-weight: 500;
}

.detail-link {
  margin-top: 12px;
  font-size: 0.82rem;
  font-weight: 800;
  color: var(--navy);
  text-decoration: underline;
  text-decoration-color: var(--gold);
  text-underline-offset: 3px;
}

.flavor-mini-grid {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px dashed rgba(26, 37, 120, 0.14);
  display: grid;
  grid-template-columns: 1fr;
  gap: 8px;
}

@media (min-width: 560px) {
  .flavor-mini-grid {
    grid-template-columns: repeat(3, 1fr);
  }
}

.flavor-mini {
  display: flex;
  align-items: center;
  gap: 10px;
  text-align: left;
  padding: 8px;
  border-radius: 12px;
  background: var(--surface-white);
  border: 2px solid transparent;
  transition: border-color var(--transition-fast), transform var(--transition-fast);
}

.flavor-mini:hover {
  transform: translateY(-1px);
}

.flavor-mini--active {
  border-color: var(--flavor-accent);
  background: var(--surface-soft);
}

.flavor-mini__img {
  width: 44px;
  height: 44px;
  border-radius: 10px;
  object-fit: cover;
  flex-shrink: 0;
}

.flavor-mini__text {
  min-width: 0;
  flex: 1;
}

.flavor-mini__name {
  display: block;
  font-size: 0.84rem;
  font-weight: 800;
  color: var(--flavor-accent);
}

.flavor-mini__desc {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  font-size: 0.72rem;
  line-height: 1.3;
  color: var(--ink-soft);
}

.flavor-mini__zoom {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: rgba(26, 37, 120, 0.08);
  color: var(--navy);
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

/* Pricing card */
.pricing-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.pricing-title {
  font-family: var(--font-display);
  font-size: 1.45rem;
  font-weight: 400;
  color: var(--navy);
  line-height: 1.05;
}

.pricing-note {
  font-size: 0.78rem;
  font-weight: 700;
  color: var(--green);
  margin-top: 2px;
}

.protein-switch {
  display: inline-flex;
  background: var(--surface-soft);
  padding: 3px;
  border-radius: var(--radius-pill);
  gap: 2px;
}

.protein-pill {
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  font-size: 0.75rem;
  font-weight: 700;
  color: var(--ink-muted);
  transition: all var(--transition-fast);
}

.protein-pill--active {
  background: var(--navy);
  color: var(--surface-white);
}

.price-matrix {
  width: 100%;
  border-collapse: collapse;
}

.price-matrix th {
  font-size: 0.78rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  text-align: left;
  padding: 8px 6px;
  border-bottom: 2px solid var(--gold);
  transition: opacity var(--transition-fast), color var(--transition-fast);
}

.price-matrix td {
  padding: 12px 6px;
  border-bottom: 1px dashed rgba(26, 37, 120, 0.16);
  transition: opacity var(--transition-fast), background var(--transition-fast);
}

.price-matrix tr:last-child td {
  border-bottom: none;
}

.price-matrix .num {
  text-align: right;
  white-space: nowrap;
}

.size-cell {
  font-weight: 700;
  font-size: 0.98rem;
  color: var(--ink);
}

.price-cell {
  font-family: var(--font-display);
  font-size: 1.35rem;
  letter-spacing: 0.02em;
  color: var(--navy);
}

.col-focus {
  color: var(--green) !important;
}

.col-dim {
  opacity: 0.38;
}

.includes-callout {
  margin-top: 14px;
  padding: 10px 12px;
  background: var(--surface-soft);
  border-left: 4px solid var(--gold);
  border-radius: 10px;
  font-size: 0.82rem;
  line-height: 1.45;
  color: var(--ink);
}

.includes-callout__label {
  font-weight: 800;
  color: var(--navy);
}
</style>
