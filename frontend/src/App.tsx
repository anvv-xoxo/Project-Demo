import { useEffect, useState } from "react";
import { apiFetch } from "./api";
import { useAuth } from "./AuthContext";

type DeviceType = "router" | "switch" | "server";
type DeviceStatus = "online" | "offline";

type DeviceTypeAnalytics = {
  device_type: DeviceType;
  total_count: number;
  online_count: number;
  offline_count: number;
};

type DeviceAlertCount = {
  device_id: string;
  name: string;
  device_type: DeviceType;
  status: DeviceStatus;
  alert_count: number;
};

type LatestAlert = {
  alert_id: number;
  device_id: string;
  device_name: string | null;
  message: string;
  timestamp: string;
};

type DeviceAnalytics = {
  total_devices: number;
  online_count: number;
  offline_count: number;
  device_type_counts: DeviceTypeAnalytics[];
  total_alerts: number;
  repeated_alert_device_count: number;
  attention_device_count: number;
  offline_devices_with_alerts: number;
  device_alert_counts: DeviceAlertCount[];
  repeated_alert_devices: DeviceAlertCount[];
  latest_alerts: LatestAlert[];
};

type Device = {
  device_id: string;
  name: string;
  device_type: DeviceType;
  ip_address: string;
  status: DeviceStatus;
};

type DeviceRegistration = {
  name: string;
  device_type: DeviceType;
  ip_address: string;
  status: DeviceStatus;
};

type RegistrationForm = DeviceRegistration;

const EMPTY_REGISTRATION: RegistrationForm = {
  name: "",
  device_type: "router",
  ip_address: "",
  status: "online",
};

function isDevice(value: unknown): value is Device {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const record = value as Record<string, unknown>;
  return (
    typeof record.device_id === "string" &&
    typeof record.name === "string" &&
    (record.device_type === "router" ||
      record.device_type === "switch" ||
      record.device_type === "server") &&
    typeof record.ip_address === "string" &&
    (record.status === "online" || record.status === "offline")
  );
}

function isDeviceAnalytics(value: unknown): value is DeviceAnalytics {
  if (typeof value !== "object" || value === null) {
    return false;
  }
  const record = value as Record<string, unknown>;
  return (
    typeof record.total_devices === "number" &&
    typeof record.online_count === "number" &&
    typeof record.offline_count === "number" &&
    typeof record.total_alerts === "number" &&
    typeof record.repeated_alert_device_count === "number" &&
    typeof record.attention_device_count === "number" &&
    typeof record.offline_devices_with_alerts === "number" &&
    Array.isArray(record.device_type_counts) &&
    Array.isArray(record.device_alert_counts) &&
    Array.isArray(record.repeated_alert_devices) &&
    Array.isArray(record.latest_alerts)
  );
}

async function responseError(response: Response): Promise<string> {
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    return `The device service returned HTTP ${response.status}.`;
  }

  if (
    typeof body === "object" &&
    body !== null &&
    "detail" in body
  ) {
    const detail = body.detail;
    if (typeof detail === "string") {
      return detail;
    }
    if (Array.isArray(detail)) {
      return detail
        .map((item) => {
          if (typeof item !== "object" || item === null) {
            return "";
          }
          const location: unknown = "loc" in item ? item.loc : undefined;
          const field = Array.isArray(location)
            ? location.filter((part: unknown) => part !== "body").join(". ")
            : "";
          const message = "msg" in item && typeof item.msg === "string"
            ? item.msg
            : "";
          return field ? `${field}: ${message}` : message;
        })
        .filter(Boolean)
        .join(" ");
    }
  }
  return `The device service returned HTTP ${response.status}.`;
}

async function fetchDevices(
  signal: AbortSignal,
  params?: URLSearchParams,
  token: string | null = null,
): Promise<Device[]> {
  const query = params?.toString();
  const response = await apiFetch(
    `/devices${query ? `?${query}` : ""}`,
    token,
    { signal },
  );
  if (!response.ok) {
    throw new Error(`The device service returned HTTP ${response.status}.`);
  }

  const body: unknown = await response.json();
  if (!Array.isArray(body) || !body.every(isDevice)) {
    throw new Error("The device service returned an unexpected response.");
  }
  return body;
}

