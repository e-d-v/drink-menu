import { HttpInterceptorFn } from '@angular/common/http';
import { environment } from '../../environments/environment';
import { createMockInterceptors } from './mock-backend/mock-backend.interceptor';

/**
 * Ordered list of HTTP interceptors registered via `withInterceptors`.
 * Later tasks append here (auth token, 401 handling).
 * The mock interceptor is first and is absent when `mockBackend` is false.
 */
export const httpInterceptors: HttpInterceptorFn[] = [...createMockInterceptors(environment)];
