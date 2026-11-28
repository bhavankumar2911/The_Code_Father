// Claude Code hook, same behaviour as slop-checker/checks/hook.mjs but for this project.
//   after every file edit   -> Claude is told straight away when a check breaks
//   before Claude says done -> Claude is sent back to work while a check is red
// Exit code 2 tells Claude Code "blocked, here is why". If the checks cannot run, that blocks too.
import { readFileSync } from "node:fs";

const mode = process.argv[2] || "edit";

let event = {};
try {
  event = JSON.parse(readFileSync(0, "utf8") || "{}");
} catch {
  event = {};
}

let result;
try {
  const { runAll } = await import("./all.mjs");
  result = runAll();
} catch (error) {
  result = { ok: false, report: `The checks could not run: ${error.message}\nRESULT: checks FAILED. Not done yet.` };
}

if (result.ok) process.exit(0);

if (mode === "stop" && event.stop_hook_active) {
  console.error("Checks are still failing after a retry. Stopping so a person can look.\n" + result.report);
  process.exit(0);
}

console.error(
  (mode === "stop"
    ? "You are not done: the checks are failing. Fix the cause; do not weaken a check.\n"
    : "This edit broke a check. Fix the cause; do not weaken a check.\n") + result.report,
);
process.exit(2);