async function registerDevice(
  payload: DeviceRegistration,
  token: string | null,
): Promise<Device> {
  const response = await apiFetch("/devices", token, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await responseError(response));
  }

  const body: unknown = await response.json();
  if (!isDevice(body)) {
    throw new Error("The device service returned an unexpected response.");
  }
  return body;
}

async function fetchDeviceAnalytics(
  signal: AbortSignal,
  token: string | null,
): Promise<DeviceAnalytics> {
  const response = await apiFetch("/analytics/devices", token, { signal });
  if (!response.ok) {
    throw new Error(`The analytics service returned HTTP ${response.status}.`);
  }

  const body: unknown = await response.json();
  if (!isDeviceAnalytics(body)) {
    throw new Error("The analytics service returned an unexpected response.");
  }
  return body;
}

function App() {
  const { token, user, logout } = useAuth();
  const [devices, setDevices] = useState<Device[]>([]);
  const [allDevices, setAllDevices] = useState<Device[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [allDevicesLoading, setAllDevicesLoading] = useState(true);
  const [allDevicesError, setAllDevicesError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<DeviceStatus | "">("");
  const [typeFilter, setTypeFilter] = useState<DeviceType | "">("");
  const [refreshKey, setRefreshKey] = useState(0);
  const [analytics, setAnalytics] = useState<DeviceAnalytics | null>(null);
  const [analyticsLoading, setAnalyticsLoading] = useState(true);
  const [analyticsError, setAnalyticsError] = useState<string | null>(null);
  const [registrationOpen, setRegistrationOpen] = useState(false);
  const [registration, setRegistration] =
    useState<RegistrationForm>(EMPTY_REGISTRATION);
  const [submitting, setSubmitting] = useState(false);
  const [registrationError, setRegistrationError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [statusUpdateError, setStatusUpdateError] = useState<string | null>(null);
  const [updatingDeviceId, setUpdatingDeviceId] = useState<string | null>(null);
  const onlineCount = allDevices.filter((device) => device.status === "online").length;
  const offlineCount = allDevices.filter((device) => device.status === "offline").length;
  const hasFilters = Boolean(search.trim() || statusFilter || typeFilter);
  const hasSelection = Boolean(search || statusFilter || typeFilter);

  useEffect(() => {
    const controller = new AbortController();
    setAllDevicesLoading(true);
    setAllDevicesError(null);

    fetchDevices(controller.signal, undefined, token)
      .then((result) => {
        setAllDevices(result);
        setAllDevicesError(null);
      })
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === "AbortError") {
          return;
        }
        setAllDevicesError(
          reason instanceof Error
            ? reason.message
            : "Unable to load devices. Please try again.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setAllDevicesLoading(false);
        }
      });

    return () => controller.abort();
  }, [refreshKey, token]);

  useEffect(() => {
    const controller = new AbortController();
    setAnalyticsLoading(true);
    setAnalyticsError(null);
    fetchDeviceAnalytics(controller.signal, token)
      .then(setAnalytics)
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === "AbortError") {
          return;
        }
        setAnalyticsError(
          reason instanceof Error
            ? reason.message
            : "Unable to load device analytics. Please try again.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setAnalyticsLoading(false);
        }
      });

    return () => controller.abort();
  }, [refreshKey, token]);

  useEffect(() => {
    if (!hasFilters) {
      return;
    }

    const params = new URLSearchParams();
    const searchTerm = search.trim();
    if (searchTerm) {
      params.set("search", searchTerm);
    }
    if (statusFilter) {
      params.set("status", statusFilter);
    }
    if (typeFilter) {
      params.set("device_type", typeFilter);
    }

    const controller = new AbortController();
    setLoading(true);
    setError(null);

    fetchDevices(controller.signal, params, token)
      .then(setDevices)
      .catch((reason: unknown) => {
        if (reason instanceof Error && reason.name === "AbortError") {
          return;
        }
        setError(
          reason instanceof Error
            ? reason.message
            : "Unable to load devices. Please try again.",
        );
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });

    return () => controller.abort();
  }, [
    search,
    statusFilter,
    typeFilter,
    refreshKey,
    token,
  ]);

  useEffect(() => {
    if (!hasFilters) {
      setDevices(allDevices);
      setError(allDevicesError);
      setLoading(allDevicesLoading);
    }
  }, [hasFilters, allDevices, allDevicesError, allDevicesLoading]);

  useEffect(() => {
    if (!registrationOpen) {
      return;
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !submitting) {
        setRegistrationOpen(false);
        setRegistrationError(null);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [registrationOpen, submitting]);

  function openRegistration() {
    setRegistration(EMPTY_REGISTRATION);
    setRegistrationError(null);
    setSuccessMessage(null);
    setRegistrationOpen(true);
  }

  async function changeDeviceStatus(device: Device) {
    const nextStatus: DeviceStatus = device.status === "online" ? "offline" : "online";
    setStatusUpdateError(null);
    setUpdatingDeviceId(device.device_id);
    try {
      const response = await apiFetch(
        `/devices/${encodeURIComponent(device.device_id)}/status`,
        token,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ status: nextStatus }),
        },
      );
      if (!response.ok) {
        throw new Error(await responseError(response));
      }
      setRefreshKey((key) => key + 1);
    } catch (reason: unknown) {
      setStatusUpdateError(
        reason instanceof TypeError
          ? "Unable to reach NetPulse. Check the service connection and try again."
          : reason instanceof Error
            ? reason.message
            : "Unable to update device status.",
      );
    } finally {
      setUpdatingDeviceId(null);
    }
  }

  function closeRegistration() {
    if (!submitting) {
      setRegistrationOpen(false);
      setRegistrationError(null);
    }
  }

  async function submitRegistration(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setRegistrationError(null);
    setSuccessMessage(null);

    const name = registration.name.trim();
    if (!name) {
      setRegistrationError("Enter a device name.");
      return;
    }
    if (name.length > 100) {
      setRegistrationError("Device name must be 100 characters or fewer.");
      return;
    }
    if (!isIPv4Address(registration.ip_address.trim())) {
      setRegistrationError("Enter a valid IPv4 address.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await registerDevice({
        ...registration,
        name,
        ip_address: registration.ip_address.trim(),
      }, token);
      setSuccessMessage(`${created.name} was registered successfully.`);
      setRegistrationOpen(false);
      setRegistration(EMPTY_REGISTRATION);
      setError(null);
      setRefreshKey((key) => key + 1);
    } catch (reason: unknown) {
      setRegistrationError(
        reason instanceof TypeError
          ? "Unable to reach the device service. Check your connection and try again."
          : reason instanceof Error
            ? reason.message
            : "Unable to register this device. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="app-shell">
      <aside className="sidebar" aria-label="Main navigation">
        <a className="brand" href="/" aria-label="NetPulse home">
          <span className="brand-mark" aria-hidden="true">
            <PulseIcon />
          </span>
          <span>Net<span className="brand-light">Pulse</span></span>
        </a>
        <div className="nav-caption">WORKSPACE</div>
        <nav>
          <a className="nav-item active" href="#overview" aria-current="page">
            <GridIcon />
            <span>Overview</span>
          </a>
          <a className="nav-item" href="#inventory">
            <DeviceIcon />
            <span>Devices</span>
            <span className="nav-count">{allDevices.length}</span>
          </a>
        </nav>
        <div className="sidebar-bottom">
          <span className={`connection-dot${error ? " disconnected" : ""}`} aria-hidden="true" />
          <span>API connection</span>
          <span className={`connection-state${error ? " disconnected" : ""}`}>
            {error ? "Offline" : loading ? "Connecting" : "Live"}
          </span>
        </div>
      </aside>

      <div className="main-panel">
        <header className="topbar">
          <div className="breadcrumb">Workspace <span>/</span> Overview</div>
          <div className="topbar-right">
            <span className={`live-indicator${error ? " disconnected" : ""}`}>
              <i aria-hidden="true" /> {error ? "API unavailable" : loading ? "Connecting" : "Live data"}
            </span>
            <div className="auth-identity">
              <span>{user?.username}</span>
              <small>{user?.role}</small>
            </div>
            <button type="button" className="logout-button" onClick={logout}>Sign out</button>
          </div>
        </header>

        <section className="content" id="overview" aria-labelledby="page-title">
          <div className="page-heading">
            <div>
              <p className="eyebrow">NETWORK OPERATIONS</p>
              <h1 id="page-title">Device overview</h1>
              <p className="page-subtitle">Monitor your network health and connected devices.</p>
            </div>
            <div className="page-heading-actions">
              {user?.role === "admin" && (
                <button className="primary-button add-device-button" onClick={openRegistration}>
                  <span aria-hidden="true">+</span> Add Device
                </button>
              )}
              <div className={`updated-badge${error ? " disconnected" : ""}`}>
                <span className={`status-pulse${error ? " disconnected" : ""}`} aria-hidden="true" />
                {error ? "API unavailable" : loading ? "Connecting to API" : "Connected to API"}
              </div>
            </div>
          </div>

          {successMessage && (
            <div className="success-message" role="status">{successMessage}</div>
          )}

          {statusUpdateError && (
            <div className="state-message error-message" role="alert">{statusUpdateError}</div>
          )}

          {error && (
            <div className="state-message error-message" role="alert">
              <span className="state-icon" aria-hidden="true">!</span>
              <div>
                <strong>Couldn’t load devices</strong>
                <p>{error} Check that the FastAPI server is running at http://127.0.0.1:18766.</p>
              </div>
            </div>
          )}

          <section className="metrics" aria-label="Device summary">
            <MetricCard
              label="Total Devices"
              value={allDevicesLoading || allDevicesError ? "—" : allDevices.length.toLocaleString()}
              detail="Across your network"
              icon={<DeviceIcon />}
              tone="blue"
              loading={allDevicesLoading}
            />
            <MetricCard
              label="Online Devices"
              value={allDevicesLoading || allDevicesError ? "—" : onlineCount.toLocaleString()}
              detail="Currently reachable"
              icon={<PulseIcon />}
              tone="green"
              loading={allDevicesLoading}
            />
            <MetricCard
              label="Offline Devices"
              value={allDevicesLoading || allDevicesError ? "—" : offlineCount.toLocaleString()}
              detail="Need attention"
              icon={<WarningIcon />}
              tone="orange"
              loading={allDevicesLoading}
            />
          </section>

          <section className="analytics-grid" aria-label="Device and alert analytics">
            <article className="analytics-card">
              <div className="analytics-heading">
                <div>
                  <p className="eyebrow">INVENTORY BREAKDOWN</p>
                  <h2>Device analytics</h2>
                </div>
                <span className="analytics-total">
                  {analyticsLoading || !analytics ? "—" : analytics.total_devices}
                </span>
              </div>
              {analyticsLoading ? (
                <div className="analytics-state" role="status">
                  <span className="spinner" /> Loading analytics…
                </div>
              ) : analyticsError ? (
                <div className="analytics-error" role="alert">{analyticsError}</div>
              ) : analytics && analytics.device_type_counts.length > 0 ? (
                <div className="type-analytics">
                  {analytics.device_type_counts.map((item) => {
                    const onlineWidth = item.total_count
                      ? (item.online_count / item.total_count) * 100
                      : 0;
                    const offlineWidth = item.total_count
                      ? (item.offline_count / item.total_count) * 100
                      : 0;
                    return (
                      <div className="type-analytics-row" key={item.device_type}>
                        <div className="type-analytics-label">
                          <span>{item.device_type}</span>
                          <span>{item.total_count}</span>
                        </div>
                        <div
                          className="stacked-bar"
                          role="img"
                          aria-label={`${item.device_type}: ${item.online_count} online, ${item.offline_count} offline`}
                        >
                          <span className="stacked-bar-online" style={{ width: `${onlineWidth}%` }} />
                          <span className="stacked-bar-offline" style={{ width: `${offlineWidth}%` }} />
                        </div>
                        <div className="type-analytics-counts">
                          <span>{item.online_count} online</span>
                          <span>{item.offline_count} offline</span>
                        </div>
                      </div>
                    );
                  })}
                  <div className="analytics-legend">
                    <span><i className="legend-online" /> Online</span>
                    <span><i className="legend-offline" /> Offline</span>
                  </div>
                </div>
              ) : (
                <div className="analytics-state">No device analytics available yet.</div>
              )}
            </article>

            <article className="analytics-card alerts-analytics-card">
              <div className="analytics-heading">
                <div>
                  <p className="eyebrow">NETWORK HEALTH</p>
                  <h2>Alert analytics</h2>
                </div>
              </div>
              {analyticsLoading ? (
                <div className="analytics-state" role="status">
                  <span className="spinner" /> Loading alerts…
                </div>
              ) : analyticsError ? (
                <div className="analytics-error" role="alert">{analyticsError}</div>
              ) : analytics ? (
                <div className="alert-analytics-content">
                  <div className="alert-stat-row">
                    <div className="alert-stat">
                      <span>Total alerts</span>
                      <strong>{analytics.total_alerts}</strong>
                    </div>
                    <div className="alert-stat">
                      <span>Devices needing attention</span>
                      <strong>{analytics.attention_device_count}</strong>
                    </div>
                    <div className="alert-stat">
                      <span>Offline with alerts</span>
                      <strong>{analytics.offline_devices_with_alerts}</strong>
                    </div>
                  </div>
                  <div className="repeated-alert-total">
                    <span>Repeated-alert devices</span>
                    <strong>{analytics.repeated_alert_device_count}</strong>
                  </div>
                  {analytics.repeated_alert_devices.length > 0 ? (
                    <div className="repeated-alert-list">
                      <h3>Repeated alerts</h3>
                      {analytics.repeated_alert_devices.map((device) => (
                        <div className="repeated-alert-row" key={device.device_id}>
                          <span>
                            <strong>{device.name}</strong>
                            <small>{device.device_type} · {device.status}</small>
                          </span>
                          <span className="alert-count-badge">{device.alert_count} alerts</span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <div className="analytics-empty-note">No devices have repeated alerts.</div>
                  )}
                  {analytics.latest_alerts.length > 0 ? (
                    <div className="latest-alert-list">
                      <h3>Latest alerts</h3>
                      {analytics.latest_alerts.slice(0, 4).map((alert) => (
                        <article className="latest-alert-card" key={alert.alert_id}>
                          <span className="latest-alert-mark" aria-hidden="true">!</span>
                          <div>
                            <strong>{alert.device_name ?? "Unknown device"}</strong>
                            <p>{alert.message}</p>
                            <time dateTime={alert.timestamp}>
                              {new Date(alert.timestamp).toLocaleString()}
                            </time>
                          </div>
                        </article>
                      ))}
                    </div>
                  ) : (
                    <div className="analytics-empty-note">No alerts have been recorded.</div>
                  )}
                </div>
              ) : (
                <div className="analytics-state">No alert analytics available.</div>
              )}
            </article>
          </section>

          <section className="inventory-card" id="inventory" aria-labelledby="inventory-title">
            <div className="inventory-heading">
              <div>
                <h2 id="inventory-title">Device inventory</h2>
                <p>Search and filter registered devices</p>
              </div>
              {!loading && !error && (
                <span className="record-count">{devices.length} records</span>
              )}
            </div>
            <div className="inventory-controls" role="search">
              <label className="search-field">
                <span>Search devices</span>
                <span className="search-input-wrap">
                  <SearchIcon />
                  <input
                    type="search"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                    placeholder="Search name or IP address"
                    aria-label="Search device name or IP address"
                  />
                </span>
              </label>
              <label className="filter-field">
                <span>Status</span>
                <select
                  value={statusFilter}
                  onChange={(event) => {
                    const value = event.target.value;
                    setStatusFilter(isDeviceStatus(value) ? value : "");
                  }}
                  aria-label="Filter by status"
                >
                  <option value="">All statuses</option>
                  <option value="online">Online</option>
                  <option value="offline">Offline</option>
                </select>
              </label>
              <label className="filter-field">
                <span>Device type</span>
                <select
                  value={typeFilter}
                  onChange={(event) => {
                    const value = event.target.value;
                    setTypeFilter(isDeviceType(value) ? value : "");
                  }}
                  aria-label="Filter by device type"
                >
                  <option value="">All types</option>
                  <option value="router">Router</option>
                  <option value="switch">Switch</option>
                  <option value="server">Server</option>
                </select>
              </label>
              <button
                type="button"
                className="clear-filters-button"
                onClick={() => {
                  setSearch("");
                  setStatusFilter("");
                  setTypeFilter("");
                }}
                disabled={!hasSelection}
              >
                Clear filters
              </button>
            </div>
            {loading ? (
              <div className="state-message loading-message" role="status" aria-live="polite">
                <span className="spinner" aria-hidden="true" />
                Loading devices…
              </div>
            ) : error ? (
              <div className="table-state">Inventory is unavailable until the API connection is restored.</div>
            ) : devices.length === 0 ? (
              <div className="state-message empty-message" role="status">
                <span className="state-icon" aria-hidden="true"><DeviceIcon /></span>
                <div>
                  <strong>{hasFilters ? "No matching devices" : "No devices yet"}</strong>
                  <p>
                    {hasFilters
                      ? "Try changing your search or filters."
                      : "No device records were returned by the API."}
                  </p>
                  {hasFilters && (
                    <button
                      type="button"
                      className="empty-clear-button"
                      onClick={() => {
                        setSearch("");
                        setStatusFilter("");
                        setTypeFilter("");
                      }}
                    >
                      Clear filters
                    </button>
                  )}
                </div>
              </div>
            ) : (
              <div className="table-scroll">
                <table>
                  <caption className="visually-hidden">Network device inventory</caption>
                  <thead>
                    <tr>
                      <th scope="col">Device ID</th>
                      <th scope="col">Name</th>
                      <th scope="col">Type</th>
                      <th scope="col">IP address</th>
                      <th scope="col">Status</th>
                      {user?.role === "admin" && <th scope="col">Actions</th>}
                    </tr>
                  </thead>
                  <tbody>
                    {devices.map((device) => (
                      <tr key={device.device_id}>
                        <td><span className="device-id">{device.device_id}</span></td>
                        <td>
                          <span className="device-name">
                            <span className={`device-avatar ${device.device_type.toLowerCase()}`} aria-hidden="true">
                              <DeviceIcon />
                            </span>
                            {device.name}
                          </span>
                        </td>
                        <td><span className="type-label">{device.device_type}</span></td>
                        <td><span className="ip-address">{device.ip_address}</span></td>
                        <td><StatusBadge status={device.status} /></td>
                        {user?.role === "admin" && (
                          <td>
                            <button
                              type="button"
                              className="status-action-button"
                              disabled={updatingDeviceId === device.device_id}
                              onClick={() => void changeDeviceStatus(device)}
                              aria-label={`Mark ${device.name} ${device.status === "online" ? "offline" : "online"}`}
                            >
                              {updatingDeviceId === device.device_id
                                ? "Updating…"
                                : `Mark ${device.status === "online" ? "offline" : "online"}`}
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
          <footer className="footer">NetPulse <span>·</span> Network visibility at a glance</footer>
        </section>
      </div>
      {registrationOpen && (
        <div className="modal-backdrop">
          <section
            className="device-dialog"
            role="dialog"
            aria-modal="true"
            aria-labelledby="registration-title"
          >
            <div className="dialog-heading">
              <div>
                <p className="eyebrow">DEVICE INVENTORY</p>
                <h2 id="registration-title">Add a device</h2>
                <p className="dialog-subtitle">Enter the device details to add it to your network.</p>
              </div>
              <button
                type="button"
                className="icon-button"
                aria-label="Close registration form"
                onClick={closeRegistration}
                disabled={submitting}
              >
                ×
              </button>
            </div>
            <form className="registration-form" onSubmit={submitRegistration}>
              <label>
                <span className="field-label">Device name <span aria-hidden="true">*</span></span>
                <input
                  autoFocus
                  type="text"
                  name="name"
                  value={registration.name}
                  onChange={(event) =>
                    setRegistration({ ...registration, name: event.target.value })
                  }
                  maxLength={100}
                  required
                  placeholder="e.g. Core router"
                  disabled={submitting}
                />
              </label>
              <label>
                <span className="field-label">Device type <span aria-hidden="true">*</span></span>
                <select
                  name="device_type"
                  value={registration.device_type}
                  onChange={(event) => {
                    const deviceType = event.target.value;
                    if (isDeviceType(deviceType)) {
                      setRegistration({ ...registration, device_type: deviceType });
                    }
                  }}
                  disabled={submitting}
                >
                  <option value="router">Router</option>
                  <option value="switch">Switch</option>
                  <option value="server">Server</option>
                </select>
              </label>
              <label>
                <span className="field-label">IPv4 address <span aria-hidden="true">*</span></span>
                <input
                  type="text"
                  name="ip_address"
                  inputMode="decimal"
                  value={registration.ip_address}
                  onChange={(event) =>
                    setRegistration({ ...registration, ip_address: event.target.value })
                  }
                  required
                  placeholder="e.g. 192.168.1.1"
                  disabled={submitting}
                />
              </label>
              <label>
                Initial status
                <select
                  name="status"
                  value={registration.status}
                  onChange={(event) => {
                    const status = event.target.value;
                    if (isDeviceStatus(status)) {
                      setRegistration({ ...registration, status });
                    }
                  }}
                  disabled={submitting}
                >
                  <option value="online">Online</option>
                  <option value="offline">Offline</option>
                </select>
              </label>
              {registrationError && (
                <p className="form-error" role="alert">{registrationError}</p>
              )}
              <div className="form-actions">
                <button
                  type="button"
                  className="secondary-button"
                  onClick={closeRegistration}
                  disabled={submitting}
                >
                  Cancel
                </button>
                <button type="submit" className="primary-button" disabled={submitting}>
                  {submitting ? (
                    <><span className="button-spinner" aria-hidden="true" /> Registering…</>
                  ) : (
                    "Register device"
                  )}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
    </main>
  );
}

function isIPv4Address(value: string): boolean {
  const parts = value.split(".");
  return (
    parts.length === 4 &&
    parts.every((part) =>
      /^(25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)$/.test(part),
    )
  );
}

function isDeviceType(value: string): value is DeviceType {
  return value === "router" || value === "switch" || value === "server";
}

function isDeviceStatus(value: string): value is DeviceStatus {
  return value === "online" || value === "offline";
}

function MetricCard({
  label,
  value,
  detail,
  icon,
  tone,
  loading,
}: {
  label: string;
  value: string;
  detail: string;
  icon: React.ReactNode;
  tone: "blue" | "green" | "orange";
  loading: boolean;
}) {
  return (
    <article className="metric-card">
      <div className={`metric-icon ${tone}`} aria-hidden="true">{icon}</div>
      <div className="metric-label">{label}</div>
      <div className={`metric-value${loading ? " shimmer" : ""}`} aria-live="polite">{value}</div>
      <div className="metric-detail">{detail}</div>
    </article>
  );
}

function StatusBadge({ status }: { status: string }) {
  const tone = status === "online" ? "online" : status === "offline" ? "offline" : "unknown";
  return (
    <span className={`status-badge ${tone}`}>
      <span className="badge-dot" aria-hidden="true" />
      {status}
    </span>
  );
}

function PulseIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 12h4l3-8 4 16 3-8h4" />
    </svg>
  );
}

function GridIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3.5" y="3.5" width="7" height="7" rx="1.5" />
      <rect x="13.5" y="3.5" width="7" height="7" rx="1.5" />
      <rect x="3.5" y="13.5" width="7" height="7" rx="1.5" />
      <rect x="13.5" y="13.5" width="7" height="7" rx="1.5" />
    </svg>
  );
}

function DeviceIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="4" width="18" height="7" rx="2" />
      <rect x="3" y="13" width="18" height="7" rx="2" />
      <path d="M7 7.5h.01M7 16.5h.01M11 7.5h6M11 16.5h6" />
    </svg>
  );
}

function WarningIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d="m10.3 4.3-7 12.1A2 2 0 0 0 5 19.5h14a2 2 0 0 0 1.7-3.1l-7-12.1a2 2 0 0 0-3.4 0Z" />
      <path d="M12 9v4M12 16.5h.01" />
    </svg>
  );
}

function SearchIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="10.8" cy="10.8" r="6.8" />
      <path d="m16 16 4.5 4.5" />
    </svg>
  );
}

export default App;
