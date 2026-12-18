// === AI 辅助说明 ===
// 本文件共 4 条测试用例
// [AI生成-人工修改]：4 条（AI 生成初稿，人工审核修正断言与场景后采纳）
// [手写]：0 条
// 使用工具：Claude Code（Claude 系列大模型）
// 提示词见：../../../../Desktop/DefectGuard-测试交付/system_test/prompts/system_cases_01.md

import { test, expect } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
const root = path.resolve("../..");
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
test.afterEach(async ({ page }) => {
  if (await page.getByRole("button", { name: "退出登录" }).count())
    await page.getByRole("button", { name: "退出登录" }).click();
});

test("feedback batch: training form offers one-click standardize, cleaning and selector", async ({
  page,
}) => {
  test.setTimeout(60000);
  await login(page);
  await page.getByRole("link", { name: "模型研究", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "一键全部标准化" }),
  ).toBeVisible();
  await expect(
    page.getByRole("group", { name: "数据清洗（可选环节，默认开启去重）" }),
  ).toBeVisible();
  await expect(
    page.getByRole("group", { name: "特征选择（可选，按算法而不是手工挑）" }),
  ).toBeVisible();
  // 默认全标准化：切换模型后形式仍为标准化（v5 口径）
  await page.getByLabel("用哪种模型").selectOption("rf");
  const firstForm = page.locator("table select").first();
  await expect(firstForm).toHaveValue("standardize");
});

test("feedback batch: evaluate page compares registered models and renders curves", async ({
  page,
}, info) => {
  test.setTimeout(120000);
  await login(page);
  // 依赖已有注册模型（model-init 预置或上一用例产出）；没有则跳过评估页断言来源
  await page.getByRole("link", { name: "模型研究", exact: true }).click();
  const evaluateLinks = page.getByRole("link", { name: "评估" });
  if ((await evaluateLinks.count()) === 0) {
    info.skip("no registered models on this stack; seed a run first");
    return;
  }
  await evaluateLinks.first().click();
  await expect(page.getByRole("heading", { name: /模型评估/ })).toBeVisible();
  await expect(page.getByText("评估页只做模型之间的比较与评判")).toBeVisible();
  // 选择模型 A 后出现指标对比与阈值定义
  await page.getByLabel("模型 A").selectOption({ index: 1 });
  await expect(page.getByText("指标对比（测试分区；评估环节，不是预测结论）")).toBeVisible();
  await expect(page.getByText(/高中低定义：/)).toBeVisible();
});

test("feedback batch: review page shows hover definition and batch entry", async ({
  page,
}) => {
  test.setTimeout(60000);
  await login(page);
  await page.getByRole("link", { name: "合入前评审", exact: true }).click();
  await expect(
    page.getByRole("group", { name: "批量预测（时间窗扫描，结果进风险队列）" }),
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "发起批量预测" })).toBeVisible();
  // 悬停定义：等级问号提示存在于结果区（结果需要一次预测后出现，这里只验证入口文案）
  await expect(page.getByText(/比较模型效果请到/)).toBeVisible();
  await expect(page.getByRole("link", { name: "评估页" })).toBeVisible();
});

test("feedback batch: dataset page shows distribution and combined export", async ({
  page,
}) => {
  test.setTimeout(180000);
  await login(page);
  await page.getByRole("link", { name: "数据集", exact: true }).click();
  // 自建一个小数据集，保证 ready 且不依赖其他用例副作用
  await page.getByLabel("起个名字").fill("反馈批分布导出验证");
  await page.getByLabel("用哪份公开数据").selectOption({ index: 1 });
  await page.getByRole("button", { name: "生成研究数据集" }).click();
  await expect(page.getByRole("heading", { name: "数据集已可用" })).toBeVisible({
    timeout: 90000,
  });
  await expect(
    page.getByRole("group", { name: "各分区分布（复训练前先看这里）" }),
  ).toBeVisible();
  const downloading = page.waitForEvent("download");
  await page
    .getByRole("button", { name: "导出总和二维数据集（CSV，全部分区 + split 列）" })
    .click();
  const download = await downloading;
  const stream = await download.createReadStream();
  const chunks = [];
  for await (const chunk of stream) chunks.push(chunk);
  const text = Buffer.concat(chunks).toString("utf8").slice(0, 4096);
  expect(text.startsWith("split,canonical_repository")).toBe(true);
});
