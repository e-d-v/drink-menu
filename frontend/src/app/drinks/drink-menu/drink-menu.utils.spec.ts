import * as fc from 'fast-check';
import type { DrinkListItem } from '../models/drink-list-item';
import { filterByIngredients } from './drink-menu.utils';

const ingredientName = fc.constantFrom('Tequila', 'Triple Sec', 'Lime Juice', 'Rum', 'Gin', 'Soda', 'Mint');

const drinkArb: fc.Arbitrary<DrinkListItem> = fc.record({
  id: fc.integer({ min: 1, max: 10000 }),
  name: fc.string({ minLength: 1, maxLength: 20 }),
  image_url: fc.constant(null),
  abv: fc.integer({ min: 0, max: 1000 }),
  is_favorite: fc.boolean(),
  recipe_type: fc.constantFrom('inline' as const, 'link' as const),
  ingredients: fc.uniqueArray(ingredientName, { minLength: 1, maxLength: 5 }),
  url: fc.constant(null),
});

describe('filterByIngredients', () => {
  /**
   * Feature: drink-menu-recipe-book, Property 3: Ingredient filter correctness
   * **Validates: Requirements 2.2**
   */
  it('returns only drinks containing every selected ingredient', () => {
    fc.assert(
      fc.property(
        fc.array(drinkArb, { maxLength: 20 }),
        fc.uniqueArray(ingredientName, { minLength: 1, maxLength: 4 }),
        (drinks, selected) => {
          const result = filterByIngredients(drinks, selected);
          const expected = drinks.filter((d) => selected.every((s) => d.ingredients.includes(s)));
          expect(result.every((d) => selected.every((s) => d.ingredients.includes(s)))).toBe(true);
          // Nothing matching is dropped, and nothing is invented.
          expect(result).toEqual(expected);
        },
      ),
      { numRuns: 100 },
    );
  });
});
