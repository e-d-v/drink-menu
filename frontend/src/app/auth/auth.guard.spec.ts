import * as fc from 'fast-check';
import { TestBed } from '@angular/core/testing';
import { ActivatedRouteSnapshot, Router, RouterStateSnapshot, UrlTree } from '@angular/router';
import { authGuard } from './auth.guard';
import { AUTH_TOKEN_KEY } from './auth.service';

function runGuard() {
  return TestBed.runInInjectionContext(() =>
    authGuard({} as ActivatedRouteSnapshot, {} as RouterStateSnapshot),
  );
}

describe('authGuard', () => {
  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({});
  });

  it('redirects to /admin/login when no token is present', () => {
    const result = runGuard();
    expect(result).toBeInstanceOf(UrlTree);
    expect(TestBed.inject(Router).serializeUrl(result as UrlTree)).toBe('/admin/login');
  });

  it('allows navigation when a token is stored', () => {
    localStorage.setItem(AUTH_TOKEN_KEY, 'some-token');
    expect(runGuard()).toBe(true);
  });
});

/**
 * Feature: drink-menu-recipe-book, Property 7: Auth guard covers all admin routes
 * **Validates: Requirements 4.4**
 */
describe('authGuard property: covers all admin routes', () => {
  const adminUrl = fc.oneof(
    fc.constantFrom('/admin/ingredients', '/admin/recipes', '/admin/recipes/new'),
    fc.stringMatching(/^[A-Za-z0-9_-]{1,20}$/).map((id) => `/admin/recipes/${id}/edit`),
  );

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({});
  });

  it('redirects to /admin/login for every admin route when no token is stored', () => {
    fc.assert(
      fc.property(adminUrl, (url) => {
        localStorage.clear();
        const result = TestBed.runInInjectionContext(() =>
          authGuard({} as ActivatedRouteSnapshot, { url } as RouterStateSnapshot),
        );
        expect(result).toBeInstanceOf(UrlTree);
        expect(TestBed.inject(Router).serializeUrl(result as UrlTree)).toBe('/admin/login');
      }),
      { numRuns: 100 },
    );
  });
});
