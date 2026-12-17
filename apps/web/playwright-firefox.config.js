import base from "./playwright.config.js";
// 兼容性测试（考核 4.2）：Firefox 单独项目，主配置不变。
export default {
  ...base,
  projects: [{ name: "firefox", use: { browserName: "firefox" } }],
};
