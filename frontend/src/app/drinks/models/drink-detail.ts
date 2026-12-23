import type { Drink } from './drink';

export interface DrinkDetail extends Drink {
  /** Ingredient names. */
  ingredients: string[];
  instructions: string | null;
  url: string | null;
}
