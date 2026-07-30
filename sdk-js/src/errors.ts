/**
 * A.B.S.O.L.U.T.E. SDK — Error hierarchy
 */

export class AbsoluteError extends Error {
  readonly statusCode: number | undefined;
  readonly detail: string | undefined;

  constructor(message: string, statusCode?: number, detail?: string) {
    super(message);
    this.name = "AbsoluteError";
    this.statusCode = statusCode;
    this.detail = detail;
    // Fix prototype chain for instanceof checks in transpiled code
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

export class AbsoluteConnectionError extends AbsoluteError {
  constructor(message: string) {
    super(message);
    this.name = "AbsoluteConnectionError";
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

export class AuthenticationError extends AbsoluteError {
  constructor(message: string, detail?: string) {
    super(message, 401, detail);
    this.name = "AuthenticationError";
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

export class LicenseError extends AbsoluteError {
  constructor(message: string, detail?: string) {
    super(message, 403, detail);
    this.name = "LicenseError";
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

export class RateLimitError extends AbsoluteError {
  readonly retryAfter: number | undefined;

  constructor(message: string, retryAfter?: number) {
    super(message, 429);
    this.name = "RateLimitError";
    this.retryAfter = retryAfter;
    Object.setPrototypeOf(this, new.target.prototype);
  }
}

export class ServerError extends AbsoluteError {
  constructor(message: string, statusCode: number, detail?: string) {
    super(message, statusCode, detail);
    this.name = "ServerError";
    Object.setPrototypeOf(this, new.target.prototype);
  }
}
