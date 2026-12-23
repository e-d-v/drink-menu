import { HttpResponse } from '@angular/common/http';
import type { MockHandler } from '../core/mock-backend/mock-backend.router';

const json = (url: string, status: number, body: unknown, statusText = '') =>
  new HttpResponse({ status, statusText, url, body });

/**
 * Mock_Handlers for `IngredientAdminService`.
 * The router returns 401 for `/admin/*` paths without a valid mock session before these run.
 */
export const mockHandlers: MockHandler[] = [
  {
    method: 'GET',
    pattern: '/admin/ingredients',
    handler: ({ request, store }) => {
      const all = [...store.state.ingredients]
        .sort((a, b) => a.name.localeCompare(b.name))
        .map((i) => ({ id: i.id, name: i.name, in_cabinet: i.in_cabinet }));
      return json(request.url, 200, all);
    },
  },
  {
    method: 'POST',
    pattern: '/admin/ingredients',
    handler: ({ request, store }) => {
      const body = (request.body ?? {}) as { name?: unknown; in_cabinet?: unknown };
      const name = typeof body.name === 'string' ? body.name.trim() : '';
      if (!name) return json(request.url, 400, { error: 'name is required' }, 'Bad Request');
      if (name.length > 255) {
        return json(
          request.url,
          400,
          { error: 'name must be at most 255 characters' },
          'Bad Request',
        );
      }
      const inCabinet = body.in_cabinet ?? false;
      if (typeof inCabinet !== 'boolean') {
        return json(request.url, 400, { error: 'in_cabinet must be a boolean' }, 'Bad Request');
      }
      const lower = name.toLowerCase();
      if (store.state.ingredients.some((i) => i.name.toLowerCase() === lower)) {
        return json(request.url, 409, { error: 'Ingredient already exists' }, 'Conflict');
      }
      const created = { id: store.nextId(store.state.ingredients), name, in_cabinet: inCabinet };
      store.state.ingredients.push(created);
      store.save();
      return json(request.url, 201, created);
    },
  },
  {
    method: 'PATCH',
    pattern: '/admin/ingredients/:id',
    handler: ({ request, params, store }) => {
      const found = store.state.ingredients.find((i) => String(i.id) === params['id']);
      if (!found) return json(request.url, 404, { error: 'Not found' }, 'Not Found');
      found.in_cabinet = !found.in_cabinet;
      store.save();
      return json(request.url, 200, {
        id: found.id,
        name: found.name,
        in_cabinet: found.in_cabinet,
      });
    },
  },
];
