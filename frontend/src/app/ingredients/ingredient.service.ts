import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import type { Ingredient } from './models/ingredient';

@Injectable({ providedIn: 'root' })
export class IngredientService {
  private readonly http = inject(HttpClient);

  /** `GET /ingredients`. Ingredients currently in the cabinet, ordered by name. */
  getIngredients(): Observable<Ingredient[]> {
    return this.http.get<Ingredient[]>(`${environment.apiBaseUrl}/ingredients`);
  }
}
