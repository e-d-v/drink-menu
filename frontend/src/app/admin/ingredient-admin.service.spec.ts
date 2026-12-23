import { HttpErrorResponse, provideHttpClient, withInterceptors } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { environment } from '../../environments/environment';
import { mockHandlers as authMockHandlers } from '../auth/auth.service.mock';
import { AUTH_TOKEN_KEY } from '../auth/auth.service';
import { createMockInterceptors } from '../core/mock-backend/mock-backend.interceptor';
import { MOCK_SESSION_TOKEN, MOCK_STORE_KEY } from '../core/mock-backend/mock-store';
import type { MockData } from '../core/mock-backend/models/mock-data';
import { IngredientAdminService } from './ingredient-admin.service';
import { mockHandlers } from './ingredient-admin.service.mock';

const data: MockData = {
  drinks: [],
  ingredients: [
    { id: 1, name: 'Tequila', in_cabinet: true },
    { id: 2, name: 'Gin', in_cabinet: false },
  ],
  drink_ingredients: [],
  recipes: [],
  sessions: [MOCK_SESSION_TOKEN],
};

function setup(authenticated = true) {
  localStorage.clear();
  localStorage.setItem(MOCK_STORE_KEY, JSON.stringify(data));
  if (authenticated) localStorage.setItem(AUTH_TOKEN_KEY, MOCK_SESSION_TOKEN);
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      provideHttpClient(
        withInterceptors(
          createMockInterceptors({ apiBaseUrl: environment.apiBaseUrl, mockBackend: true }, [
            ...mockHandlers,
            ...authMockHandlers,
          ]),
        ),
      ),
    ],
  });
  return TestBed.inject(IngredientAdminService);
}

const stored = () =>
  (JSON.parse(localStorage.getItem(MOCK_STORE_KEY) as string) as MockData).ingredients;
const failure = (p: Promise<unknown>) => p.catch((e) => e as HttpErrorResponse);

describe('IngredientAdminService with admin ingredient Mock_Handlers', () => {
  it('GET /admin/ingredients returns all ingredients ordered by name', async () => {
    expect(await firstValueFrom(setup().getIngredients())).toEqual([
      { id: 2, name: 'Gin', in_cabinet: false },
      { id: 1, name: 'Tequila', in_cabinet: true },
    ]);
  });

  it('POST /admin/ingredients returns 201 with the created ingredient and persists it', async () => {
    const created = await firstValueFrom(setup().addIngredient({ name: ' Rum ' }));
    expect(created).toEqual({ id: 3, name: 'Rum', in_cabinet: false });
    expect(stored()).toContainEqual(created);
  });

  it('POST /admin/ingredients returns 409 {"error"} on a duplicate name and does not write', async () => {
    const err = (await failure(
      firstValueFrom(setup().addIngredient({ name: 'tequila' })),
    )) as HttpErrorResponse;
    expect(err.status).toBe(409);
    expect(err.error).toEqual({ error: 'Ingredient already exists' });
    expect(stored()).toHaveLength(2);
  });

  it('POST /admin/ingredients returns 400 when the name is missing', async () => {
    const err = (await failure(
      firstValueFrom(setup().addIngredient({ name: '  ' })),
    )) as HttpErrorResponse;
    expect(err.status).toBe(400);
    expect(err.error).toEqual({ error: 'name is required' });
  });

  it('PATCH /admin/ingredients/:id toggles in_cabinet and persists it', async () => {
    const updated = await firstValueFrom(setup().toggleIngredient(2));
    expect(updated).toEqual({ id: 2, name: 'Gin', in_cabinet: true });
    expect(stored().find((i) => i.id === 2)?.in_cabinet).toBe(true);
  });

  it('PATCH /admin/ingredients/:id returns 404 for an unknown id', async () => {
    const err = (await failure(firstValueFrom(setup().toggleIngredient(99)))) as HttpErrorResponse;
    expect(err.status).toBe(404);
    expect(err.error).toEqual({ error: 'Not found' });
  });

  it('returns 401 on all three endpoints without a valid token, discards the token, and leaves data unchanged', async () => {
    const service = setup(false);
    for (const call of [
      () => service.getIngredients(),
      () => service.addIngredient({ name: 'Rum' }),
      () => service.toggleIngredient(1),
    ]) {
      const err = (await failure(firstValueFrom(call()))) as HttpErrorResponse;
      expect(err.status).toBe(401);
      expect(err.error).toEqual({ error: 'Unauthorized' });
    }
    expect(stored()).toEqual(data.ingredients);
  });

  it('a 401 from a stale token triggers logout and clears the stored token', async () => {
    const service = setup(false);
    localStorage.setItem(AUTH_TOKEN_KEY, 'stale');
    const err = (await failure(firstValueFrom(service.getIngredients()))) as HttpErrorResponse;
    expect(err.status).toBe(401);
    await new Promise((r) => setTimeout(r, 50));
    expect(localStorage.getItem(AUTH_TOKEN_KEY)).toBeNull();
  });
});
