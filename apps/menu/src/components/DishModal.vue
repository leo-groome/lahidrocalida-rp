<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import type { DishImage, PriceRow } from '../data/menu';
import { formatMxn } from '../data/menu';

export interface ModalPayload {
  sectionLabel: string;
  title: string;
  subtitle?: string;
  description?: string;
  badge?: string;
  accent?: string;
  images: DishImage[];
  initialImageIndex?: number;
  includesNote?: string;
  footnote?: string;
  dualHeaders?: [string, string];
  items?: PriceRow[];
  pozoleMatrix?: {
    priceNote: string;
    rows: Array<{ size: string; puerco: number; pollo: number }>;
  };
}

const props = defineProps<{
  payload: ModalPayload | null;
}>();

const emit = defineEmits<{
  (e: 'close'): void;
}>();

const activeIndex = ref(0);
const zoomed = ref(false);

const currentImage = computed<DishImage | null>(() => {
  if (!props.payload || props.payload.images.length === 0) return null;
  return props.payload.images[activeIndex.value] ?? props.payload.images[0];
});

const hasGallery = computed(() => (props.payload?.images.length ?? 0) > 1);

watch(
  () => props.payload,
  (val) => {
    activeIndex.value = val?.initialImageIndex ?? 0;
    zoomed.value = false;
    if (typeof document !== 'undefined') {
      document.body.style.overflow = val ? 'hidden' : '';
    }
  },
);

function prevImage() {
  if (!props.payload || props.payload.images.length < 2) return;
  zoomed.value = false;
  activeIndex.value =
    (activeIndex.value - 1 + props.payload.images.length) %
    props.payload.images.length;
}

function nextImage() {
  if (!props.payload || props.payload.images.length < 2) return;
  zoomed.value = false;
  activeIndex.value = (activeIndex.value + 1) % props.payload.images.length;
}

function selectImage(idx: number) {
  zoomed.value = false;
  activeIndex.value = idx;
}

function onKeydown(e: KeyboardEvent) {
  if (!props.payload) return;
  if (e.key === 'Escape') emit('close');
  if (e.key === 'ArrowLeft') prevImage();
  if (e.key === 'ArrowRight') nextImage();
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown);
});

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown);
  if (typeof document !== 'undefined') {
    document.body.style.overflow = '';
  }
});
</script>

