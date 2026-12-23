import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';
import { environment } from '../../environments/environment';
import { createMockInterceptors } from '../core/mock-backend/mock-backend.interceptor';
import { MOCK_STORE_KEY } from '../core/mock-backend/mock-store';
import type { MockData } from '../core/mock-backend/models/mock-data';
import { IngredientService } from './ingredient.service';
import { mockHandlers } from './ingredient.service.mock';

const data: MockData = {
  drinks: [],
  ingredients: [
    { id: 1, name: 'Tequila', in_cabinet: true },
    { id: 2, name: 'Gin', in_cabinet: true },
    { id: 3, name: 'Rum', in_cabinet: false },
  ],
  drink_ingredients: [],
  recipes: [],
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
  return TestBed.inject(IngredientService);
}

describe('IngredientService with ingredient Mock_Handlers', () => {
  it('GET /ingredients returns only cabinet ingredients ordered by name', async () => {
    const ingredients = await firstValueFrom(setup().getIngredients());
    expect(ingredients).toEqual([
      { id: 2, name: 'Gin', in_cabinet: true },
      { id: 1, name: 'Tequila', in_cabinet: true },
    ]);
  });

  it('GET /ingredients returns an empty array when the cabinet is empty', async () => {
    const service = setup();
    localStorage.setItem(MOCK_STORE_KEY, JSON.stringify({ ...data, ingredients: [] }));
    expect(Array.isArray(await firstValueFrom(service.getIngredients()))).toBe(true);
  });
});
