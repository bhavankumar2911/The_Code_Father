// Project checks, following the rules in slop-checker/ (see slop-checker/CLAUDE.md).
// The slop markers come from slop-checker/checks/slop-scan.mjs, so there is one list.
// Run: node checks/all.mjs   (the Claude Code hook and every teammate run the same command)
// A check that crashes counts as failed: when in doubt, it is not done.
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { findSlop } from "../slop-checker/checks/slop-scan.mjs";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");

// Everything that ends up in front of the café owner or their customers, plus the code behind it.
const SCAN = [
  { dir: "frontend/src", ext: /\.(tsx?|css|json)$/ },
  { dir: "backend/app", ext: /\.py$/ },
  { dir: "backend/data/synthetic", ext: /\.(json|csv|txt|md)$/ },
  { dir: "backend/data/fixtures", ext: /\.json$/ },
];

const SECRET_PATTERNS = [
  ["Anthropic API key", /sk-ant-[A-Za-z0-9_-]{20,}/],
  ["OpenAI-style API key", /\bsk-[A-Za-z0-9]{32,}\b/],
  ["Google API key", /\bAIza[0-9A-Za-z_-]{35}\b/],
  ["Telegram bot token", /\b\d{8,10}:[A-Za-z0-9_-]{35}\b/],
  ["Meta access token", /\bEAA[A-Za-z0-9]{50,}\b/],
  ["Private key", /-----BEGIN [A-Z ]*PRIVATE KEY-----/],
];

function filesIn(dir) {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).flatMap((name) => {
    if (name === "node_modules" || name === "__pycache__" || name.startsWith(".")) return [];
    const path = join(dir, name);
    return statSync(path).isDirectory() ? filesIn(path) : [path];
  });
}

function scannedFiles() {
  return SCAN.flatMap(({ dir, ext }) => filesIn(join(root, dir)).filter((f) => ext.test(f)));
}

export function selfTest() {
  const problems = [];
  if (findSlop("Lorem ipsum dolor sit amet").length === 0) {
    problems.push("the slop scan no longer flags filler text. The slop scan has been weakened.");
  }
  if (findSlop("Neuer Kuchen heute? Schick mir ein Foto.").length > 0) {
    problems.push("the slop scan flags an ordinary German caption. It would cry wolf.");
  }
  // Built from two parts so this file holds no key-shaped text for tools/basic-ci.mjs to flag.
  const fakeKey = "sk-ant-" + "api03-abcdefghijklmnopqrstuvwxyz";
  if (!SECRET_PATTERNS.some(([, re]) => re.test(fakeKey))) {
    problems.push("the secret scan no longer catches an Anthropic key. It has been weakened.");
  }
  return { problems };
}

export function slopScan(files) {
  const problems = [];
  if (files.length === 0) {
    return { problems: ["no project files found to scan. Nothing to check means nothing was checked."] };
  }
  for (const file of files) {
    readFileSync(file, "utf8")
      .split("\n")
      .forEach((line, i) => {
        for (const why of findSlop(line)) {
          problems.push(`${relative(root, file)} line ${i + 1}: ${why} ("${line.trim().slice(0, 60)}")`);
        }
      });
  }
  return { problems };
}

export function secretScan(files) {
  const problems = [];
  const extra = [".env.example", "frontend/.env.local.example"].map((f) => join(root, f)).filter(existsSync);
  for (const file of [...files, ...extra]) {
    readFileSync(file, "utf8")
      .split("\n")
      .forEach((line, i) => {
        for (const [label, re] of SECRET_PATTERNS) {
          if (re.test(line)) problems.push(`${relative(root, file)} line ${i + 1}: looks like a ${label}. Remove it and rotate it.`);
        }
      });
  }
  return { problems };
}

export function jsonValid(files) {
  const problems = [];
  for (const file of files.filter((f) => f.endsWith(".json"))) {
    try {
      JSON.parse(readFileSync(file, "utf8"));
    } catch (error) {
      problems.push(`${relative(root, file)} is not valid JSON: ${error.message}`);
    }
  }
  return { problems };
}

function safely(name, check, lines) {
  try {
    return check();
  } catch (error) {
    lines.push(`${name}: CRASHED`, `  BROKEN ${error.message}`);
    return null;
  }
}

export function runAll() {
  const lines = [];
  let ok = true;
  const files = safely("Finding files", scannedFiles, lines) ?? [];

  const checks = [
    ["Self-test", () => selfTest(), "BROKEN", "the checks can still fail"],
    ["Slop scan", () => slopScan(files), "SLOP  ", `${files.length} files read, no filler or unfinished markers`],
    ["Secret scan", () => secretScan(files), "SECRET", "no keys or tokens in the code"],
    ["JSON files", () => jsonValid(files), "WRONG ", "all fixtures, mocks and synthetic data parse"],
  ];
  for (const [name, check, tag, okText] of checks) {
    const result = safely(name, check, lines);
    if (!result) {
      ok = false;
      continue;
    }
    lines.push(result.problems.length === 0 ? `${name}: ${okText}` : `${name}: ${result.problems.length} problems`);
    lines.push(...result.problems.map((p) => `  ${tag} ${p}`));
    if (result.problems.length > 0) ok = false;
  }

  lines.push(ok ? "RESULT: all checks passed" : "RESULT: checks FAILED. Not done yet.");
  return { ok, report: lines.join("\n") };
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const result = runAll();
  console.log(result.report);
  process.exit(result.ok ? 0 : 1);
}
