import { Component, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { MultiSelectComponent, type MultiSelectOption } from './multi-select.component';

@Component({
  imports: [MultiSelectComponent],
  template: `<app-multi-select
    [options]="options"
    [selected]="selected()"
    searchLabel="Search things"
    (selectedChange)="selected.set($event)"
  />`,
})
class HostComponent {
  readonly options: MultiSelectOption<number>[] = [
    { value: 1, label: 'Gin' },
    { value: 2, label: 'Tonic' },
  ];
  readonly selected = signal<number[]>([]);
}

describe('MultiSelectComponent', () => {
  const setup = () => {
    const fixture = TestBed.createComponent(HostComponent);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    const search = (text: string) => {
      const input = el.querySelector<HTMLInputElement>('input[role=combobox]')!;
      input.value = text;
      input.dispatchEvent(new Event('input'));
      fixture.detectChanges();
    };
    const optionLabels = () =>
      Array.from(el.querySelectorAll('[role=option]')).map((o) => o.textContent?.trim());
    return { fixture, el, search, optionLabels };
  };

  it('filters options by search text', () => {
    const { el, search, optionLabels } = setup();
    search('ton');
    expect(optionLabels()).toEqual(['Tonic']);
    search('zzz');
    expect(optionLabels()).toEqual([]);
    expect(el.textContent).toContain('No matches');
  });

  it('emits the selection, shows chips, and removes via the chip button', () => {
    const { fixture, el, search } = setup();
    search('');
    el.querySelector<HTMLElement>('[role=option]')!.click();
    fixture.detectChanges();
    expect(fixture.componentInstance.selected()).toEqual([1]);
    expect(el.querySelectorAll('[data-testid=selected-options] li').length).toBe(1);
    el.querySelector<HTMLButtonElement>('.multi-select__chip-remove')!.click();
    fixture.detectChanges();
    expect(fixture.componentInstance.selected()).toEqual([]);
    expect(el.querySelector('[data-testid=selected-options]')).toBeNull();
  });
});
