import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import type { Ingredient } from '../../ingredients/models/ingredient';
import { IngredientAdminService } from '../ingredient-admin.service';

/** Admin page listing all ingredients with a cabinet toggle and an add-ingredient form. */
@Component({
  selector: 'app-ingredient-manager',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ReactiveFormsModule, RouterLink],
  templateUrl: './ingredient-manager.component.html',
  styleUrl: './ingredient-manager.component.scss',
})
export class IngredientManagerComponent {
  private readonly service = inject(IngredientAdminService);

  protected readonly ingredients = signal<Ingredient[]>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly submitting = signal(false);

  protected readonly form = inject(FormBuilder).nonNullable.group({
    name: ['', Validators.required],
  });

  constructor() {
    this.service.getIngredients().subscribe({
      next: (list) => this.ingredients.set(list),
      error: () => this.error.set('Could not load ingredients.'),
    });
  }

  protected toggle(ingredient: Ingredient): void {
    this.error.set(null);
    this.service.toggleIngredient(ingredient.id).subscribe({
      next: (updated) =>
        this.ingredients.update((list) => list.map((i) => (i.id === updated.id ? updated : i))),
      error: () => this.error.set(`Could not update ${ingredient.name}.`),
    });
  }

  protected add(): void {
    const name = this.form.getRawValue().name.trim();
    if (!name || this.submitting()) {
      this.form.markAllAsTouched();
      return;
    }
    this.error.set(null);
    this.submitting.set(true);
    this.service.addIngredient({ name }).subscribe({
      next: (created) => {
        this.submitting.set(false);
        this.ingredients.update((list) =>
          [...list, created].sort((a, b) => a.name.localeCompare(b.name)),
        );
        this.form.reset();
      },
      error: (err: unknown) => {
        this.submitting.set(false);
        this.error.set(
          err instanceof HttpErrorResponse && err.status === 409
            ? `"${name}" already exists.`
            : 'Could not add ingredient. Please try again.',
        );
      },
    });
  }
}
