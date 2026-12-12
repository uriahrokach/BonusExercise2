import { useQuery } from "@tanstack/react-query";

import { api } from "../api/client";

async function fetchHealth() {
  const { data, response } = await api.GET("/api/v1/health");
  if (!data) throw new Error(`Health check failed: ${response.status}`);
  return data;
}

export function ServerStatus() {
  const { isError } = useQuery({ queryKey: ["health"], queryFn: fetchHealth });
  if (!isError) return null;

  return (
    <p role="alert" className="bg-primary-soft px-5 py-3 text-sm text-primary-shadow">
      Can't reach the server. Try again in a moment.
    </p>
  );
}
