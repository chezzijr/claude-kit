import { homedir } from "node:os"
import { basename, isAbsolute, join, resolve } from "node:path"

// Shared by the server tool that creates the session and the TUI part that focuses it.
export const HANDOFF_KEY = "kit.handoff"

export function handoffPath(raw: string, base: string, home = homedir()): string {
  return raw.startsWith("~/") ? join(home, raw.slice(2)) : isAbsolute(raw) ? raw : resolve(base, raw)
}

export function handoffPrompt(path: string, note?: string): string {
  const base =
    basename(path) === "plan.md"
      ? `Resume the plan at ${path}. Read plan.md and research.md next to it, then follow the Resume section in kit:build.`
      : `Resume from the handoff note at ${path}. Read it, then continue the task.`
  return note ? `${base} ${note}` : base
}

export function isHandoffSession(metadata: Record<string, unknown> | undefined): boolean {
  return typeof metadata?.[HANDOFF_KEY] === "string"
}
