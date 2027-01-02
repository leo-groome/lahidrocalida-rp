<script setup lang="ts">
import { computed, reactive } from 'vue';
import {
  formatMxn,
  type MenuCardGroup,
  type MenuSectionData,
  type PriceRow,
} from '../data/menu';
import type { ModalPayload } from './DishModal.vue';

const props = defineProps<{
  section: MenuSectionData;
  searchQuery?: string;
}>();

const emit = defineEmits<{
  (e: 'open-modal', payload: ModalPayload): void;
}>();

// Per-group presentation highlight for dual-price tables ('both' | 'single' | 'order')
const dualMode = reactive<Record<string, 'both' | 'single' | 'order'>>({});

function getDualMode(groupId: string) {
  return dualMode[groupId] ?? 'both';
}

function setDualMode(groupId: string, mode: 'both' | 'single' | 'order') {
  dualMode[groupId] = mode;
}

const filteredGroups = computed(() => {
  const q = (props.searchQuery ?? '').trim().toLowerCase();
  if (!q) return props.section.groups;

  const sectionHit = props.section.title.toLowerCase().includes(q);
  if (sectionHit) return props.section.groups;

  return props.section.groups
    .map((group) => {
      const groupHit = [
        group.name,
        group.subtitle,
        group.badge,
        group.includesNote,
        group.footnote,
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
        .includes(q);

      if (groupHit) return group;

      const matchedItems = group.items.filter((item) =>
        `${item.label} ${item.sublabel ?? ''} ${item.badge ?? ''}`
          .toLowerCase()
          .includes(q),
      );
      if (matchedItems.length === 0) return null;
      return { ...group, items: matchedItems };
    })
    .filter((g): g is MenuCardGroup => g !== null);
});

function openGroupModal(group: MenuCardGroup, imageIndex = 0) {
  emit('open-modal', {
    sectionLabel: `${props.section.number} · ${props.section.title}`,
    title: group.name,
    subtitle: group.subtitle,
    badge: group.badge,
    images: group.images,
    initialImageIndex: imageIndex,
    includesNote: group.includesNote,
    footnote: group.footnote,
    dualHeaders: group.dualHeaders,
    items: group.items,
  });
}

function openDrinkItemModal(group: MenuCardGroup, item: PriceRow) {
  const imgIdx = item.image
    ? Math.max(
        0,
        group.images.findIndex((img) => img.src === item.image?.src),
      )
    : 0;
  openGroupModal(group, imgIdx);
}
</script>

<template>
  <section
    v-if="filteredGroups.length > 0"
    :id="section.id"
    class="menu-section"
    :aria-labelledby="`heading-${section.id}`"
  >
    <div class="section-banner">
      <div class="section-banner__num" aria-hidden="true">{{ section.number }}</div>
      <div class="section-banner__bar">
        <h2 :id="`heading-${section.id}`" class="section-banner__title">
          {{ section.title }}
        </h2>
        <span v-if="section.subtitle" class="section-banner__sub">
          {{ section.subtitle }}
        </span>
      </div>
    </div>

    <div
      class="groups-grid"
      :class="{
        'groups-grid--single': filteredGroups.length === 1,
      }"
    >
      <article
        v-for="group in filteredGroups"
        :key="group.id"
        class="dish-card"
        :class="{
          'dish-card--full':
            group.layout === 'extras-grid' || group.layout === 'drinks-grid',
        }"
      >
        <!-- Photo header for list / dual layouts -->
        <div
          v-if="group.images.length > 0 && group.layout !== 'drinks-grid'"
          class="dish-media"
          :class="{
            'dish-media--double': group.images.length === 2,
            'dish-media--cutout': group.images[0].cutout,
          }"
        >
          <button
            v-for="(img, imgIdx) in group.images"
            :key="img.src + imgIdx"
            type="button"
            class="dish-photo-btn"
            :class="{ 'dish-photo-btn--cutout': img.cutout }"
            :aria-label="`Agrandar foto: ${img.alt}`"
            @click="openGroupModal(group, imgIdx)"
          >
            <img
              :src="img.src"
              :alt="img.alt"
              class="dish-photo"
              :class="{ 'dish-photo--cutout': img.cutout }"
              loading="lazy"
              decoding="async"
            />
            <span class="zoom-chip">
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <circle cx="11" cy="11" r="8" />
                <path d="m21 21-4.3-4.3" />
                <path d="M11 8v6M8 11h6" />
              </svg>
              <span>{{ group.images.length > 1 ? `Foto ${imgIdx + 1}` : 'Ver foto' }}</span>
            </span>
          </button>
        </div>

        <div class="dish-card__body">
          <div class="dish-header">
            <div>
              <h3 class="dish-title">{{ group.name }}</h3>
              <p v-if="group.subtitle" class="dish-subtitle">{{ group.subtitle }}</p>
            </div>
            <span
              v-if="group.badge"
              class="dish-badge"
              :class="`dish-badge--${group.badgeTone ?? 'gold'}`"
            >
              {{ group.badge }}
            </span>
          </div>

          <!-- Layout 1: Drinks visual shelf (Refrescos & Cervezas) -->
          <template v-if="group.layout === 'drinks-grid'">
            <div class="drinks-shelf">
              <button
                v-for="item in group.items"
                :key="item.label"
                type="button"
                class="drink-tile"
                :aria-label="`Ver detalle de ${item.label}`"
                @click="openDrinkItemModal(group, item)"
              >
                <div
                  class="drink-tile__media"
                  :class="{ 'drink-tile__media--cutout': item.image?.cutout }"
                >
                  <img
                    v-if="item.image"
                    :src="item.image.src"
                    :alt="item.image.alt"
                    class="drink-tile__img"
                    :class="{ 'drink-tile__img--cutout': item.image.cutout }"
                    loading="lazy"
                    decoding="async"
                  />
                  <div v-else class="drink-tile__placeholder" aria-hidden="true">
                    💧
                  </div>
                  <span v-if="item.badge" class="drink-tile__badge">{{ item.badge }}</span>
                </div>
                <div class="drink-tile__info">
                  <span class="drink-tile__name">{{ item.label }}</span>
                  <span v-if="typeof item.price === 'number'" class="drink-tile__price">
                    {{ formatMxn(item.price) }}
                  </span>
                </div>
              </button>
            </div>
          </template>

          <!-- Layout 2: Dual price matrix (Sopes & Tostadas) -->
          <template v-else-if="group.layout === 'dual'">
            <div class="dual-controls" role="group" :aria-label="`Presentación de ${group.name}`">
              <button
                type="button"
                class="dual-pill"
                :class="{ 'dual-pill--active': getDualMode(group.id) === 'both' }"
                @click="setDualMode(group.id, 'both')"
              >
                Ambas
              </button>
              <button
                type="button"
                class="dual-pill"
                :class="{ 'dual-pill--active': getDualMode(group.id) === 'single' }"
                @click="setDualMode(group.id, 'single')"
              >
                {{ group.dualHeaders?.[0] ?? '1 pieza' }}
              </button>
              <button
                type="button"
                class="dual-pill"
                :class="{ 'dual-pill--active': getDualMode(group.id) === 'order' }"
                @click="setDualMode(group.id, 'order')"
              >
                {{ group.dualHeaders?.[1] ?? 'Orden (3)' }}
              </button>
            </div>

            <table class="dual-table">
              <thead>
                <tr>
                  <th>Opción</th>
                  <th
                    class="num"
                    :class="{
                      'col-focus': getDualMode(group.id) === 'single',
                      'col-dim': getDualMode(group.id) === 'order',
                    }"
                  >
                    {{ group.dualHeaders?.[0] ?? '1 pieza' }}
                  </th>
                  <th
                    class="num"
                    :class="{
                      'col-focus': getDualMode(group.id) === 'order',
                      'col-dim': getDualMode(group.id) === 'single',
                    }"
                  >
                    {{ group.dualHeaders?.[1] ?? 'Orden (3)' }}
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in group.items" :key="item.label">
                  <td>
                    <div class="item-name-row">
                      <span class="item-name">{{ item.label }}</span>
                      <span v-if="item.badge" class="item-mini-badge">{{ item.badge }}</span>
                    </div>
                    <span v-if="item.sublabel" class="item-sub">{{ item.sublabel }}</span>
                  </td>
                  <td
                    class="num item-price"
                    :class="{
                      'col-focus': getDualMode(group.id) === 'single',
                      'col-dim': getDualMode(group.id) === 'order',
                    }"
                  >
                    {{ typeof item.priceSingle === 'number' ? formatMxn(item.priceSingle) : '—' }}
                  </td>
                  <td
                    class="num item-price"
                    :class="{
                      'col-focus': getDualMode(group.id) === 'order',
                      'col-dim': getDualMode(group.id) === 'single',
                    }"
                  >
                    {{ typeof item.priceOrder === 'number' ? formatMxn(item.priceOrder) : '—' }}
                  </td>
                </tr>
              </tbody>
            </table>
          </template>

          <!-- Layout 3: Compact 2-column extras -->
          <template v-else-if="group.layout === 'extras-grid'">
            <ul class="extras-list">
              <li v-for="item in group.items" :key="item.label" class="extras-item">
                <span class="item-name">{{ item.label }}</span>
                <span class="dotted-line" aria-hidden="true"></span>
                <span v-if="typeof item.price === 'number'" class="item-price">
                  {{ formatMxn(item.price) }}
                </span>
              </li>
            </ul>
          </template>

          <!-- Layout 4: Standard item list -->
          <template v-else>
            <ul class="price-list">
              <li v-for="item in group.items" :key="item.label" class="price-row">
                <div class="price-row__left">
                  <div class="item-name-row">
                    <span class="item-name">{{ item.label }}</span>
                    <span v-if="item.badge" class="item-mini-badge">{{ item.badge }}</span>
                  </div>
                  <span v-if="item.sublabel" class="item-sub">{{ item.sublabel }}</span>
                </div>
                <span class="dotted-line" aria-hidden="true"></span>
                <span v-if="typeof item.price === 'number'" class="item-price">
                  {{ formatMxn(item.price) }}
                </span>
              </li>
            </ul>
          </template>

          <div v-if="group.includesNote" class="includes-note">
            {{ group.includesNote }}
          </div>
          <p v-if="group.footnote" class="footnote">
            {{ group.footnote }}
          </p>
        </div>
      </article>
    </div>

    <div v-if="section.legalNote" class="legal-banner" role="note">
      <span class="legal-banner__pill">+18</span>
      <p>{{ section.legalNote }}</p>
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
  gap: 10px;
  flex-wrap: wrap;
}

