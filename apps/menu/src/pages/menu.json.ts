import type { APIRoute } from 'astro';
import { MENU_SECTIONS, POZOLE_DATA, RESTAURANT_INFO } from '../data/menu';

export const prerender = true;

export const GET: APIRoute = () => {
  const payload = {
    restaurant: RESTAURANT_INFO,
    pozoles: POZOLE_DATA,
    sections: MENU_SECTIONS,
  };

  return new Response(JSON.stringify(payload, null, 2), {
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'public, max-age=3600',
    },
  });
};
