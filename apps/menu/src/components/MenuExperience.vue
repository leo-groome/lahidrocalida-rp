<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { ALL_NAV_SECTIONS, MENU_SECTIONS, POZOLE_DATA } from '../data/menu';
import DishModal, { type ModalPayload } from './DishModal.vue';
import MenuCategorySection from './MenuCategorySection.vue';
import PozoleShowcase from './PozoleShowcase.vue';

const activeSectionId = ref<string>(POZOLE_DATA.id);
const searchOpen = ref(false);
const searchQuery = ref('');
const modalPayload = ref<ModalPayload | null>(null);
const navTrackRef = ref<HTMLElement | null>(null);

let observer: IntersectionObserver | null = null;

const hasAnyMatch = computed(() => {
  const q = searchQuery.value.trim().toLowerCase();
  if (!q) return true;

  const pozoleHay = [
    POZOLE_DATA.title,
    POZOLE_DATA.subtitle,
    POZOLE_DATA.includesNote,
    'puerco pollo infantil regular grande',
    ...POZOLE_DATA.flavors.map((f) => `${f.name} ${f.description}`),
  ]
    .join(' ')
    .toLowerCase();
  if (pozoleHay.includes(q)) return true;

  return MENU_SECTIONS.some((sec) => {
    if (sec.title.toLowerCase().includes(q)) return true;
    return sec.groups.some((g) => {
      const groupStr = [
        g.name,
        g.subtitle,
        g.badge,
        g.includesNote,
        g.footnote,
        ...g.items.map((i) => `${i.label} ${i.sublabel ?? ''} ${i.badge ?? ''}`),
      ]
        .filter(Boolean)
        .join(' ')
        .toLowerCase();
      return groupStr.includes(q);
    });
  });
});

function scrollToSection(id: string) {
  activeSectionId.value = id;
  if (searchQuery.value.trim()) {
    searchQuery.value = '';
  }
  const el = document.getElementById(id);
  if (el) {
    el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
}

function centerActivePill(id: string) {
  const track = navTrackRef.value;
  if (!track) return;
  const pill = track.querySelector<HTMLElement>(`[data-nav-id="${id}"]`);
  if (!pill) return;
  const targetLeft =
    pill.offsetLeft - track.clientWidth / 2 + pill.clientWidth / 2;
  track.scrollTo({ left: Math.max(0, targetLeft), behavior: 'smooth' });
}

function toggleSearch() {
  searchOpen.value = !searchOpen.value;
  if (!searchOpen.value) {
    searchQuery.value = '';
  }
}

onMounted(() => {
  if (typeof IntersectionObserver === 'undefined') return;
  observer = new IntersectionObserver(
    (entries) => {
      const visible = entries
        .filter((e) => e.isIntersecting)
        .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
      if (visible[0]?.target.id) {
        activeSectionId.value = visible[0].target.id;
        centerActivePill(visible[0].target.id);
      }
    },
    {
      rootMargin: '-95px 0px -60% 0px',
      threshold: 0.01,
    },
  );

  for (const item of ALL_NAV_SECTIONS) {
    const el = document.getElementById(item.id);
    if (el) observer.observe(el);
  }
});

onBeforeUnmount(() => {
  observer?.disconnect();
});
</script>

<template>
  <div class="menu-experience">
    <!-- Sticky Category Nav + Quick Search -->
    <nav class="sticky-nav" aria-label="Categorías del menú">
      <div class="menu-container sticky-nav__inner">
        <div ref="navTrackRef" class="nav-track">
          <button
            v-for="item in ALL_NAV_SECTIONS"
            :key="item.id"
            type="button"
            :data-nav-id="item.id"
            class="nav-pill"
            :class="{ 'nav-pill--active': activeSectionId === item.id && !searchQuery }"
            @click="scrollToSection(item.id)"
          >
            <span class="nav-pill__num">{{ item.number }}</span>
            <span>{{ item.label }}</span>
          </button>
        </div>

        <button
          type="button"
          class="search-toggle"
          :class="{ 'search-toggle--active': searchOpen || Boolean(searchQuery) }"
          :aria-expanded="searchOpen"
          aria-label="Buscar en el menú"
          @click="toggleSearch"
        >
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <circle cx="11" cy="11" r="8" />
            <path d="m21 21-4.3-4.3" />
          </svg>
        </button>
      </div>

      <Transition name="search-slide">
        <div v-if="searchOpen" class="menu-container search-bar-wrap">
          <div class="search-bar">
            <input
              v-model="searchQuery"
              type="search"
              class="search-input"
              placeholder="Buscar platillo o bebida (ej. pozole verde, sopes, horchata...)"
              aria-label="Buscar platillo o bebida"
            />
            <button
              v-if="searchQuery"
              type="button"
              class="search-clear"
              @click="searchQuery = ''"
            >
              Limpiar
            </button>
          </div>
        </div>
      </Transition>
    </nav>

    <!-- Main Menu Body -->
    <main class="menu-container menu-main">
      <p class="tap-tip">
        <span>✨</span> Toca cualquier foto para agrandarla y ver los detalles del platillo.
      </p>

      <PozoleShowcase
        :search-query="searchQuery"
        @open-modal="modalPayload = $event"
      />

      <MenuCategorySection
        v-for="section in MENU_SECTIONS"
        :key="section.id"
        :section="section"
        :search-query="searchQuery"
        @open-modal="modalPayload = $event"
      />

      <div v-if="!hasAnyMatch" class="empty-search">
        <p class="empty-search__title">No encontramos "{{ searchQuery }}"</p>
        <p class="empty-search__sub">
          Prueba buscando pozole, enchiladas, flautas, sopes, tostadas, tamales, aguas o cerveza.
        </p>
        <button type="button" class="empty-search__btn" @click="searchQuery = ''">
          Ver todo el menú
        </button>
      </div>
    </main>

    <!-- Shared Dish Detail / Photo Lightbox Modal -->
    <DishModal :payload="modalPayload" @close="modalPayload = null" />
  </div>
</template>

<style scoped>
.sticky-nav {
  position: sticky;
  top: 0;
  z-index: 80;
  background: rgba(255, 217, 168, 0.9);
  backdrop-filter: blur(14px) saturate(1.3);
  -webkit-backdrop-filter: blur(14px) saturate(1.3);
  border-bottom: 1px solid rgba(26, 37, 120, 0.12);
  box-shadow: 0 6px 18px rgba(60, 30, 0, 0.08);
}

.sticky-nav__inner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-top: 10px;
  padding-bottom: 10px;
}

