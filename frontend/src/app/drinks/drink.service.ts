import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import type { Observable } from 'rxjs';
import { environment } from '../../environments/environment';
import type { Drink } from './models/drink';
import type { DrinkDetail } from './models/drink-detail';

@Injectable({ providedIn: 'root' })
export class DrinkService {
  private readonly http = inject(HttpClient);

  /** `GET /drinks`. Drinks whose ingredients are all in the cabinet. */
  getDrinks(): Observable<Drink[]> {
    return this.http.get<Drink[]>(`${environment.apiBaseUrl}/drinks`);
  }

  /** `GET /drinks/:id`. A 404 error propagates to the caller. */
  getDrink(id: number): Observable<DrinkDetail> {
    return this.http.get<DrinkDetail>(`${environment.apiBaseUrl}/drinks/${id}`);
  }
}
