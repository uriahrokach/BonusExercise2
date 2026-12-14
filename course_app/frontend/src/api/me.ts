import { queryOptions } from "@tanstack/react-query";

import { ApiError, api, unwrap } from "./client";

/** The signed-in user, or null when nobody is signed in. */
export const meQuery = queryOptions({
  queryKey: ["me"],
  queryFn: async () => {
    try {
      const me = await unwrap(api.GET("/api/v1/me"));
      // Streaks need to know when the user's day ends.
      const { timeZone } = Intl.DateTimeFormat().resolvedOptions();
      if (me.timezone === timeZone) return me;
      const { data } = await api.PUT("/api/v1/me/timezone", { body: { timezone: timeZone } });
      return data ?? me;
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return null;
      throw error;
    }
  },
  staleTime: Infinity,
});
