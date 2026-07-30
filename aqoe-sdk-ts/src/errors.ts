export class AqoeError extends Error {
    constructor(
        message: string,
        public readonly statusCode?: number,
    ) {
        super(message);
        this.name = 'AqoeError';
        Object.setPrototypeOf(this, new.target.prototype);
    }
}

export class AuthenticationError extends AqoeError {
    constructor(message: string) {
        super(message, 401);
        this.name = 'AuthenticationError';
    }
}

export class RateLimitError extends AqoeError {
    constructor(
        message: string,
        public readonly retryAfter: number = 60,
    ) {
        super(message, 429);
        this.name = 'RateLimitError';
    }
}

export class QuotaExceededError extends AqoeError {
    constructor(message: string) {
        super(message, 402);
        this.name = 'QuotaExceededError';
    }
}

export class AqoeConnectionError extends AqoeError {
    constructor(message: string) {
        super(message);
        this.name = 'AqoeConnectionError';
    }
}

export class InvalidInputError extends AqoeError {
    constructor(message: string) {
        super(message, 422);
        this.name = 'InvalidInputError';
    }
}
