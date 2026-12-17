import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
const root = path.resolve("../..");
const outDir =
  process.env.DG_SHOT_DIR || path.join(root, "runtime/acceptance/screenshots");
const config = Object.fromEntries(
  fs
    .readFileSync(
      process.env.DG_E2E_ENV_FILE || path.join(root, ".env"),
      "utf8",
    )
    .split(/\r?\n/)
    .filter((line) => line && !line.startsWith("#"))
    .map((line) => {
      const split = line.indexOf("=");
      return [line.slice(0, split), line.slice(split + 1)];
    }),
);
async function login(page) {
  await page.goto("/login");
  await page
    .getByLabel("用户名", { exact: true })
    .fill(config.DG_BOOTSTRAP_USERNAME);
  await page
    .getByLabel("密码", { exact: true })
    .fill(config.DG_BOOTSTRAP_PASSWORD);
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "任务中心", exact: true }),
  ).toBeVisible();
}

test("capture delivery screenshots for integration/system/acceptance records", async ({
  page,
}) => {
  test.setTimeout(240000);
  fs.mkdirSync(outDir, { recursive: true });
  await login(page);
  const shots = [
    ["01-tasks", "/tasks"],
    ["02-datasets", "/datasets"],
    ["03-models", "/models"],
    ["04-evaluate", "/evaluate"],
    ["05-review", "/review"],
    ["06-risk", "/risk"],
    ["07-predict", "/predict"],
  ];
  for (const [name, pathname] of shots) {
    await page.goto(pathname);
    await page.waitForTimeout(1200);
    await page.screenshot({ path: path.join(outDir, `${name}.png`), fullPage: false });
  }
  // 数据集详情（含分布与导出按钮）取列表第一条
  await page.goto("/datasets");
  const first = page.locator("table tbody tr a").first();
  if ((await first.count()) > 0) {
    await first.click();
    await page.waitForTimeout(1200);
    await page.screenshot({
      path: path.join(outDir, "08-dataset-detail.png"),
      fullPage: false,
    });
  }
});
