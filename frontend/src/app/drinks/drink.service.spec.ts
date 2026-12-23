import { HttpErrorResponse, provideHttpClient, withInterceptors } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { environment } from '../../environments/environment';
import { createMockInterceptors } from '../core/mock-backend/mock-backend.interceptor';
import { MOCK_STORE_KEY } from '../core/mock-backend/mock-store';
import type { MockData } from '../core/mock-backend/models/mock-data';
import { DrinkService } from './drink.service';
import { mockHandlers } from './drink.service.mock';

const data: MockData = {
  drinks: [
    { id: 1, name: 'Zed', image_url: null, abv: 10, is_favorite: true, recipe_type: 'inline' },
    {
      id: 2,
      name: 'Alpha',
      image_url: 'http://x/a.png',
      abv: 5,
      is_favorite: false,
      recipe_type: 'link',
    },
    { id: 3, name: 'Missing', image_url: null, abv: 0, is_favorite: false, recipe_type: 'inline' },
    { id: 4, name: 'Empty', image_url: null, abv: 0, is_favorite: false, recipe_type: 'inline' },
  ],
  ingredients: [
    { id: 1, name: 'Gin', in_cabinet: true },
    { id: 2, name: 'Lime', in_cabinet: true },
    { id: 3, name: 'Rum', in_cabinet: false },
  ],
  drink_ingredients: [
    { drink_id: 1, ingredient_id: 1 },
    { drink_id: 1, ingredient_id: 2 },
    { drink_id: 2, ingredient_id: 1 },
    { drink_id: 3, ingredient_id: 1 },
    { drink_id: 3, ingredient_id: 3 },
  ],
  recipes: [
    { drink_id: 1, instructions: 'Shake.', url: null },
    { drink_id: 2, instructions: null, url: 'http://r/a' },
  ],
  sessions: [],
};

function setup() {
  localStorage.clear();
  localStorage.setItem(MOCK_STORE_KEY, JSON.stringify(data));
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(
        withInterceptors(
          createMockInterceptors(
            { apiBaseUrl: environment.apiBaseUrl, mockBackend: true },
            mockHandlers,
          ),
        ),
      ),
    ],
  });
  return TestBed.inject(DrinkService);
}

describe('DrinkService with drink Mock_Handlers', () => {
  it('GET /drinks returns only fully available drinks as list items', async () => {
    const drinks = await firstValueFrom(setup().getDrinks());
    expect(drinks).toEqual([
      {
        id: 2,
        name: 'Alpha',
        image_url: 'http://x/a.png',
        abv: 5,
        is_favorite: false,
        recipe_type: 'link',
        ingredients: ['Gin'],
        url: 'http://r/a',
      },
      {
        id: 1,
        name: 'Zed',
        image_url: null,
        abv: 10,
        is_favorite: true,
        recipe_type: 'inline',
        ingredients: ['Gin', 'Lime'],
        url: null,
      },
    ]);
  });

  it('GET /drinks/:id returns detail with ingredient names, instructions and url', async () => {
    const drink = await firstValueFrom(setup().getDrink(1));
    expect(drink).toEqual({
      id: 1,
      name: 'Zed',
      image_url: null,
      abv: 10,
      is_favorite: true,
      recipe_type: 'inline',
      ingredients: ['Gin', 'Lime'],
      instructions: 'Shake.',
      url: null,
    });
  });

  it('GET /drinks/:id returns 404 {"error":"Not found"} for an unknown id', async () => {
    const err = (await firstValueFrom(setup().getDrink(99)).catch((e) => e)) as HttpErrorResponse;
    expect(err.status).toBe(404);
    expect(err.error).toEqual({ error: 'Not found' });
  });
});
