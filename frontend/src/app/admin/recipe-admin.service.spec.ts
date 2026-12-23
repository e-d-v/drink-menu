import { HttpErrorResponse, provideHttpClient, withInterceptors } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { environment } from '../../environments/environment';
import { AUTH_TOKEN_KEY } from '../auth/auth.service';
import { mockHandlers as authMockHandlers } from '../auth/auth.service.mock';
import { createMockInterceptors } from '../core/mock-backend/mock-backend.interceptor';
import { MOCK_SESSION_TOKEN, MOCK_STORE_KEY } from '../core/mock-backend/mock-store';
import type { MockData } from '../core/mock-backend/models/mock-data';
import type { DrinkInput } from './models/drink-input';
import { RecipeAdminService } from './recipe-admin.service';
import { mockHandlers } from './recipe-admin.service.mock';

const data: MockData = {
  drinks: [
    { id: 1, name: 'Margarita', image_url: null, abv: 150, is_favorite: false, recipe_type: 'inline' },
    { id: 2, name: 'Gin Tonic', image_url: 'http://x/y.png', abv: 100, is_favorite: true, recipe_type: 'link' },
  ],
  ingredients: [
    { id: 1, name: 'Tequila', in_cabinet: true },
    { id: 2, name: 'Gin', in_cabinet: false },
  ],
  drink_ingredients: [
    { drink_id: 1, ingredient_id: 1 },
    { drink_id: 2, ingredient_id: 2 },
  ],
  recipes: [
    { drink_id: 1, instructions: 'Shake', url: null },
    { drink_id: 2, instructions: null, url: 'http://recipes/gt' },
  ],
  sessions: [MOCK_SESSION_TOKEN],
};

const valid: DrinkInput = {
  name: ' Daiquiri ',
  abv: 120,
  recipe_type: 'inline',
  is_favorite: true,
  ingredients: [1, 'Gin'],
  instructions: 'Shake\nStrain',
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
  return TestBed.inject(RecipeAdminService);
}

const store = () => JSON.parse(localStorage.getItem(MOCK_STORE_KEY) as string) as MockData;
const failure = (p: Promise<unknown>) => p.catch((e) => e as HttpErrorResponse);

