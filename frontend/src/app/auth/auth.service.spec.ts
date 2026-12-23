import { HttpClient, HttpErrorResponse, provideHttpClient, withInterceptors } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { environment } from '../../environments/environment';
import { createMockInterceptors } from '../core/mock-backend/mock-backend.interceptor';
import { AUTH_TOKEN_KEY, AuthService } from './auth.service';
import { mockHandlers } from './auth.service.mock';

const admin = { username: 'admin', password: 'password' };

function setup() {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(
        withInterceptors(
          createMockInterceptors(
            { apiBaseUrl: environment.apiBaseUrl, mockBackend: true, mockAdmin: admin },
            mockHandlers,
          ),
        ),
      ),
    ],
  });
  return { service: TestBed.inject(AuthService), http: TestBed.inject(HttpClient) };
}

describe('AuthService with auth Mock_Handlers', () => {
  beforeEach(() => localStorage.clear());

  it('login returns 200 {token} and stores the token', async () => {
    const { service } = setup();
    const res = await firstValueFrom(service.login(admin.username, admin.password));
    expect(res).toEqual({ token: 'mock-session' });
    expect(localStorage.getItem(AUTH_TOKEN_KEY)).toBe('mock-session');
    expect(service.authHeaders()).toEqual({ Authorization: 'Bearer mock-session' });
  });

  it('login with wrong credentials gives 401 {"error":"Unauthorized"} and stores nothing', async () => {
    const { service } = setup();
    const err = (await firstValueFrom(service.login('admin', 'nope')).catch((e) => e)) as HttpErrorResponse;
    expect(err.status).toBe(401);
    expect(err.error).toEqual({ error: 'Unauthorized' });
    expect(service.getToken()).toBeNull();
  });

  it('logout returns 200, removes the mock session, and clears the stored token', async () => {
    const { service, http } = setup();
    await firstValueFrom(service.login(admin.username, admin.password));
    await firstValueFrom(service.logout());
    expect(service.getToken()).toBeNull();
    const stored = JSON.parse(localStorage.getItem('drink-menu-mock-store') as string);
    expect(stored.sessions).toEqual([]);
    const err = (await firstValueFrom(
      http.post(`${environment.apiBaseUrl}/auth/logout`, null, {
        headers: { Authorization: 'Bearer mock-session' },
      }),
    ).catch((e) => e)) as HttpErrorResponse;
    expect(err.status).toBe(401);
  });

  it('logout without a valid session responds 401 but still clears the local token', async () => {
    const { service } = setup();
    service.setToken('stale');
    await firstValueFrom(service.logout());
    expect(service.getToken()).toBeNull();
  });
});
