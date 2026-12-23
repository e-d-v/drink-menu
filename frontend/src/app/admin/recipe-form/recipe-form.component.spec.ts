import * as fc from 'fast-check';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router } from '@angular/router';
import { of } from 'rxjs';
import { DrinkService } from '../../drinks/drink.service';
import type { DrinkDetail } from '../../drinks/models/drink-detail';
import { IngredientAdminService } from '../ingredient-admin.service';
import { RecipeAdminService } from '../recipe-admin.service';
import { RecipeFormComponent } from './recipe-form.component';

describe('RecipeFormComponent', () => {
  const ingredients = [
    { id: 1, name: 'Gin', in_cabinet: true },
    { id: 2, name: 'Tonic', in_cabinet: true },
  ];

  const setup = (routeId: string | null = null, drink?: DrinkDetail) => {
    const recipes = {
      createDrink: jest.fn(() => of({} as DrinkDetail)),
      updateDrink: jest.fn(() => of({} as DrinkDetail)),
    };
    const router = { navigateByUrl: jest.fn(() => Promise.resolve(true)) };
    TestBed.configureTestingModule({
      providers: [
        { provide: RecipeAdminService, useValue: recipes },
        { provide: IngredientAdminService, useValue: { getIngredients: () => of(ingredients) } },
        { provide: DrinkService, useValue: { getDrink: () => of(drink) } },
        { provide: Router, useValue: router },
        { provide: ActivatedRoute, useValue: { snapshot: { paramMap: { get: () => routeId } } } },
      ],
    });
    const fixture = TestBed.createComponent(RecipeFormComponent);
    fixture.detectChanges();
    return { fixture, recipes, el: fixture.nativeElement as HTMLElement };
  };

  const type = (el: HTMLElement, selector: string, value: string) => {
    const input = el.querySelector<HTMLInputElement>(selector)!;
    input.value = value;
    input.dispatchEvent(new Event('input'));
  };

  /** Searches for an ingredient by name and selects the first matching option. */
  const pick = (fixture: ComponentFixture<RecipeFormComponent>, el: HTMLElement, name: string) => {
    type(el, 'input[role=combobox]', name);
    fixture.detectChanges();
    el.querySelector<HTMLElement>('[role=option]')!.click();
    fixture.detectChanges();
  };

  it('filters options by search text and removes a selection via its chip', () => {
    const { fixture, el } = setup();
    type(el, 'input[role=combobox]', 'ton');
    fixture.detectChanges();
    const names = Array.from(el.querySelectorAll('[role=option]')).map((o) => o.textContent?.trim());
    expect(names).toEqual(['Tonic']);
    el.querySelector<HTMLElement>('[role=option]')!.click();
    fixture.detectChanges();
    expect(el.querySelectorAll('[data-testid=selected-ingredients] li').length).toBe(1);
    el.querySelector<HTMLButtonElement>('.recipe-form__chip-remove')!.click();
    fixture.detectChanges();
    expect(el.querySelector('[data-testid=selected-ingredients]')).toBeNull();
  });

  it('does not call the API and shows errors when the form is invalid', () => {
    const { fixture, recipes, el } = setup();
    el.querySelector('form')!.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    expect(recipes.createDrink).not.toHaveBeenCalled();
    expect(el.querySelectorAll('.recipe-form__error').length).toBeGreaterThan(0);
  });

  it('rejects a malformed URL for link recipes', () => {
    const { fixture, recipes, el } = setup();
    el.querySelector<HTMLInputElement>('input[value=link]')!.click();
    fixture.detectChanges();
    type(el, 'input[formcontrolname=name]', 'Negroni');
    type(el, 'input[formcontrolname=abv]', '20');
    type(el, 'input[formcontrolname=url]', 'not a url');
    pick(fixture, el, 'Gin');
    el.querySelector('form')!.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
    expect(recipes.createDrink).not.toHaveBeenCalled();
    expect(el.textContent).toContain('valid http(s) URL');
  });

  it('submits a valid inline recipe with ABV stored as tenths', () => {
    const { fixture, recipes, el } = setup();
    type(el, 'input[formcontrolname=name]', 'G&T');
    type(el, 'input[formcontrolname=abv]', '12.5');
    type(el, 'textarea', 'Pour\nStir');
    pick(fixture, el, 'Gin');
    const star = el.querySelector<HTMLButtonElement>('[data-testid=favorite-toggle] i')!;
    expect(star.classList.contains('fa-regular')).toBe(true);
    el.querySelector<HTMLButtonElement>('[data-testid=favorite-toggle]')!.click();
    fixture.detectChanges();
    expect(star.classList.contains('fa-solid')).toBe(true);
    expect(star.classList.contains('fa-regular')).toBe(false);
    fixture.detectChanges();
    el.querySelector('form')!.dispatchEvent(new Event('submit'));
    expect(recipes.createDrink).toHaveBeenCalledWith({
      name: 'G&T',
      image_url: null,
      abv: 125,
      is_favorite: true,
      ingredients: [1],
      recipe_type: 'inline',
      instructions: 'Pour\nStir',
    });
  });

  it('pre-populates every field, including Favorite, when editing', () => {
    const drink: DrinkDetail = {
      id: 7,
      name: 'Negroni',
      image_url: 'https://img.test/n.png',
      abv: 245,
      is_favorite: true,
      recipe_type: 'link',
      ingredients: ['Gin'],
      instructions: null,
      url: 'https://example.com/negroni',
    };
    const { fixture, recipes, el } = setup('7', drink);
    fixture.detectChanges();
    const val = (s: string) => el.querySelector<HTMLInputElement>(s)!;
    expect(val('input[formcontrolname=name]').value).toBe('Negroni');
    expect(val('input[formcontrolname=imageUrl]').value).toBe('https://img.test/n.png');
    expect(val('input[formcontrolname=abv]').value).toBe('24.5');
    expect(val('input[formcontrolname=url]').value).toBe('https://example.com/negroni');
    expect(el.querySelector('[data-testid=favorite-toggle] i')!.classList.contains('fa-solid')).toBe(true);
    expect(val('input[value=link]').checked).toBe(true);
    const chips = el.querySelectorAll('[data-testid=selected-ingredients] li');
    expect(Array.from(chips).map((c) => c.textContent?.trim())).toEqual(['Gin']);
    el.querySelector('form')!.dispatchEvent(new Event('submit'));
    expect(recipes.updateDrink).toHaveBeenCalledWith(7, expect.objectContaining({ abv: 245, is_favorite: true }));
  });
  /**
   * Feature: drink-menu-recipe-book, Property 13: Required field validation on recipe forms
   * **Validates: Requirements 6.3, 7.3**
   */
  it('Property 13: Required field validation on recipe forms', () => {
    const blank = fc.constantFrom('', ' ', '   ', '\t');
    const text = fc.stringMatching(/^[A-Za-z0-9]{1,20}$/);
    const scenario = fc.record({
      recipeType: fc.constantFrom<'inline' | 'link'>('inline', 'link'),
      name: fc.oneof(text, blank),
      abv: fc.oneof(fc.integer({ min: 0, max: 100 }).map(String), fc.constant('')),
      ingredients: fc.subarray(['Gin', 'Tonic']),
      content: fc.oneof(text, blank),
    });
    fc.assert(
      fc.property(scenario, (s) => {
        const contentMissing = s.content.trim() === '';
        const omitted =
          s.name.trim() === '' || s.abv === '' || s.ingredients.length === 0 || contentMissing;
        fc.pre(omitted);
        TestBed.resetTestingModule();
        const { fixture, recipes, el } = setup();
        if (s.recipeType === 'link') {
          el.querySelector<HTMLInputElement>('input[value=link]')!.click();
          fixture.detectChanges();
        }
        type(el, 'input[formcontrolname=name]', s.name);
        type(el, 'input[formcontrolname=abv]', s.abv);
        type(
          el,
          s.recipeType === 'inline' ? 'textarea' : 'input[formcontrolname=url]',
          s.recipeType === 'inline' || contentMissing ? s.content : `https://example.com/${s.content}`,
        );
        s.ingredients.forEach((n) => pick(fixture, el, n));
        el.querySelector('form')!.dispatchEvent(new Event('submit'));
        fixture.detectChanges();
        expect((fixture.componentInstance as unknown as { form: { invalid: boolean } }).form.invalid).toBe(true);
        expect(recipes.createDrink).not.toHaveBeenCalled();
        expect(recipes.updateDrink).not.toHaveBeenCalled();
      }),
      { numRuns: 50 },
    );
  });

  /**
   * Feature: drink-menu-recipe-book, Property 16: Edit form pre-population
   * **Validates: Requirements 8.2**
   */
  it('Property 16: Edit form pre-population', () => {
    const text = fc.stringMatching(/^[A-Za-z0-9]{1,20}$/);
    const common = {
      id: fc.integer({ min: 1, max: 10_000 }),
      name: text,
      image_url: fc.oneof(fc.constant(null), text.map((t) => `https://img.test/${t}.png`)),
      abv: fc.integer({ min: 0, max: 1000 }),
      is_favorite: fc.boolean(),
      ingredients: fc.subarray(['Gin', 'Tonic'], { minLength: 1 }),
    };
    const drinkArb: fc.Arbitrary<DrinkDetail> = fc.oneof(
      fc.record({
        ...common,
        recipe_type: fc.constant<'inline'>('inline'),
        instructions: fc.array(text, { minLength: 1, maxLength: 3 }).map((l) => l.join('\n')),
        url: fc.constant(null),
      }),
      fc.record({
        ...common,
        recipe_type: fc.constant<'link'>('link'),
        instructions: fc.constant(null),
        url: text.map((t) => `https://example.com/${t}`),
      }),
    );

    fc.assert(
      fc.property(drinkArb, (drink) => {
        TestBed.resetTestingModule();
        const { fixture, el } = setup(String(drink.id), drink);
        fixture.detectChanges();
        const input = (s: string) => el.querySelector<HTMLInputElement>(s)!;

        expect(input('input[formcontrolname=name]').value).toBe(drink.name);
        expect(input('input[formcontrolname=imageUrl]').value).toBe(drink.image_url ?? '');
        expect(Number(input('input[formcontrolname=abv]').value)).toBe(drink.abv / 10);
        expect(input(`input[value=${drink.recipe_type}]`).checked).toBe(true);
        if (drink.recipe_type === 'inline') {
          expect(el.querySelector<HTMLTextAreaElement>('textarea')!.value).toBe(drink.instructions);
        } else {
          expect(input('input[formcontrolname=url]').value).toBe(drink.url);
        }
        const star = el.querySelector('[data-testid=favorite-toggle] i')!;
        expect(star.classList.contains('fa-solid')).toBe(drink.is_favorite);
        const chips = Array.from(el.querySelectorAll('[data-testid=selected-ingredients] li')).map((c) =>
          c.textContent?.trim(),
        );
        expect(chips.sort()).toEqual([...drink.ingredients].sort());
      }),
      { numRuns: 50 },
    );
  });
});