<template>
  <Transition name="modal-fade">
    <div
      v-if="payload"
      class="modal-backdrop"
      role="dialog"
      aria-modal="true"
      :aria-label="`Detalle de ${payload.title}`"
      @click.self="emit('close')"
    >
      <div class="modal-sheet">
        <button
          type="button"
          class="modal-close"
          aria-label="Cerrar detalle"
          @click="emit('close')"
        >
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round">
            <path d="M18 6 6 18M6 6l12 12" />
          </svg>
        </button>

        <!-- Image stage -->
        <div
          v-if="currentImage"
          class="modal-stage"
          :class="{
            'modal-stage--cutout': currentImage.cutout,
            'modal-stage--zoomed': zoomed,
          }"
          @click="zoomed = !zoomed"
        >
          <img
            :src="currentImage.src"
            :alt="currentImage.alt"
            class="modal-stage__img"
            :class="{
              'modal-stage__img--cutout': currentImage.cutout,
              'modal-stage__img--zoomed': zoomed,
            }"
          />

          <button
            v-if="hasGallery"
            type="button"
            class="modal-nav modal-nav--prev"
            aria-label="Foto anterior"
            @click.stop="prevImage"
          >
            ‹
          </button>
          <button
            v-if="hasGallery"
            type="button"
            class="modal-nav modal-nav--next"
            aria-label="Siguiente foto"
            @click.stop="nextImage"
          >
            ›
          </button>

          <span class="modal-zoom-hint">
            {{ zoomed ? 'Toca para alejar' : 'Toca la foto para acercar' }}
          </span>
        </div>

        <!-- Thumbnail strip for galleries -->
        <div v-if="hasGallery && payload" class="modal-thumbs">
          <button
            v-for="(img, idx) in payload.images"
            :key="img.src + idx"
            type="button"
            class="modal-thumb"
            :class="{ 'modal-thumb--active': idx === activeIndex }"
            @click="selectImage(idx)"
          >
            <img :src="img.src" :alt="img.alt" />
          </button>
        </div>

        <!-- Content -->
        <div class="modal-body">
          <div class="modal-meta">
            <span class="modal-section-tag">{{ payload.sectionLabel }}</span>
            <span v-if="payload.badge" class="modal-badge">{{ payload.badge }}</span>
          </div>

          <h2
            class="modal-title"
            :style="payload.accent ? { color: payload.accent } : undefined"
          >
            {{ payload.title }}
          </h2>
          <p v-if="payload.subtitle" class="modal-subtitle">{{ payload.subtitle }}</p>
          <p v-if="currentImage?.caption" class="modal-caption">
            {{ currentImage.caption }}
          </p>
          <p v-if="payload.description" class="modal-desc">
            {{ payload.description }}
          </p>

          <!-- Pozole matrix inside modal -->
          <div v-if="payload.pozoleMatrix" class="modal-prices">
            <p class="modal-prices__note">{{ payload.pozoleMatrix.priceNote }}</p>
            <table class="modal-table">
              <thead>
                <tr>
                  <th>Tamaño</th>
                  <th class="num">Puerco</th>
                  <th class="num">Pollo</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in payload.pozoleMatrix.rows" :key="row.size">
                  <td>{{ row.size }}</td>
                  <td class="num price-val">{{ formatMxn(row.puerco) }}</td>
                  <td class="num price-val">{{ formatMxn(row.pollo) }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <!-- Regular or dual items inside modal -->
          <div v-else-if="payload.items && payload.items.length" class="modal-prices">
            <table v-if="payload.dualHeaders" class="modal-table">
              <thead>
                <tr>
                  <th>Opción</th>
                  <th class="num">{{ payload.dualHeaders[0] }}</th>
                  <th class="num">{{ payload.dualHeaders[1] }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="item in payload.items" :key="item.label">
                  <td>
                    <span class="row-label">{{ item.label }}</span>
                    <span v-if="item.sublabel" class="row-sub">{{ item.sublabel }}</span>
                  </td>
                  <td class="num price-val">
                    {{ typeof item.priceSingle === 'number' ? formatMxn(item.priceSingle) : '—' }}
                  </td>
                  <td class="num price-val">
                    {{ typeof item.priceOrder === 'number' ? formatMxn(item.priceOrder) : '—' }}
                  </td>
                </tr>
              </tbody>
            </table>

            <ul v-else class="modal-list">
              <li v-for="item in payload.items" :key="item.label" class="modal-list__row">
                <div>
                  <span class="row-label">{{ item.label }}</span>
                  <span v-if="item.sublabel" class="row-sub">{{ item.sublabel }}</span>
                </div>
                <span v-if="typeof item.price === 'number'" class="price-val">
                  {{ formatMxn(item.price) }}
                </span>
              </li>
            </ul>
          </div>

          <div v-if="payload.includesNote" class="modal-includes">
            <strong>Incluye:</strong> {{ payload.includesNote }}
          </div>
          <p v-if="payload.footnote" class="modal-footnote">
            {{ payload.footnote }}
          </p>
        </div>
      </div>
    </div>
  </Transition>
</template>

<style scoped>
.modal-backdrop {
  position: fixed;
  inset: 0;
  z-index: 200;
  background: rgba(20, 29, 94, 0.72);
  backdrop-filter: blur(6px);
  display: flex;
  align-items: flex-end;
  justify-content: center;
  padding: 0;
}

@media (min-width: 640px) {
  .modal-backdrop {
    align-items: center;
    padding: 24px;
  }
}

.modal-sheet {
  position: relative;
  width: 100%;
  max-width: 600px;
  max-height: 92vh;
  overflow-y: auto;
  background: var(--surface-card);
  border-radius: 24px 24px 0 0;
  box-shadow: 0 24px 60px rgba(0, 0, 0, 0.4);
}

@media (min-width: 640px) {
  .modal-sheet {
    border-radius: 24px;
    max-height: 90vh;
  }
}

.modal-close {
  position: absolute;
  top: 12px;
  right: 12px;
  z-index: 10;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: rgba(26, 37, 120, 0.9);
  color: var(--surface-white);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25);
  transition: transform var(--transition-fast), background var(--transition-fast);
}

.modal-close:hover {
  background: var(--navy-deep);
  transform: scale(1.06);
}

.modal-stage {
  position: relative;
  width: 100%;
  background: #141936;
  overflow: hidden;
  cursor: zoom-in;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 240px;
  max-height: 52vh;
}

.modal-stage--cutout {
  background: radial-gradient(circle at center, #FFFDF8 0%, #FFE1BA 100%);
  padding: 20px;
}

.modal-stage--zoomed {
  cursor: zoom-out;
  overflow: auto;
}

.modal-stage__img {
  width: 100%;
  max-height: 52vh;
  object-fit: contain;
  transition: transform 280ms var(--ease-out);
}

.modal-stage__img--cutout {
  max-height: 300px;
  filter: drop-shadow(0 14px 20px rgba(60, 30, 0, 0.28));
}

.modal-stage__img--zoomed {
  transform: scale(1.6);
}

.modal-nav {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: rgba(255, 249, 240, 0.92);
  color: var(--navy);
  font-size: 1.75rem;
  line-height: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.22);
}

.modal-nav--prev {
  left: 12px;
}

.modal-nav--next {
  right: 12px;
}

.modal-zoom-hint {
  position: absolute;
  bottom: 10px;
  left: 50%;
  transform: translateX(-50%);
  background: rgba(26, 37, 120, 0.82);
  color: var(--surface-white);
  font-size: 0.72rem;
  font-weight: 600;
  padding: 4px 12px;
  border-radius: var(--radius-pill);
  pointer-events: none;
}

.modal-thumbs {
  display: flex;
  gap: 8px;
  padding: 10px 18px 0;
  overflow-x: auto;
}

.modal-thumb {
  width: 56px;
  height: 56px;
  flex-shrink: 0;
  border-radius: 10px;
  overflow: hidden;
  border: 2px solid transparent;
  background: var(--surface-soft);
  padding: 2px;
  opacity: 0.7;
  transition: opacity var(--transition-fast), border-color var(--transition-fast);
}

.modal-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  border-radius: 7px;
}

