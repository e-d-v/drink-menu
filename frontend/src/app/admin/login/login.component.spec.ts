import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router } from '@angular/router';
import { of, throwError } from 'rxjs';
import { AUTH_TOKEN_KEY, AuthService } from '../../auth/auth.service';
import { LoginComponent } from './login.component';

function setup(login: jest.Mock) {
  const navigate = jest.fn();
  TestBed.configureTestingModule({
    imports: [LoginComponent],
    providers: [
      { provide: AuthService, useValue: { login } },
      { provide: Router, useValue: { navigate } },
    ],
  });
  const fixture = TestBed.createComponent(LoginComponent);
  fixture.detectChanges();
  const el = fixture.nativeElement as HTMLElement;
  const fill = (u: string, p: string) => {
    const [user, pass] = Array.from(el.querySelectorAll('input'));
    user.value = u;
    user.dispatchEvent(new Event('input'));
    pass.value = p;
    pass.dispatchEvent(new Event('input'));
    el.querySelector('form')!.dispatchEvent(new Event('submit'));
    fixture.detectChanges();
  };
  return { el, fill, navigate };
}

describe('LoginComponent', () => {
  it('logs in with the entered credentials and navigates to the admin area', () => {
    const login = jest.fn().mockReturnValue(of({ token: 't' }));
    const { fill, navigate, el } = setup(login);
    fill('admin', 'pw');
    expect(login).toHaveBeenCalledWith('admin', 'pw');
    expect(navigate).toHaveBeenCalledWith(['/admin/ingredients']);
    expect(el.querySelector('.login__error')).toBeNull();
  });

  it('shows an error message on 401', () => {
    const login = jest.fn().mockReturnValue(throwError(() => new HttpErrorResponse({ status: 401 })));
    const { fill, navigate, el } = setup(login);
    fill('admin', 'bad');
    expect(el.querySelector('.login__error')?.textContent).toContain('Invalid username or password');
    expect(navigate).not.toHaveBeenCalled();
  });

  it('does not call the API when fields are empty', () => {
    const login = jest.fn();
    const { fill } = setup(login);
    fill('', '');
    expect(login).not.toHaveBeenCalled();
  });

  it('stores the token on successful login', () => {
    localStorage.clear();
    TestBed.resetTestingModule();
    TestBed.configureTestingModule({
      imports: [LoginComponent],
      providers: [provideHttpClient(), provideHttpClientTesting(), { provide: Router, useValue: { navigate: jest.fn() } }],
    });
    const fixture = TestBed.createComponent(LoginComponent);
    fixture.detectChanges();
    const el = fixture.nativeElement as HTMLElement;
    const [user, pass] = Array.from(el.querySelectorAll('input'));
    user.value = 'admin';
    user.dispatchEvent(new Event('input'));
    pass.value = 'pw';
    pass.dispatchEvent(new Event('input'));
    el.querySelector('form')!.dispatchEvent(new Event('submit'));
    TestBed.inject(HttpTestingController).expectOne((r) => r.url.endsWith('/auth/login')).flush({ token: 'abc' });
    expect(localStorage.getItem(AUTH_TOKEN_KEY)).toBe('abc');
    expect(TestBed.inject(AuthService).isAuthenticated()).toBe(true);
  });
});
