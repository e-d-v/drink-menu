import { ChangeDetectionStrategy, Component, DOCUMENT, computed, inject, input } from '@angular/core';
import { Drink } from '../models/drink';

/** Fallback used only when the active Theme does not define `--icon-favorite`. */
const DEFAULT_FAVORITE_ICON = 'fa-regular fa-star';

/** Single drink card: name, image (or placeholder), ABV and Favorite icon. */
@Component({
  selector: 'app-drink-card',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './drink-card.component.html',
  styleUrl: './drink-card.component.scss',
})
export class DrinkCardComponent {
  readonly drink = input.required<Drink>();

  private readonly document = inject(DOCUMENT);

  /** ABV is stored as 0-1000 and displayed divided by 10. */
  protected readonly abvPercent = computed(() => this.drink().abv / 10);

  /** FontAwesome 7 Free identifier taken from the Theme's `--icon-favorite` token. */
  protected readonly favoriteIconClass = this.readFavoriteIcon();

  private readFavoriteIcon(): string {
    const root = this.document.documentElement;
    const value = this.document.defaultView?.getComputedStyle(root).getPropertyValue('--icon-favorite') ?? '';
    const cleaned = value.trim().replace(/^["']|["']$/g, '').trim();
    return cleaned || DEFAULT_FAVORITE_ICON;
  }
}
