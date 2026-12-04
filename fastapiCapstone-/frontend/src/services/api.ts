import type { Device, DeviceAnalyticsResponse, DeviceCreate, DeviceFilters, DeviceStatus, TokenResponse, UserProfile } from "../types";

export interface ApiSession {
  token: string;
  signal: AbortSignal;
  onUnauthorized: () => void;
}

export class ApiError extends Error {
  constructor(readonly status: number) {
    super(
      status === 401 ? "Your session has ended. Please sign in again." :
      status === 403 ? "You do not have permission to perform this action." :
      status === 409 ? "A device with this ID already exists." :
      status === 422 ? "Check the submitted fields and try again." :
      "The request could not be completed. Please try again.",
    );
    this.name = "ApiError";
  }
}

async function request<T>(path: string, options: RequestInit = {}, session?: ApiSession): Promise<T> {
  const url = new URL(path, window.location.origin);
  const isBackendPath = ["/auth/login", "/auth/me", "/devices", "/analytics/devices"].includes(url.pathname)
    || /^\/devices\/[^/]+\/status$/.test(url.pathname);
  if (url.origin !== window.location.origin || !path.startsWith("/") || path.startsWith("//") || !isBackendPath) {
    throw new Error("Invalid API path");
  }
  const headers = new Headers(options.headers);
  if (session) headers.set("Authorization", `Bearer ${session.token}`);
  const response = await fetch(url, {
    ...options,
    headers,
    signal: session?.signal ?? options.signal,
    cache: "no-store",
    redirect: "error",
  });
  if (!response.ok) {
    if (response.status === 401 && session && !session.signal.aborted) session.onUnauthorized();
    throw new ApiError(response.status);
  }
  return (await response.json()) as T;
}

export function login(username: string, password: string, signal: AbortSignal): Promise<TokenResponse> {
  return request<TokenResponse>("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
    signal,
  });
}

export function fetchProfile(session: ApiSession): Promise<UserProfile> {
  return request<UserProfile>("/auth/me", {}, session);
}

export function fetchDevices(filters: DeviceFilters, session: ApiSession): Promise<Device[]> {
  const params = new URLSearchParams();
  if (filters.search?.trim()) params.set("search", filters.search.trim());
  if (filters.status) params.set("status", filters.status);
  if (filters.device_type) params.set("device_type", filters.device_type);
  const query = params.toString();
  return request<Device[]>(query ? `/devices?${query}` : "/devices", {}, session);
}

export function fetchDeviceAnalytics(session: ApiSession): Promise<DeviceAnalyticsResponse> {
  return request<DeviceAnalyticsResponse>("/analytics/devices", {}, session);
}

export function registerDevice(device: DeviceCreate, session: ApiSession): Promise<Device> {
  return request<Device>("/devices", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(device),
  }, session);
}

export function updateDeviceStatus(deviceId: string, status: DeviceStatus, session: ApiSession): Promise<Device> {
  return request<Device>(`/devices/${encodeURIComponent(deviceId)}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  }, session);
}