.section-banner__title {
  font-family: var(--font-display);
  font-size: clamp(1.45rem, 4.2vw, 2rem);
  font-weight: 400;
  line-height: 1.06;
  letter-spacing: 0.02em;
}

.section-banner__sub {
  font-size: 0.85rem;
  font-weight: 700;
  color: var(--gold);
}

.groups-grid {
  display: grid;
  grid-template-columns: 1fr;
  gap: 18px;
}

@media (min-width: 760px) {
  .groups-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    align-items: start;
  }

  .groups-grid--single {
    grid-template-columns: 1fr;
  }
}

.dish-card {
  background: var(--surface-card);
  border-radius: var(--radius-lg);
  overflow: hidden;
  box-shadow: var(--shadow-card);
  border: 1px solid rgba(26, 37, 120, 0.08);
  display: flex;
  flex-direction: column;
}

@media (min-width: 760px) {
  .dish-card--full {
    grid-column: 1 / -1;
  }
}

.dish-media {
  padding: 12px 12px 0;
  display: grid;
  grid-template-columns: 1fr;
  gap: 10px;
}

.dish-media--double {
  grid-template-columns: repeat(2, 1fr);
}

.dish-photo-btn {
  position: relative;
  display: block;
  width: 100%;
  aspect-ratio: 16 / 10;
  border-radius: 16px;
  overflow: hidden;
  border: 4px solid var(--surface-white);
  box-shadow: var(--shadow-photo);
  background: #231a12;
}

