/**
 * A.B.S.O.L.U.T.E. SDK — HTTP transport
 *
 * Works in Node.js ≥18 (native fetch) and modern browsers.
 * Falls back to node-fetch if global fetch is unavailable.
 */

import {
  AbsoluteConnectionError,
  AbsoluteError,
  AuthenticationError,
  LicenseError,
  RateLimitError,
  ServerError,
} from "./errors.js";

export class HttpTransport {
  readonly baseUrl: string;
  private readonly licenseKey: string;
  private readonly developerKey: string;
  private readonly timeout: number;

  constructor(
    baseUrl: string,
    licenseKey: string,
    timeout: number,
    developerKey = ""
  ) {
    this.baseUrl = baseUrl.replace(/\/$/, "");
    this.licenseKey = licenseKey;
    this.developerKey = developerKey;
    this.timeout = timeout;
  }

  private headers(): Record<string, string> {
    const h: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "application/json",
      "User-Agent": "absolute-sdk-js/4.0.0",
    };
    if (this.developerKey) {
      h["Authorization"] = `Bearer ${this.developerKey}`;
    } else if (this.licenseKey) {
      h["X-License-Key"] = this.licenseKey;
    }
    return h;
  }

  async request<T>(
    method: "GET" | "POST" | "PUT" | "DELETE",
    path: string,
    body?: unknown
  ): Promise<T> {
    const url = this.baseUrl + path;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeout);

    let response: Response;
    try {
      response = await fetch(url, {
        method,
        headers: this.headers(),
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal: controller.signal,
      });
    } catch (err: unknown) {
      clearTimeout(timer);
      if (err instanceof Error && err.name === "AbortError") {
        throw new AbsoluteConnectionError(
          `Request timed out after ${this.timeout}ms (${url})`
        );
      }
      throw new AbsoluteConnectionError(
        `Cannot connect to A.B.S.O.L.U.T.E. server at ${this.baseUrl}: ${
          err instanceof Error ? err.message : String(err)
        }`
      );
    }

    clearTimeout(timer);

    const text = await response.text();
    let data: unknown;
    try {
      data = JSON.parse(text);
    } catch {
      data = { detail: text.slice(0, 300) };
    }

    if (!response.ok) {
      const detail =
        typeof data === "object" && data !== null && "detail" in data
          ? String((data as Record<string, unknown>).detail)
          : text.slice(0, 300);

      if (response.status === 401) {
        throw new AuthenticationError(
          `Authentication failed (${url}): ${detail}`,
          detail
        );
      }
      if (response.status === 403) {
        throw new LicenseError(
          `License invalid or quota exceeded (${url}): ${detail}`,
          detail
        );
      }
      if (response.status === 429) {
        const retryAfter = parseInt(
          response.headers.get("Retry-After") ?? "0",
          10
        );
        throw new RateLimitError(
          `Rate limit exceeded (${url}): ${detail}`,
          retryAfter || undefined
        );
      }
      if (response.status >= 500) {
        throw new ServerError(
          `Server error ${response.status} (${url}): ${detail}`,
          response.status,
          detail
        );
      }
      throw new AbsoluteError(
        `HTTP ${response.status} (${url}): ${detail}`,
        response.status,
        detail
      );
    }

    return data as T;
  }

  get<T>(path: string): Promise<T> {
    return this.request<T>("GET", path);
  }

  async getRaw(path: string): Promise<string> {
    const url = this.baseUrl + path;
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeout);
    let response: Response;
    try {
      response = await fetch(url, {
        method: "GET",
        headers: this.headers(),
        signal: controller.signal,
      });
    } catch (err: unknown) {
      clearTimeout(timer);
      throw new AbsoluteConnectionError(
        `Cannot connect to A.B.S.O.L.U.T.E. server at ${this.baseUrl}: ${
          err instanceof Error ? err.message : String(err)
        }`
      );
    }
    clearTimeout(timer);
    return response.text();
  }

  post<T>(path: string, body: unknown): Promise<T> {
    return this.request<T>("POST", path, body);
  }

  put<T>(path: string, body: unknown): Promise<T> {
    return this.request<T>("PUT", path, body);
  }

  delete<T>(path: string): Promise<T> {
    return this.request<T>("DELETE", path);
  }
}
