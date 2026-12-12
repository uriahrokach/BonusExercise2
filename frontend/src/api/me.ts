import { queryOptions } from "@tanstack/react-query";

import { api } from "./client";

/** The signed-in user, or null when nobody is signed in. */
export const meQuery = queryOptions({
  queryKey: ["me"],
  queryFn: async () => {
    const { data, response } = await api.GET("/api/v1/me");
    if (response.status === 401) return null;
    if (!data) throw new Error(`Loading the user failed: ${response.status}`);
    return data;
  },
  staleTime: Infinity,
});
