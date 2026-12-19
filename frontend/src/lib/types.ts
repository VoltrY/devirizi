export type UserRef = { id: number; name: string; email: string; active?: boolean };

export type Me = {
  user: UserRef;
  org: { id: number; name: string; description: string };
  role: string;
  role_label: string;
  title: string;
  organizations: { id: number; name: string; role_label: string }[];
  unread_notifications: number;
  permissions: { manage_members: boolean; manage_inventory: boolean; close_handover: boolean; view_audit: boolean };
};

export type RiskFactor = { code: string; label: string; points: number; applies: boolean };
export type Risk = { score: number; level: "low" | "medium" | "high"; level_label: string; factors: RiskFactor[] };

export type Asset = {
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
  renewal_date: string | null;
  risk: Risk;
  active_handover: { id: number; code: string; item_status_label: string; overdue: boolean } | null;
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
  closed_at: string | null;
  item_count: number;
  progress: { approved: number; total: number };
};

export type AuditEvent = {
  id: number;
  at: string;
  actor: { id: number | null; name: string };
  action: string;
  action_label: string;
  target_type: string;
  target_id: number | null;
  target_label: string;
  outcome: string;
  outcome_label: string;
  detail: string;
  handover_id: number | null;
  asset_id: number | null;
};

export type Member = { id: number; name: string; email: string; role: string; role_label: string; title: string };
