import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import type { Drink } from '../../drinks/models/drink';
import { ErrorNotificationService } from '../../shared/error-notification/error-notification.service';
import { RecipeAdminService } from '../recipe-admin.service';

/** Admin page listing all drinks, with edit links and confirm-then-delete. */
@Component({
  selector: 'app-recipe-manager',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink],
  templateUrl: './recipe-manager.component.html',
  styleUrl: './recipe-manager.component.scss',
})
export class RecipeManagerComponent {
  private readonly service = inject(RecipeAdminService);
  private readonly notifications = inject(ErrorNotificationService);

  protected readonly drinks = signal<Drink[]>([]);
  /** Id of the drink awaiting delete confirmation, or null. */
  protected readonly pendingDeleteId = signal<number | null>(null);
  protected readonly deleting = signal(false);

  constructor() {
    this.service.getDrinks().subscribe({
      next: (list) => this.drinks.set(list),
      error: () => this.notifications.show('Could not load recipes.'),
    });
  }

  protected requestDelete(drink: Drink): void {
    this.pendingDeleteId.set(drink.id);
  }

  protected cancelDelete(): void {
    this.pendingDeleteId.set(null);
  }

  protected confirmDelete(drink: Drink): void {
    if (this.pendingDeleteId() !== drink.id || this.deleting()) {
      return;
    }
    this.deleting.set(true);
    this.service.deleteDrink(drink.id).subscribe({
      next: () => {
        this.deleting.set(false);
        this.pendingDeleteId.set(null);
        this.drinks.update((list) => list.filter((d) => d.id !== drink.id));
      },
      error: () => {
        this.deleting.set(false);
        this.pendingDeleteId.set(null);
        this.notifications.show(`Could not delete ${drink.name}.`);
      },
    });
  }
}