describe('RecipeAdminService with admin drink Mock_Handlers', () => {
  it('GET /admin/drinks returns all drinks as list items including is_favorite, ordered by name', async () => {
    expect(await firstValueFrom(setup().getDrinks())).toEqual([
      { id: 2, name: 'Gin Tonic', image_url: 'http://x/y.png', abv: 100, is_favorite: true, recipe_type: 'link' },
      { id: 1, name: 'Margarita', image_url: null, abv: 150, is_favorite: false, recipe_type: 'inline' },
    ]);
  });

  it('POST /admin/drinks returns the created drink detail and persists it', async () => {
    const created = await firstValueFrom(setup().createDrink(valid));
    expect(created).toEqual({
      id: 3,
      name: 'Daiquiri',
      image_url: null,
      abv: 120,
      is_favorite: true,
      recipe_type: 'inline',
      ingredients: ['Tequila', 'Gin'],
      instructions: 'Shake\nStrain',
      url: null,
    });
    const s = store();
    expect(s.drinks).toHaveLength(3);
    expect(s.drink_ingredients.filter((di) => di.drink_id === 3)).toHaveLength(2);
    expect(s.recipes).toContainEqual({ drink_id: 3, instructions: 'Shake\nStrain', url: null });
  });

  it('POST /admin/drinks defaults is_favorite to false and accepts a link recipe', async () => {
    const created = await firstValueFrom(
      setup().createDrink({ name: 'Link', abv: 0, recipe_type: 'link', ingredients: [2], url: 'http://a/b' }),
    );
    expect(created.is_favorite).toBe(false);
    expect(created.url).toBe('http://a/b');
    expect(created.instructions).toBeNull();
  });

  it.each<[string, Partial<DrinkInput> | Record<string, unknown>, string]>([
    ['missing name', { name: '' }, 'name is required'],
    ['missing abv', { abv: undefined }, 'abv is required'],
    ['abv above 1000', { abv: 1001 }, 'abv must be between 0 and 1000'],
    ['abv below 0', { abv: -1 }, 'abv must be between 0 and 1000'],
    ['bad recipe_type', { recipe_type: 'other' }, "recipe_type must be 'inline' or 'link'"],
    ['missing instructions', { instructions: '' }, 'instructions is required'],
    ['empty ingredients', { ingredients: [] }, 'at least one valid ingredient is required'],
    ['unknown ingredient', { ingredients: [99] }, 'at least one valid ingredient is required'],
  ])('POST /admin/drinks returns 400 for %s and does not write', async (_label, patch, message) => {
    const err = (await failure(
      firstValueFrom(setup().createDrink({ ...valid, ...patch } as DrinkInput)),
    )) as HttpErrorResponse;
    expect(err.status).toBe(400);
    expect(err.error).toEqual({ error: message });
    expect(store()).toEqual(data);
  });

  it('PUT /admin/drinks/:id updates the drink, ingredients, and recipe, switching recipe type', async () => {
    const updated = await firstValueFrom(
      setup().updateDrink(1, {
        name: 'Margarita 2',
        abv: 200,
        recipe_type: 'link',
        is_favorite: true,
        ingredients: ['Gin'],
        url: 'http://z',
      }),
    );
    expect(updated).toEqual({
      id: 1,
      name: 'Margarita 2',
      image_url: null,
      abv: 200,
      is_favorite: true,
      recipe_type: 'link',
      ingredients: ['Gin'],
      instructions: null,
      url: 'http://z',
    });
    const s = store();
    expect(s.drink_ingredients.filter((di) => di.drink_id === 1)).toEqual([
      { drink_id: 1, ingredient_id: 2 },
    ]);
    expect(s.recipes.find((r) => r.drink_id === 1)).toEqual({
      drink_id: 1,
      instructions: null,
      url: 'http://z',
    });
  });

  it('PUT /admin/drinks/:id returns 404 for an unknown id and 400 for an invalid body', async () => {
    const service = setup();
    const missing = (await failure(firstValueFrom(service.updateDrink(99, valid)))) as HttpErrorResponse;
    expect(missing.status).toBe(404);
    expect(missing.error).toEqual({ error: 'Not found' });
    const invalid = (await failure(
      firstValueFrom(service.updateDrink(1, { ...valid, name: '' })),
    )) as HttpErrorResponse;
    expect(invalid.status).toBe(400);
    expect(store()).toEqual(data);
  });

  it('DELETE /admin/drinks/:id removes the drink, its links, and its recipe', async () => {
    expect(await firstValueFrom(setup().deleteDrink(1))).toEqual({ message: 'Deleted' });
    const s = store();
    expect(s.drinks.map((d) => d.id)).toEqual([2]);
    expect(s.drink_ingredients.every((di) => di.drink_id !== 1)).toBe(true);
    expect(s.recipes.every((r) => r.drink_id !== 1)).toBe(true);
  });

  it('DELETE /admin/drinks/:id returns 404 for an unknown id', async () => {
    const err = (await failure(firstValueFrom(setup().deleteDrink(99)))) as HttpErrorResponse;
    expect(err.status).toBe(404);
    expect(err.error).toEqual({ error: 'Not found' });
    expect(store()).toEqual(data);
  });

  it('returns 401 on all four endpoints without a valid token and leaves data unchanged', async () => {
    const service = setup(false);
    for (const call of [
      () => service.getDrinks(),
      () => service.createDrink(valid),
      () => service.updateDrink(1, valid),
      () => service.deleteDrink(1),
    ]) {
      const err = (await failure(firstValueFrom(call()))) as HttpErrorResponse;
      expect(err.status).toBe(401);
      expect(err.error).toEqual({ error: 'Unauthorized' });
    }
    expect(store()).toEqual(data);
  });

  it('a 401 from a stale token triggers logout and clears the stored token', async () => {
    const service = setup(false);
    localStorage.setItem(AUTH_TOKEN_KEY, 'stale');
    const err = (await failure(firstValueFrom(service.getDrinks()))) as HttpErrorResponse;
    expect(err.status).toBe(401);
    await new Promise((r) => setTimeout(r, 50));
    expect(localStorage.getItem(AUTH_TOKEN_KEY)).toBeNull();
  });
});
