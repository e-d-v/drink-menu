import { DestroyRef, Injectable, inject, signal } from '@angular/core';
import { ViewportClassification } from './models/viewport-classification';

/** Media query conditions. Widths are CSS px; the max-width values sit just under the thresholds. */
export const TABLET_QUERY = '(min-width: 768px)';
export const PORTRAIT_QUERY = '(orientation: portrait)';
export const NARROW_QUERY = '(max-width: 575.98px)';

/**
 * Classifies the viewport as Phone_Portrait, Phone_Landscape or Tablet.
 * Uses matchMedia change events (fired on resize and rotation); it does not poll.
 */
@Injectable({ providedIn: 'root' })
export class ViewportService {
  private readonly tablet = window.matchMedia(TABLET_QUERY);
  private readonly portrait = window.matchMedia(PORTRAIT_QUERY);
  private readonly narrow = window.matchMedia(NARROW_QUERY);

  private readonly state = signal<ViewportClassification>(this.classify());
  readonly classification = this.state.asReadonly();

  constructor() {
    const update = () => this.state.set(this.classify());
    const queries = [this.tablet, this.portrait, this.narrow];
    queries.forEach((q) => q.addEventListener('change', update));
    inject(DestroyRef).onDestroy(() =>
      queries.forEach((q) => q.removeEventListener('change', update)),
    );
  }

  private classify(): ViewportClassification {
    if (this.tablet.matches) return 'tablet';
    if (this.portrait.matches && this.narrow.matches) return 'phone-portrait';
    return 'phone-landscape';
  }
}