.modal-thumb--active {
  opacity: 1;
  border-color: var(--navy);
}

.modal-body {
  padding: 18px 20px 24px;
}

.modal-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 6px;
}

.modal-section-tag {
  font-size: 0.72rem;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--ink-muted);
}

.modal-badge {
  font-size: 0.72rem;
  font-weight: 800;
  background: var(--gold);
  color: var(--navy);
  padding: 3px 10px;
  border-radius: var(--radius-pill);
}

.modal-title {
  font-family: var(--font-display);
  font-size: 2rem;
  font-weight: 400;
  line-height: 1.05;
  color: var(--navy);
}

.modal-subtitle {
  margin-top: 3px;
  font-size: 0.9rem;
  font-weight: 700;
  color: var(--ink-muted);
}

.modal-caption {
  margin-top: 6px;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--green);
}

.modal-desc {
  margin-top: 8px;
  font-size: 0.95rem;
  color: var(--ink);
}

.modal-prices {
  margin-top: 14px;
  background: var(--surface-white);
  border-radius: 14px;
  padding: 12px 14px;
  border: 1px solid rgba(26, 37, 120, 0.1);
}

.modal-prices__note {
  font-size: 0.78rem;
  font-weight: 700;
  color: var(--ink-muted);
  margin-bottom: 8px;
}

.modal-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.92rem;
}

.modal-table th {
  text-align: left;
  font-size: 0.75rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--ink-muted);
  padding-bottom: 8px;
  border-bottom: 2px solid var(--surface-soft);
}

.modal-table td {
  padding: 8px 0;
  border-bottom: 1px dashed rgba(26, 37, 120, 0.14);
}

.modal-table tr:last-child td {
  border-bottom: none;
}

.modal-table .num {
  text-align: right;
  white-space: nowrap;
  padding-left: 12px;
}

.modal-list {
  list-style: none;
}

.modal-list__row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding: 7px 0;
  border-bottom: 1px dashed rgba(26, 37, 120, 0.14);
}

.modal-list__row:last-child {
  border-bottom: none;
}

.row-label {
  display: block;
  font-weight: 600;
  color: var(--ink);
}

.row-sub {
  display: block;
  font-size: 0.78rem;
  color: var(--ink-soft);
}

.price-val {
  font-weight: 800;
  color: var(--navy);
  font-variant-numeric: tabular-nums;
}

.modal-includes {
  margin-top: 14px;
  padding: 10px 14px;
  background: var(--surface-soft);
  border-left: 4px solid var(--gold);
  border-radius: 10px;
  font-size: 0.85rem;
  color: var(--ink);
}

.modal-footnote {
  margin-top: 8px;
  font-size: 0.78rem;
  color: var(--ink-soft);
  font-style: italic;
}

/* Transitions */
.modal-fade-enter-active,
.modal-fade-leave-active {
  transition: opacity 220ms var(--ease-out);
}
.modal-fade-enter-active .modal-sheet,
.modal-fade-leave-active .modal-sheet {
  transition: transform 260ms var(--ease-out);
}
.modal-fade-enter-from,
.modal-fade-leave-to {
  opacity: 0;
}
.modal-fade-enter-from .modal-sheet,
.modal-fade-leave-to .modal-sheet {
  transform: translateY(28px);
}
</style>
