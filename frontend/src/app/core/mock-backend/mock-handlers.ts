import { MockHandler } from './mock-backend.router';

/**
 * Collected Mock_Handlers. Per-service `*.mock.ts` modules register here (task 8).
 * Only loaded through a dynamic import when `mockBackend` is true.
 */
export const mockHandlers: MockHandler[] = [];
