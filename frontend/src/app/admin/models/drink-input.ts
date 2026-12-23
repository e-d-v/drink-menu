/** Request body for `POST /admin/drinks` and `PUT /admin/drinks/:id`. */
export interface DrinkInput {
  name: string;
  image_url?: string | null;
  /** Integer 0 to 1000 (tenths of a percent). */
  abv: number;
  recipe_type: 'inline' | 'link';
  is_favorite?: boolean;
  /** Ingredient ids, names, or `{ id }` / `{ name }` objects. At least one is required. */
  ingredients: (number | string | { id?: number; name?: string })[];
  /** Required when `recipe_type` is `inline`. */
  instructions?: string | null;
  /** Required when `recipe_type` is `link`. */
  url?: string | null;
}
