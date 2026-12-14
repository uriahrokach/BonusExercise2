import createClient from "openapi-fetch";

import type { paths } from "./schema";

export const api = createClient<paths>();

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number) {
    super(`Request failed with status ${status}`);
    this.status = status;
  }
}

/** The response body, or an ApiError so TanStack Query sees the failure. */
export async function unwrap<T>(request: Promise<{ data?: T; response: Response }>): Promise<T> {
  const { data, response } = await request;
  if (!response.ok) throw new ApiError(response.status);
  return data as T;
}
