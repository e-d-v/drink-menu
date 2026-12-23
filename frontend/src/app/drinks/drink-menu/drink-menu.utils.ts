import type { DrinkListItem } from '../models/drink-list-item';

export type SortOrder = 'default' | 'abv-asc' | 'abv-desc';

/** Keeps only drinks whose ingredient list contains every selected ingredient. */
export function filterByIngredients(
  drinks: readonly DrinkListItem[],
  selected: readonly string[],
): DrinkListItem[] {
  if (selected.length === 0) return [...drinks];
  return drinks.filter((d) => selected.every((name) => d.ingredients.includes(name)));
}

function sortGroup(group: DrinkListItem[], order: SortOrder): DrinkListItem[] {
  if (order === 'abv-asc') return group.sort((a, b) => a.abv - b.abv);
  if (order === 'abv-desc') return group.sort((a, b) => b.abv - a.abv);
  return group;
}

/** Favorites first; each group is ordered by the active sort (default keeps input order). */
export function orderDrinks(drinks: readonly DrinkListItem[], order: SortOrder): DrinkListItem[] {
  const favorites = drinks.filter((d) => d.is_favorite);
  const others = drinks.filter((d) => !d.is_favorite);
  return [...sortGroup(favorites, order), ...sortGroup(others, order)];
}
