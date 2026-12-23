import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, throwError } from 'rxjs';
import { environment } from '../../environments/environment';
import { AuthService } from '../auth/auth.service';
import type { Drink } from '../drinks/models/drink';
import type { DrinkDetail } from '../drinks/models/drink-detail';
import type { DeleteDrinkResponse } from './models/delete-drink-response';
import type { DrinkInput } from './models/drink-input';

@Injectable({ providedIn: 'root' })
export class RecipeAdminService {
  private readonly http = inject(HttpClient);
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly url = `${environment.apiBaseUrl}/admin/drinks`;

  /** `GET /admin/drinks`. All drinks, regardless of cabinet state. */
  getDrinks(): Observable<Drink[]> {
    return this.http
      .get<Drink[]>(this.url, { headers: this.auth.authHeaders() })
      .pipe(catchError((e) => this.handleError(e)));
  }

  /** `POST /admin/drinks`. A 400 error propagates for missing or invalid fields. */
  createDrink(drink: DrinkInput): Observable<DrinkDetail> {
    return this.http
      .post<DrinkDetail>(this.url, drink, { headers: this.auth.authHeaders() })
      .pipe(catchError((e) => this.handleError(e)));
  }

  /** `PUT /admin/drinks/:id`. A 404 error propagates for an unknown id. */
  updateDrink(id: number, drink: DrinkInput): Observable<DrinkDetail> {
    return this.http
      .put<DrinkDetail>(`${this.url}/${id}`, drink, { headers: this.auth.authHeaders() })
      .pipe(catchError((e) => this.handleError(e)));
  }

  /** `DELETE /admin/drinks/:id`. A 404 error propagates for an unknown id. */
  deleteDrink(id: number): Observable<DeleteDrinkResponse> {
    return this.http
      .delete<DeleteDrinkResponse>(`${this.url}/${id}`, { headers: this.auth.authHeaders() })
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
