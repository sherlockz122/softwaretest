import base from "./playwright.config.js";
// 交付录屏：跑 feedback-batch 全套并录制视频（联调记录/验收执行记录共用）
export default {
  ...base,
  use: { ...base.use, video: "on" },
};
