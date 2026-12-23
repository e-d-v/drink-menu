import { HttpResponse } from '@angular/common/http';
import type { MockHandler } from '../core/mock-backend/mock-backend.router';
import type { MockStore } from '../core/mock-backend/mock-store';
import type { MockDrink } from '../core/mock-backend/models/mock-drink';

const toBase = (d: MockDrink): MockDrink => ({
  id: d.id,
  name: d.name,
  image_url: d.image_url,
  abv: d.abv,
  is_favorite: d.is_favorite,
  recipe_type: d.recipe_type,
});

const ingredientNames = (store: MockStore, drinkId: number): string[] =>
  store.state.drink_ingredients
    .filter((di) => di.drink_id === drinkId)
    .map((di) => store.state.ingredients.find((i) => i.id === di.ingredient_id)?.name)
    .filter((n): n is string => n !== undefined);

/** Mock_Handlers for `DrinkService`. */
export const mockHandlers: MockHandler[] = [
  {
    method: 'GET',
    pattern: '/drinks',
    handler: ({ request, store }) => {
      const { drinks, ingredients, drink_ingredients, recipes } = store.state;
      const available = drinks
        .filter((d) => {
          const links = drink_ingredients.filter((di) => di.drink_id === d.id);
          return (
            links.length > 0 &&
            links.every(
              (di) => ingredients.find((i) => i.id === di.ingredient_id)?.in_cabinet === true,
            )
          );
        })
        .sort((a, b) => a.name.localeCompare(b.name))
        .map((d) => ({
          ...toBase(d),
          ingredients: ingredientNames(store, d.id),
          url: recipes.find((r) => r.drink_id === d.id)?.url ?? null,
        }));
      return new HttpResponse({ status: 200, url: request.url, body: available });
    },
  },
  {
    method: 'GET',
    pattern: '/drinks/:id',
    handler: ({ request, params, store }) => {
      const { drinks, ingredients, drink_ingredients, recipes } = store.state;
      const drink = /^\d+$/.test(params['id'])
        ? drinks.find((d) => d.id === Number(params['id']))
        : undefined;
      if (!drink) {
        return new HttpResponse({
          status: 404,
          statusText: 'Not Found',
          url: request.url,
          body: { error: 'Not found' },
        });
      }
      const recipe = recipes.find((r) => r.drink_id === drink.id);
      const names = drink_ingredients
        .filter((di) => di.drink_id === drink.id)
        .map((di) => ingredients.find((i) => i.id === di.ingredient_id)?.name)
        .filter((n): n is string => n !== undefined);
      return new HttpResponse({
        status: 200,
        url: request.url,
        body: {
          ...toBase(drink),
          ingredients: names,
          instructions: recipe?.instructions ?? null,
          url: recipe?.url ?? null,
        },
      });
    },
  },
];
