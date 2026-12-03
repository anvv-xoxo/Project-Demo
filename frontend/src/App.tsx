import { useEffect, useState } from "react";

type Device = {
  device_id: string;
  name: string;
  device_type: string;
  ip_address: string;
  status: string;
};

function isDevice(value: unknown): value is Device {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const record = value as Record<string, unknown>;
  return (
    typeof record.device_id === "string" &&
    typeof record.name === "string" &&
    typeof record.device_type === "string" &&
    typeof record.ip_address === "string" &&
    typeof record.status === "string"
  );
}

async function fetchDevices(signal: AbortSignal): Promise<Device[]> {
  const response = await fetch("/devices", { signal });
  if (!response.ok) {
    throw new Error(`The device service returned HTTP ${response.status}.`);
  }

  const body: unknown = await response.json();
  if (!Array.isArray(body) || !body.every(isDevice)) {
    throw new Error("The device service returned an unexpected response.");
  }
  return body;
}

function App() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    fetchDevices(controller.signal)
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
  }, []);

  const onlineCount = devices.filter((device) => device.status === "online").length;
  const offlineCount = devices.filter((device) => device.status === "offline").length;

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
            <span className="nav-count">{devices.length}</span>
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
            <div className="avatar" aria-label="NetPulse workspace">N</div>
          </div>
        </header>

        <section className="content" id="overview" aria-labelledby="page-title">
          <div className="page-heading">
            <div>
              <p className="eyebrow">NETWORK OPERATIONS</p>
              <h1 id="page-title">Device overview</h1>
              <p className="page-subtitle">Monitor your network health and connected devices.</p>
            </div>
            <div className={`updated-badge${error ? " disconnected" : ""}`}>
              <span className={`status-pulse${error ? " disconnected" : ""}`} aria-hidden="true" />
              {error ? "API unavailable" : loading ? "Connecting to API" : "Connected to API"}
            </div>
          </div>

          {error && (
            <div className="state-message error-message" role="alert">
              <span className="state-icon" aria-hidden="true">!</span>
              <div>
                <strong>Couldn’t load devices</strong>
                <p>{error} Check that the FastAPI server is running at http://127.0.0.1:8000.</p>
              </div>
            </div>
          )}

          <section className="metrics" aria-label="Device summary">
            <MetricCard
              label="Total Devices"
              value={loading || error ? "—" : devices.length.toLocaleString()}
              detail="Across your network"
              icon={<DeviceIcon />}
              tone="blue"
              loading={loading}
            />
            <MetricCard
              label="Online Devices"
              value={loading || error ? "—" : onlineCount.toLocaleString()}
              detail="Currently reachable"
              icon={<PulseIcon />}
              tone="green"
              loading={loading}
            />
            <MetricCard
              label="Offline Devices"
              value={loading || error ? "—" : offlineCount.toLocaleString()}
              detail="Need attention"
              icon={<WarningIcon />}
              tone="orange"
              loading={loading}
            />
          </section>

          <section className="inventory-card" id="inventory" aria-labelledby="inventory-title">
            <div className="inventory-heading">
              <div>
                <h2 id="inventory-title">Device inventory</h2>
                <p>All registered devices in your network</p>
              </div>
              {!loading && !error && (
                <span className="record-count">{devices.length} records</span>
              )}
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
                  <strong>No devices yet</strong>
                  <p>No device records were returned by the API.</p>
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
    </main>
  );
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

export default App;
