import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, throwError } from 'rxjs';
import { environment } from '../../environments/environment';
import { AuthService } from '../auth/auth.service';
import type { Ingredient } from '../ingredients/models/ingredient';
import type { NewIngredient } from './models/new-ingredient';

@Injectable({ providedIn: 'root' })
export class IngredientAdminService {
  private readonly http = inject(HttpClient);
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  private readonly url = `${environment.apiBaseUrl}/admin/ingredients`;

  /** `GET /admin/ingredients`. All ingredients, regardless of cabinet state. */
  getIngredients(): Observable<Ingredient[]> {
    return this.http
      .get<Ingredient[]>(this.url, { headers: this.auth.authHeaders() })
      .pipe(catchError((e) => this.handleError(e)));
  }

  /** `POST /admin/ingredients`. A 409 error propagates when the name already exists. */
  addIngredient(ingredient: NewIngredient): Observable<Ingredient> {
    return this.http
      .post<Ingredient>(this.url, ingredient, { headers: this.auth.authHeaders() })
      .pipe(catchError((e) => this.handleError(e)));
  }

  /** `PATCH /admin/ingredients/:id`. Toggles `in_cabinet` and returns the updated ingredient. */
  toggleIngredient(id: number): Observable<Ingredient> {
    return this.http
      .patch<Ingredient>(`${this.url}/${id}`, null, { headers: this.auth.authHeaders() })
      .pipe(catchError((e) => this.handleError(e)));
  }

  /** On 401 the session is discarded and the user is sent to the login page; the error still propagates. */
  private handleError(error: unknown): Observable<never> {
    if (error instanceof HttpErrorResponse && error.status === 401) {
      this.auth.logout().subscribe();
      this.router.navigateByUrl('/admin/login').catch(() => undefined);
    }
    return throwError(() => error);
  }
}
