import { chromium } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const baseUrl = process.env.BASE_URL ?? "http://127.0.0.1:4173";
const screenshotDir = process.env.SCREENSHOT_DIR ?? "./artifacts/browser-smoke";
const captureFixture = process.env.CAPTURE_FIXTURE;
const learnFixture = process.env.LEARN_FIXTURE;
const gitCommit = process.env.E2E_GIT_COMMIT;
const gitStatusDigest = process.env.E2E_GIT_STATUS_DIGEST;
mkdirSync(screenshotDir, { recursive: true });

function assert(condition, message) {
  if (!condition) throw new Error(message);
}
assert(captureFixture, "CAPTURE_FIXTURE is required");
assert(learnFixture, "LEARN_FIXTURE is required");
assert(gitCommit, "E2E_GIT_COMMIT is required");
assert(gitStatusDigest, "E2E_GIT_STATUS_DIGEST is required");

const browser = await chromium.launch({ headless: true });
const browserErrors = [];
const failedResponses = [];
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  page.on("console", (message) => {
    if (message.type() === "error") browserErrors.push(message.text());
  });
  page.on("response", (response) => {
    if (response.status() >= 400) {
      failedResponses.push({ status: response.status(), url: response.url() });
    }
  });
  await page.goto(baseUrl, { waitUntil: "networkidle" });
  assert((await page.title()) === "Second Brain", "unexpected page title");
  assert(await page.getByRole("heading", { name: "今天想做什么？" }).isVisible(), "primary prompt missing");
  assert((await page.getByRole("navigation", { name: "Primary" }).getByRole("button").count()) === 9, "navigation count mismatch");
  for (const action of ["开始任务", "继续项目", "收进第二大脑", "学会这里面的东西", "问我的第二大脑", "反馈结果"]) {
    assert(await page.getByRole("button", { name: action }).isVisible(), `missing action: ${action}`);
  }
  await page.screenshot({ path: join(screenshotDir, "desktop-home.png"), fullPage: false });

  await page.getByRole("button", { name: "Brain Health" }).click();
  await page.getByRole("heading", { name: "Brain Health" }).waitFor();
  await page.getByText(/"status": "healthy"/).waitFor();

  await page.getByRole("button", { name: "Home" }).click();
  const input = page.getByPlaceholder("描述任务、项目、资料或问题…");
  await input.fill("What do I know about canonical memory?");
  await page.getByRole("button", { name: "问我的第二大脑" }).click();
  await page.locator(".answer").waitFor();

  await input.fill("Prepare a browser smoke task");
  await page.getByRole("button", { name: "开始任务" }).click();
  await page.getByText(/ready_for_handoff/).waitFor();

  await input.fill(captureFixture);
  await page.getByRole("button", { name: "收进第二大脑" }).click();
  await page.getByText(/candidate_ids/).waitFor();
  await input.fill(learnFixture);
  await page.getByRole("button", { name: "学会这里面的东西" }).click();
  await page.getByText(/"resolved": true/).waitFor();

  await input.fill("missing project");
  const errorsBeforeExpected404 = browserErrors.length;
  const failuresBeforeExpected404 = failedResponses.length;
  await page.getByRole("button", { name: "继续项目" }).click();
  await page.getByText("The request could not be completed.").waitFor();
  await page.waitForTimeout(60);
  const errorsAfterExpected404 = browserErrors.length;
  const failuresAfterExpected404 = failedResponses.length;
  const expectedBrowserErrors = browserErrors.slice(errorsBeforeExpected404);
  const expectedFailedResponses = failedResponses.slice(
    failuresBeforeExpected404,
    failuresAfterExpected404
  );
  assert(
    expectedFailedResponses.length === 1 &&
      expectedFailedResponses[0].status === 404 &&
      expectedFailedResponses[0].url.includes("/api/projects/missing%20project"),
    "missing-Project check did not produce exactly its allowed 404"
  );
  assert(
    expectedBrowserErrors.length === 1 && expectedBrowserErrors[0].includes("404"),
    "missing-Project check did not produce exactly its allowed console 404"
  );

  await page.getByRole("button", { name: "反馈结果" }).click();
  await page.getByRole("heading", { name: "沉淀一次真实结果" }).waitFor();
  assert(await page.getByLabel("Project ID").isVisible(), "feedback project binding missing");

  const pages = ["Inbox", "Projects", "Knowledge", "Experience", "Capabilities", "Activity", "Brain Health", "Settings"];
  for (const name of pages) {
    await page.getByRole("button", { name }).click();
    await page.getByRole("heading", { name }).waitFor();
    await page.waitForTimeout(60);
    assert((await page.getByText(`Unable to load ${name}.`).count()) === 0, `${name} failed to load`);
  }
  await page.getByRole("button", { name: "Brain Health" }).click();
  await page.getByText(/staging_backlog/).waitFor();
  const navigationState = await page.getByRole("navigation", { name: "Primary" }).getByRole("button").evaluateAll((buttons) =>
    buttons.map((button) => {
      const rect = button.getBoundingClientRect();
      const style = getComputedStyle(button);
      return {
        text: button.textContent,
        visible: rect.width > 0 && rect.height > 0 && style.visibility !== "hidden" && style.display !== "none",
        color: style.color,
        background: style.backgroundColor,
        top: Math.round(rect.top),
        bottom: Math.round(rect.bottom)
      };
    })
  );
  assert(navigationState.every((item) => item.visible), "desktop navigation item is hidden");
  await page.screenshot({ path: join(screenshotDir, "desktop-health.png"), fullPage: false });

  const desktopFit = await page.evaluate(() => ({
    width: innerWidth,
    height: innerHeight,
    scrollWidth: document.documentElement.scrollWidth,
    canScrollX: document.documentElement.scrollWidth > document.documentElement.clientWidth
  }));
  assert(!desktopFit.canScrollX, "desktop has horizontal overflow");

  const mobileContext = await browser.newContext({
    viewport: { width: 390, height: 844 },
    isMobile: true,
    hasTouch: true
  });
  const mobilePage = await mobileContext.newPage();
  mobilePage.on("console", (message) => {
    if (message.type() === "error") browserErrors.push(message.text());
  });
  mobilePage.on("response", (response) => {
    if (response.status() >= 400) {
      failedResponses.push({ status: response.status(), url: response.url() });
    }
  });
  await mobilePage.goto(baseUrl, { waitUntil: "networkidle" });
  const mobileFit = await mobilePage.evaluate(() => {
    const prompt = document.querySelector(".prompt-shell")?.getBoundingClientRect();
    return {
      canScrollX: document.documentElement.scrollWidth > document.documentElement.clientWidth,
      promptVisible: Boolean(prompt && prompt.top < innerHeight && prompt.left >= 0 && prompt.right <= innerWidth)
    };
  });
  assert(!mobileFit.canScrollX, "mobile has horizontal overflow");
  assert(mobileFit.promptVisible, "mobile prompt is clipped from initial viewport");
  await mobilePage.screenshot({ path: join(screenshotDir, "mobile-home.png"), fullPage: false });
  await mobileContext.close();
  await context.close();

  const unexpectedBrowserErrors = [
    ...browserErrors.slice(0, errorsBeforeExpected404),
    ...browserErrors.slice(errorsAfterExpected404)
  ];
  const unexpectedFailedResponses = [
    ...failedResponses.slice(0, failuresBeforeExpected404),
    ...failedResponses.slice(failuresAfterExpected404)
  ];
  assert(unexpectedBrowserErrors.length === 0, "unexpected browser console errors occurred");
  assert(unexpectedFailedResponses.length === 0, "unexpected failed browser responses occurred");
  const result = {
    status: "pass",
    provenance: { gitCommit, gitStatusDigest },
    baseUrl,
    desktopFit,
    mobileFit,
    unexpectedBrowserErrors,
    expectedBrowserErrors,
    expectedFailedResponses,
    unexpectedFailedResponses,
    navigationState,
    screenshots: ["desktop-home.png", "desktop-health.png", "mobile-home.png"]
  };
  writeFileSync(join(screenshotDir, "browser-smoke.json"), JSON.stringify(result, null, 2));
  console.log(JSON.stringify(result));
} finally {
  await browser.close();
}
