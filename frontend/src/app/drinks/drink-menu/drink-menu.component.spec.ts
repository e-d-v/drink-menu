import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting, HttpTestingController } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { environment } from '../../../environments/environment';
import type { DrinkListItem } from '../models/drink-list-item';
import { DrinkMenuComponent } from './drink-menu.component';
import { filterByIngredients, orderDrinks } from './drink-menu.utils';

const d = (over: Partial<DrinkListItem>): DrinkListItem => ({
  id: 1,
  name: 'x',
  image_url: null,
  abv: 0,
  is_favorite: false,
  recipe_type: 'inline',
  ingredients: [],
  url: null,
  ...over,
});

/** jsdom has no matchMedia; report a 1024 px wide portrait viewport (Tablet). */
function stubMatchMedia(): void {
  window.matchMedia = ((query: string) => ({
    matches: query.includes('min-width: 768px') || query.includes('orientation: portrait'),
    media: query,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  })) as unknown as typeof window.matchMedia;
}
function setup(drinks: DrinkListItem[]) {
  stubMatchMedia();
  TestBed.configureTestingModule({
    imports: [DrinkMenuComponent],
    providers: [provideHttpClient(), provideHttpClientTesting(), provideRouter([])],
  });
  const http = TestBed.inject(HttpTestingController);
  const fixture = TestBed.createComponent(DrinkMenuComponent);
  http.expectOne(`${environment.apiBaseUrl}/drinks`).flush(drinks);
  http
    .expectOne(`${environment.apiBaseUrl}/ingredients`)
    .flush([{ id: 1, name: 'Gin', in_cabinet: true }]);
  fixture.detectChanges();
  return { fixture, el: fixture.nativeElement as HTMLElement };
}

describe('drink menu ordering and filtering', () => {
  it('pins favorites first and sorts each group by ABV', () => {
    const list = [
      d({ id: 1, abv: 50 }),
      d({ id: 2, abv: 100, is_favorite: true }),
      d({ id: 3, abv: 10 }),
      d({ id: 4, abv: 20, is_favorite: true }),
    ];
    expect(orderDrinks(list, 'abv-asc').map((x) => x.id)).toEqual([4, 2, 3, 1]);
    expect(orderDrinks(list, 'abv-desc').map((x) => x.id)).toEqual([2, 4, 1, 3]);
    expect(orderDrinks(list, 'default').map((x) => x.id)).toEqual([2, 4, 1, 3]);
  });

  it('filters to drinks containing every selected ingredient', () => {
    const list = [d({ id: 1, ingredients: ['Gin', 'Lime'] }), d({ id: 2, ingredients: ['Gin'] })];
    expect(filterByIngredients(list, ['Gin', 'Lime']).map((x) => x.id)).toEqual([1]);
    expect(filterByIngredients(list, []).length).toBe(2);
  });
});

describe('DrinkMenuComponent', () => {
  it('loads drinks on init and renders a card per drink', () => {
    const { el } = setup([d({ id: 1, name: 'A' }), d({ id: 2, name: 'B' })]);
    expect(el.querySelectorAll('app-drink-card').length).toBe(2);
  });

  it('exposes the current viewport classification on the grid for column selection', () => {
    const { el } = setup([d({ id: 1 })]);
    expect(el.querySelector('.drink-menu__grid')?.getAttribute('data-viewport')).toBe('tablet');
  });
  it('shows the empty message when there are no drinks', () => {
    const { el } = setup([]);
    expect(el.querySelector('.drink-menu__empty')?.textContent).toContain('No drinks available');
  });

  it('filters by a selected ingredient and shows the empty state when nothing matches', () => {
    const { fixture, el } = setup([d({ id: 1, ingredients: ['Rum'] })]);
    (el.querySelector('input[role=combobox]') as HTMLInputElement).dispatchEvent(new Event('focus'));
    fixture.detectChanges();
    (el.querySelector('[role=option]') as HTMLElement).click();
    fixture.detectChanges();
    expect(el.querySelector('.drink-menu__empty')).not.toBeNull();
  });

  it('cycles the sort icon default, ascending, descending, default on each press', () => {
    const { fixture, el } = setup([d({ id: 1 })]);
    const button = el.querySelector('.drink-menu__sort-button') as HTMLButtonElement;
    const icon = () => button.querySelector('i')!.className;
    expect(icon()).toBe('fa-solid fa-sort');
    for (const expected of ['fa-solid fa-sort-up', 'fa-solid fa-sort-down', 'fa-solid fa-sort']) {
      button.click();
      fixture.detectChanges();
      expect(icon()).toBe(expected);
    }
  });

  it('navigates to /drink/:id for inline drinks', () => {
    const { fixture, el } = setup([d({ id: 7 })]);
    const navigate = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    (el.querySelector('.drink-menu__card-button') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(navigate).toHaveBeenCalledWith(['/drink', 7]);
  });

  it('does not navigate in-app for link drinks', () => {
    const { el } = setup([d({ id: 8, recipe_type: 'link', url: '#linked' })]);
    const navigate = jest.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    (el.querySelector('.drink-menu__card-button') as HTMLButtonElement).click();
    expect(navigate).not.toHaveBeenCalled();
    expect(document.location.hash).toBe('#linked');
  });
});
