import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { ErrorNotificationService } from '../../shared/error-notification/error-notification.service';
import { DrinkService } from '../drink.service';
import type { DrinkDetail } from '../models/drink-detail';

/** Inline recipe detail: name, image (or placeholder), ABV, ingredients and instructions. */
@Component({
  selector: 'app-recipe-detail',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './recipe-detail.component.html',
  styleUrl: './recipe-detail.component.scss',
})
export class RecipeDetailComponent {
  private readonly drinkService = inject(DrinkService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly errors = inject(ErrorNotificationService);

  protected readonly drink = signal<DrinkDetail | null>(null);
  /** ABV is stored as 0-1000 and displayed divided by 10. */
  protected readonly abvPercent = computed(() => (this.drink()?.abv ?? 0) / 10);

  constructor() {
    const id = Number(this.route.snapshot.paramMap.get('id'));
    this.drinkService.getDrink(id).subscribe({
      next: (drink) => this.drink.set(drink),
      error: () => {
        this.errors.show('Could not load the recipe.');
        void this.router.navigate(['/']);
      },
    });
  }

  protected backToMenu(): void {
    void this.router.navigate(['/']);
  }
}
