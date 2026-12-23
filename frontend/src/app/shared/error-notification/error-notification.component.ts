import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { ErrorNotificationService } from './error-notification.service';

/** Shared notification surface for API errors. Place once in the app shell. */
@Component({
  selector: 'app-error-notification',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './error-notification.component.html',
  styleUrl: './error-notification.component.scss',
})
export class ErrorNotificationComponent {
  protected readonly notifications = inject(ErrorNotificationService);
}
