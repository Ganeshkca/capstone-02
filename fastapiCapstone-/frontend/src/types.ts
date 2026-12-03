export type DeviceType = "router" | "switch" | "server";
export type DeviceStatus = "online" | "offline";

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