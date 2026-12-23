import { HttpResponse } from '@angular/common/http';
import type { MockHandler } from '../core/mock-backend/mock-backend.router';
import type { MockStore } from '../core/mock-backend/mock-store';
import type { MockDrink } from '../core/mock-backend/models/mock-drink';

const json = (url: string, status: number, body: unknown, statusText = '') =>
  new HttpResponse({ status, statusText, url, body });

const badRequest = (url: string, error: string) => json(url, 400, { error }, 'Bad Request');
const notFound = (url: string) => json(url, 404, { error: 'Not found' }, 'Not Found');

interface ParsedDrink {
  name: string;
  image_url: string | null;
  abv: number;
  recipe_type: 'inline' | 'link';
  is_favorite: boolean;
  instructions: string | null;
  url: string | null;
}

/** Same rules as the API's drink payload validation. Returns the parsed fields or an error message. */
function parseDrink(body: Record<string, unknown>): ParsedDrink | string {
  const rawName = body['name'];
  if (typeof rawName !== 'string' || !rawName.trim()) return 'name is required';
  const name = rawName.trim();
  if (name.length > 255) return 'name must be at most 255 characters';

  const imageUrl = body['image_url'] ?? null;
  if (imageUrl !== null && typeof imageUrl !== 'string') return 'image_url must be a string';
  if (typeof imageUrl === 'string' && imageUrl.length > 2048) {
    return 'image_url must be at most 2048 characters';
  }

  const abv = body['abv'];
  if (typeof abv !== 'number') return 'abv is required';
  if (!Number.isInteger(abv)) return 'abv must be an integer';
  if (abv < 0 || abv > 1000) return 'abv must be between 0 and 1000';

  const recipeType = body['recipe_type'];
  if (recipeType !== 'inline' && recipeType !== 'link') {
    return "recipe_type must be 'inline' or 'link'";
  }

  const isFavorite = body['is_favorite'] ?? false;
  if (typeof isFavorite !== 'boolean') return 'is_favorite must be a boolean';

  let instructions: string | null = null;
  let url: string | null = null;
  if (recipeType === 'inline') {
    const raw = body['instructions'];
    if (typeof raw !== 'string' || !raw.trim()) return 'instructions is required';
    instructions = raw;
  } else {
    const raw = body['url'];
    if (typeof raw !== 'string' || !raw.trim()) return 'url is required';
    url = raw.trim();
    if (url.length > 2048) return 'url must be at most 2048 characters';
  }

  return {
    name,
    image_url: imageUrl,
    abv,
    recipe_type: recipeType,
    is_favorite: isFavorite,
    instructions,
    url,
  };
}

/** Resolves ingredient ids, names, or `{ id }` / `{ name }` objects to unique ingredient ids; null when invalid. */
function resolveIngredientIds(store: MockStore, entries: unknown): number[] | null {
  if (!Array.isArray(entries) || entries.length === 0) return null;
  const ids: number[] = [];
  for (const entry of entries) {
    let found;
    if (typeof entry === 'number') {
      found = store.state.ingredients.find((i) => i.id === entry);
    } else if (typeof entry === 'string') {
      found = store.state.ingredients.find((i) => i.name === entry.trim());
    } else if (typeof entry === 'object' && entry !== null) {
      const { id, name } = entry as { id?: unknown; name?: unknown };
      if (typeof id === 'number') found = store.state.ingredients.find((i) => i.id === id);
      else if (typeof name === 'string') {
        found = store.state.ingredients.find((i) => i.name === name.trim());
      }
    }
    if (!found) return null;
    if (!ids.includes(found.id)) ids.push(found.id);
  }
  return ids;
}

const toListItem = (d: MockDrink): MockDrink => ({
  id: d.id,
  name: d.name,
  image_url: d.image_url,
  abv: d.abv,
  is_favorite: d.is_favorite,
  recipe_type: d.recipe_type,
});

