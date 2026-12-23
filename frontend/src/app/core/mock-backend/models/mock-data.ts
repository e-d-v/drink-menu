import type { MockDrink } from './mock-drink';
import type { MockDrinkIngredient } from './mock-drink-ingredient';
import type { MockIngredient } from './mock-ingredient';
import type { MockRecipe } from './mock-recipe';

/** The single persisted document, using the same JSON shapes as the API. */
export interface MockData {
  drinks: MockDrink[];
  ingredients: MockIngredient[];
  drink_ingredients: MockDrinkIngredient[];
  recipes: MockRecipe[];
  sessions: string[];
}
