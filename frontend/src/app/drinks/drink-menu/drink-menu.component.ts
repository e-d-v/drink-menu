import { ChangeDetectionStrategy, Component, DOCUMENT, computed, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { ErrorNotificationService } from '../../shared/error-notification/error-notification.service';
import { IngredientService } from '../../ingredients/ingredient.service';
import type { Ingredient } from '../../ingredients/models/ingredient';
import { MultiSelectComponent, type MultiSelectOption } from '../../shared/multi-select/multi-select.component';
import { ViewportService } from '../../layout/viewport.service';
import { DrinkCardComponent } from '../drink-card/drink-card.component';
import { DrinkService } from '../drink.service';
import type { DrinkListItem } from '../models/drink-list-item';
import { filterByIngredients, orderDrinks, type SortOrder } from './drink-menu.utils';

const SORT_CYCLE: readonly SortOrder[] = ['default', 'abv-asc', 'abv-desc'];
const SORT_ICONS: Record<SortOrder, string> = {
  default: 'fa-solid fa-sort',
  'abv-asc': 'fa-solid fa-sort-up',
  'abv-desc': 'fa-solid fa-sort-down',
};
const SORT_NAMES: Record<SortOrder, string> = {
  default: 'default order',
  'abv-asc': 'lowest first',
  'abv-desc': 'highest first',
};

/** Public menu: sortable, filterable grid of drink cards with Favorites pinned first. */
@Component({
  selector: 'app-drink-menu',
  imports: [DrinkCardComponent, MultiSelectComponent, RouterLink],
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './drink-menu.component.html',
  styleUrl: './drink-menu.component.scss',
})
export class DrinkMenuComponent {
  private readonly drinkService = inject(DrinkService);
  private readonly ingredientService = inject(IngredientService);
  private readonly router = inject(Router);
  private readonly document = inject(DOCUMENT);
  private readonly errors = inject(ErrorNotificationService);

  protected readonly viewport = inject(ViewportService).classification;
  protected readonly drinks = signal<DrinkListItem[]>([]);
  protected readonly ingredients = signal<Ingredient[]>([]);
  protected readonly sortOrder = signal<SortOrder>('default');
  protected readonly selectedIngredients = signal<string[]>([]);
  protected readonly loaded = signal(false);
  protected readonly sortIcon = computed(() => SORT_ICONS[this.sortOrder()]);
  protected readonly sortLabel = computed(() => `Sort by ABV: ${SORT_NAMES[this.sortOrder()]}`);
  protected readonly ingredientOptions = computed<MultiSelectOption<string>[]>(() =>
    this.ingredients().map((i) => ({ value: i.name, label: i.name })),
  );

  protected readonly visibleDrinks = computed(() =>
    orderDrinks(filterByIngredients(this.drinks(), this.selectedIngredients()), this.sortOrder()),
  );

  constructor() {
    this.drinkService.getDrinks().subscribe({
      next: (drinks) => {
        this.drinks.set(drinks);
        this.loaded.set(true);
      },
      error: () => {
        this.loaded.set(true);
        this.errors.show('Could not load drinks.');
      },
    });
    this.ingredientService.getIngredients().subscribe({
      next: (list) => this.ingredients.set(list.filter((i) => i.in_cabinet)),
      error: () => this.errors.show('Could not load ingredients.'),
    });
  }

  /** Advances the ABV sort: default, ascending, descending, then back to default. */
  protected cycleSort(): void {
    this.sortOrder.update((order) => SORT_CYCLE[(SORT_CYCLE.indexOf(order) + 1) % SORT_CYCLE.length]);
  }

  protected setIngredients(names: string[]): void {
    this.selectedIngredients.set(names);
  }

  /** Inline recipes open the detail route; link recipes go straight to the stored URL. */
  protected openDrink(drink: DrinkListItem): void {
    if (drink.recipe_type === 'link' && drink.url) {
      this.document.location.href = drink.url;
      return;
    }
    void this.router.navigate(['/drink', drink.id]);
  }
}
