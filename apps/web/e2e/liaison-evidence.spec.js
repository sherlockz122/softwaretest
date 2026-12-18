// === AI 辅助说明 ===
// 本文件共 1 条测试用例
// [AI生成-人工修改]：1 条（AI 生成初稿，人工审核修正断言与场景后采纳）
// [手写]：0 条
// 使用工具：Claude Code（Claude 系列大模型）
// 提示词见：../../../../Desktop/DefectGuard-测试交付/system_test/prompts/system_cases_01.md

import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
const root = path.resolve("../..");
const outDir = process.env.DG_SHOT_DIR || path.join(root, "runtime/acceptance/liaison-evidence");
const config = Object.fromEntries(
  fs.readFileSync(process.env.DG_E2E_ENV_FILE || path.join(root, ".env"), "utf8")
    .split(/\r?\n/)
    .filter((line) => line && !line.startsWith("#"))
    .map((line) => {
      const split = line.indexOf("=");
      return [line.slice(0, split), line.slice(split + 1)];
    }),
);
async function login(page) {
  await page.goto("/login");
  await page.getByLabel("用户名", { exact: true }).fill(config.DG_BOOTSTRAP_USERNAME);
  await page.getByLabel("密码", { exact: true }).fill(config.DG_BOOTSTRAP_PASSWORD);
  await page.getByRole("button", { name: "登录", exact: true }).click();
  await expect(page.getByRole("heading", { name: "任务中心", exact: true })).toBeVisible();
}
async function spaGoto(page, pathname) {
  await page.evaluate((target) => {
    window.history.pushState({}, "", target);
    window.dispatchEvent(new PopStateEvent("popstate"));
  }, pathname);
  await expect(page).toHaveURL(new RegExp(`${pathname}(?:[?#].*)?$`));
}

test("capture liaison evidence: page + real API response side by side", async ({ page }) => {
  test.setTimeout(240000);
  fs.mkdirSync(outDir, { recursive: true });
  const captured = new Map();
  page.on("response", async (response) => {
    const url = response.url();
    for (const key of ["/distribution", "/models?page", "/risk-items", "/datasets?page"]) {
      if (url.includes(key) && response.status() === 200 && !captured.has(key)) {
        try {
          captured.set(key, JSON.stringify(await response.json(), null, 2).slice(0, 6000));
        } catch {
          /* 非 JSON 响应忽略 */
        }
      }
    }
  });
  await login(page);
  const targets = [
    ["01-distribution", "/datasets", "/distribution", "数据集详情·分布"],
    ["02-datasets-list", "/datasets", "/datasets?page", "数据集列表"],
    ["03-risk", "/risk", "/risk-items", "风险队列"],
    ["04-evaluate", "/evaluate", "/models?page", "评估页·模型列表"],
  ];
  for (const [name, pathname, key, title] of targets) {
    captured.clear();
    await spaGoto(page, pathname);
    await page.waitForTimeout(2500);
    if (name === "01-distribution") {
      const first = page.locator("table tbody tr a").first();
      if ((await first.count()) > 0) await first.click();
      await page.waitForTimeout(2500);
    }
    await expect(page).not.toHaveURL(/\/login/);
    await page.screenshot({ path: path.join(outDir, `${name}-page.png`), fullPage: false });
    const body = captured.get(key) || "";
    fs.writeFileSync(path.join(outDir, `${name}-response.json`), body, "utf8");
    fs.writeFileSync(path.join(outDir, `${name}-meta.txt`), title, "utf8");
  }
});
