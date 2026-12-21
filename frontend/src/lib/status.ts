export const ACTIVE_STATUSES = [
  "pending",
  "extracting_information",
  "generating_notes",
  "verifying_evidence",
  "exporting",
];

export function statusLabel(status: string): string {
  const text = status.replace(/_/g, " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function verificationText(status: string): string {
  if (status === "verified") return "Checks passed";
  if (status === "needs_review") return "Needs review";
  return "Not verified";
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}
