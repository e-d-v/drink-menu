import { HttpErrorResponse } from '@angular/common/http';
import * as fc from 'fast-check';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { of, throwError } from 'rxjs';
import { IngredientAdminService } from '../ingredient-admin.service';
import { IngredientManagerComponent } from './ingredient-manager.component';

describe('IngredientManagerComponent', () => {
  const setup = (svc: Partial<IngredientAdminService>) => {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), { provide: IngredientAdminService, useValue: svc }],
    });
    const fixture = TestBed.createComponent(IngredientManagerComponent);
    fixture.detectChanges();
    return fixture;
  };
  const el = (f: { nativeElement: HTMLElement }) => f.nativeElement;

  it('lists ingredients with cabinet status', () => {
    const f = setup({
      getIngredients: () =>
        of([
          { id: 1, name: 'Gin', in_cabinet: true },
          { id: 2, name: 'Rum', in_cabinet: false },
        ]),
    });
    const boxes = el(f).querySelectorAll<HTMLInputElement>('input[type=checkbox]');
    expect(boxes.length).toBe(2);
    expect(boxes[0].checked).toBe(true);
    expect(boxes[1].checked).toBe(false);
  });

  /**
   * Feature: drink-menu-recipe-book, Property 9: Ingredient list renders with cabinet status
   * **Validates: Requirements 5.1**
   */
  it('Property 9: Ingredient list renders with cabinet status', () => {
    const ingredientsArb = fc.uniqueArray(
      fc.record({
        id: fc.integer({ min: 1, max: 100000 }),
        name: fc.string({ minLength: 1, maxLength: 40 }).filter((s) => s.trim().length > 0),
        in_cabinet: fc.boolean(),
      }),
      { maxLength: 15, selector: (i) => i.id },
    );
    fc.assert(
      fc.property(ingredientsArb, (list) => {
        TestBed.resetTestingModule();
        const f = setup({ getIngredients: () => of(list) });
        const items = el(f).querySelectorAll('.ingredients__item');
        expect(items.length).toBe(list.length);
        list.forEach((ing, idx) => {
          const box = items[idx].querySelector<HTMLInputElement>('input[type=checkbox]')!;
          expect(items[idx].querySelector('.ingredients__name')?.textContent).toBe(ing.name);
          expect(box.checked).toBe(ing.in_cabinet);
        });
      }),
      { numRuns: 50 },
    );
  });

  it('toggles cabinet status via the service', () => {
    const toggleIngredient = jest.fn(() => of({ id: 2, name: 'Rum', in_cabinet: true }));
    const f = setup({
      getIngredients: () => of([{ id: 2, name: 'Rum', in_cabinet: false }]),
      toggleIngredient,
    });
    el(f).querySelector<HTMLInputElement>('input[type=checkbox]')!.click();
    f.detectChanges();
    expect(toggleIngredient).toHaveBeenCalledWith(2);
    expect(el(f).querySelector<HTMLInputElement>('input[type=checkbox]')!.checked).toBe(true);
  });

  it('adds a new ingredient to the list', () => {
    const f = setup({
      getIngredients: () => of([]),
      addIngredient: (i) => of({ id: 3, name: i.name, in_cabinet: false }),
    });
    const input = el(f).querySelector<HTMLInputElement>('input[type=text]')!;
    input.value = 'Vodka';
    input.dispatchEvent(new Event('input'));
    el(f).querySelector('form')!.dispatchEvent(new Event('submit'));
    f.detectChanges();
    expect(el(f).querySelector('.ingredients__name')?.textContent).toBe('Vodka');
  });

  it('shows an inline error on duplicate name (409)', () => {
    const f = setup({
      getIngredients: () => of([]),
      addIngredient: () => throwError(() => new HttpErrorResponse({ status: 409 })),
    });
    const input = el(f).querySelector<HTMLInputElement>('input[type=text]')!;
    input.value = 'Gin';
    input.dispatchEvent(new Event('input'));
    el(f).querySelector('form')!.dispatchEvent(new Event('submit'));
    f.detectChanges();
    expect(el(f).querySelector('[role=alert]')?.textContent).toContain('already exists');
  });
});
