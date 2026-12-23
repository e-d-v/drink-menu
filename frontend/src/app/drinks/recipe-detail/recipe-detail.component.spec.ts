import { readFileSync } from 'fs';
import { join } from 'path';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router } from '@angular/router';
import * as fc from 'fast-check';
import { HttpErrorResponse } from '@angular/common/http';
import { of, throwError } from 'rxjs';
import { ErrorNotificationService } from '../../shared/error-notification/error-notification.service';
import { DrinkService } from '../drink.service';
import type { DrinkDetail } from '../models/drink-detail';
import { RecipeDetailComponent } from './recipe-detail.component';

const text = fc.string({ minLength: 1, maxLength: 30 }).filter((s) => s.trim().length > 0);

const inlineDrinkArb: fc.Arbitrary<DrinkDetail> = fc.record({
  id: fc.integer({ min: 1, max: 10000 }),
  name: text,
  image_url: fc.webUrl(),
  abv: fc.integer({ min: 0, max: 1000 }),
  is_favorite: fc.boolean(),
  recipe_type: fc.constant('inline' as const),
  ingredients: fc.array(text, { minLength: 1, maxLength: 6 }),
  instructions: text,
  url: fc.constant(null),
});

function render(drink: DrinkDetail): HTMLElement {
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({
    imports: [RecipeDetailComponent],
    providers: [
      { provide: DrinkService, useValue: { getDrink: () => of(drink) } },
      { provide: ActivatedRoute, useValue: { snapshot: { paramMap: { get: () => String(drink.id) } } } },
      { provide: Router, useValue: { navigate: jest.fn() } },
      { provide: ErrorNotificationService, useValue: { show: jest.fn() } },
    ],
  });
  const fixture = TestBed.createComponent(RecipeDetailComponent);
  fixture.detectChanges();
  return fixture.nativeElement as HTMLElement;
}

describe('RecipeDetailComponent', () => {
  /**
   * Feature: drink-menu-recipe-book, Property 4: Inline recipe detail renders all fields
   * **Validates: Requirements 3.1**
   */
  it('renders name, image, ABV, ingredients and instructions for any inline drink', () => {
    fc.assert(
      fc.property(inlineDrinkArb, (drink) => {
        const el = render(drink);
        expect(el.querySelector('.recipe-detail__name')?.textContent).toBe(drink.name);
        expect(el.querySelector('img.recipe-detail__image')?.getAttribute('src')).toBe(drink.image_url);
        expect(el.querySelector('.recipe-detail__abv')?.textContent).toContain(`${drink.abv / 10}%`);
        const items = Array.from(el.querySelectorAll('.recipe-detail__ingredients li')).map((li) => li.textContent);
        expect(items).toEqual(drink.ingredients);
        expect(el.querySelector('.recipe-detail__instructions')?.textContent).toBe(drink.instructions);
      }),
      { numRuns: 100 },
    );
  });

  /**
   * Feature: drink-menu-recipe-book, Property 5: Newline rendering in instructions
   * **Validates: Requirements 3.2**
   */
  it('preserves every newline in instructions and styles them as visual line breaks', () => {
    const baseDrink: DrinkDetail = {
      id: 1,
      name: 'Negroni',
      image_url: 'http://example.com/a.png',
      abv: 200,
      is_favorite: false,
      recipe_type: 'inline',
      ingredients: ['Gin'],
      instructions: '',
      url: null,
    };
    const line = text.filter((s) => !/[\r\n]/.test(s));
    const multiline = fc.array(line, { minLength: 2, maxLength: 6 }).map((ls) => ls.join('\n'));
    // jsdom does not apply component stylesheets, so verify the rule from the SCSS source.
    const scss = readFileSync(join(__dirname, 'recipe-detail.component.scss'), 'utf8');
    expect(scss).toMatch(/\.recipe-detail__instructions\s*\{[^}]*white-space:\s*pre-(line|wrap)/);
    fc.assert(
      fc.property(multiline, (instructions) => {
        const el = render({ ...baseDrink, instructions });
        const rendered = el.querySelector('.recipe-detail__instructions')?.textContent ?? '';
        expect(rendered).toBe(instructions);
        expect(rendered.split('\n').length).toBe(instructions.split('\n').length);
      }),
      { numRuns: 100 },
    );
  });

  it('navigates to the menu when the back button is pressed', () => {
    const navigate = jest.fn();
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      imports: [RecipeDetailComponent],
      providers: [
        {
          provide: DrinkService,
          useValue: {
            getDrink: () =>
              of({
                id: 1,
                name: 'Negroni',
                image_url: null,
                abv: 200,
                is_favorite: false,
                recipe_type: 'inline',
                ingredients: ['Gin'],
                instructions: 'Stir',
                url: null,
              } as DrinkDetail),
          },
        },
        { provide: ActivatedRoute, useValue: { snapshot: { paramMap: { get: () => '1' } } } },
        { provide: Router, useValue: { navigate } },
        { provide: ErrorNotificationService, useValue: { show: jest.fn() } },
      ],
    });
    const fixture = TestBed.createComponent(RecipeDetailComponent);
    fixture.detectChanges();
    (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('.recipe-detail__back')!.click();
    expect(navigate).toHaveBeenCalledWith(['/']);
  });

  it('navigates back to the menu on a 404', () => {
    const navigate = jest.fn();
    const show = jest.fn();
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      imports: [RecipeDetailComponent],
      providers: [
        {
          provide: DrinkService,
          useValue: { getDrink: () => throwError(() => new HttpErrorResponse({ status: 404 })) },
        },
        { provide: ActivatedRoute, useValue: { snapshot: { paramMap: { get: () => '999' } } } },
        { provide: Router, useValue: { navigate } },
        { provide: ErrorNotificationService, useValue: { show } },
      ],
    });
    TestBed.createComponent(RecipeDetailComponent).detectChanges();
    expect(navigate).toHaveBeenCalledWith(['/']);
    expect(show).toHaveBeenCalled();
  });
});
