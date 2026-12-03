import type { Device, DeviceAnalyticsResponse, DeviceCreate, DeviceFilters } from "../types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function readError(response: Response): Promise<ApiError> {
  let detail: unknown;
  try {
    const body: { detail?: unknown } = await response.json();
    detail = body.detail;
  } catch {
    detail = undefined;
  }

  const message = Array.isArray(detail)
    ? detail
        .map((item) => {
          if (typeof item === "object" && item !== null && "msg" in item) {
            return String(item.msg);
          }
          return "Invalid request";
        })
        .join(" ")
    : typeof detail === "string"
      ? detail
      : `Request failed with status ${response.status}`;

  return new ApiError(message, response.status);
}

export async function fetchDevices(filters: DeviceFilters = {}): Promise<Device[]> {
  const params = new URLSearchParams();
  if (filters.search?.trim()) params.set("search", filters.search.trim());
  if (filters.status) params.set("status", filters.status);
  if (filters.device_type) params.set("device_type", filters.device_type);
  const query = params.toString();
  const response = await fetch(query ? `/devices?${query}` : "/devices");
  if (!response.ok) throw await readError(response);
  return (await response.json()) as Device[];
}

export async function fetchDeviceAnalytics(): Promise<DeviceAnalyticsResponse> {
  const response = await fetch("/analytics/devices");
  if (!response.ok) throw await readError(response);
  return (await response.json()) as DeviceAnalyticsResponse;
}

export async function registerDevice(device: DeviceCreate): Promise<Device> {
  const response = await fetch("/devices", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(device),
  });
  if (!response.ok) throw await readError(response);
  return (await response.json()) as Device;
}