.dish-media--double .dish-photo-btn {
  aspect-ratio: 4 / 3;
}

.dish-photo-btn--cutout {
  aspect-ratio: 16 / 9;
  background: radial-gradient(circle at center, #FFFDF8 0%, #FFE0B5 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 14px;
}

.dish-photo {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 350ms var(--ease-out);
}

.dish-photo--cutout {
  object-fit: contain;
  filter: drop-shadow(0 12px 16px rgba(60, 30, 0, 0.28));
}

.dish-photo-btn:hover .dish-photo {
  transform: scale(1.04);
}

.zoom-chip {
  position: absolute;
  bottom: 8px;
  right: 8px;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  background: rgba(26, 37, 120, 0.88);
  color: var(--surface-white);
  font-size: 0.7rem;
  font-weight: 700;
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  backdrop-filter: blur(4px);
}

.dish-card__body {
  padding: 18px;
}

.dish-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
}

.dish-title {
  font-family: var(--font-display);
  font-size: 1.6rem;
  font-weight: 400;
  line-height: 1.05;
  color: var(--navy);
}

.dish-subtitle {
  margin-top: 2px;
  font-size: 0.82rem;
  font-weight: 700;
  color: var(--green);
}

.dish-badge {
  flex-shrink: 0;
  font-size: 0.72rem;
  font-weight: 800;
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  letter-spacing: 0.02em;
}

.dish-badge--gold {
  background: var(--gold);
  color: var(--navy);
}

.dish-badge--navy {
  background: var(--navy);
  color: var(--surface-white);
}

.dish-badge--green {
  background: var(--green);
  color: var(--surface-white);
}

.dish-badge--red {
  background: var(--red);
  color: var(--surface-white);
}

