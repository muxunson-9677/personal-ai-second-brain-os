import { execFileSync, spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const e2eRoot = dirname(fileURLToPath(import.meta.url));
const frontendRoot = resolve(e2eRoot, "..");
const repositoryRoot = resolve(frontendRoot, "..");
const runRoot = mkdtempSync(join(tmpdir(), "second-brain-browser-"));
const screenshotDir = process.env.SCREENSHOT_DIR ?? join(frontendRoot, "artifacts", "browser-smoke");
const gitCommit = execFileSync("git", ["rev-parse", "HEAD"], {
  cwd: repositoryRoot,
  encoding: "utf8"
}).trim();
const gitStatus = execFileSync("git", ["status", "--short"], {
  cwd: repositoryRoot,
  encoding: "utf8"
});
const gitStatusDigest = createHash("sha256").update(gitStatus).digest("hex");

function freePort() {
  return new Promise((resolvePort, reject) => {
    const server = createServer();
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      const port = typeof address === "object" && address ? address.port : null;
      server.close((error) => error ? reject(error) : resolvePort(port));
    });
  });
}

function processResult(child) {
  return new Promise((resolveExit) => {
    child.once("exit", (code, signal) => resolveExit({ code, signal }));
  });
}

async function waitFor(url, child, label) {
  for (let attempt = 0; attempt < 80; attempt += 1) {
    if (child.exitCode !== null) throw new Error(`${label} exited before becoming ready`);
    try {
      const response = await fetch(url);
      if (response.ok) return;
    } catch {
      // The real process is still starting.
    }
    await new Promise((resolveWait) => setTimeout(resolveWait, 125));
  }
  throw new Error(`${label} did not become ready: ${url}`);
}

async function stop(child) {
  if (!child || child.exitCode !== null) return;
  child.kill("SIGTERM");
  await Promise.race([
    processResult(child),
    new Promise((resolveWait) => setTimeout(resolveWait, 2000))
  ]);
  if (child.exitCode === null) child.kill("SIGKILL");
}

const windowsPython = join(repositoryRoot, ".venv", "Scripts", "python.exe");
const unixPython = join(repositoryRoot, ".venv", "bin", "python");
const python = process.env.SECOND_BRAIN_PYTHON ?? (
  existsSync(windowsPython) ? windowsPython : existsSync(unixPython) ? unixPython : "python"
);
const apiPort = await freePort();
const webPort = await freePort();
const apiUrl = `http://127.0.0.1:${apiPort}`;
const baseUrl = `http://127.0.0.1:${webPort}`;
const api = spawn(
  python,
  ["-m", "uvicorn", "interfaces.api:default_api", "--factory", "--host", "127.0.0.1", "--port", String(apiPort)],
  {
    cwd: repositoryRoot,
    env: { ...process.env, SECOND_BRAIN_ROOT: runRoot },
    stdio: ["ignore", "pipe", "pipe"]
  }
);
const vite = spawn(
  process.execPath,
  [join(frontendRoot, "node_modules", "vite", "bin", "vite.js"), "--host", "127.0.0.1", "--port", String(webPort)],
  {
    cwd: frontendRoot,
    env: { ...process.env, SECOND_BRAIN_API_URL: apiUrl },
    stdio: ["ignore", "pipe", "pipe"]
  }
);

try {
  await waitFor(`${apiUrl}/api/health`, api, "uvicorn API");
  await waitFor(baseUrl, vite, "Vite console");
  const smoke = spawn(process.execPath, [join(e2eRoot, "browser-smoke.mjs")], {
    cwd: frontendRoot,
    env: {
      ...process.env,
      BASE_URL: baseUrl,
      SCREENSHOT_DIR: screenshotDir,
      CAPTURE_FIXTURE: join(repositoryRoot, "tests", "fixtures", "browser-capture.md"),
      LEARN_FIXTURE: join(repositoryRoot, "tests", "fixtures", "browser-learn.md"),
      E2E_GIT_COMMIT: gitCommit,
      E2E_GIT_STATUS_DIGEST: gitStatusDigest
    },
    stdio: "inherit"
  });
  const result = await processResult(smoke);
  if (result.code !== 0) throw new Error(`browser smoke exited with code ${result.code}`);
} finally {
  await stop(vite);
  await stop(api);
  rmSync(runRoot, { recursive: true, force: true });
}
