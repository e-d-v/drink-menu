export const MOCK_STORE_KEY = 'drink-menu-mock-store';
export const MOCK_SESSION_TOKEN = 'mock-session';

export interface MockDrink {
  id: number;
  name: string;
  image_url: string | null;
  abv: number;
  is_favorite: boolean;
  recipe_type: 'inline' | 'link';
}
export interface MockIngredient {
  id: number;
  name: string;
  in_cabinet: boolean;
}
export interface MockDrinkIngredient {
  drink_id: number;
  ingredient_id: number;
}
export interface MockRecipe {
  drink_id: number;
  instructions: string | null;
  url: string | null;
}

/** The single persisted document, using the same JSON shapes as the API. */
export interface MockData {
  drinks: MockDrink[];
  ingredients: MockIngredient[];
  drink_ingredients: MockDrinkIngredient[];
  recipes: MockRecipe[];
  sessions: string[];
}

export interface MockAdminCredentials {
  username: string;
  password: string;
}

export function emptyMockData(): MockData {
  return { drinks: [], ingredients: [], drink_ingredients: [], recipes: [], sessions: [] };
}

function isValidData(value: unknown): value is MockData {
  if (typeof value !== 'object' || value === null) return false;
  const v = value as Record<string, unknown>;
  return ['drinks', 'ingredients', 'drink_ingredients', 'recipes', 'sessions'].every((k) =>
    Array.isArray(v[k]),
  );
}

export class MockStore {
  private data: MockData;

  constructor(
    private readonly admin?: MockAdminCredentials,
    private readonly storage: Storage = localStorage,
  ) {
    this.data = this.read();
  }

  /** Current data. Mutate it, then call `save()`. */
  get state(): MockData {
    return this.data;
  }

  /** Reloads from storage, creating an empty valid store when the key is absent or invalid. */
  private read(): MockData {
    const raw = this.storage.getItem(MOCK_STORE_KEY);
    if (raw !== null) {
      try {
        const parsed: unknown = JSON.parse(raw);
        if (isValidData(parsed)) return parsed;
      } catch {
        // fall through to blank store
      }
    }
    const blank = emptyMockData();
    this.storage.setItem(MOCK_STORE_KEY, JSON.stringify(blank));
    return blank;
  }

  save(): void {
    this.storage.setItem(MOCK_STORE_KEY, JSON.stringify(this.data));
  }

  nextId(items: { id: number }[]): number {
    return items.reduce((max, i) => Math.max(max, i.id), 0) + 1;
  }

  /** Returns the session token when the credentials match `mockAdmin`, otherwise null. */
  login(username: string, password: string): string | null {
    if (!this.admin || username !== this.admin.username || password !== this.admin.password) {
      return null;
    }
    if (!this.data.sessions.includes(MOCK_SESSION_TOKEN)) {
      this.data.sessions.push(MOCK_SESSION_TOKEN);
      this.save();
    }
    return MOCK_SESSION_TOKEN;
  }

  logout(token: string): void {
    this.data.sessions = this.data.sessions.filter((t) => t !== token);
    this.save();
  }

  isValidSession(token: string | null): boolean {
    return token !== null && this.data.sessions.includes(token);
  }
}
