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
});
