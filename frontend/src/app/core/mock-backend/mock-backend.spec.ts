import { HttpErrorResponse, HttpRequest, HttpResponse } from '@angular/common/http';
import { of, firstValueFrom } from 'rxjs';
import { createMockInterceptors } from './mock-backend.interceptor';
import { matchPattern, MockHandler } from './mock-backend.router';
import { MockStore, MOCK_STORE_KEY, MOCK_SESSION_TOKEN } from './mock-store';

const BASE = 'http://api.test';
const ok = (body: unknown) => new HttpResponse({ status: 200, body });

const handlers: MockHandler[] = [
  { method: 'GET', pattern: '/drinks/:id', handler: (c) => ok({ id: c.params['id'] }) },
  { method: 'DELETE', pattern: '/admin/drinks/:id', handler: () => ok('deleted') },
];

async function run(url: string, method: string, headers: Record<string, string> = {}, env = true) {
  const [interceptor] = createMockInterceptors({ apiBaseUrl: BASE, mockBackend: env }, handlers);
  const next = jest.fn(() => of(ok('network')));
  const req = new HttpRequest(method as 'GET', url, { headers: undefined as never });
  const withHeaders = req.clone({ setHeaders: headers });
  const res = (await firstValueFrom(interceptor(withHeaders, next as never)).catch((e) => {
    if (e instanceof HttpErrorResponse) return e;
    throw e;
  })) as HttpResponse<unknown>;
  return { res, next };
}

describe('mock backend', () => {
  beforeEach(() => localStorage.clear());

  it('returns no interceptor when mockBackend is false', () => {
    expect(createMockInterceptors({ apiBaseUrl: BASE, mockBackend: false })).toEqual([]);
  });

  it('answers matched requests without calling the network', async () => {
    const { res, next } = await run(`${BASE}/drinks/7?x=1`, 'GET');
    expect(res.body).toEqual({ id: '7' });
    expect(next).not.toHaveBeenCalled();
  });

  it('forwards unmatched API requests and other origins unchanged', async () => {
    expect((await run(`${BASE}/nope`, 'GET')).next).toHaveBeenCalledTimes(1);
    expect((await run(`${BASE}/drinks/7`, 'POST')).next).toHaveBeenCalledTimes(1);
    expect((await run('http://other.test/drinks/7', 'GET')).next).toHaveBeenCalledTimes(1);
  });

  it('returns 401 for admin paths without the mock session token', async () => {
    const { res, next } = await run(`${BASE}/admin/drinks/1`, 'DELETE');
    expect(res.status).toBe(401);
    expect(next).not.toHaveBeenCalled();
    const bad = await run(`${BASE}/admin/drinks/1`, 'DELETE', { Authorization: 'Bearer wrong' });
    expect(bad.res.status).toBe(401);
  });

  it('allows admin paths after login', async () => {
    new MockStore({ username: 'a', password: 'b' }).login('a', 'b');
    const [interceptor] = createMockInterceptors(
      { apiBaseUrl: BASE, mockBackend: true, mockAdmin: { username: 'a', password: 'b' } },
      handlers,
    );
    const req = new HttpRequest('DELETE', `${BASE}/admin/drinks/1`).clone({
      setHeaders: { Authorization: `Bearer ${MOCK_SESSION_TOKEN}` },
    });
    const res = (await firstValueFrom(interceptor(req, jest.fn() as never))) as HttpResponse<unknown>;
    expect(res.status).toBe(200);
  });

  it('matches :id patterns', () => {
    expect(matchPattern('/a/:id/b', '/a/5/b')).toEqual({ id: '5' });
    expect(matchPattern('/a/:id', '/a/5/b')).toBeNull();
    expect(matchPattern('/a/x', '/a/y')).toBeNull();
  });
});

describe('MockStore', () => {
  beforeEach(() => localStorage.clear());

  it('creates an empty valid store when the key is absent', () => {
    const s = new MockStore();
    expect(s.state).toEqual({
      drinks: [],
      ingredients: [],
      drink_ingredients: [],
      recipes: [],
      sessions: [],
    });
    expect(JSON.parse(localStorage.getItem(MOCK_STORE_KEY)!)).toEqual(s.state);
  });

  it('persists writes across re-initialization and resets when the key is cleared', () => {
    const s = new MockStore();
    s.state.ingredients.push({ id: 1, name: 'Gin', in_cabinet: true });
    s.save();
    expect(new MockStore().state.ingredients).toHaveLength(1);
    localStorage.removeItem(MOCK_STORE_KEY);
    expect(new MockStore().state.ingredients).toEqual([]);
  });

  it('accepts only the mockAdmin credentials', () => {
    const s = new MockStore({ username: 'admin', password: 'pw' });
    expect(s.login('admin', 'bad')).toBeNull();
    expect(s.login('x', 'pw')).toBeNull();
    expect(s.login('admin', 'pw')).toBe(MOCK_SESSION_TOKEN);
    expect(s.isValidSession(MOCK_SESSION_TOKEN)).toBe(true);
    s.logout(MOCK_SESSION_TOKEN);
    expect(s.isValidSession(MOCK_SESSION_TOKEN)).toBe(false);
  });
});
