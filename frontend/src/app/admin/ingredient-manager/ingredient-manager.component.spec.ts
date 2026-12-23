import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { of, throwError } from 'rxjs';
import { IngredientAdminService } from '../ingredient-admin.service';
import { IngredientManagerComponent } from './ingredient-manager.component';

describe('IngredientManagerComponent', () => {
  const setup = (svc: Partial<IngredientAdminService>) => {
    TestBed.configureTestingModule({
      providers: [{ provide: IngredientAdminService, useValue: svc }],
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
