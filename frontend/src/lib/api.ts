// FastAPI istemcisi. Tüm iş kuralları ve yetki sunucuda uygulanır; burada yalnızca istek gönderilir.

export class ApiError extends Error {
  status: number;
  code: string;
  extra: Record<string, unknown>;
  constructor(status: number, code: string, message: string, extra: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.extra = extra;
  }
}

function csrf(): string {
  if (typeof document === "undefined") return "";
  const m = document.cookie.match(/(?:^|;\s*)devirizi_csrf=([^;]+)/);
  return m ? decodeURIComponent(m[1]) : "";
}

type Query = Record<string, string | number | boolean | null | undefined>;

export function qs(params: Query): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "" || v === false) continue;
    sp.set(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

export async function api<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const method = init.method ?? "GET";
  const headers: Record<string, string> = { Accept: "application/json" };
  if (init.body !== undefined) headers["Content-Type"] = "application/json";
  if (method !== "GET") headers["x-csrf-token"] = csrf();
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers,
      credentials: "same-origin",
      body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
      cache: "no-store",
    });
  } catch {
    throw new ApiError(0, "network", "Sunucuya ulaşılamadı. Bağlantınızı kontrol edip tekrar deneyin.");
  }
  if (res.status === 204) return undefined as T;
  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    /* gövdesiz yanıt */
  }
  if (!res.ok) {
    const err = (data as { error?: { code?: string; message?: string } } | null)?.error;
    const { code, message, ...extra } = (err ?? {}) as { code?: string; message?: string };
    throw new ApiError(res.status, code ?? `http_${res.status}`, message ?? "Beklenmeyen bir hata oluştu.", extra);
  }
  return data as T;
}

export const post = <T>(path: string, body?: unknown) => api<T>(path, { method: "POST", body: body ?? {} });
export const patch = <T>(path: string, body: unknown) => api<T>(path, { method: "PATCH", body });
export const del = <T>(path: string) => api<T>(path, { method: "DELETE" });

// --- Tipler -------------------------------------------------------------------------------

export type Role = "admin" | "it" | "auditor" | "member";
export type UserRef = { id: number; name: string; email: string; active?: boolean };

export type Me = {
  user: UserRef;
  org: { id: number; name: string; slug: string; description: string };
  role: Role;
  role_label: string;
  title: string;
  organizations: { id: number; name: string; role: Role; role_label: string }[];
  unread_notifications: number;
  session_expires_at: string;
  permissions: {
    manage_members: boolean;
    manage_projects: boolean;
    manage_assets: boolean;
    create_handover: boolean;
    close_handover: boolean;
    view_audit: boolean;
    edit_org: boolean;
  };
};

export type RiskFactor = { code: string; label: string; points: number; applies: boolean };
export type Risk = { score: number; level: "low" | "medium" | "high"; level_label: string; factors: RiskFactor[] };

export type ItemStatus = "pending" | "delivered" | "missing" | "approved";

export type AssetRow = {
  id: number;
  code: string;
  name: string;
  kind: string;
  kind_label: string;
  platform: string;
  identifier: string;
  account_email: string | null;
  project: { id: number; code: string; name: string };
  primary_owner: UserRef | null;
  secondary_owners: UserRef[];
  privileged: boolean;
  last_verified_at: string | null;
  risk: Risk;
  active_handover: { id: number; code: string; item_status: ItemStatus; item_status_label: string; overdue: boolean } | null;
};

export type AuditRow = {
  id: number;
  at: string;
  actor: { id: number | null; name: string };
  action: string;
  action_label: string;
  target_type: string;
  target_id: number | null;
  target_label: string;
  outcome: "success" | "blocked" | "denied";
  outcome_label: string;
  detail: string;
  handover_id: number | null;
  asset_id: number | null;
};

export type AssetDetail = AssetRow & {
  notes: string;
  created_at: string;
  updated_at: string;
  projects: { id: number; code: string; name: string; primary: boolean }[];
  ownership_history: {
    id: number;
    user: UserRef;
    kind: "primary" | "secondary";
    from: string | null;
    until: string | null;
    reason: string | null;
    handover_id: number | null;
  }[];
  handovers: {
    id: number;
    code: string;
    title: string;
    status: "open" | "closed";
    item_status: ItemStatus;
    item_status_label: string;
    revision: number;
    from_user: UserRef;
    to_user: UserRef;
    due_date: string;
    closed_at: string | null;
    visible: boolean;
  }[];
  audit: AuditRow[];
  audit_visible: boolean;
  permissions: { edit: boolean; edit_all: boolean; verify: boolean };
};

