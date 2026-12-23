import * as fc from 'fast-check';
import { TestBed } from '@angular/core/testing';
import { DrinkCardComponent } from './drink-card.component';
import { readFileSync } from 'fs';
import { join } from 'path';
import { Drink } from '../models/drink';

const nonBlankName = fc.string({ minLength: 1, maxLength: 40 }).filter((s) => s.trim().length > 0);

const drinkArb: fc.Arbitrary<Drink> = fc.record({
  id: fc.integer({ min: 1, max: 100000 }),
  name: nonBlankName,
  image_url: fc.oneof(fc.constant(null), fc.constant(''), fc.webUrl()),
  abv: fc.integer({ min: 0, max: 1000 }),
  is_favorite: fc.boolean(),
  recipe_type: fc.constantFrom<'inline' | 'link'>('inline', 'link'),
});

function render(drink: Drink): HTMLElement {
  const fixture = TestBed.createComponent(DrinkCardComponent);
  fixture.componentRef.setInput('drink', drink);
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

describe('DrinkCardComponent', () => {
  beforeEach(() => TestBed.configureTestingModule({ imports: [DrinkCardComponent] }));

  /**
   * Feature: drink-menu-recipe-book, Property 2: Drink card renders required fields
   * **Validates: Requirements 1.3, 1.4**
   */
  it('renders name, image or placeholder, and ABV percentage for any drink', () => {
    fc.assert(
      fc.property(drinkArb, (drink) => {
        const el = render(drink);

        expect(el.querySelector('.drink-card__name')?.textContent).toBe(drink.name);
        expect(el.querySelector('.drink-card__abv')?.textContent).toContain(`${drink.abv / 10}%`);

        const img = el.querySelector('img');
        if (drink.image_url) {
          expect(img?.getAttribute('src')).toBe(drink.image_url);
          expect(el.querySelector('.drink-card__image--placeholder')).toBeNull();
        } else {
          expect(img).toBeNull();
          expect(el.querySelector('.drink-card__image--placeholder')).not.toBeNull();
        }
      }),
      { numRuns: 100 },
    );
  });

  describe('favorite star icon', () => {
    const base: Drink = {
      id: 1,
      name: 'Negroni',
      image_url: null,
      abv: 200,
      is_favorite: true,
      recipe_type: 'inline',
    };

    afterEach(() => document.documentElement.style.removeProperty('--icon-favorite'));

    it('renders the icon from the --icon-favorite token for a favorite drink', () => {
      document.documentElement.style.setProperty('--icon-favorite', '"fa-solid fa-star"');
      const icon = render(base).querySelector('.drink-card__favorite');
      expect(icon).not.toBeNull();
      expect(icon?.classList.contains('fa-solid')).toBe(true);
      expect(icon?.classList.contains('fa-star')).toBe(true);
    });

    it("renders the champagne-glasses icon from the New Year's Eve Theme override", () => {
      const css = readFileSync(join(process.cwd(), 'src/styles/themes/theme-new-years-eve.css'), 'utf8');
      const value = /--icon-favorite\s*:\s*([^;]+);/.exec(css)?.[1].trim() ?? '';
      document.documentElement.style.setProperty('--icon-favorite', value);
      const icon = render(base).querySelector('.drink-card__favorite');
      expect(icon?.classList.contains('fa-solid')).toBe(true);
      expect(icon?.classList.contains('fa-champagne-glasses')).toBe(true);
    });
    
    it('omits the icon for a non-favorite drink', () => {
      document.documentElement.style.setProperty('--icon-favorite', '"fa-solid fa-star"');
      expect(render({ ...base, is_favorite: false }).querySelector('.drink-card__favorite')).toBeNull();
    });
  });
});
