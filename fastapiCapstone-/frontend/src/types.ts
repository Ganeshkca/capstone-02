export type DeviceType = "router" | "switch" | "server";
export type DeviceStatus = "online" | "offline";
export type UserRole = "admin" | "viewer";

export interface UserProfile {
  id: number;
  username: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
}

export interface Device {
  device_id: string;
  name: string;
  device_type: DeviceType;
  ip_address: string;
  status: DeviceStatus;
}

export interface DeviceCreate {
  device_id: string;
  name: string;
  device_type: DeviceType;
  ip_address: string;
  status: DeviceStatus;
}

export interface DeviceFilters {
  search?: string;
  status?: DeviceStatus;
  device_type?: DeviceType;
}

export interface DeviceTypeCount {
  device_type: DeviceType;
  count: number;
}

export interface DeviceStatusCount {
  status: DeviceStatus;
  count: number;
}

export interface DeviceAlertCount {
  device_id: string;
  device_name: string;
  alert_count: number;
}

export interface LatestDeviceAlert {
  alert_id: number;
  device_id: string;
  device_name: string;
  message: string;
  timestamp: string;
}

export interface DeviceAnalyticsResponse {
  total_devices: number;
  online_count: number;
  offline_count: number;
  devices_by_type: DeviceTypeCount[];
  devices_by_status: DeviceStatusCount[];
  total_alerts: number;
  alert_counts_per_device: DeviceAlertCount[];
  repeated_alert_devices: DeviceAlertCount[];
  latest_alerts: LatestDeviceAlert[];
}