/* Price list */
.price-list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.price-row {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.price-row__left {
  min-width: 0;
}

.item-name-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.item-name {
  font-size: 0.94rem;
  font-weight: 700;
  color: var(--ink);
}

.item-sub {
  display: block;
  font-size: 0.76rem;
  color: var(--ink-soft);
  margin-top: 1px;
}

.item-mini-badge {
  font-size: 0.66rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  background: var(--surface-soft);
  color: var(--navy);
  border: 1px solid rgba(26, 37, 120, 0.14);
  padding: 1px 7px;
  border-radius: var(--radius-pill);
}

.dotted-line {
  flex: 1;
  min-width: 14px;
  border-bottom: 2px dotted rgba(26, 37, 120, 0.22);
  transform: translateY(-3px);
}

.item-price {
  font-family: var(--font-display);
  font-size: 1.25rem;
  color: var(--navy);
  letter-spacing: 0.02em;
  white-space: nowrap;
}

/* Dual presentation table */
.dual-controls {
  display: inline-flex;
  background: var(--surface-soft);
  padding: 3px;
  border-radius: var(--radius-pill);
  gap: 2px;
  margin-bottom: 10px;
}

.dual-pill {
  padding: 4px 11px;
  border-radius: var(--radius-pill);
  font-size: 0.75rem;
  font-weight: 700;
  color: var(--ink-muted);
  transition: all var(--transition-fast);
}

.dual-pill--active {
  background: var(--navy);
  color: var(--surface-white);
}

.dual-table {
  width: 100%;
  border-collapse: collapse;
}

.dual-table th {
  font-size: 0.74rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-muted);
  text-align: left;
  padding: 6px 4px;
  border-bottom: 2px solid var(--gold);
  transition: opacity var(--transition-fast), color var(--transition-fast);
}

.dual-table td {
  padding: 9px 4px;
  border-bottom: 1px dashed rgba(26, 37, 120, 0.14);
  vertical-align: middle;
  transition: opacity var(--transition-fast), color var(--transition-fast);
}

.dual-table tr:last-child td {
  border-bottom: none;
}

.dual-table .num {
  text-align: right;
  white-space: nowrap;
  padding-left: 10px;
}

.col-focus {
  color: var(--green) !important;
}

.col-dim {
  opacity: 0.36;
}

/* Extras 2-column grid */
.extras-list {
  list-style: none;
  display: grid;
  grid-template-columns: 1fr;
  gap: 8px 24px;
}

@media (min-width: 560px) {
  .extras-list {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.extras-item {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

/* Visual drinks shelf */
.drinks-shelf {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

@media (min-width: 600px) {
  .drinks-shelf {
    grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
  }
}

.drink-tile {
  background: var(--surface-white);
  border-radius: 16px;
  overflow: hidden;
  border: 1px solid rgba(26, 37, 120, 0.1);
  display: flex;
  flex-direction: column;
  text-align: left;
  transition: transform var(--transition-fast), box-shadow var(--transition-fast);
}

.drink-tile:hover {
  transform: translateY(-3px);
  box-shadow: 0 10px 20px rgba(60, 30, 0, 0.14);
}

.drink-tile__media {
  position: relative;
  aspect-ratio: 4 / 5;
  width: 100%;
  overflow: hidden;
  background: #1b1720;
}

.drink-tile__media--cutout {
  background: radial-gradient(circle at center, #FFFDF8 0%, #FFE0B5 100%);
  padding: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.drink-tile__img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 300ms var(--ease-out);
}

.drink-tile__img--cutout {
  object-fit: contain;
  filter: drop-shadow(0 8px 12px rgba(60, 30, 0, 0.22));
}

.drink-tile:hover .drink-tile__img {
  transform: scale(1.05);
}

.drink-tile__placeholder {
  width: 100%;
  height: 100%;
  background: linear-gradient(135deg, #E8F4FF 0%, #D3EAFF 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 2.5rem;
}

.drink-tile__badge {
  position: absolute;
  top: 8px;
  left: 8px;
  background: var(--green);
  color: var(--surface-white);
  font-size: 0.68rem;
  font-weight: 800;
  padding: 3px 8px;
  border-radius: var(--radius-pill);
}

.drink-tile__info {
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.drink-tile__name {
  font-size: 0.85rem;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.25;
}

.drink-tile__price {
  font-family: var(--font-display);
  font-size: 1.2rem;
  color: var(--navy);
}

.includes-note {
  margin-top: 14px;
  padding: 9px 12px;
  background: var(--surface-soft);
  border-left: 4px solid var(--gold);
  border-radius: 10px;
  font-size: 0.82rem;
  color: var(--ink-muted);
  font-weight: 500;
}

.footnote {
  margin-top: 10px;
  font-size: 0.78rem;
  color: var(--ink-soft);
  font-style: italic;
}

.legal-banner {
  margin-top: 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  background: rgba(26, 37, 120, 0.92);
  color: var(--surface-card);
  border-radius: 14px;
  font-size: 0.82rem;
  font-weight: 600;
}

.legal-banner__pill {
  flex-shrink: 0;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--gold);
  color: var(--navy);
  font-family: var(--font-display);
  font-size: 1.05rem;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