function toDetail(store: MockStore, drink: MockDrink) {
  const recipe = store.state.recipes.find((r) => r.drink_id === drink.id);
  const names = store.state.drink_ingredients
    .filter((di) => di.drink_id === drink.id)
    .map((di) => store.state.ingredients.find((i) => i.id === di.ingredient_id)?.name)
    .filter((n): n is string => n !== undefined);
  return {
    ...toListItem(drink),
    ingredients: names,
    instructions: recipe?.instructions ?? null,
    url: recipe?.url ?? null,
  };
}

const findDrink = (store: MockStore, rawId: string) =>
  /^\d+$/.test(rawId) ? store.state.drinks.find((d) => d.id === Number(rawId)) : undefined;

/**
 * Mock_Handlers for `RecipeAdminService`.
 * The router returns 401 for `/admin/*` paths without a valid mock session before these run.
 */
export const mockHandlers: MockHandler[] = [
  {
    method: 'GET',
    pattern: '/admin/drinks',
    handler: ({ request, store }) =>
      json(
        request.url,
        200,
        [...store.state.drinks].sort((a, b) => a.name.localeCompare(b.name)).map(toListItem),
      ),
  },
  {
    method: 'POST',
    pattern: '/admin/drinks',
    handler: ({ request, store }) => {
      const body = (request.body ?? {}) as Record<string, unknown>;
      const parsed = parseDrink(body);
      if (typeof parsed === 'string') return badRequest(request.url, parsed);
      const ingredientIds = resolveIngredientIds(store, body['ingredients']);
      if (!ingredientIds) {
        return badRequest(request.url, 'at least one valid ingredient is required');
      }
      const drink: MockDrink = {
        id: store.nextId(store.state.drinks),
        name: parsed.name,
        image_url: parsed.image_url,
        abv: parsed.abv,
        is_favorite: parsed.is_favorite,
        recipe_type: parsed.recipe_type,
      };
      store.state.drinks.push(drink);
      store.state.drink_ingredients.push(
        ...ingredientIds.map((ingredient_id) => ({ drink_id: drink.id, ingredient_id })),
      );
      store.state.recipes.push({
        drink_id: drink.id,
        instructions: parsed.instructions,
        url: parsed.url,
      });
      store.save();
      return json(request.url, 201, toDetail(store, drink));
    },
  },
  {
    method: 'PUT',
    pattern: '/admin/drinks/:id',
    handler: ({ request, params, store }) => {
      const body = (request.body ?? {}) as Record<string, unknown>;
      const parsed = parseDrink(body);
      if (typeof parsed === 'string') return badRequest(request.url, parsed);
      const drink = findDrink(store, params['id']);
      if (!drink) return notFound(request.url);
      const ingredientIds = resolveIngredientIds(store, body['ingredients']);
      if (!ingredientIds) {
        return badRequest(request.url, 'at least one valid ingredient is required');
      }
      drink.name = parsed.name;
      drink.image_url = parsed.image_url;
      drink.abv = parsed.abv;
      drink.is_favorite = parsed.is_favorite;
      drink.recipe_type = parsed.recipe_type;
      store.state.drink_ingredients = [
        ...store.state.drink_ingredients.filter((di) => di.drink_id !== drink.id),
        ...ingredientIds.map((ingredient_id) => ({ drink_id: drink.id, ingredient_id })),
      ];
      const recipe = store.state.recipes.find((r) => r.drink_id === drink.id);
      if (recipe) {
        recipe.instructions = parsed.instructions;
        recipe.url = parsed.url;
      } else {
        store.state.recipes.push({
          drink_id: drink.id,
          instructions: parsed.instructions,
          url: parsed.url,
        });
      }
      store.save();
      return json(request.url, 200, toDetail(store, drink));
    },
  },
  {
    method: 'DELETE',
    pattern: '/admin/drinks/:id',
    handler: ({ request, params, store }) => {
      const drink = findDrink(store, params['id']);
      if (!drink) return notFound(request.url);
      store.state.drinks = store.state.drinks.filter((d) => d.id !== drink.id);
      store.state.drink_ingredients = store.state.drink_ingredients.filter(
        (di) => di.drink_id !== drink.id,
      );
      store.state.recipes = store.state.recipes.filter((r) => r.drink_id !== drink.id);
      store.save();
      return json(request.url, 200, { message: 'Deleted' });
    },
  },
];
