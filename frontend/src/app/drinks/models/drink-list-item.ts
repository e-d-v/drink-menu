import type { Drink } from './drink';
/** `GET /drinks` item: carries ingredient names (filtering) and the link URL (redirect). */
export interface DrinkListItem extends Drink {
  /** Ingredient names. */
  ingredients: string[];
  /** Stored URL for `link` recipes, otherwise null. */
  url: string | null;
}
