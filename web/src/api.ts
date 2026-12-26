import { useQuery } from "@tanstack/react-query";

export type HomeType = "house" | "terraced_house";

/** A home as the API sends it. `null` means "not stated", which is different from "no". */
export interface Home {
  id: number;
  street: string;
  postcode: string;
  city: string;
  home_type: HomeType;
  price: number | null;
  living_area: number | null;
  rooms: number | null;
}

async function get<T>(path: string): Promise<T> {
  const response = await fetch(path);
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail =
      body && typeof body === "object" && "detail" in body ? String(body.detail) : response.statusText;
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const useHomes = () => useQuery({ queryKey: ["homes"], queryFn: () => get<Home[]>("/api/homes") });

export const useHome = (id: number) =>
  useQuery({ queryKey: ["home", id], queryFn: () => get<Home>(`/api/homes/${id}`) });
