import { reactive } from "vue";

const messages = {
  MODEL_DATASET_NOT_READY: "数据集尚未发布，请等待其完成后训练。",
  MODEL_DATASET_INCOMPATIBLE:
    "数据集用途或特征不兼容，请选择已发布的研究十二指标数据。",
  MODEL_DATA_DRIFT: "固定数据或分区摘要不符，已停止训练。",
  MODEL_INVALID_INPUT: "模型参数超出支持范围，请核对算法、种子和参数。",
  MODEL_FEATURE_INVALID:
    "特征选择不合法：至少勾选一个特征，形式只能是原始值、取对数或标准化，并且只对已勾选的特征指定形式。",
  MODEL_CALIBRATION_UNUSABLE:
    "验证区不能形成两类校准和阈值子集，请核对预声明数据分区。",
  MODEL_PURPOSE_INCOMPATIBLE: "研究模型尚不具备候选产品发布资格。",
  MODEL_ARTIFACT_DRIFT: "模型工件校验失败，已停止下载。",
  MODEL_NOT_READY: "研究模型尚未完成，暂不能下载。",
  MODEL_NOT_FOUND: "模型运行不存在，请返回列表。",
  MODEL_MEMORY_LIMIT: "训练达到内存限制，请核对模型规模后重试。",
  MODEL_DEADLINE: "训练达到当前时限，请核对模型规模后重试。",
  MODEL_NOT_CONVERGED: "模型未收敛，请调整训练参数并创建新的研究运行。",
  PRED_MODEL_NOT_FOUND: "模型运行不存在，请返回模型研究选择已注册的模型。",
  PRED_MODEL_INELIGIBLE: "模型不具备预测资格，请选择已注册且工件完整的运行。",
  PRED_HISTORY_UNAVAILABLE: "仓库历史特征不可用，请先完成历史特征提取。",
  PRED_BASE_UNREACHABLE: "基准点在仓库中不可达，请检查基准引用。",
  PRED_REF_UNRESOLVABLE: "候选引用无法解析，请检查分支或标签名称。",
  PRED_INVALID_INPUT: "候选改动不符合评审口径，请检查引用与改动内容。",
  PRED_INPUT_LIMIT: "改动超过输入上限，请缩小范围后重试。",
  PRED_FEATURE_UNAVAILABLE:
    "这条提交算不出完整的模型特征：它的历史里有合并或没解析完整的提交，换一条提交试试。",
  PRED_NOT_FOUND: "预测结果不存在，请刷新后重试。",
  PRED_STATE_CONFLICT: "预测任务状态或记录发生变化，请刷新后重试。",
  PRED_VERSION_CONFLICT: "预测口径已升级，请重新提交评审。",
  LLM_NOT_CONFIGURED: "还没有配置大模型：在 .env 里填写 DG_LLM_API_KEY 后重启后端。",
  LLM_UNAVAILABLE: "大模型暂时不可用：服务繁忙或网络不通，请稍后重试；如果一直失败，请检查所选入口的配置。",
  LLM_RATE_LIMITED: "大模型服务限流：短时间请求太密集，已自动重试仍未成功；请等几秒再试，或减少一次勾选的提交数。",
  LLM_AUTH_FAILED: "大模型密钥无效或没有权限，请检查 .env 里填的 key。",
  LLM_INSUFFICIENT_BALANCE: "大模型账户余额不足，请检查 DeepSeek 账户余额。",
  LLM_TIMEOUT: "大模型响应超时，请稍后重试，或减少一次勾选的提交数。",
  LLM_PROVIDER_UNKNOWN: "没有这个大模型入口，请刷新页面重新选择。",
  MODEL_RISK_LIST_LIMIT:
    "这次运行的提交数量超过风险列表能处理的上限，列表暂时打不开；训练和评估结果不受影响。",
  MODEL_DATASET_NOT_FOUND: "找不到这次训练用的数据集，请返回数据集列表检查。",
  MODEL_DATA_INVALID: "训练数据不完整或格式不对，已停止训练。",
  MODEL_DATA_LIMIT: "训练数据超过当前上限，已停止训练。",
  MODEL_CAPACITY_UNSAFE: "项目磁盘空间不足，无法保存训练结果，请先清理空间。",
  MODEL_ARTIFACT_UNTRUSTED: "模型产出文件没有通过完整性校验，已停止读取。",
  MODEL_PERSISTENCE_DRIFT: "保存的模型记录与产出文件不一致，已停止读取。",
  MODEL_VERSION_CONFLICT: "这次运行的数据或参数已经变化，请重新创建运行。",
  MODEL_POOL_NOT_FOUND: "模型池条目不存在或已被移除，请重新选择。",
  MODEL_POOL_CONTRACT_MISMATCH: "池条目与本次训练配置不一致，请重新选择或改回从零训练。",
  MODEL_POOL_VERSION_CONFLICT: "池条目是旧版本代码训练的，不能用于本次训练。",
  MODEL_POOL_FORBIDDEN: "只有条目所有者或管理员能移除池条目。",
  MODEL_POOL_INVALID: "模型池参数不合法，请检查复用方式。",
  MODEL_POOL_SOURCE_INVALID: "这次运行不能加入模型池（缺少可复用的模型参数）。",
  MODEL_POOL_ARTIFACT_DRIFT: "池条目工件校验失败，已停止复用。",
  MODEL_POOL_ARTIFACT_UNTRUSTED: "池条目文件没有通过完整性校验，已停止复用。",
  MODEL_POOL_PRESET_ASSET_MISSING: "没有可用的内置资产来训练预置基线，请先导入公开数据。",
  MODEL_POOL_ARTIFACT_MISSING: "池条目文件缺失，已停止复用。",
  MODEL_POOL_ARTIFACT_LIMIT: "池条目文件超过大小上限。",
  FIX_RECOMMEND_COMMIT_NOT_FOUND: "找不到这个提交，请核对提交编号。",
  FIX_RECOMMEND_REPOSITORY_NOT_FOUND: "找不到这个仓库，请返回仓库目录。",
  FIX_RECOMMEND_LIMIT_INVALID: "参考数量超出允许范围。",
  DATA_PLAN_CONFLICT: "数据集的生成计划与已保存的记录不一致，请重新创建数据集。",
  DATA_SOURCE_CONFLICT: "数据来源与记录不一致，请重新导入后重试。",
  DATA_MEMBER_DRIFT: "数据集成员与清单不一致，请重新创建数据集。",
  DATA_SOURCE_INVALID: "数据来源文件缺失或格式不对，请重新导入。",
  DATA_SPLIT_INVALID: "训练、验证、测试的比例不合法，请调整后重试。",
  DATA_POLICY_INVALID: "数据集用途或统计口径不合法，请使用公开二分类研究。",
  DATA_CAPACITY_UNSAFE: "项目磁盘空间不足，无法生成数据集，请先清理空间。",
  DATA_CATALOG_LIMIT: "保存的数据集数量已达上限，请先清理不再使用的数据集。",
  DATA_SOURCE_DRIFT: "数据源版本发生变化，请刷新来源后重新创建。",
  DATA_PURPOSE_UNSUPPORTED: "当前数据尚不支持该用途，请使用公开二分类研究。",
  DATA_SPLIT_UNUSABLE: "数据不足以形成完整分区，请调整策略或选择其它数据。",
  DATA_SPLIT_SINGLE_CLASS: "某分区只有一类标签，请核对数据和预声明分区策略。",
  DATA_DUPLICATE_CONFLICT: "同一提交存在冲突记录，请先核验来源。",
  DATA_NORMALIZATION_DRIFT: "派生数据与原始来源不一致，请重新核验数据。",
  DATA_SOURCE_OR_STORAGE_INVALID:
    "数据源或工件暂不可用，请核对来源或存储后重试。",
  DATASET_IMPORT_COLUMNS_INVALID:
    "列映射不合法：请检查是否漏了身份列或 12 个数值特征列，且每一列只映射一次。",
  DATASET_IMPORT_ROW_INVALID:
    "文件里有不符合要求的数据行，请按导入说明核对标签、时间与数值。",
  DATASET_IMPORT_FILE_INVALID:
    "文件不是可解析的 CSV/JSONL，或编码不是 UTF-8。",
  DATASET_IMPORT_LIMIT: "文件超过导入上限（20,000 行或 32 MB），请缩小文件后重试。",
  DATASET_IMPORT_LICENSE_INVALID: "请选择有效的许可声明。",
  DATASET_IMPORT_PATH_INVALID: "服务器本地路径不可用，请检查路径。",
  DATA_ARTIFACT_DRIFT: "导出工件校验失败，已停止下载。",
  DATA_LICENSE_UNVERIFIED: "数据许可尚未核实，不能用于当前研究导出。",
  DATA_NOT_READY: "数据集尚未完成，暂不能导出。",
  DATA_NOT_FOUND: "数据集不存在，请返回列表。",
  DATA_BUILD_DEADLINE: "构建达到当前时限，请检查任务和规模后重试。",
  SZZ_STATE_CONFLICT: "请先完成第二步（找出疑似修复的提交），并等当前任务结束后再追溯。",
  SZZ_SOURCE_CONFLICT: "这一轮修复识别和仓库当时的最新提交对不上，请重新选择可用的轮次。",
  SZZ_VERSION_CONFLICT: "仓库内容或追溯方法发生了变化，请检查这一轮的记录。",
  SZZ_CUTOFF_FUTURE: "截止时间不能晚于现在。",
  SZZ_RUN_NOT_FOUND: "找不到这一轮追溯记录，请刷新列表。",
  FIX_STATE_CONFLICT: "请先完成第一步（整理提交记录），等当前任务结束后再找出疑似修复的提交。",
  FIX_VERSION_CONFLICT: "识别规则或仓库内容发生了变化，请检查这一轮的记录。",
  FIX_PLAN_CONFLICT: "分析计划和已保存的数据对不上，已经停止写入。",
  FIX_REVIEW_CONFLICT: "复核记录已被更新，请刷新后重新确认。",
  FIX_RULE_UNSUPPORTED: "这个规则版本暂不支持，请换用当前可用的版本。",
  FIX_RUN_NOT_FOUND: "找不到这一轮识别记录，请刷新列表。",
  REPOSITORY_SYNC_STATE_CONFLICT:
    "请先完成第一步整理提交记录；如果已经有同步记录、同步失败或等待人工确认，请先看当前任务。",
  REPOSITORY_SYNC_BASE_CONFLICT:
    "同步基线发生变化，已停止写入，请检查当前窗口。",
  REPOSITORY_PARSE_STATE_CONFLICT:
    "仓库还没下载完，或已经开始整理提交记录，请刷新详情或等当前任务结束后再试。",
  REPOSITORY_UNSAFE_URL:
    "地址格式未通过，请使用无凭据的公开 HTTPS 仓库地址（443 端口）。",
  REPOSITORY_UNSAFE_ADDRESS: "仓库地址解析到不允许访问的网络位置。",
  REPOSITORY_REDIRECT_REJECTED:
    "仓库地址发生了跳转，请填写跳转后的最终仓库地址。",
  REPOSITORY_DNS_UNAVAILABLE: "仓库域名解析暂不可用，请稍后重试。",
  REPOSITORY_NETWORK_UNAVAILABLE:
    "仓库 HTTPS 连接或证书校验未通过，请检查连接后重试。",
  REPOSITORY_NOT_PUBLIC_GIT: "该地址未提供可匿名访问的 Git 仓库。",
  REPOSITORY_ALREADY_EXISTS: "此仓库已经添加，请在仓库目录查看已有记录。",
  REPOSITORY_STORAGE_LOW:
    "项目磁盘无法容纳预计增长，请先补充空间；任务不会转移到其他盘。",
  REPOSITORY_STORAGE_UNAVAILABLE: "仓库存储目录不可用，请检查项目启动配置。",
  REPOSITORY_NOT_FOUND: "仓库不存在，请返回仓库目录。",
  AUTH_INVALID_CREDENTIALS: "用户名或密码不正确，请重新输入。",
  AUTH_RATE_LIMITED: "登录尝试过于频繁，请稍后再试。",
  AUTH_FORBIDDEN: "当前账号没有此操作权限。",
  TASK_STATE_CONFLICT: "任务状态已变化，请刷新后再操作。",
  TASK_RETRY_EXISTS: "此任务已有后继，请查看最新任务。",
  TASK_IDEMPOTENCY_CONFLICT: "操作输入发生冲突，请确认后重新创建。",
  TASK_NOT_FOUND: "任务不存在，请返回任务列表。",
  TASK_INVALID_INPUT: "任务输入无效，请检查时长和筛选条件。",
  SYSTEM_DEPENDENCY_UNAVAILABLE: "服务暂不可用，请稍后重试。",
  NETWORK_UNAVAILABLE: "连接失败，操作结果可能尚未返回；重试将沿用同一次操作。",
  AUTH_REQUIRED: "会话已失效，请重新登录。",
  SESSION_CHANGED: "会话已变化，请重新登录。",
};
export class ApiError extends Error {
  constructor(status, code, requestId = "") {
    super(messages[code] || "请求未完成，请刷新或稍后重试。");
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}
// Credentials stay in this closure; nothing is written to browser storage.
export function createClient(fetcher = (...args) => fetch(...args)) {
  const state = reactive({ user: null, busy: false, reason: "" });
  let token = "";
  let csrf = "";
  let epoch = 0;
  let refreshing = null;
  function clear(reason = "") {
    epoch += 1;
    token = csrf = "";
    state.user = null;
    state.reason = reason;
  }
  async function raw(path, { signal, responseType = "json", ...options } = {}) {
    const timeout = AbortSignal.timeout(
      options.timeoutMs ?? (responseType === "blob" ? 60000 : 10000),
    );
    try {
      const response = await fetcher("/api/v1" + path, {
        credentials: "same-origin",
        cache: "no-store",
        ...options,
        signal: signal ? AbortSignal.any([signal, timeout]) : timeout,
      });
      const data =
        response.ok && responseType === "blob"
          ? await response.blob()
          : response.status === 204
            ? null
            : await response.json().catch(() => null);
      if (!response.ok)
        throw new ApiError(
          response.status,
          data?.code || "SYSTEM_DEPENDENCY_UNAVAILABLE",
          data?.request_id || response.headers.get("X-Request-ID") || "",
        );
      return data;
    } catch (error) {
      if (error instanceof ApiError || signal?.aborted) throw error;
      throw new ApiError(0, "NETWORK_UNAVAILABLE");
    }
  }
  function accept(data, expected) {
    if (epoch !== expected) throw new ApiError(401, "SESSION_CHANGED");
    token = data.access_token;
    csrf = data.csrf_token;
    state.user = data.user;
    state.reason = "";
  }
  async function login(username, password) {
    if (state.busy) return;
    clear();
    const expected = epoch;
    state.busy = true;
    try {
      const data = await raw("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      accept(data, expected);
    } finally {
      state.busy = false;
    }
  }
  function refresh() {
    if (refreshing) return refreshing;
    const expected = epoch;
    refreshing = (async () => {
      try {
        const data = await raw("/auth/refresh", {
          method: "POST",
          headers: { "X-CSRF-Token": csrf },
        });
        accept(data, expected);
      } catch (error) {
        if (epoch === expected && [401, 403].includes(error.status))
          clear("会话已失效，请重新登录。");
        throw error;
      } finally {
        refreshing = null;
      }
    })();
    return refreshing;
  }
  async function request(path, options = {}) {
    if (!token || state.busy) throw new ApiError(401, "AUTH_REQUIRED");
    const expected = epoch;
    const usedToken = token;
    const send = () =>
      raw(path, {
        ...options,
        headers: { ...options.headers, Authorization: "Bearer " + token },
      });
    try {
      const data = await send();
      if (epoch !== expected) throw new ApiError(401, "SESSION_CHANGED");
      return data;
    } catch (error) {
      if (error.status !== 401 || epoch !== expected || options.signal?.aborted)
        throw error;
      if (token === usedToken) await refresh();
      if (epoch !== expected) throw new ApiError(401, "SESSION_CHANGED");
      try {
        const data = await send();
        if (epoch !== expected) throw new ApiError(401, "SESSION_CHANGED");
        return data;
      } catch (retryError) {
        if (epoch === expected && retryError.status === 401)
          clear("会话已失效，请重新登录。");
        throw retryError;
      }
    }
  }
  async function logout() {
    if (state.busy) return;
    state.busy = true;
    try {
      if (refreshing) await refreshing.catch(() => {});
      const currentCsrf = csrf;
      clear();
      if (currentCsrf) {
        try {
          await raw("/auth/logout", {
            method: "POST",
            headers: { "X-CSRF-Token": currentCsrf },
          });
        } catch (error) {
          if (error.status !== 401) {
            state.reason =
              "已退出本页；服务未确认会话撤销。请恢复连接后重新登录并退出。";
            throw error;
          }
        }
      }
    } finally {
      state.busy = false;
    }
  }
  return { state, login, logout, request };
}
export const client = createClient();
