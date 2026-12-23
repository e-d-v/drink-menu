import * as fc from 'fast-check';
import type { DrinkListItem } from '../models/drink-list-item';
import { filterByIngredients, orderDrinks, type SortOrder } from './drink-menu.utils';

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

describe('orderDrinks', () => {
  /**
   * Feature: drink-menu-recipe-book, Property 22: Favorite pinning and group sorting
   * **Validates: Requirements 12.1, 12.2**
   */
  it('Property 22: pins favorites first and sorts each group by the active order', () => {
    const uniqueDrinks = fc.uniqueArray(drinkArb, { selector: (d) => d.id, maxLength: 25 });
    const sortOrder = fc.constantFrom<SortOrder>('default', 'abv-asc', 'abv-desc');
    fc.assert(
      fc.property(uniqueDrinks, sortOrder, (drinks, order) => {
        const result = orderDrinks(drinks, order);
        expect(result).toHaveLength(drinks.length);
        expect(new Set(result.map((d) => d.id))).toEqual(new Set(drinks.map((d) => d.id)));

        // Every favorite precedes every non-favorite.
        const firstOther = result.findIndex((d) => !d.is_favorite);
        if (firstOther !== -1) {
          expect(result.slice(firstOther).some((d) => d.is_favorite)).toBe(false);
        }

        // Each group follows the selected sort order.
        for (const group of [result.filter((d) => d.is_favorite), result.filter((d) => !d.is_favorite)]) {
          const abvs = group.map((d) => d.abv);
          if (order === 'abv-asc') {
            expect(abvs).toEqual([...abvs].sort((a, b) => a - b));
          } else if (order === 'abv-desc') {
            expect(abvs).toEqual([...abvs].sort((a, b) => b - a));
          } else {
            const inputIds = drinks.filter((d) => d.is_favorite === group[0]?.is_favorite).map((d) => d.id);
            expect(group.map((d) => d.id)).toEqual(inputIds);
          }
        }
      }),
      { numRuns: 100 },
    );
  });
});
