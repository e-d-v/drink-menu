import { Routes } from '@angular/router';
import { LoginComponent } from './admin/login/login.component';
import { IngredientManagerComponent } from './admin/ingredient-manager/ingredient-manager.component';
import { RecipeFormComponent } from './admin/recipe-form/recipe-form.component';
import { RecipeManagerComponent } from './admin/recipe-manager/recipe-manager.component';
import { authGuard } from './auth/auth.guard';
import { DrinkMenuComponent } from './drinks/drink-menu/drink-menu.component';
import { RecipeDetailComponent } from './drinks/recipe-detail/recipe-detail.component';
export const routes: Routes = [
  { path: '', component: DrinkMenuComponent, pathMatch: 'full' },
  { path: 'drink/:id', component: RecipeDetailComponent },
  { path: 'admin/login', component: LoginComponent },
  { path: 'admin/ingredients', component: IngredientManagerComponent, canActivate: [authGuard] },
  { path: 'admin/recipes', component: RecipeManagerComponent, canActivate: [authGuard] },
  { path: 'admin/recipes/new', component: RecipeFormComponent, canActivate: [authGuard] },
  { path: 'admin/recipes/:id/edit', component: RecipeFormComponent, canActivate: [authGuard] },
];
