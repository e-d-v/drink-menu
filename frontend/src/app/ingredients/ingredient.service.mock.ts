import { HttpResponse } from '@angular/common/http';
import type { MockHandler } from '../core/mock-backend/mock-backend.router';

/** Mock_Handlers for `IngredientService`. */
export const mockHandlers: MockHandler[] = [
  {
    method: 'GET',
    pattern: '/ingredients',
    handler: ({ request, store }) => {
      const cabinet = store.state.ingredients
        .filter((i) => i.in_cabinet)
        .sort((a, b) => a.name.localeCompare(b.name))
        .map((i) => ({ id: i.id, name: i.name, in_cabinet: i.in_cabinet }));
      return new HttpResponse({ status: 200, url: request.url, body: cabinet });
    },
  },
];
