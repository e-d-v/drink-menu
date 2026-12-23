import { HttpResponse } from '@angular/common/http';
import { bearerToken, MockHandler } from '../core/mock-backend/mock-backend.router';

const unauthorized = (url: string) =>
  new HttpResponse({ status: 401, statusText: 'Unauthorized', url, body: { error: 'Unauthorized' } });

/** Mock_Handlers for `AuthService`. Credentials come from `mockAdmin` through the mock store. */
export const mockHandlers: MockHandler[] = [
  {
    method: 'POST',
    pattern: '/auth/login',
    handler: ({ request, store }) => {
      const body = (request.body ?? {}) as { username?: unknown; password?: unknown };
      const token =
        typeof body.username === 'string' && typeof body.password === 'string'
          ? store.login(body.username, body.password)
          : null;
      if (token === null) return unauthorized(request.url);
      return new HttpResponse({ status: 200, url: request.url, body: { token } });
    },
  },
  {
    method: 'POST',
    pattern: '/auth/logout',
    handler: ({ request, store }) => {
      const token = bearerToken(request);
      if (!store.isValidSession(token)) return unauthorized(request.url);
      store.logout(token as string);
      return new HttpResponse({ status: 200, url: request.url, body: { message: 'Logged out' } });
    },
  },
];
