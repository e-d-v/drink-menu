import { ChangeDetectionStrategy, Component, computed, input, output, signal } from '@angular/core';

export interface MultiSelectOption<T extends string | number> {
  value: T;
  label: string;
}

let nextId = 0;

/**
 * Searchable multi-select. Selected options show as removable chips; the dropdown filters
 * options by the search text. The parent owns the selection: pass it in via `selected` and
 * apply changes from `selectedChange`.
 */
@Component({
  selector: 'app-multi-select',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './multi-select.component.html',
  styleUrl: './multi-select.component.scss',
})
export class MultiSelectComponent<T extends string | number> {
  readonly options = input.required<readonly MultiSelectOption<T>[]>();
  readonly selected = input<readonly T[]>([]);
  /** Used as the placeholder and accessible name of the search box. */
  readonly searchLabel = input('Search');
  readonly selectedChange = output<T[]>();

  protected readonly listboxId = `multi-select-options-${nextId++}`;
  protected readonly search = signal('');
  protected readonly open = signal(false);

  protected readonly filteredOptions = computed(() => {
    const term = this.search().trim().toLowerCase();
    return this.options().filter((o) => o.label.toLowerCase().includes(term));
  });

  protected readonly selectedOptions = computed(() => {
    const values = new Set(this.selected());
    return this.options().filter((o) => values.has(o.value));
  });

  protected onSearch(event: Event): void {
    this.search.set((event.target as HTMLInputElement).value);
    this.open.set(true);
  }

  /** Closes the dropdown when focus leaves the multi-select. */
  protected onFocusOut(event: FocusEvent): void {
    const container = event.currentTarget as HTMLElement;
    if (!container.contains(event.relatedTarget as Node | null)) {
      this.open.set(false);
    }
  }

  protected isSelected(value: T): boolean {
    return this.selected().includes(value);
  }

  protected toggle(value: T): void {
    const current = this.selected();
    this.selectedChange.emit(
      current.includes(value) ? current.filter((v) => v !== value) : [...current, value],
    );
  }
}
