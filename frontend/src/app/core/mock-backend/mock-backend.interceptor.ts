import { HttpErrorResponse, HttpEvent, HttpHandlerFn, HttpInterceptorFn, HttpRequest } from '@angular/common/http';
import { from, Observable, of, switchMap, throwError } from 'rxjs';
import type { MockHandler } from './mock-backend.router';
import type { MockAdminCredentials } from './models/mock-admin-credentials';

export interface MockEnvironment {
  apiBaseUrl: string;
  mockBackend: boolean;
  mockAdmin?: MockAdminCredentials;
}

/**
 * Returns no interceptor when `mockBackend` is false, so production requests are never altered.
 * When true, mock modules are loaded dynamically and matched API requests are answered locally.
 * `handlers` overrides the default handler list (used by tests).
 */
export function createMockInterceptors(
  env: MockEnvironment,
  handlers?: MockHandler[],
): HttpInterceptorFn[] {
  if (!env.mockBackend) return [];

  const ready = Promise.all([
    import('./mock-backend.router'),
    import('./mock-store'),
    handlers ? Promise.resolve({ mockHandlers: handlers }) : import('./mock-handlers'),
  ]).then(([r, s, h]) => new r.MockRouter(h.mockHandlers, new s.MockStore(env.mockAdmin)));

  const interceptor: HttpInterceptorFn = (
    req: HttpRequest<unknown>,
    next: HttpHandlerFn,
  ): Observable<HttpEvent<unknown>> => {
    if (!req.url.startsWith(env.apiBaseUrl)) return next(req);
    const path = req.url.slice(env.apiBaseUrl.length).split(/[?#]/)[0] || '/';
    return from(ready).pipe(
      switchMap((router) => {
        const response = router.matches(req.method, path) ? router.handle(req, path) : null;
        if (!response) return next(req);
        // Like the real HTTP backend, error statuses surface as HttpErrorResponse.
        if (response.status >= 400) {
          return throwError(
            () =>
              new HttpErrorResponse({
                status: response.status,
                statusText: response.statusText,
                url: response.url ?? req.url,
                error: response.body,
              }),
          );
        }
        return of(response);
      }),
    );
  };
  return [interceptor];
}
