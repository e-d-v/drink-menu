import { mockHandlers as ingredientAdminMockHandlers } from '../../admin/ingredient-admin.service.mock';
import { mockHandlers as recipeAdminMockHandlers } from '../../admin/recipe-admin.service.mock';
import { mockHandlers as authMockHandlers } from '../../auth/auth.service.mock';
import { mockHandlers as drinkMockHandlers } from '../../drinks/drink.service.mock';
import { mockHandlers as ingredientMockHandlers } from '../../ingredients/ingredient.service.mock';
import { MockHandler } from './mock-backend.router';

/**
 * Collected Mock_Handlers. Each service's `*.mock.ts` module exports a `mockHandlers` array that is spread in here.
 * Only loaded through a dynamic import when `mockBackend` is true.
 */
export const mockHandlers: MockHandler[] = [...authMockHandlers, ...drinkMockHandlers, ...ingredientMockHandlers,
  ...ingredientAdminMockHandlers,
  ...recipeAdminMockHandlers,
];
