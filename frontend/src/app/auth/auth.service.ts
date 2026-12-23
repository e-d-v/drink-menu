import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError, finalize, of, tap } from 'rxjs';
import { environment } from '../../environments/environment';
import { LoginResponse } from './models/login-response';

export const AUTH_TOKEN_KEY = 'drink-menu-auth-token';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);

  /** `POST /auth/login`. Stores the returned token on success; a 401 error propagates to the caller. */
  login(username: string, password: string): Observable<LoginResponse> {
    return this.http
      .post<LoginResponse>(`${environment.apiBaseUrl}/auth/login`, { username, password })
      .pipe(tap((res) => this.setToken(res.token)));
  }

  /** `POST /auth/logout`. The stored token is discarded even when the request fails. */
  logout(): Observable<unknown> {
    const headers = this.authHeaders();
    return this.http.post(`${environment.apiBaseUrl}/auth/logout`, null, { headers }).pipe(
      catchError(() => of(null)),
      finalize(() => this.clearToken()),
    );
  }

  getToken(): string | null {
    return localStorage.getItem(AUTH_TOKEN_KEY);
  }

  setToken(token: string): void {
    localStorage.setItem(AUTH_TOKEN_KEY, token);
  }

  clearToken(): void {
    localStorage.removeItem(AUTH_TOKEN_KEY);
  }

  isAuthenticated(): boolean {
    return !!this.getToken();
  }

  /** `{ Authorization: 'Bearer <token>' }` when a token is stored, otherwise an empty object. */
  authHeaders(): Record<string, string> {
    const token = this.getToken();
    return token ? { Authorization: `Bearer ${token}` } : {};
  }
}
