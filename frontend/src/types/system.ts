export interface CheckResult {
  ok: boolean;
  detail?: string | null;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  app: string;
  version: string;
  checks: Record<string, CheckResult>;
}

export interface SystemStatusResponse {
  tools: Record<string, CheckResult>;
}
