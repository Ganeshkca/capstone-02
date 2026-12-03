import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { ApiError, fetchDevices, registerDevice } from "./services/api";
import type { Device, DeviceCreate, DeviceFilters, DeviceStatus, DeviceType } from "./types";

type DeviceForm = {
  device_id: string;
  name: string;
  device_type: DeviceType | "";
  ip_address: string;
};

type FormErrors = Partial<Record<keyof DeviceForm, string>>;

const emptyForm: DeviceForm = {
  device_id: "",
  name: "",
  device_type: "",
  ip_address: "",
};

const deviceTypes: DeviceType[] = ["router", "switch", "server"];

function isIPv4(value: string): boolean {
  const parts = value.trim().split(".");
  return (
    parts.length === 4 &&
    parts.every(
      (part) =>
        /^\d{1,3}$/.test(part) &&
        Number(part) <= 255 &&
        (part === "0" || !part.startsWith("0")),
    )
  );
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 409) return error.message;
    if (error.status === 422) return `Check the submitted fields. ${error.message}`;
    return error.message;
  }
  return "Could not reach the NetPulse API. Check that the backend is running and try again.";
}

function App() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [inventory, setInventory] = useState<Device[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<DeviceStatus | "">("");
  const [deviceTypeFilter, setDeviceTypeFilter] = useState<DeviceType | "">("");
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [form, setForm] = useState<DeviceForm>(emptyForm);
  const [formErrors, setFormErrors] = useState<FormErrors>({});
  const [submitError, setSubmitError] = useState("");
  const [notice, setNotice] = useState("");
  const dialogRef = useRef<HTMLDialogElement>(null);
  const inventoryRequestId = useRef(0);

  const filters = useMemo<DeviceFilters>(() => ({
    ...(debouncedSearch ? { search: debouncedSearch } : {}),
    ...(statusFilter ? { status: statusFilter } : {}),
    ...(deviceTypeFilter ? { device_type: deviceTypeFilter } : {}),
  }), [debouncedSearch, statusFilter, deviceTypeFilter]);

  const hasFilters = Boolean(searchInput.trim() || statusFilter || deviceTypeFilter);

  const counts = useMemo(
    () => ({
      total: inventory.length,
      online: inventory.filter((device) => device.status === "online").length,
      offline: inventory.filter((device) => device.status === "offline").length,
    }),
    [inventory],
  );

  async function refreshInventory(activeFilters: DeviceFilters = filters) {
    const requestId = ++inventoryRequestId.current;
    setIsLoading(true);
    setLoadError("");
    try {
      const allDevicesRequest = fetchDevices();
      const hasActiveFilters = Object.keys(activeFilters).length > 0;
      const visibleDevicesRequest = hasActiveFilters
        ? fetchDevices(activeFilters)
        : allDevicesRequest;
      const [allDevices, visibleDevices] = await Promise.all([
        allDevicesRequest,
        visibleDevicesRequest,
      ]);
      if (requestId !== inventoryRequestId.current) return;
      setInventory(allDevices);
      setDevices(visibleDevices);
    } catch (error) {
      if (requestId === inventoryRequestId.current) setLoadError(errorMessage(error));
    } finally {
      if (requestId === inventoryRequestId.current) setIsLoading(false);
    }
  }

  useEffect(() => {
    const timeout = window.setTimeout(() => setDebouncedSearch(searchInput.trim()), 250);
    return () => window.clearTimeout(timeout);
  }, [searchInput]);

  useEffect(() => {
    void refreshInventory(filters);
  }, [filters]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (isDialogOpen && !dialog.open) dialog.showModal();
    if (!isDialogOpen && dialog.open) dialog.close();
  }, [isDialogOpen]);

  useEffect(() => {
    if (!notice) return;
    const timeout = window.setTimeout(() => setNotice(""), 4200);
    return () => window.clearTimeout(timeout);
  }, [notice]);

  function openForm() {
    setForm(emptyForm);
    setFormErrors({});
    setSubmitError("");
    setIsDialogOpen(true);
  }

  function closeForm() {
    if (isSubmitting) return;
    setIsDialogOpen(false);
    setForm(emptyForm);
    setFormErrors({});
    setSubmitError("");
  }

  function updateField<K extends keyof DeviceForm>(key: K, value: DeviceForm[K]) {
    setForm((current) => ({ ...current, [key]: value }));
    setFormErrors((current) => ({ ...current, [key]: undefined }));
    setSubmitError("");
  }

  function clearFilters() {
    setSearchInput("");
    setDebouncedSearch("");
    setStatusFilter("");
    setDeviceTypeFilter("");
  }

  function validateForm(): FormErrors {
    const errors: FormErrors = {};
    if (!form.device_id.trim()) errors.device_id = "Device ID is required.";
    if (!form.name.trim()) errors.name = "Device name is required.";
    if (!form.device_type) errors.device_type = "Choose a device type.";
    if (!form.ip_address.trim()) {
      errors.ip_address = "IPv4 address is required.";
    } else if (!isIPv4(form.ip_address)) {
      errors.ip_address = "Enter a valid IPv4 address, for example 192.168.1.10.";
    }
    return errors;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const errors = validateForm();
    setFormErrors(errors);
    if (Object.keys(errors).length > 0 || !form.device_type) return;

    const payload: DeviceCreate = {
      device_id: form.device_id.trim(),
      name: form.name.trim(),
      device_type: form.device_type,
      ip_address: form.ip_address.trim(),
      status: "online",
    };

    setIsSubmitting(true);
    setSubmitError("");
    try {
      const created = await registerDevice(payload);
      setIsDialogOpen(false);
      setForm(emptyForm);
      setFormErrors({});
      setNotice(`${created.name} was added to the inventory.`);
      await refreshInventory();
    } catch (error) {
      setSubmitError(errorMessage(error));
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <a className="brand" href="#top" aria-label="NetPulse dashboard home">
          <span className="brand-mark" aria-hidden="true">NP</span>
          <span className="brand-copy"><strong>NetPulse</strong><small>Network Monitoring Dashboard</small></span>
        </a>
        <div className="topbar-actions">
          <button className="button button-primary" onClick={openForm}>
            <span className="plus-glyph" aria-hidden="true">+</span>
            Add Device
          </button>
        </div>
      </header>

      <main className="dashboard" id="top">
        <section className="metrics" aria-label="Device summary">
          <article className="metric metric-total">
            <div className="metric-topline"><span>Total Devices</span><span className="metric-dot" /></div>
            <strong>{isLoading && devices.length === 0 ? "—" : counts.total}</strong>
          </article>
          <article className="metric metric-online">
            <div className="metric-topline"><span>Online Devices</span><span className="metric-dot" /></div>
            <strong>{isLoading && devices.length === 0 ? "—" : counts.online}</strong>
          </article>
          <article className="metric metric-offline">
            <div className="metric-topline"><span>Offline Devices</span><span className="metric-dot" /></div>
            <strong>{isLoading && devices.length === 0 ? "—" : counts.offline}</strong>
          </article>
        </section>

        <section className="inventory-section" aria-labelledby="inventory-title">
          <div className="section-heading">
            <div>
              <p className="eyebrow">OVERVIEW</p>
              <div className="section-title-line">
                <h2 id="inventory-title">Device Inventory</h2>
              </div>
            </div>
            <span className="record-count">{counts.total} devices</span>
          </div>

          <div className="inventory-toolbar">
            <label className="search-control">
              <span className="control-label">Search</span>
              <span className="search-glyph" aria-hidden="true">⌕</span>
              <input
                type="search"
                aria-label="Search devices by name, ID, or IP"
                placeholder="Search by name or IP address"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
              />
            </label>
            <label className="filter-control">
              <span className="control-label">Status</span>
              <select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value as DeviceStatus | "")}
              >
                <option value="">All</option>
                <option value="online">Online</option>
                <option value="offline">Offline</option>
              </select>
            </label>
            <label className="filter-control">
              <span className="control-label">Device Type</span>
              <select
                aria-label="Filter by device type"
                value={deviceTypeFilter}
                onChange={(event) => setDeviceTypeFilter(event.target.value as DeviceType | "")}
              >
                <option value="">All</option>
                {deviceTypes.map((type) => <option value={type} key={type}>{type[0].toUpperCase() + type.slice(1)}</option>)}
              </select>
            </label>
            <button className="clear-filters" type="button" onClick={clearFilters} disabled={!hasFilters}>
              Clear Filters
            </button>
            <span className="filter-result-count" role="status" aria-live="polite">
              {isLoading ? "Updating…" : `${devices.length} ${devices.length === 1 ? "result" : "results"}`}
            </span>
          </div>

          {loadError ? (
            <div className="state-panel state-error" role="alert">
              <span className="state-symbol" aria-hidden="true">!</span>
              <div><strong>Inventory unavailable</strong><p>{loadError}</p></div>
              <button className="button button-secondary" onClick={() => void refreshInventory()}>Try again</button>
            </div>
          ) : isLoading && devices.length === 0 ? (
            <div className="state-panel" role="status"><span className="loader" /><span>Loading device inventory…</span></div>
          ) : devices.length === 0 && hasFilters ? (
            <div className="state-panel empty-state">
              <span className="empty-mark" aria-hidden="true">?</span>
              <div><strong>No matching devices</strong><p>Try another search or clear the selected filters.</p></div>
              <button className="button button-secondary" onClick={clearFilters}>Clear filters</button>
            </div>
          ) : devices.length === 0 ? (
            <div className="state-panel empty-state">
              <span className="empty-mark" aria-hidden="true">N</span>
              <div><strong>No devices registered</strong><p>Add a device to start building your inventory.</p></div>
              <button className="button button-primary" onClick={openForm}>Add first device</button>
            </div>
          ) : (
            <div className="table-scroll" aria-busy={isLoading}>
              <table>
                <thead>
                  <tr><th scope="col">Device ID</th><th scope="col">Device Name</th><th scope="col">Device Type</th><th scope="col">IP Address</th><th scope="col">Status</th></tr>
                </thead>
                <tbody>
                  {devices.map((device) => (
                    <tr key={device.device_id}>
                      <td data-label="Device ID"><span className="device-id">{device.device_id}</span></td>
                      <td data-label="Device Name"><div className="device-name">{device.name}</div></td>
                      <td data-label="Device Type"><span className="type-label">{device.device_type}</span></td>
                      <td data-label="IP Address"><code className="ip-address">{device.ip_address}</code></td>
                      <td data-label="Status"><span className={`status status-${device.status}`}><span />{device.status}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {devices.length > 0 && (
            <div className="inventory-footer">
              {hasFilters
                ? `Showing ${devices.length} of ${inventory.length} devices`
                : `Showing ${inventory.length} ${inventory.length === 1 ? "device" : "devices"}`}
            </div>
          )}
        </section>

        <footer className="page-footer"><span>NETPULSE / DEVICE MANAGEMENT</span><span>Inventory updates from the live API</span></footer>
      </main>

      <dialog
        className="device-dialog"
        ref={dialogRef}
        aria-labelledby="dialog-title"
        onClose={() => {
          setIsDialogOpen(false);
          setForm(emptyForm);
          setFormErrors({});
        }}
        onClick={(event) => {
          if (event.target === event.currentTarget) closeForm();
        }}
      >
        <div className="dialog-content">
          <div className="dialog-heading">
            <div><p className="eyebrow">DEVICE REGISTRATION</p><h2 id="dialog-title">Add a device</h2></div>
            <button className="close-button" type="button" onClick={closeForm} disabled={isSubmitting} aria-label="Close registration form">×</button>
          </div>
          <p className="dialog-intro">Enter the device details to add it to your network inventory.</p>
          <form onSubmit={handleSubmit} noValidate>
            <fieldset disabled={isSubmitting}>
              <label className="field">
                <span>Device ID <span className="required-mark">*</span></span>
                <input autoFocus name="device_id" value={form.device_id} onChange={(event) => updateField("device_id", event.target.value)} placeholder="e.g. router-01" aria-invalid={Boolean(formErrors.device_id)} aria-describedby={formErrors.device_id ? "device-id-error" : undefined} />
                {formErrors.device_id && <small className="field-error" id="device-id-error">{formErrors.device_id}</small>}
              </label>
              <label className="field">
                <span>Device name <span className="required-mark">*</span></span>
                <input name="name" value={form.name} onChange={(event) => updateField("name", event.target.value)} placeholder="e.g. Main office router" aria-invalid={Boolean(formErrors.name)} aria-describedby={formErrors.name ? "device-name-error" : undefined} />
                {formErrors.name && <small className="field-error" id="device-name-error">{formErrors.name}</small>}
              </label>
              <div className="form-grid">
                <label className="field">
                  <span>Device type <span className="required-mark">*</span></span>
                  <select name="device_type" value={form.device_type} onChange={(event) => updateField("device_type", event.target.value as DeviceForm["device_type"])} aria-invalid={Boolean(formErrors.device_type)} aria-describedby={formErrors.device_type ? "device-type-error" : undefined}>
                    <option value="">Select type</option>
                    {deviceTypes.map((type) => <option value={type} key={type}>{type[0].toUpperCase() + type.slice(1)}</option>)}
                  </select>
                  {formErrors.device_type && <small className="field-error" id="device-type-error">{formErrors.device_type}</small>}
                </label>
                <label className="field">
                  <span>IPv4 address <span className="required-mark">*</span></span>
                  <input name="ip_address" inputMode="decimal" value={form.ip_address} onChange={(event) => updateField("ip_address", event.target.value)} placeholder="192.168.1.10" aria-invalid={Boolean(formErrors.ip_address)} aria-describedby={formErrors.ip_address ? "ip-address-error" : undefined} />
                  {formErrors.ip_address && <small className="field-error" id="ip-address-error">{formErrors.ip_address}</small>}
                </label>
              </div>
            </fieldset>
            {submitError && <p className="form-error" role="alert">{submitError}</p>}
            <div className="dialog-actions">
              <button className="button button-secondary" type="button" onClick={closeForm} disabled={isSubmitting}>Cancel</button>
              <button className="button button-primary" type="submit" disabled={isSubmitting}>
                {isSubmitting ? <><span className="button-spinner" />Adding device…</> : "Register device"}
              </button>
            </div>
          </form>
        </div>
      </dialog>

      <div className="toast" role="status" aria-live="polite" data-visible={Boolean(notice)}>{notice}</div>
    </div>
  );
}

export default App;