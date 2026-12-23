export interface MockDrink {
  id: number;
  name: string;
  image_url: string | null;
  abv: number;
  is_favorite: boolean;
  recipe_type: 'inline' | 'link';
}
