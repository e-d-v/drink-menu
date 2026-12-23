import { TestBed } from '@angular/core/testing';
import * as fc from 'fast-check';
import { ErrorNotificationComponent } from './error-notification.component';
import { ErrorNotificationService } from './error-notification.service';

describe('ErrorNotificationComponent', () => {
  function setup() {
    const fixture = TestBed.createComponent(ErrorNotificationComponent);
    const service = TestBed.inject(ErrorNotificationService);
    return { fixture, service, el: fixture.nativeElement as HTMLElement };
  }

  it('renders nothing when there is no error', () => {
    const { fixture, el } = setup();
    fixture.detectChanges();
    expect(el.querySelector('[role="alert"]')).toBeNull();
  });

  it('shows the message and hides it after dismiss', () => {
    const { fixture, service, el } = setup();
    service.show('Unable to load drinks');
    fixture.detectChanges();
    expect(el.querySelector('[role="alert"]')?.textContent).toContain('Unable to load drinks');

    (el.querySelector('button') as HTMLButtonElement).click();
    fixture.detectChanges();
    expect(el.querySelector('[role="alert"]')).toBeNull();
  });

  it('service stores any shown message and clears it (fast-check wired up)', () => {
    const service = TestBed.inject(ErrorNotificationService);
    fc.assert(
      fc.property(fc.string({ minLength: 1 }), (msg) => {
        service.show(msg);
        const shown = service.message() === msg;
        service.clear();
        return shown && service.message() === null;
      }),
    );
  });
});
