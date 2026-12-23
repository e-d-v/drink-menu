import { HttpErrorResponse } from '@angular/common/http';
import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import {
  AbstractControl,
  FormBuilder,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { ActivatedRoute, Router } from '@angular/router';
import { DrinkService } from '../../drinks/drink.service';
import type { DrinkDetail } from '../../drinks/models/drink-detail';
import type { Ingredient } from '../../ingredients/models/ingredient';
import { IngredientAdminService } from '../ingredient-admin.service';
import type { DrinkInput } from '../models/drink-input';
import { RecipeAdminService } from '../recipe-admin.service';

/** Accepts only well-formed absolute http(s) URLs. Empty values are left to `required`. */
export function httpUrlValidator(control: AbstractControl<string>): ValidationErrors | null {
  const value = (control.value ?? '').trim();
  if (!value) {
    return null;
  }
  try {
    const { protocol } = new URL(value);
    return protocol === 'http:' || protocol === 'https:' ? null : { url: true };
  } catch {
    return { url: true };
  }
}

/** Requires at least one non-whitespace character. */
function notBlank(control: AbstractControl<string>): ValidationErrors | null {
  return (control.value ?? '').trim() ? null : { required: true };
}

/**
 * Shared add/edit form for inline and link recipes. When the route has an `id`
 * parameter the drink is loaded and every field, including Favorite, is pre-populated.
 */
@Component({
  selector: 'app-recipe-form',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ReactiveFormsModule],
  templateUrl: './recipe-form.component.html',
  styleUrl: './recipe-form.component.scss',
})
export class RecipeFormComponent {
  private readonly recipes = inject(RecipeAdminService);
  private readonly ingredientService = inject(IngredientAdminService);
  private readonly drinks = inject(DrinkService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  protected readonly ingredients = signal<Ingredient[]>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly submitting = signal(false);
  protected readonly submitted = signal(false);
  /** Id of the drink being edited, or `null` when adding. */
  protected readonly drinkId = signal<number | null>(null);

  protected readonly form = inject(FormBuilder).nonNullable.group({
    name: ['', [notBlank]],
    imageUrl: [''],
    /** Percent as shown to the admin (0 to 100, one decimal). Stored as tenths. */
    abv: [null as number | null, [Validators.required, Validators.min(0), Validators.max(100)]],
    ingredientIds: [[] as number[], [Validators.required, Validators.minLength(1)]],
    recipeType: ['inline' as 'inline' | 'link'],
    instructions: ['', [notBlank]],
    url: [''],
    isFavorite: [false],
  });

  constructor() {
    this.applyRecipeType('inline');
    this.form.controls.recipeType.valueChanges.subscribe((type) => this.applyRecipeType(type));
    this.form.controls.ingredientIds.valueChanges.subscribe((ids) => this.selectedIds.set(ids));

    const rawId = this.route.snapshot.paramMap.get('id');
    const id = rawId === null ? null : Number(rawId);
    this.drinkId.set(id !== null && Number.isInteger(id) ? id : null);

    this.ingredientService.getIngredients().subscribe({
      next: (list) => {
        this.ingredients.set(list);
        this.loadDrink();
      },
      error: () => this.error.set('Could not load ingredients.'),
    });
  }

  protected readonly ingredientSearch = signal('');
  protected readonly dropdownOpen = signal(false);
  private readonly selectedIds = signal<number[]>([]);

  protected readonly filteredIngredients = computed(() => {
    const term = this.ingredientSearch().trim().toLowerCase();
    return this.ingredients().filter((i) => i.name.toLowerCase().includes(term));
  });

  protected readonly selectedIngredients = computed(() => {
    const ids = new Set(this.selectedIds());
    return this.ingredients().filter((i) => ids.has(i.id));
  });

  protected onIngredientSearch(event: Event): void {
    this.ingredientSearch.set((event.target as HTMLInputElement).value);
    this.dropdownOpen.set(true);
  }

  /** Closes the dropdown when focus leaves the multiselect. */
  protected onMultiselectFocusOut(event: FocusEvent): void {
    const container = event.currentTarget as HTMLElement;
    if (!container.contains(event.relatedTarget as Node | null)) {
      this.dropdownOpen.set(false);
    }
  }

  protected isSelected(id: number): boolean {
    return this.selectedIds().includes(id);
  }

  protected toggleIngredient(id: number): void {
    const control = this.form.controls.ingredientIds;
    const current = control.value;
    control.setValue(current.includes(id) ? current.filter((i) => i !== id) : [...current, id]);
    control.markAsTouched();
  }

  protected toggleFavorite(): void {
    const control = this.form.controls.isFavorite;
    control.setValue(!control.value);
  }

  /** True when the control is invalid and the user has touched it or tried to submit. */
  protected showError(name: keyof typeof this.form.controls): boolean {
    const control = this.form.controls[name];
    return control.invalid && (control.touched || this.submitted());
  }

  protected submit(): void {
    this.submitted.set(true);
    this.form.markAllAsTouched();
    if (this.form.invalid || this.submitting()) {
      return;
    }
    this.error.set(null);
    this.submitting.set(true);
    const id = this.drinkId();
    const payload = this.buildPayload();
    const request = id === null ? this.recipes.createDrink(payload) : this.recipes.updateDrink(id, payload);
    request.subscribe({
      next: () => {
        this.submitting.set(false);
        this.router.navigateByUrl('/admin/recipes').catch(() => undefined);
      },
      error: (err: unknown) => {
        this.submitting.set(false);
        this.error.set(
          err instanceof HttpErrorResponse && err.status === 400
            ? 'The server rejected the recipe. Check the fields and try again.'
            : 'Could not save the recipe. Please try again.',
        );
      },
    });
  }

  private buildPayload(): DrinkInput {
    const v = this.form.getRawValue();
    const image = v.imageUrl.trim();
    const base = {
      name: v.name.trim(),
      image_url: image || null,
      abv: Math.round((v.abv ?? 0) * 10),
      is_favorite: v.isFavorite,
      ingredients: v.ingredientIds,
    };
    return v.recipeType === 'inline'
      ? { ...base, recipe_type: 'inline', instructions: v.instructions }
      : { ...base, recipe_type: 'link', url: v.url.trim() };
  }

  /** Requires instructions for inline recipes and a well-formed URL for link recipes. */
  private applyRecipeType(type: 'inline' | 'link'): void {
    const { instructions, url } = this.form.controls;
    if (type === 'inline') {
      instructions.setValidators([notBlank]);
      url.clearValidators();
    } else {
      url.setValidators([Validators.required, httpUrlValidator]);
      instructions.clearValidators();
    }
    instructions.updateValueAndValidity();
    url.updateValueAndValidity();
  }

  private loadDrink(): void {
    const id = this.drinkId();
    if (id === null) {
      return;
    }
    this.drinks.getDrink(id).subscribe({
      next: (drink) => this.populate(drink),
      error: () => this.error.set('Could not load the recipe.'),
    });
  }

  private populate(drink: DrinkDetail): void {
    const byName = new Map(this.ingredients().map((i) => [i.name, i.id]));
    const ids = drink.ingredients
      .map((name) => byName.get(name))
      .filter((id): id is number => id !== undefined);
    this.form.setValue({
      name: drink.name,
      imageUrl: drink.image_url ?? '',
      abv: drink.abv / 10,
      ingredientIds: ids,
      recipeType: drink.recipe_type,
      instructions: drink.instructions ?? '',
      url: drink.url ?? '',
      isFavorite: drink.is_favorite,
    });
  }
}
