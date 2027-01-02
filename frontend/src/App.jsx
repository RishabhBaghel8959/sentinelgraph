import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowDownRight,
  BarChart3,
  CheckCircle2,
  ClipboardList,
  CircleHelp,
  Clock3,
  ExternalLink,
  FileText,
  Fingerprint,
  Gauge,
  LayoutDashboard,
  LockKeyhole,
  LogOut,
  Network,
  RefreshCw,
  Search,
  Settings2,
  Shield,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  UserRound,
  Users,
  X,
  Zap,
} from "lucide-react";

const API_BASE_DEFAULT = import.meta.env.VITE_API_BASE_URL || "";

const NAV_ITEMS = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "score", label: "Score a transaction", icon: ScanIcon },
  { id: "drift", label: "Drift monitor", icon: Activity },
  { id: "activity", label: "Transaction history", icon: BarChart3 },
  { id: "cases", label: "Investigation cases", icon: ClipboardList },
];

function ScanIcon(props) {
  return <Fingerprint {...props} />;
}

function formatPercent(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return `${(value * 100).toFixed(1)}%`;
}

function formatNumber(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(value);
}

function formatTime(value) {
  return new Intl.DateTimeFormat("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).format(new Date(value));
}

function decisionLabel(decision) {
  if (!decision) return "Awaiting score";
  if (decision === "no_flag") return "No flag";
  if (decision === "review_recommended") return "Review recommended";
  if (decision === "manual_review_drift_detected") return "Manual review · drift";
  if (decision === "manual_review_monitor_warming_up") return "Manual review · warming up";
  if (decision === "manual_review_monitor_unavailable") return "Manual review · monitor unavailable";
  return decision.replaceAll("_", " ");
}

function statusTone(status) {
  if (status === "stable" || status === "ready") return "success";
  if (status === "drift_detected" || status === "not_ready" || status === "error") return "danger";
  if (status === "warming_up") return "warning";
  return "neutral";
}

function MetricCard({ label, value, hint, icon: Icon, tone = "blue" }) {
  return (
    <article className="metric-card">
      <div className={`metric-icon metric-icon-${tone}`}>
        <Icon size={19} strokeWidth={1.9} />
      </div>
      <div className="metric-copy">
        <p className="metric-label">{label}</p>
        <p className="metric-value">{value}</p>
        <p className="metric-hint">{hint}</p>
      </div>
    </article>
  );
}

function Pill({ tone = "neutral", children, dot = false }) {
  return (
    <span className={`pill pill-${tone}`}>
      {dot && <span className="pill-dot" />}
      {children}
    </span>
  );
}

function EmptyState({ icon: Icon = Activity, title, text }) {
  return (
    <div className="empty-state">
      <div className="empty-icon"><Icon size={22} /></div>
      <strong>{title}</strong>
      <p>{text}</p>
    </div>
  );
}

function AuthScreen({ base, mode, setMode, form, setForm, onSubmit, busy, error }) {
  return (
    <div className="auth-shell">
      <section className="auth-card">
        <div className="auth-brand">
          <div className="brand-mark"><Network size={22} /></div>
          <div>
            <strong>SentinelGraph</strong>
            <span>RISK INTELLIGENCE</span>
          </div>
        </div>
        <div className="auth-eyebrow"><ShieldCheck size={14} /> SECURE WORKSPACE ACCESS</div>
        <h1>{mode === "register" ? "Create your account" : "Welcome back."}</h1>
        <p className="auth-description">
          {mode === "register"
            ? "Register for a viewer account. An administrator can grant additional permissions."
            : "Sign in with your SentinelGraph account to access your workspace."}
        </p>
        <form className="auth-form" onSubmit={onSubmit}>
          {mode === "register" && (
            <label className="field">
              Full name
              <input
                value={form.full_name}
                onChange={(event) => setForm({ ...form, full_name: event.target.value })}
                minLength={2}
                maxLength={120}
                autoComplete="name"
                required
              />
            </label>
          )}
          <label className="field">
            Email address
            <input
              type="email"
              value={form.email}
              onChange={(event) => setForm({ ...form, email: event.target.value })}
              autoComplete="email"
              required
            />
          </label>
          <label className="field">
            Password
            <input
              type="password"
              value={form.password}
              onChange={(event) => setForm({ ...form, password: event.target.value })}
              minLength={mode === "register" ? 12 : 1}
              maxLength={128}
              autoComplete={mode === "register" ? "new-password" : "current-password"}
              required
            />
            {mode === "register" && <small className="auth-hint">Use at least 12 characters.</small>}
          </label>
          {error && <div className="inline-error"><AlertTriangle size={15} />{error}</div>}
          <button className="button-primary auth-submit" disabled={busy} type="submit">
            {busy ? <RefreshCw size={16} className="spin" /> : <LockKeyhole size={16} />}
            {busy ? "Please wait…" : mode === "register" ? "Create viewer account" : "Sign in"}
          </button>
        </form>
        <div className="auth-switch">
          {mode === "register" ? "Already have an account?" : "New to SentinelGraph?"}
          <button
            type="button"
            onClick={() => {
              setMode(mode === "register" ? "login" : "register");
            }}
          >
            {mode === "register" ? "Sign in" : "Create account"}
          </button>
        </div>
        <div className="auth-security-note">
          <LockKeyhole size={14} />
          Access is protected by short-lived JWT sessions and role-based permissions.
        </div>
        <div className="auth-api-note">API · {base || "Local development proxy"}</div>
      </section>
    </div>
  );
}

function App() {
  const [apiBase, setApiBase] = useState(API_BASE_DEFAULT);
  const [accessToken, setAccessToken] = useState("");
  const [currentUser, setCurrentUser] = useState(null);
  const [authMode, setAuthMode] = useState("login");
  const [authForm, setAuthForm] = useState({ full_name: "", email: "", password: "" });
  const [authBusy, setAuthBusy] = useState(false);
  const [authError, setAuthError] = useState("");
  const [users, setUsers] = useState([]);
  const [usersError, setUsersError] = useState("");
  const [showSettings, setShowSettings] = useState(false);
  const [health, setHealth] = useState("checking");
  const [model, setModel] = useState(null);
  const [modelError, setModelError] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [activeNav, setActiveNav] = useState("overview");
  const [transactions, setTransactions] = useState([]);
  const [historySummary, setHistorySummary] = useState(null);
  const [historyTotal, setHistoryTotal] = useState(0);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [historyQuery, setHistoryQuery] = useState("");
  const [historyRiskBand, setHistoryRiskBand] = useState("");
  const [auditEvents, setAuditEvents] = useState([]);
  const [auditTotal, setAuditTotal] = useState(0);
  const [auditError, setAuditError] = useState("");
  const [selectedDetail, setSelectedDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [caseItems, setCaseItems] = useState([]);
  const [caseTotal, setCaseTotal] = useState(0);
  const [caseSummary, setCaseSummary] = useState(null);
  const [caseLoading, setCaseLoading] = useState(false);
  const [caseError, setCaseError] = useState("");
  const [caseStatusFilter, setCaseStatusFilter] = useState("");
  const [casePriorityFilter, setCasePriorityFilter] = useState("");
  const [selectedCase, setSelectedCase] = useState(null);
  const [caseActionBusy, setCaseActionBusy] = useState(false);
  const [caseNoteText, setCaseNoteText] = useState("");
  const [caseNoteType, setCaseNoteType] = useState("comment");
  const [form, setForm] = useState({
    transaction_id: "demo-tx-001",
    sender_id: "customer-1042",
    receiver_id: "merchant-7781",
    amount: "8500",
  });
  const [scoring, setScoring] = useState(false);
  const [scoreError, setScoreError] = useState("");
  const [notice, setNotice] = useState("");
  const lastTimestamp = useRef(0);

  const base = apiBase.trim().replace(/\/+$/, "");

  const apiRequest = useCallback(async (path, options = {}) => {
    const headers = {
      "Content-Type": "application/json",
      ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      ...(options.headers || {}),
    };
    const response = await fetch(`${base}${path}`, { ...options, headers });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      if (response.status === 401 && accessToken) {
        setAccessToken("");
        setCurrentUser(null);
        setUsers([]);
        setTransactions([]);
        setCaseItems([]);
        setSelectedCase(null);
      }
      const detail = typeof body.detail === "string" ? body.detail : `Request failed (${response.status})`;
      throw new Error(detail);
    }
    return body;
  }, [accessToken, base]);

  const refresh = useCallback(async () => {
    setRefreshing(true);
    setModelError("");
    const healthPromise = fetch(`${base}/health/ready`).then(async (response) => {
      const body = await response.json().catch(() => ({}));
      if (response.ok && body.model_available) return "ready";
      return body.status || "not_ready";
    });
    const modelPromise = accessToken ? apiRequest("/api/v1/model") : Promise.resolve(null);
    const [healthResult, modelResult] = await Promise.allSettled([healthPromise, modelPromise]);

    if (healthResult.status === "fulfilled") setHealth(healthResult.value);
    else setHealth("error");

    if (modelResult.status === "fulfilled") {
      setModel(modelResult.value);
    } else {
      setModel(null);
      setModelError(modelResult.reason?.message || "Unable to load model status");
    }
    setRefreshing(false);
  }, [accessToken, apiRequest, base]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const loadHistory = useCallback(async () => {
    if (!currentUser || !["admin", "analyst"].includes(currentUser.role)) {
      setTransactions([]);
      setHistorySummary(null);
      setHistoryTotal(0);
      return;
    }
    setHistoryLoading(true);
    setHistoryError("");
    try {
      const params = new URLSearchParams({ skip: "0", limit: "50" });
      if (historyQuery.trim()) params.set("transaction_id", historyQuery.trim());
      if (historyRiskBand) params.set("risk_band", historyRiskBand);
      const [history, summary] = await Promise.all([
        apiRequest(`/api/v1/transactions?${params.toString()}`),
        apiRequest("/api/v1/transactions/summary"),
      ]);
      setTransactions(history.items.map((item) => ({
        transaction_id: item.transaction_id,
        timestamp: item.timestamp,
        sender_id: item.sender_id,
        receiver_id: item.receiver_id,
        amount: item.amount,
        receivedAt: item.created_at,
        result: {
          risk_score: item.risk_score,
          risk_band: item.risk_band,
          threshold: item.threshold,
          decision: item.decision,
          drift_alert: item.drift_alert,
          drift_status: item.drift_status,
          drifted_features: item.drifted_features,
          drift_sample_count: item.drift_sample_count,
          drift_max_psi: item.drift_max_psi,
          review_reason: item.review_reason,
        },
      })));
      setHistoryTotal(history.total);
      setHistorySummary(summary);
    } catch (error) {
      setHistoryError(error.message || "Could not load transaction history");
    } finally {
      setHistoryLoading(false);
    }
  }, [apiRequest, currentUser, historyQuery, historyRiskBand]);

  const loadAuditEvents = useCallback(async () => {
    if (currentUser?.role !== "admin") {
      setAuditEvents([]);
      setAuditTotal(0);
      return;
    }
    try {
      const result = await apiRequest("/api/v1/audit-events?skip=0&limit=25");
      setAuditEvents(result.items);
      setAuditTotal(result.total);
      setAuditError("");
    } catch (error) {
      setAuditError(error.message || "Could not load audit events");
    }
  }, [apiRequest, currentUser?.role]);

  const openTransaction = async (transactionId) => {
    setSelectedDetail(null);
    setDetailLoading(true);
    try {
      const result = await apiRequest(`/api/v1/transactions/${encodeURIComponent(transactionId)}`);
      setSelectedDetail(result);
    } catch (error) {
      setHistoryError(error.message || "Could not load transaction details");
    } finally {
      setDetailLoading(false);
    }
  };

  const loadCases = useCallback(async () => {
    if (!["admin", "analyst"].includes(currentUser?.role || "")) {
      setCaseItems([]);
      setCaseSummary(null);
      setCaseTotal(0);
      setSelectedCase(null);
      return;
    }
    setCaseLoading(true);
    setCaseError("");
    try {
      const params = new URLSearchParams({ skip: "0", limit: "100" });
      if (caseStatusFilter) params.set("status", caseStatusFilter);
      if (casePriorityFilter) params.set("priority", casePriorityFilter);
      const [list, summary] = await Promise.all([
        apiRequest(`/api/v1/cases?${params.toString()}`),
        apiRequest("/api/v1/cases/summary"),
      ]);
      setCaseItems(list.items);
      setCaseTotal(list.total);
      setCaseSummary(summary);
    } catch (error) {
      setCaseError(error.message || "Could not load investigation cases");
    } finally {
      setCaseLoading(false);
    }
  }, [apiRequest, casePriorityFilter, caseStatusFilter, currentUser?.role]);

  const openCase = async (caseId) => {
    setCaseError("");
    try {
      const result = await apiRequest(`/api/v1/cases/${caseId}`);
      setSelectedCase(result);
    } catch (error) {
      setCaseError(error.message || "Could not load case details");
    }
  };

  const createCaseFromTransaction = async (transactionId) => {
    setCaseError("");
    setCaseActionBusy(true);
    try {
      const result = await apiRequest("/api/v1/cases", {
        method: "POST",
        body: JSON.stringify({
          transaction_id: transactionId,
          title: `Review transaction ${transactionId}`,
        }),
      });
      setSelectedCase(result);
      await loadCases();
      setNotice(`Investigation case ${result.case.case_number} created.`);
      jumpTo("cases");
    } catch (error) {
      setCaseError(error.message || "Could not create investigation case");
    } finally {
      setCaseActionBusy(false);
    }
  };

  const updateCaseAssignment = async (caseId, assignedToUserId) => {
    setCaseActionBusy(true);
    setCaseError("");
    try {
      await apiRequest(`/api/v1/cases/${caseId}/assignment`, {
        method: "PATCH",
        body: JSON.stringify({
          assigned_to_user_id: assignedToUserId === "" ? null : Number(assignedToUserId),
        }),
      });
      await Promise.all([loadCases(), openCase(caseId)]);
      setNotice("Case assignment updated.");
    } catch (error) {
      setCaseError(error.message || "Case assignment failed");
    } finally {
      setCaseActionBusy(false);
    }
  };

  const updateCaseStatus = async (caseId, status, resolutionOutcome = null) => {
    setCaseActionBusy(true);
    setCaseError("");
    try {
      await apiRequest(`/api/v1/cases/${caseId}/status`, {
        method: "PATCH",
        body: JSON.stringify({
          status,
          resolution_outcome: resolutionOutcome,
        }),
      });
      await Promise.all([loadCases(), openCase(caseId)]);
      setNotice(status === "resolved" ? "Investigation case resolved." : "Case workflow updated.");
    } catch (error) {
      setCaseError(error.message || "Case status update failed");
    } finally {
      setCaseActionBusy(false);
    }
  };

  const addCaseNote = async (event) => {
    event.preventDefault();
    if (!selectedCase || !caseNoteText.trim()) return;
    setCaseActionBusy(true);
    setCaseError("");
    try {
      await apiRequest(`/api/v1/cases/${selectedCase.case.id}/notes`, {
        method: "POST",
        body: JSON.stringify({
          note_type: caseNoteType,
          content: caseNoteText.trim(),
        }),
      });
      setCaseNoteText("");
      await openCase(selectedCase.case.id);
      setNotice("Investigation note added.");
    } catch (error) {
      setCaseError(error.message || "Could not add investigation note");
    } finally {
      setCaseActionBusy(false);
    }
  };

  const handleAuthSubmit = async (event) => {
    event.preventDefault();
    setAuthError("");
    setAuthBusy(true);
    try {
      if (authMode === "register") {
        const registration = await fetch(`${base}/api/v1/auth/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            email: authForm.email.trim(),
            full_name: authForm.full_name.trim(),
            password: authForm.password,
          }),
        });
        const registrationBody = await registration.json().catch(() => ({}));
        if (!registration.ok) {
          throw new Error(typeof registrationBody.detail === "string"
            ? registrationBody.detail
            : `Registration failed (${registration.status})`);
        }
      }

      const credentials = new URLSearchParams({
        username: authForm.email.trim(),
        password: authForm.password,
      });
      const response = await fetch(`${base}/api/v1/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: credentials,
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(typeof body.detail === "string" ? body.detail : "Sign in failed");
      }

      setAccessToken(body.access_token);
      setCurrentUser(body.user);
      setAuthForm((value) => ({ ...value, password: "" }));
      setAuthMode("login");
      setTransactions([]);
      setNotice(authMode === "register" ? "Account created. Welcome to SentinelGraph." : "Signed in successfully.");
    } catch (error) {
      setAuthError(error.message || "Authentication failed.");
    } finally {
      setAuthBusy(false);
    }
  };

  const logout = () => {
    setAccessToken("");
    setCurrentUser(null);
    setUsers([]);
    setTransactions([]);
    setCaseItems([]);
    setSelectedCase(null);
    setModel(null);
    setModelError("");
    setAuthError("");
    setNotice("");
  };

  const isAdmin = currentUser?.role === "admin";
  const canScore = currentUser?.role === "admin" || currentUser?.role === "analyst";
  const visibleNavItems = NAV_ITEMS.filter(
    (item) => (item.id !== "score" && item.id !== "cases") || canScore
  );

  const loadUsers = useCallback(async () => {
    if (currentUser?.role !== "admin") {
      setUsers([]);
      return;
    }
    try {
      const result = await apiRequest("/api/v1/auth/users");
      setUsers(result);
      setUsersError("");
    } catch (error) {
      setUsersError(error.message || "Could not load accounts");
    }
  }, [apiRequest, currentUser]);

  useEffect(() => {
    if (currentUser?.role === "admin") loadUsers();
    else setUsers([]);
  }, [currentUser?.role, loadUsers]);

  useEffect(() => {
    if (currentUser?.role === "admin" || currentUser?.role === "analyst") {
      loadHistory();
    } else {
      setTransactions([]);
      setHistorySummary(null);
      setHistoryTotal(0);
    }
    // History filters are applied explicitly with the Apply filters button.
  }, [currentUser?.role]);

  useEffect(() => {
    if (currentUser?.role === "admin") loadAuditEvents();
    else setAuditEvents([]);
  }, [currentUser?.role, loadAuditEvents]);

  useEffect(() => {
    if (currentUser?.role === "admin" || currentUser?.role === "analyst") loadCases();
    else setCaseItems([]);
  }, [currentUser?.role, loadCases]);

  const updateUserRole = async (userId, role) => {
    try {
      await apiRequest(`/api/v1/auth/users/${userId}/role`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      });
      await loadUsers();
      setNotice("User role updated.");
    } catch (error) {
      setUsersError(error.message || "Role update failed");
    }
  };

  const updateUserActive = async (userId, isActive) => {
    try {
      await apiRequest(`/api/v1/auth/users/${userId}/active`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: isActive }),
      });
      await loadUsers();
      setNotice(isActive ? "Account activated." : "Account deactivated.");
    } catch (error) {
      setUsersError(error.message || "Account update failed");
    }
  };

  const metrics = model?.metrics || {};
  const driftConfig = model?.drift_monitoring || {};
  const latest = transactions[0] || null;
  const latestDrift = latest?.result || null;
  const scoredCount = historySummary?.total_transactions ?? historyTotal;
  const reviewCount = historySummary?.review_recommended ?? 0;
  const highRiskCount = historySummary?.high_risk ?? 0;
  const driftDetectedCount = historySummary?.drift_alerts ?? 0;
  const driftSampleCount = latestDrift?.drift_sample_count ?? 0;
  const driftMinSamples = driftConfig.minimum_samples ?? 100;
  const driftProgress = Math.min(100, (driftSampleCount / Math.max(driftMinSamples, 1)) * 100);
  const driftStatus = latestDrift?.drift_status || "not_started";

  const riskDistribution = useMemo(() => {
    const total = historySummary?.total_transactions || 0;
    return ["high", "medium", "low"].map((band) => {
      const count = historySummary?.[`${band}_risk`] ?? 0;
      return { band, count, percent: total ? (count / total) * 100 : 0 };
    });
  }, [historySummary]);

  const scoreTrend = useMemo(() => transactions.slice(0, 12).reverse(), [transactions]);

  const jumpTo = (id) => {
    setActiveNav(id);
    const element = document.getElementById(id);
    element?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  const submitScore = async (event) => {
    event.preventDefault();
    setScoreError("");
    setNotice("");

    const amount = Number(form.amount);
    if (!form.transaction_id.trim() || !form.sender_id.trim() || !form.receiver_id.trim()) {
      setScoreError("Transaction, sender, and receiver IDs are required.");
      return;
    }
    if (!Number.isFinite(amount) || amount < 0) {
      setScoreError("Enter a valid non-negative amount.");
      return;
    }

    setScoring(true);
    const timestampMs = Math.max(Date.now(), lastTimestamp.current + 1000);
    lastTimestamp.current = timestampMs;
    const payload = {
      transaction_id: form.transaction_id.trim(),
      timestamp: new Date(timestampMs).toISOString(),
      sender_id: form.sender_id.trim(),
      receiver_id: form.receiver_id.trim(),
      amount,
    };

    try {
      await apiRequest("/api/v1/score", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setNotice(`Scored ${payload.transaction_id} successfully and saved to transaction history.`);
      setForm((current) => ({
        ...current,
        transaction_id: `demo-tx-${String(Date.now()).slice(-6)}`,
      }));
      await Promise.all([loadHistory(), refresh(), loadAuditEvents()]);
    } catch (error) {
      setScoreError(error.message || "Scoring request failed.");
    } finally {
      setScoring(false);
    }
  };

  const scoreBars = scoreTrend.map((item, index) => {
    const score = Math.max(0, Math.min(1, item.result.risk_score));
    const x = scoreTrend.length === 1 ? 240 : 12 + (index / (scoreTrend.length - 1)) * 456;
    return { x, y: 118 - score * 92, score };
  });
  const trendLine = scoreBars.map((point) => `${point.x},${point.y}`).join(" ");

  if (!accessToken || !currentUser) {
    return (
      <AuthScreen
        base={base}
        mode={authMode}
        setMode={(mode) => {
          setAuthMode(mode);
          setAuthError("");
        }}
        form={authForm}
        setForm={setAuthForm}
        onSubmit={handleAuthSubmit}
        busy={authBusy}
        error={authError}
      />
    );
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Network size={22} /></div>
          <div>
            <div className="brand-name">SentinelGraph</div>
            <div className="brand-subtitle">RISK INTELLIGENCE</div>
          </div>
        </div>

        <div className="sidebar-section-label">WORKSPACE</div>
        <nav className="nav-list" aria-label="Main navigation">
          {visibleNavItems.map(({ id, label, icon: Icon }) => (
            <button
              className={`nav-item ${activeNav === id ? "nav-item-active" : ""}`}
              key={id}
              onClick={() => jumpTo(id)}
              type="button"
            >
              <Icon size={18} />
              <span>{label}</span>
              {id === "score" && <span className="nav-plus">+</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-spacer" />
        <div className="sidebar-health">
          <div className="sidebar-health-top">
            <span className="health-pulse" />
            <span>API CONNECTION</span>
          </div>
          <strong>{health === "ready" ? "Connected" : health === "checking" ? "Checking…" : "Needs attention"}</strong>
          <span className="sidebar-health-sub">{base || "Local development proxy"}</span>
        </div>
        <div className="sidebar-footer">
          <div className="avatar">SG</div>
          <div className="footer-copy">
            <strong>{currentUser.full_name}</strong>
            <span>{currentUser.email} · {currentUser.role}</span>
          </div>
          <CircleHelp size={17} />
        </div>
      </aside>

      <main className="main-area" id="overview">
        <header className="topbar">
          <div className="breadcrumb">
            <span>Workspace</span>
            <span className="breadcrumb-slash">/</span>
            <strong>Overview</strong>
          </div>
          <div className="topbar-actions">
            <Pill tone={health === "ready" ? "success" : health === "checking" ? "warning" : "danger"} dot>
              {health === "ready" ? "API connected" : health === "checking" ? "Connecting" : "API unavailable"}
            </Pill>
            <button className="icon-button" onClick={refresh} disabled={refreshing} title="Refresh model status" type="button">
              <RefreshCw size={17} className={refreshing ? "spin" : ""} />
            </button>
            <Pill tone="neutral"><UserRound size={12} /> {currentUser.full_name} · {currentUser.role}</Pill>
            <button className="settings-button" onClick={() => setShowSettings((value) => !value)} type="button">
              <Settings2 size={17} />
              <span>Connection</span>
            </button>
            <button className="icon-button" onClick={logout} title="Sign out" type="button" aria-label="Sign out">
              <LogOut size={16} />
            </button>
          </div>
        </header>

        {showSettings && (
          <section className="connection-panel">
            <div className="connection-heading">
              <div><strong>API connection</strong><p>Blank base URL uses the local Vite proxy.</p></div>
              <button className="icon-button" onClick={() => setShowSettings(false)} type="button" aria-label="Close settings"><X size={16} /></button>
            </div>
            <div className="connection-fields connection-fields-single">
              <label>
                API base URL
                <input value={apiBase} onChange={(event) => setApiBase(event.target.value)} placeholder="Leave blank for local proxy" />
              </label>
              <button className="button-primary connection-save" onClick={refresh} disabled={refreshing} type="button">
                <RefreshCw size={15} /> Test connection
              </button>
            </div>
          </section>
        )}

        <div className="page-content">
          <section className="page-heading">
            <div>
              <div className="eyebrow"><Sparkles size={14} /> TRANSACTION RISK OVERVIEW</div>
              <h1>Good to see you.</h1>
              <p>Monitor transaction risk, model health, and feature drift from one workspace.</p>
            </div>
            <div className="heading-date">
              <Clock3 size={16} />
              <span>{new Intl.DateTimeFormat("en-IN", { dateStyle: "medium" }).format(new Date())}</span>
            </div>
          </section>

          {modelError && (
            <div className="alert-banner alert-banner-danger">
              <AlertTriangle size={18} />
              <div><strong>Model status could not be loaded</strong><span>{modelError}. Check the API URL, or sign in again if your access token expired.</span></div>
              <button onClick={refresh} type="button">Retry</button>
            </div>
          )}
          {notice && (
            <div className="alert-banner alert-banner-success">
              <CheckCircle2 size={18} /><span>{notice}</span><button onClick={() => setNotice("")} type="button" aria-label="Dismiss"><X size={16} /></button>
            </div>
          )}

          <section className="metric-grid" aria-label="Session metrics">
            <MetricCard label="Transactions scored" value={formatNumber(scoredCount)} hint="This browser session" icon={Activity} tone="blue" />
            <MetricCard label="Sent for review" value={formatNumber(reviewCount)} hint="Manual or model review decisions" icon={ShieldAlert} tone="amber" />
            <MetricCard label="High-risk results" value={formatNumber(highRiskCount)} hint="Risk band marked high" icon={Zap} tone="rose" />
            <MetricCard label="Drift alerts" value={formatNumber(driftDetectedCount)} hint="Confirmed PSI threshold alerts" icon={AlertTriangle} tone="violet" />
          </section>

          {isAdmin && (
            <section className="panel users-admin-panel">
              <div className="panel-header compact-header">
                <div>
                  <div className="panel-kicker">ACCESS CONTROL</div>
                  <h2>User management</h2>
                  <p>Admin-only · roles are enforced by the API.</p>
                </div>
                <Pill tone="success" dot>Administrator</Pill>
              </div>
              {usersError && <div className="inline-error"><AlertTriangle size={15} />{usersError}</div>}
              {users.length ? (
                <div className="table-scroll">
                  <table className="activity-table">
                    <thead><tr><th>User</th><th>Email</th><th>Role</th><th>Status</th><th>Action</th></tr></thead>
                    <tbody>
                      {users.map((account) => (
                        <tr key={account.id}>
                          <td><strong>{account.full_name}</strong></td>
                          <td>{account.email}</td>
                          <td>
                            <select
                              className="role-select"
                              value={account.role}
                              disabled={account.id === currentUser.id}
                              onChange={(event) => updateUserRole(account.id, event.target.value)}
                            >
                              <option value="viewer">Viewer</option>
                              <option value="analyst">Analyst</option>
                              <option value="admin">Admin</option>
                            </select>
                          </td>
                          <td><Pill tone={account.is_active ? "success" : "danger"}>{account.is_active ? "Active" : "Disabled"}</Pill></td>
                          <td>
                            <button
                              className="text-action"
                              type="button"
                              disabled={account.id === currentUser.id}
                              onClick={() => updateUserActive(account.id, !account.is_active)}
                            >
                              {account.is_active ? "Disable" : "Activate"}
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <EmptyState icon={Users} title="No user accounts loaded" text="Refresh the dashboard or check administrator access." />
              )}
              <div className="users-footnote">New registrations receive viewer access. Promote trusted users only when their responsibilities require it.</div>
            </section>
          )}

          <div className="primary-grid">
            <section className="panel scoring-panel" id="score">
              <div className="panel-header">
                <div>
                  <div className="panel-kicker">LIVE INFERENCE</div>
                  <h2>Score a transaction</h2>
                  <p>Send a transaction to the connected SentinelGraph API.</p>
                </div>
                <div className="panel-symbol"><Fingerprint size={21} /></div>
              </div>

              {!canScore && (
                <div className="role-notice">
                  <LockKeyhole size={16} />
                  <span>Your account is a <strong>viewer</strong>. You can inspect model status, but an administrator must grant analyst access before you can score transactions.</span>
                </div>
              )}
              <form className="score-form" onSubmit={submitScore}>
                <div className="form-grid">
                  <label className="field field-wide">
                    Transaction ID
                    <input value={form.transaction_id} onChange={(event) => setForm({ ...form, transaction_id: event.target.value })} maxLength={128} required />
                  </label>
                  <label className="field">
                    Sender ID
                    <input value={form.sender_id} onChange={(event) => setForm({ ...form, sender_id: event.target.value })} maxLength={128} required />
                  </label>
                  <label className="field">
                    Receiver ID
                    <input value={form.receiver_id} onChange={(event) => setForm({ ...form, receiver_id: event.target.value })} maxLength={128} required />
                  </label>
                  <label className="field field-wide">
                    Transaction amount
                    <div className="amount-input"><span>₹</span><input value={form.amount} onChange={(event) => setForm({ ...form, amount: event.target.value })} type="number" min="0" step="0.01" required /></div>
                  </label>
                </div>
                {scoreError && <div className="inline-error"><AlertTriangle size={15} />{scoreError}</div>}
                <div className="form-footer">
                  <span><LockKeyhole size={14} /> Timestamp is generated automatically in UTC.</span>
                  <button className="button-primary" type="submit" disabled={scoring || health !== "ready" || !canScore}>
                    {scoring ? <RefreshCw size={16} className="spin" /> : <Zap size={16} />}
                    {scoring ? "Scoring…" : "Analyze transaction"}
                  </button>
                </div>
              </form>

              {latest && (
                <div className="latest-result">
                  <div className="result-topline">
                    <span>LAST RESULT · {latest.transaction_id}</span>
                    <Pill tone={latest.result.risk_band === "high" ? "danger" : latest.result.risk_band === "medium" ? "warning" : "success"}>
                      {latest.result.risk_band} risk
                    </Pill>
                  </div>
                  <div className="result-main">
                    <div><strong>{(latest.result.risk_score * 100).toFixed(2)}%</strong><span>Risk score</span></div>
                    <div className="result-divider" />
                    <div className="result-decision"><span>Decision</span><strong>{decisionLabel(latest.result.decision)}</strong></div>
                  </div>
                </div>
              )}
            </section>

            <section className="panel drift-panel" id="drift">
              <div className="panel-header">
                <div>
                  <div className="panel-kicker">MODEL OBSERVABILITY</div>
                  <h2>Feature drift monitor</h2>
                  <p>Population Stability Index against training reference.</p>
                </div>
                <div className="panel-symbol panel-symbol-purple"><Activity size={21} /></div>
              </div>

              <div className="drift-status-row">
                <div>
                  <span className="subtle-label">CURRENT STATUS</span>
                  <div className="drift-status-title">{latestDrift ? latestDrift.drift_status.replaceAll("_", " ") : "Awaiting first score"}</div>
                </div>
                <Pill tone={statusTone(driftStatus)} dot>
                  {latestDrift?.drift_alert === true ? "Drift detected" : latestDrift?.drift_alert === false ? "No PSI alert" : latestDrift?.drift_status === "warming_up" ? "Warming up" : "Not assessed"}
                </Pill>
              </div>

              <div className="drift-progress-block">
                <div className="progress-copy">
                  <span>Observation window</span>
                  <strong>{driftSampleCount} <small>/ {driftMinSamples}</small></strong>
                </div>
                <div className="progress-track"><div className="progress-fill" style={{ width: `${driftProgress}%` }} /></div>
                <div className="progress-foot"><span>{Math.round(driftProgress)}% of warm-up complete</span><span>PSI threshold {driftConfig.threshold ?? "—"}</span></div>
              </div>

              <div className="drift-detail-grid">
                <div><span>Monitoring window</span><strong>{driftConfig.window_size ?? "—"}</strong></div>
                <div><span>Maximum PSI</span><strong>{latestDrift?.drift_max_psi == null ? "—" : latestDrift.drift_max_psi.toFixed(4)}</strong></div>
              </div>

              <div className="flagged-features">
                <div className="flagged-heading"><strong>Flagged features</strong><span>{latestDrift?.drifted_features?.length || 0}</span></div>
                {latestDrift?.drifted_features?.length ? (
                  <div className="feature-tags">{latestDrift.drifted_features.map((name) => <span key={name}>{name}</span>)}</div>
                ) : (
                  <p>{latestDrift ? "No feature has crossed the configured PSI threshold in this assessment." : "Score a transaction to begin collecting feature observations."}</p>
                )}
              </div>
              {latestDrift?.review_reason && <div className="review-reason"><AlertTriangle size={15} /><span>{latestDrift.review_reason}</span></div>}
            </section>
          </div>

          <div className="secondary-grid">
            <section className="panel model-panel">
              <div className="panel-header compact-header">
                <div><div className="panel-kicker">MODEL CARD SNAPSHOT</div><h2>Model performance</h2></div>
                <Pill tone={model?.available ? "success" : "danger"} dot>{model?.available ? `v${model.version || "—"} · loaded` : "Unavailable"}</Pill>
              </div>
              {model?.metrics ? (
                <>
                  <div className="performance-grid">
                    <div><span>Precision</span><strong>{formatPercent(metrics.precision)}</strong></div>
                    <div><span>Recall</span><strong>{formatPercent(metrics.recall)}</strong></div>
                    <div><span>F1 score</span><strong>{formatPercent(metrics.f1)}</strong></div>
                    <div><span>ROC-AUC</span><strong>{formatPercent(metrics.roc_auc)}</strong></div>
                    <div><span>Average precision</span><strong>{formatPercent(metrics.average_precision)}</strong></div>
                    <div><span>Threshold</span><strong>{metrics.threshold ?? "—"}</strong></div>
                  </div>
                  <div className="model-footnote"><ShieldCheck size={15} /><span>Held-out training evaluation · support {formatNumber(metrics.support)}. Performance depends on the training dataset.</span></div>
                </>
              ) : (
                <EmptyState icon={Gauge} title="No model metrics available" text="Train an online model artifact and refresh this view." />
              )}
            </section>

            <section className="panel distribution-panel">
              <div className="panel-header compact-header">
                <div><div className="panel-kicker">PERSISTENT RECORDS</div><h2>Risk distribution</h2></div>
                <span className="small-muted">{scoredCount} scored</span>
              </div>
              {scoredCount ? (
                <div className="distribution-list">
                  {riskDistribution.map(({ band, count, percent }) => (
                    <div className="distribution-row" key={band}>
                      <div className="distribution-label"><span className={`risk-dot risk-dot-${band}`} />{band}<strong>{count}</strong></div>
                      <div className="distribution-track"><div className={`distribution-fill distribution-fill-${band}`} style={{ width: `${percent}%` }} /></div>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState icon={BarChart3} title="No session data yet" text="Your scored transactions will appear here." />
              )}
              <div className="distribution-foot"><span>Trend</span><span>Latest stored risk scores</span></div>
              {scoreBars.length > 1 ? (
                <svg className="trend-chart" viewBox="0 0 480 132" role="img" aria-label="Recent transaction risk scores">
                  <defs><linearGradient id="trendFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor="#4f86f7" stopOpacity=".22" /><stop offset="100%" stopColor="#4f86f7" stopOpacity="0" /></linearGradient></defs>
                  <line x1="10" y1="118" x2="470" y2="118" stroke="#e7edf5" />
                  <polygon points={`12,118 ${trendLine} 474,118`} fill="url(#trendFill)" />
                  <polyline points={trendLine} fill="none" stroke="#4f86f7" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
                  {scoreBars.map((point, index) => <circle key={index} cx={point.x} cy={point.y} r="3.5" fill="#fff" stroke="#4f86f7" strokeWidth="2" />)}
                </svg>
              ) : <div className="chart-placeholder">Score at least two transactions to see a trend.</div>}
            </section>
          </div>

          <section className="panel activity-panel" id="activity">
            <div className="panel-header compact-header">
              <div>
                <div className="panel-kicker">SQL-BACKED WORKSPACE HISTORY</div>
                <h2>Transaction history</h2>
                <p>Persisted records remain available after refresh and sign-in.</p>
              </div>
              <div className="history-actions">
                <span className="small-muted">{formatNumber(historyTotal)} matching records</span>
                <button className="icon-button" onClick={loadHistory} disabled={historyLoading} type="button" title="Refresh history">
                  <RefreshCw size={15} className={historyLoading ? "spin" : ""} />
                </button>
              </div>
            </div>
            <div className="history-filters">
              <label className="history-search">
                <Search size={15} />
                <input
                  value={historyQuery}
                  onChange={(event) => setHistoryQuery(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") loadHistory();
                  }}
                  placeholder="Search transaction ID"
                />
              </label>
              <select value={historyRiskBand} onChange={(event) => setHistoryRiskBand(event.target.value)}>
                <option value="">All risk bands</option>
                <option value="high">High risk</option>
                <option value="medium">Medium risk</option>
                <option value="low">Low risk</option>
              </select>
              <button className="button-primary history-filter-button" onClick={loadHistory} disabled={historyLoading} type="button">
                <Search size={14} /> Apply filters
              </button>
            </div>
            {historyError && <div className="inline-error"><AlertTriangle size={15} />{historyError}</div>}
            {historyLoading ? (
              <EmptyState icon={RefreshCw} title="Loading transaction history" text="Fetching stored records from SQL." />
            ) : transactions.length ? (
              <div className="table-scroll">
                <table className="activity-table">
                  <thead><tr><th>Transaction</th><th>Time</th><th>Sender → Receiver</th><th>Amount</th><th>Risk</th><th>Drift</th><th>Decision</th><th>Investigation</th></tr></thead>
                  <tbody>
                    {transactions.map((item) => (
                      <tr key={item.transaction_id}>
                        <td>
                          <button className="transaction-link" type="button" onClick={() => openTransaction(item.transaction_id)}>
                            {item.transaction_id}
                          </button>
                        </td>
                        <td>{formatTime(item.timestamp)}</td>
                        <td><span className="account-pair">{item.sender_id} <ArrowDownRight size={12} /> {item.receiver_id}</span></td>
                        <td>₹{formatNumber(item.amount)}</td>
                        <td><strong className={`risk-text risk-text-${item.result.risk_band}`}>{(item.result.risk_score * 100).toFixed(1)}%</strong></td>
                        <td><Pill tone={statusTone(item.result.drift_status)}>{item.result.drift_status.replaceAll("_", " ")}</Pill></td>
                        <td><span className="decision-text">{decisionLabel(item.result.decision)}</span></td>
                        <td>
                          {caseItems.some((entry) => entry.transaction_id === item.transaction_id) ? (
                            <Pill tone="neutral">Case exists</Pill>
                          ) : (
                            <button
                              className="text-action"
                              type="button"
                              disabled={caseActionBusy}
                              onClick={() => createCaseFromTransaction(item.transaction_id)}
                            >
                              Create case
                            </button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState icon={Search} title="No stored transactions found" text="Score a transaction as an analyst or admin, or adjust your filters." />
            )}
            {selectedDetail && (
              <div className="transaction-detail">
                <div className="panel-header compact-header">
                  <div>
                    <div className="panel-kicker">TRANSACTION RECORD</div>
                    <h2>{selectedDetail.transaction.transaction_id}</h2>
                    <p>Stored assessment and model signals</p>
                  </div>
                  <button className="icon-button" onClick={() => setSelectedDetail(null)} type="button" aria-label="Close transaction details"><X size={16} /></button>
                </div>
                <div className="detail-grid">
                  <div><span>Risk score</span><strong>{formatPercent(selectedDetail.transaction.risk_score)}</strong></div>
                  <div><span>Risk band</span><strong>{selectedDetail.transaction.risk_band}</strong></div>
                  <div><span>Decision</span><strong>{decisionLabel(selectedDetail.transaction.decision)}</strong></div>
                  <div><span>Model version</span><strong>{selectedDetail.transaction.model_version || "—"}</strong></div>
                  <div><span>Drift status</span><strong>{selectedDetail.transaction.drift_status}</strong></div>
                  <div><span>Maximum PSI</span><strong>{selectedDetail.transaction.drift_max_psi ?? "—"}</strong></div>
                </div>
                <div className="signal-list">
                  <strong>Scoring signals</strong>
                  {selectedDetail.signals.map((signal, index) => (
                    <div key={`${signal.name}-${index}`}><span>{signal.name.replaceAll("_", " ")}</span><strong>{formatNumber(signal.value)}</strong></div>
                  ))}
                </div>
              </div>
            )}
            {detailLoading && <div className="small-muted">Loading transaction details…</div>}
          </section>

          {canScore && (
          <section className="panel cases-panel" id="cases">
            <div className="panel-header compact-header">
              <div>
                <div className="panel-kicker">FRAUD OPERATIONS</div>
                <h2>Investigation case queue</h2>
                <p>Work assigned investigations, claim open cases, record findings and document outcomes.</p>
              </div>
              <div className="history-actions">
                <span className="small-muted">{formatNumber(caseTotal)} cases</span>
                <button className="icon-button" onClick={loadCases} disabled={caseLoading} title="Refresh cases" type="button">
                  <RefreshCw size={15} className={caseLoading ? "spin" : ""} />
                </button>
              </div>
            </div>

            {caseSummary && (
              <div className="case-summary-grid">
                <div><span>Open</span><strong>{caseSummary.open_cases}</strong></div>
                <div><span>In progress</span><strong>{caseSummary.in_progress_cases}</strong></div>
                <div><span>Resolved</span><strong>{caseSummary.resolved_cases}</strong></div>
                <div><span>High priority</span><strong>{caseSummary.high_priority}</strong></div>
                <div><span>Unassigned</span><strong>{caseSummary.unassigned_cases}</strong></div>
              </div>
            )}

            <div className="case-filters">
              <select value={caseStatusFilter} onChange={(event) => setCaseStatusFilter(event.target.value)}>
                <option value="">All statuses</option>
                <option value="open">Open</option>
                <option value="in_progress">In progress</option>
                <option value="resolved">Resolved</option>
              </select>
              <select value={casePriorityFilter} onChange={(event) => setCasePriorityFilter(event.target.value)}>
                <option value="">All priorities</option>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
              <button className="button-primary history-filter-button" onClick={loadCases} disabled={caseLoading} type="button">
                <Search size={14} /> Apply filters
              </button>
            </div>
            {caseError && <div className="inline-error"><AlertTriangle size={15} />{caseError}</div>}

            {caseLoading ? (
              <EmptyState icon={ClipboardList} title="Loading case queue" text="Fetching investigation records." />
            ) : caseItems.length ? (
              <div className="table-scroll">
                <table className="activity-table">
                  <thead>
                    <tr>
                      <th>Case</th><th>Transaction</th><th>Priority</th><th>Status</th>
                      <th>Assigned to</th><th>Outcome</th><th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {caseItems.map((item) => (
                      <tr key={item.id}>
                        <td><strong className="transaction-id">{item.case_number}</strong></td>
                        <td>{item.transaction_id}</td>
                        <td><Pill tone={item.priority === "critical" || item.priority === "high" ? "danger" : item.priority === "medium" ? "warning" : "neutral"}>{item.priority}</Pill></td>
                        <td><Pill tone={item.status === "resolved" ? "success" : item.status === "in_progress" ? "warning" : "neutral"}>{item.status.replaceAll("_", " ")}</Pill></td>
                        <td>{item.assigned_to_name || "Unassigned"}</td>
                        <td>{item.resolution_outcome ? item.resolution_outcome.replaceAll("_", " ") : "—"}</td>
                        <td><button className="text-action" type="button" onClick={() => openCase(item.id)}>Open case</button></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState icon={ClipboardList} title="No investigation cases yet" text="Create a case from a scored transaction in the transaction history. Analysts can also claim unassigned cases." />
            )}

            {selectedCase && (
              <div className="case-detail">
                <div className="panel-header compact-header">
                  <div>
                    <div className="panel-kicker">INVESTIGATION DETAIL · {selectedCase.case.case_number}</div>
                    <h2>{selectedCase.case.title}</h2>
                    <p>{selectedCase.case.transaction_id} · {formatNumber(selectedCase.case.amount)} · {formatPercent(selectedCase.case.risk_score)} risk score</p>
                  </div>
                  <button className="icon-button" onClick={() => setSelectedCase(null)} type="button" aria-label="Close case"><X size={16} /></button>
                </div>
                {selectedCase.case.description && <p className="case-description">{selectedCase.case.description}</p>}
                <div className="case-detail-grid">
                  <div><span>Priority</span><strong>{selectedCase.case.priority}</strong></div>
                  <div><span>Status</span><strong>{selectedCase.case.status.replaceAll("_", " ")}</strong></div>
                  <div><span>Assigned to</span><strong>{selectedCase.case.assigned_to_name || "Unassigned"}</strong></div>
                  <div><span>Resolution</span><strong>{selectedCase.case.resolution_outcome?.replaceAll("_", " ") || "Pending"}</strong></div>
                </div>

                <div className="case-action-row">
                  {currentUser.role === "analyst" && selectedCase.case.assigned_to_user_id == null && (
                    <button className="button-primary" type="button" disabled={caseActionBusy} onClick={() => updateCaseAssignment(selectedCase.case.id, currentUser.id)}>
                      <UserRound size={15} /> Claim case
                    </button>
                  )}
                  {isAdmin && (
                    <label className="case-assignee">
                      Assign to
                      <select
                        value={selectedCase.case.assigned_to_user_id ?? ""}
                        disabled={caseActionBusy}
                        onChange={(event) => updateCaseAssignment(selectedCase.case.id, event.target.value)}
                      >
                        <option value="">Unassigned</option>
                        {users.filter((user) => user.is_active && ["analyst", "admin"].includes(user.role)).map((user) => (
                          <option value={user.id} key={user.id}>{user.full_name} · {user.role}</option>
                        ))}
                      </select>
                    </label>
                  )}
                  {selectedCase.case.status === "open" && (isAdmin || selectedCase.case.assigned_to_user_id === currentUser.id) && (
                    <button className="button-primary" type="button" disabled={caseActionBusy} onClick={() => updateCaseStatus(selectedCase.case.id, "in_progress")}>
                      <Activity size={15} /> Start investigation
                    </button>
                  )}
                  {selectedCase.case.status === "in_progress" && (isAdmin || selectedCase.case.assigned_to_user_id === currentUser.id) && (
                    <>
                      <button className="button-primary" type="button" disabled={caseActionBusy} onClick={() => updateCaseStatus(selectedCase.case.id, "resolved", "confirmed_fraud")}>Confirm fraud</button>
                      <button className="button-secondary" type="button" disabled={caseActionBusy} onClick={() => updateCaseStatus(selectedCase.case.id, "resolved", "false_positive")}>False positive</button>
                      <button className="button-secondary" type="button" disabled={caseActionBusy} onClick={() => updateCaseStatus(selectedCase.case.id, "resolved", "inconclusive")}>Inconclusive</button>
                    </>
                  )}
                  {isAdmin && selectedCase.case.status === "resolved" && (
                    <button className="button-secondary" type="button" disabled={caseActionBusy} onClick={() => updateCaseStatus(selectedCase.case.id, "in_progress")}>Reopen case</button>
                  )}
                </div>

                {selectedCase.case.status !== "resolved" && (isAdmin || selectedCase.case.assigned_to_user_id === currentUser.id) && (
                  <form className="case-note-form" onSubmit={addCaseNote}>
                    <strong>Add investigation note</strong>
                    <div className="case-note-fields">
                      <select value={caseNoteType} onChange={(event) => setCaseNoteType(event.target.value)}>
                        <option value="comment">Comment</option>
                        <option value="finding">Finding</option>
                        <option value="evidence_reference">Evidence reference</option>
                      </select>
                      <textarea value={caseNoteText} onChange={(event) => setCaseNoteText(event.target.value)} maxLength={4000} rows={3} placeholder="Document an observation, finding, or reference to supporting evidence…" required />
                    </div>
                    <button className="button-primary" type="submit" disabled={caseActionBusy || !caseNoteText.trim()}>
                      <FileText size={15} /> Add note
                    </button>
                  </form>
                )}

                <div className="case-timeline-grid">
                  <div>
                    <strong>Investigation notes</strong>
                    {selectedCase.notes.length ? selectedCase.notes.map((note) => (
                      <article className="case-timeline-item" key={note.id}>
                        <div><Pill tone="neutral">{note.note_type.replaceAll("_", " ")}</Pill><span>{formatTime(note.created_at)}</span></div>
                        <p>{note.content}</p>
                        <small>Analyst #{note.author_user_id}</small>
                      </article>
                    )) : <p className="case-muted">No notes have been added.</p>}
                  </div>
                  <div>
                    <strong>Case activity</strong>
                    {selectedCase.activity.length ? selectedCase.activity.map((event) => (
                      <article className="case-timeline-item" key={event.id}>
                        <div><strong>{event.action.replaceAll(".", " ")}</strong><span>{formatTime(event.created_at)}</span></div>
                        <small>User #{event.actor_user_id ?? "system"} · {JSON.stringify(event.details)}</small>
                      </article>
                    )) : <p className="case-muted">No activity has been recorded.</p>}
                  </div>
                </div>
              </div>
            )}
          </section>
          )}

          {isAdmin && (
            <section className="panel activity-panel">
              <div className="panel-header compact-header">
                <div><div className="panel-kicker">ADMINISTRATOR ONLY</div><h2>Audit trail</h2><p>Recorded account and transaction actions.</p></div>
                <div className="history-actions">
                  <span className="small-muted">{formatNumber(auditTotal)} events</span>
                  <button className="icon-button" onClick={loadAuditEvents} type="button" title="Refresh audit trail"><RefreshCw size={15} /></button>
                </div>
              </div>
              {auditError && <div className="inline-error"><AlertTriangle size={15} />{auditError}</div>}
              {auditEvents.length ? (
                <div className="table-scroll">
                  <table className="activity-table">
                    <thead><tr><th>Time</th><th>Actor ID</th><th>Action</th><th>Resource</th><th>Details</th></tr></thead>
                    <tbody>
                      {auditEvents.map((event) => (
                        <tr key={event.id}>
                          <td>{formatTime(event.created_at)}</td>
                          <td>{event.actor_user_id ?? "System"}</td>
                          <td><strong>{event.action}</strong></td>
                          <td>{event.resource_type} · {event.resource_id || "—"}</td>
                          <td>{JSON.stringify(event.details)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <EmptyState icon={Shield} title="No audit events yet" text="Account and transaction actions will appear here." />
              )}
            </section>
          )}

          <footer className="page-footer">
            <span><Shield size={14} /> SentinelGraph is a research and decision-support prototype, not a production fraud-blocking service.</span>
            <a href="https://github.com/RishabhBaghel8959/sentinelgraph" target="_blank" rel="noreferrer">Source repository <ExternalLink size={13} /></a>
          </footer>
        </div>
      </main>
    </div>
  );
}

export default App;
