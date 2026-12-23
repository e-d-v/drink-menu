import { ChangeDetectionStrategy, Component, DOCUMENT, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { ErrorNotificationService } from '../../shared/error-notification/error-notification.service';
import { IngredientService } from '../../ingredients/ingredient.service';
import type { Ingredient } from '../../ingredients/models/ingredient';
import { ViewportService } from '../../layout/viewport.service';
import { DrinkCardComponent } from '../drink-card/drink-card.component';
import { DrinkService } from '../drink.service';
import type { DrinkListItem } from '../models/drink-list-item';
import { filterByIngredients, orderDrinks, type SortOrder } from './drink-menu.utils';

/** Public menu: sortable, filterable grid of drink cards with Favorites pinned first. */
@Component({
  selector: 'app-drink-menu',
  imports: [DrinkCardComponent],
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

  protected setSort(order: string): void {
    this.sortOrder.set(order as SortOrder);
  }

  protected toggleIngredient(name: string): void {
    this.selectedIngredients.update((current) =>
      current.includes(name) ? current.filter((n) => n !== name) : [...current, name],
    );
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