export type HandoverSummary = {
  id: number;
  code: string;
  title: string;
  status: "open" | "closed";
  status_label: string;
  overdue: boolean;
  overdue_days: number;
  due_date: string;
  from_user: UserRef;
  to_user: UserRef;
  created_at: string;
  closed_at: string | null;
  item_count: number;
  counts: Record<ItemStatus, number>;
  progress: { approved: number; total: number };
};

export type ApprovalView = {
  id: number;
  kind: "delivery" | "acceptance" | "objection" | "it_removal" | "auditor";
  label: string;
  revision: number;
  actor: UserRef | null;
  note: string;
  created_at: string;
  invalidated_at: string | null;
  invalidated_reason: string | null;
};

export type Check = {
  kind: "delivery" | "acceptance" | "it_removal" | "auditor";
  label: string;
  done: boolean;
  actor: UserRef | null;
  at: string | null;
  note: string;
};

export type ItemAction = "deliver" | "accept" | "missing" | "it_removal" | "auditor";

export type HandoverItemView = {
  id: number;
  status: ItemStatus;
  status_label: string;
  revision: number;
  requires_auditor: boolean;
  requires_auditor_reason: string;
  requires_auditor_since: string | null;
  asset: AssetRow;
  checks: Check[];
  open_objection: ApprovalView | null;
  history: ApprovalView[];
  allowed_actions: ItemAction[];
};

export type Blocker = { item_id: number | null; asset: string | null; code: string; message: string };

export type HandoverDetail = HandoverSummary & {
  description: string;
  created_by: UserRef | null;
  closed_by: UserRef | null;
  version: number;
  items: HandoverItemView[];
  blockers: Blocker[];
  timeline: AuditRow[];
  my_role: string;
  can_close: boolean;
};

export type ProjectRow = {
  id: number;
  code: string;
  name: string;
  description: string;
  status: "active" | "archived";
  lead: UserRef | null;
  asset_count: number;
  open_handover_count: number;
  updated_at: string | null;
};

export type ProjectDetail = ProjectRow & {
  assets: AssetRow[];
  linked_assets: AssetRow[];
  people: (UserRef & { primary: number; secondary: number })[];
  handovers: HandoverSummary[];
};

export type MembershipView = {
  id: number;
  user: UserRef;
  role: Role;
  role_label: string;
  title: string;
  active: boolean;
  joined_at: string | null;
  deactivated_at: string | null;
};

export type MemberRow = MembershipView & { primary_asset_count: number; open_handover_count: number };

export type MemberDetail = {
  membership: MembershipView;
  assets: (AssetRow & { ownership_kind: "primary" | "secondary"; since: string | null })[];
  projects: { id: number; code: string; name: string; is_lead: boolean; asset_count: number }[];
  handovers: (HandoverSummary & { direction: "from" | "to" })[];
  past_ownerships: {
    asset: { id: number; code: string; name: string };
    kind: "primary" | "secondary";
    from: string | null;
    until: string | null;
    reason: string | null;
  }[];
};

export type DirectoryEntry = UserRef & { role: Role; role_label: string; title: string };

export type NotificationRow = {
  id: number;
  kind: string;
  kind_label: string;
  title: string;
  body: string;
  target_type: string;
  target_id: number;
  link: string;
  created_at: string;
  read_at: string | null;
  email_status: string;
};

export type Dashboard = {
  counts: {
    assets: number;
    open_handovers: number;
    overdue_handovers: number;
    high_risk_assets: number;
    closed_handovers: number;
  };
  risk_distribution: { low: number; medium: number; high: number };
  open_handovers: HandoverSummary[];
  my_queue: {
    handover: { id: number; code: string; title: string };
    item_id: number;
    asset: { id: number; code: string; name: string };
    status_label: string;
    actions: ItemAction[];
    due_date: string;
    overdue: boolean;
  }[];
  waiting_approvals: { handover: { id: number; code: string }; asset: { id: number; name: string }; waiting_for: string[] }[];
  upcoming: HandoverSummary[];
  attention_assets: AssetRow[];
  today: string;
};

export type SessionRow = { id: number; created_at: string; expires_at: string; user_agent: string; current: boolean; org: string };
