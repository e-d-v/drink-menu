import { HttpRequest, HttpResponse } from '@angular/common/http';
import { MockStore } from './mock-store';

export interface MockContext {
  request: HttpRequest<unknown>;
  /** Path relative to the API base URL, without the query string. */
  path: string;
  params: Record<string, string>;
  store: MockStore;
}

export type MockHandlerFn = (ctx: MockContext) => HttpResponse<unknown>;

export interface MockHandler {
  method: string;
  /** Path pattern relative to the API base URL; supports `:id` style parameters. */
  pattern: string;
  handler: MockHandlerFn;
}

/** Matches a path against a pattern, returning parameters or null. */
export function matchPattern(pattern: string, path: string): Record<string, string> | null {
  const p = pattern.split('/').filter(Boolean);
  const s = path.split('/').filter(Boolean);
  if (p.length !== s.length) return null;
  const params: Record<string, string> = {};
  for (let i = 0; i < p.length; i++) {
    if (p[i].startsWith(':')) {
      params[p[i].slice(1)] = decodeURIComponent(s[i]);
    } else if (p[i] !== s[i]) {
      return null;
    }
  }
  return params;
}

export function bearerToken(request: HttpRequest<unknown>): string | null {
  const header = request.headers.get('Authorization');
  const m = header ? /^Bearer\s+(.+)$/.exec(header) : null;
  return m ? m[1] : null;
}

export function isAdminPath(path: string): boolean {
  return path === '/admin' || path.startsWith('/admin/');
}

export class MockRouter {
  constructor(
    private readonly handlers: MockHandler[],
    private readonly store: MockStore,
  ) {}

  private find(method: string, path: string) {
    for (const h of this.handlers) {
      if (h.method.toUpperCase() !== method.toUpperCase()) continue;
      const params = matchPattern(h.pattern, path);
      if (params) return { h, params };
    }
    return null;
  }

  /** True when a handler is registered for this method and path. */
  matches(method: string, path: string): boolean {
    return this.find(method, path) !== null;
  }

  /**
   * Runs the matching handler. Admin paths without a valid mock session token
   * get 401 before the handler runs, so mock data stays unchanged.
   */
  handle(request: HttpRequest<unknown>, path: string): HttpResponse<unknown> | null {
    const found = this.find(request.method, path);
    if (!found) return null;
    if (isAdminPath(path) && !this.store.isValidSession(bearerToken(request))) {
      return new HttpResponse({
        status: 401,
        statusText: 'Unauthorized',
        url: request.url,
        body: { error: 'Unauthorized' },
      });
    }
    return found.h.handler({ request, path, params: found.params, store: this.store });
  }
}