.nav-track {
  flex: 1;
  display: flex;
  align-items: center;
  gap: 8px;
  overflow-x: auto;
  scrollbar-width: none;
  -ms-overflow-style: none;
  padding-block: 2px;
}

.nav-track::-webkit-scrollbar {
  display: none;
}

.nav-pill {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 7px 12px 7px 7px;
  border-radius: var(--radius-pill);
  background: var(--surface-card);
  color: var(--navy);
  font-size: 0.8125rem;
  font-weight: 700;
  border: 1.5px solid rgba(26, 37, 120, 0.12);
  transition: all var(--transition-fast);
  white-space: nowrap;
}

.nav-pill:hover {
  border-color: var(--navy);
}

.nav-pill__num {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: var(--gold);
  color: var(--navy);
  font-family: var(--font-display);
  font-size: 0.85rem;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.nav-pill--active {
  background: var(--navy);
  color: var(--surface-white);
  border-color: var(--navy);
  box-shadow: 0 4px 12px rgba(26, 37, 120, 0.28);
}

.search-toggle {
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: var(--surface-card);
  color: var(--navy);
  border: 1.5px solid rgba(26, 37, 120, 0.16);
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all var(--transition-fast);
}

.search-toggle--active {
  background: var(--navy);
  color: var(--gold);
  border-color: var(--navy);
}

.search-bar-wrap {
  padding-bottom: 12px;
}

.search-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  background: var(--surface-white);
  border: 2px solid var(--navy);
  border-radius: var(--radius-pill);
  padding: 6px 14px;
}

.search-input {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  font: inherit;
  font-size: 0.9rem;
  color: var(--ink);
}

.search-clear {
  font-size: 0.78rem;
  font-weight: 800;
  color: var(--navy);
  padding: 4px 10px;
  border-radius: var(--radius-pill);
  background: var(--surface-soft);
}

.menu-main {
  padding-top: 20px;
}

.tap-tip {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  text-align: center;
  font-size: 0.8125rem;
  font-weight: 600;
  color: var(--ink-muted);
  background: rgba(255, 249, 240, 0.72);
  border: 1px dashed rgba(26, 37, 120, 0.2);
  border-radius: var(--radius-pill);
  padding: 7px 14px;
  margin-bottom: 22px;
}

.empty-search {
  text-align: center;
  background: var(--surface-card);
  border-radius: var(--radius-lg);
  padding: 36px 20px;
  box-shadow: var(--shadow-card);
}

.empty-search__title {
  font-family: var(--font-display);
  font-size: 1.5rem;
  color: var(--navy);
}

.empty-search__sub {
  margin-top: 6px;
  font-size: 0.9rem;
  color: var(--ink-muted);
}

.empty-search__btn {
  margin-top: 16px;
  background: var(--navy);
  color: var(--surface-white);
  font-weight: 700;
  font-size: 0.875rem;
  padding: 10px 20px;
  border-radius: var(--radius-pill);
}

.search-slide-enter-active,
.search-slide-leave-active {
  transition: opacity 180ms var(--ease-out), transform 180ms var(--ease-out);
}
.search-slide-enter-from,
.search-slide-leave-to {
  opacity: 0;
  transform: translateY(-6px);
}
</style>
