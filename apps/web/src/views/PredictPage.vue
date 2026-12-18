<script setup>
import { computed, ref, watch } from "vue";
import { client } from "../api";
import { useLatest } from "../latest";
import { date, shortId } from "../task-tools";
import RequestError from "../components/RequestError.vue";
import LoadingBlock from "../components/LoadingBlock.vue";

const repos = useLatest((signal) =>
  client.request("/repositories?page=1&page_size=100", { signal }),
);
const commits = useLatest((input, signal) =>
  input.id
    ? client.request(
        `/repositories/${encodeURIComponent(input.id)}/commits?page=1&page_size=20`,
        { signal },
      )
    : Promise.resolve({ items: [], total: 0 }),
);
const models = useLatest((signal) =>
  client.request("/models?page=1&page_size=100", { signal }),
);
const llmProviders = useLatest((signal) =>
  client.request("/predictions/llm/providers", { signal }),
);
repos.load(null);
models.load(null);
llmProviders.load(null);

const repositoryId = ref("");
const mode = ref("single");
const sha = ref("");
const selectedShas = ref([]);
const chosen = ref([]);
const running = ref(false);
const results = ref([]);
// 大模型结果按提交号存：单条和多条模式都走这一张表。
const llmResults = ref({});
const llmDone = ref(0);
const llmTotal = ref(0);
const llmError = ref(null);
const llmBusy = ref(false);
const failure = ref(null);
const provider = ref("deepseek");
const MAX_MULTI = 10;

const readyModels = computed(() =>
  (models.data.value?.items || []).filter((row) => row.registered),
);
const commitList = computed(() => commits.data.value?.items || []);
const commitBySha = computed(() =>
  Object.fromEntries(commitList.value.map((row) => [row.sha, row])),
);
// 单条模式用 sha；多条模式用 selectedShas（最多 10 条）。
const pickedShas = computed(() =>
  mode.value === "multi" ? selectedShas.value : sha.value ? [sha.value] : [],
);
const selectedCommit = computed(
  () => commitBySha.value[sha.value] || null,
);
const imputedSummary = computed(() => {
  const names = new Set();
  for (const group of results.value) {
    for (const row of group.rows) {
      for (const column of row.imputed || []) {
        names.add(featureLabels[column] || column);
      }
    }
  }
  return [...names].join("、");
});
const providerList = computed(() => llmProviders.data.value?.items || []);
const activeProvider = computed(
  () => providerList.value.find((item) => item.id === provider.value) || null,
);
const llmReady = computed(() => Boolean(activeProvider.value?.configured));
const canRun = computed(
  () =>
    Boolean(repositoryId.value && pickedShas.value.length && chosen.value.length) &&
    !running.value,
);

// 结果按提交分组；大模型结果挂到对应提交那一组里。
const displayGroups = computed(() => {
  const groups = results.value.map((group) => ({
    ...group,
    llm: llmResults.value[group.sha] || null,
  }));
  for (const [value, llm] of Object.entries(llmResults.value)) {
    if (groups.some((group) => group.sha === value)) continue;
    const commit = commitBySha.value[value];
    groups.push({
      sha: value,
      message: commit?.message || "",
      rows: [],
      llm,
    });
  }
  return groups;
});

function clearOutput() {
  results.value = [];
  llmResults.value = {};
  llmDone.value = 0;
  llmTotal.value = 0;
  llmError.value = null;
}
watch(repositoryId, (id) => {
  sha.value = "";
  selectedShas.value = [];
  clearOutput();
  commits.load({ id });
});
watch(mode, () => clearOutput());
watch(pickedShas, () => clearOutput());

const levels = { high: "高", medium: "中", low: "低" };
const percent = (value) =>
  value == null ? "—" : (value * 100).toFixed(1) + "%";
const providerLabel = computed(() => {
  const item = activeProvider.value;
  return item ? `${item.label} · ${item.model}` : provider.value;
});
const verdicts = {
  likely_defect: "可能引入缺陷",
  likely_clean: "大概率没问题",
  uncertain: "拿不准",
};
function llmLevelFor(result) {
  const verdict = result?.verdict;
  if (verdict === "likely_defect") return "high";
  if (verdict === "likely_clean") return "low";
  return "medium";
}
function thresholdTip(threshold) {
  if (threshold == null)
    return "判定门槛由训练时的验证区确定（验证区时间后段 F1 最大的取值）：高于门槛判高，高于一半判中，其余判低。";
  const half = (threshold / 2).toFixed(3);
  return `判定门槛 ${threshold}：概率 ≥ ${threshold} 判「高」；≥ ${half} 判「中」；其余判「低」。门槛来自验证区时间后段使 F1 最大的取值。`;
}

// 模型解释给的是特征代号（la/age/ns…），换成中文，并按影响大小逐条列出方向。
const featureLabels = {
  la: "新增行数",
  ld: "删除行数",
  nf: "改动文件数",
  nd: "改动目录数",
  ns: "改动子系统数",
  ent: "分散程度",
  ndev: "改过文件的人数",
  age: "文件距上次改动",
  nuc: "文件被改过次数",
  aexp: "作者此前提交数",
  arexp: "作者近期活跃度",
  asexp: "子系统内提交数",
};

function factorLines(factors) {
  return (factors || []).map((factor, index) => {
    const name = featureLabels[factor.feature] || factor.feature;
    const effect = factor.direction === "increase" ? "拉高风险" : "拉低风险";
    return `${index + 1}. ${name}（${effect}）`;
  });
}

const wait = (ms) => new Promise((done) => setTimeout(done, ms));

async function predictOne(model, shaValue) {
  const body = {
    repository_id: repositoryId.value,
    model_run_id: model.id,
    base_ref: `${shaValue}^`,
    candidate_ref: shaValue,
    allow_approximate: true,
  };
  // 超过同步窗口的预测会转成后台任务；用同一个幂等键重发，任务完成后就能拿回结果。
  const key = crypto.randomUUID();
  const deadline = Date.now() + 120000;
  try {
    while (Date.now() < deadline) {
      const response = await client.request("/predictions/candidate", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Idempotency-Key": key,
        },
        body: JSON.stringify(body),
      });
      if (response.prediction_id) {
        return {
          id: model.id,
          display: model.display_number || shortId(model.id),
          plugin: model.plugin,
          status: "ok",
          probability: response.probability,
          level: response.risk_level,
          factors: factorLines((response.top_factors || []).slice(0, 3)),
          approximate: Boolean(response.approximate),
          imputed: response.imputed || [],
          threshold: response.threshold,
        };
      }
      await wait(1500);
    }
    return {
      id: model.id,
      display: model.display_number || shortId(model.id),
      plugin: model.plugin,
      status: "error",
      message: "等了 120 秒还没算完，可以稍后在任务中心查看",
    };
  } catch (error) {
    return {
      id: model.id,
      display: model.display_number || shortId(model.id),
      plugin: model.plugin,
      status: "error",
      message: error.message || error.code || "预测失败",
      code: error.code,
    };
  }
}

async function runModels() {
  if (!canRun.value) return;
  running.value = true;
  failure.value = null;
  results.value = [];
  const picked = readyModels.value.filter((row) => chosen.value.includes(row.id));
  const targets = pickedShas.value
    .map((value) => commitBySha.value[value])
    .filter(Boolean);
  try {
    // 多条提交时按提交分组：每条提交 × 每个模型各算一次，所有请求并行发起。
    results.value = await Promise.all(
      targets.map(async (commit) => ({
        sha: commit.sha,
        message: commit.message || "（空提交消息）",
        rows: await Promise.all(
          picked.map((model) => predictOne(model, commit.sha)),
        ),
      })),
    );
  } finally {
    running.value = false;
  }
}

async function runLlm() {
  if (!repositoryId.value || !pickedShas.value.length || llmBusy.value) return;
  llmBusy.value = true;
  llmError.value = null;
  llmResults.value = {};
  // 已选的每条提交逐个问一次（最多 10 条），单条模式就是一条。
  const targets = pickedShas.value.filter((value) => commitBySha.value[value]);
  llmTotal.value = targets.length;
  llmDone.value = 0;
  const label = providerLabel.value;
  try {
    for (const target of targets) {
      try {
        const response = await client.request("/predictions/llm", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          // 大模型接口后端最多等 45 秒，前端的 10 秒默认超时要放宽。
          timeoutMs: 60000,
          body: JSON.stringify({
            repository_id: repositoryId.value,
            sha: target,
            provider: provider.value,
          }),
        });
        llmResults.value = {
          ...llmResults.value,
          [target]: { ...response, sha: target, label },
        };
      } catch (error) {
        llmResults.value = {
          ...llmResults.value,
          [target]: {
            sha: target,
            label,
            error: error.message || error.code || "大模型判断失败",
          },
        };
      }
      llmDone.value += 1;
      // 逐条之间停一下，降低连续请求触发大模型限流的概率。
      if (targets.indexOf(target) < targets.length - 1) await wait(350);
    }
  } finally {
    llmBusy.value = false;
  }
}

function toggleModel(id) {
  chosen.value = chosen.value.includes(id)
    ? chosen.value.filter((item) => item !== id)
    : [...chosen.value, id];
}

function toggleCommit(value) {
  if (selectedShas.value.includes(value)) {
    selectedShas.value = selectedShas.value.filter((item) => item !== value);
  } else if (selectedShas.value.length < MAX_MULTI) {
    selectedShas.value = [...selectedShas.value, value];
  }
}
</script>
<template>
  <section>
    <div class="section-heading">
      <div>
        <p class="eyebrow">模型与应用 · 模型预测</p>
        <h1>模型预测</h1>
      </div>
    </div>
    <p>
      选一条或多条提交，让训练好的模型判断它是否会引入缺陷；也可以让外部大模型单独判断一次，两边结果放在一起对照。
    </p>

    <label
      >选仓库<select v-model="repositoryId">
        <option value="">请选择仓库</option>
        <option
          v-for="repo in repos.data.value?.items || []"
          :key="repo.id"
          :value="repo.id"
        >
          {{ repo.url }} · {{ repo.default_branch || "—" }} ·
          {{ repo.parse_status || "未解析" }}
        </option>
      </select></label
    >

    <div v-if="repositoryId" class="pick-mode">
      <label class="mode-radio"
        ><input v-model="mode" type="radio" value="single" />单条提交</label
      >
      <label class="mode-radio"
        ><input v-model="mode" type="radio" value="multi" />多条提交（最多
        {{ MAX_MULTI }} 条）</label
      >
      <span v-if="mode === 'multi'" class="hint"
        >已选 {{ selectedShas.length }} / {{ MAX_MULTI }} 条</span
      >
    </div>
    <p v-if="repositoryId && !commits.loading.value" class="hint">
      {{
        mode === "single"
          ? "选一条提交（只列最近 20 条）："
          : "勾选要一起预测的提交（最多 10 条，只列最近 20 条）："
      }}
    </p>
    <ul v-if="repositoryId" class="predict-commits">
      <li v-for="item in commitList" :key="item.sha">
        <label>
          <input
            v-if="mode === 'single'"
            type="radio"
            :value="item.sha"
            :checked="sha === item.sha"
            @change="sha = item.sha"
          />
          <input
            v-else
            type="checkbox"
            :value="item.sha"
            :checked="selectedShas.includes(item.sha)"
            :disabled="
              !selectedShas.includes(item.sha) &&
              selectedShas.length >= MAX_MULTI
            "
            @change="toggleCommit(item.sha)"
          />
          <span class="task-id">{{ shortId(item.sha) }}</span>
          <span>{{ item.message || "（空提交消息）" }}</span>
          <small>{{ date(item.committer_time) }} · {{ item.file_count }} 个文件</small>
        </label>
      </li>
    </ul>
    <LoadingBlock v-else-if="commits.loading.value" text="正在读取提交记录…" :rows="2" />

    <fieldset v-if="pickedShas.length" class="predict-models">
      <legend>用哪些模型预测</legend>
      <label v-for="model in readyModels" :key="model.id" class="check-row">
        <input
          type="checkbox"
          :checked="chosen.includes(model.id)"
          @change="toggleModel(model.id)"
        />
        {{ model.plugin.toUpperCase() }} · 种子 {{ model.seed }} ·
        {{ model.display_number || shortId(model.id) }}
      </label>
      <p v-if="!readyModels.length" class="hint">
        还没有训练完成的模型，先去「模型研究」训练一个。
      </p>
      <button class="primary" :disabled="!canRun" @click="runModels">
        {{
          running
            ? "预测中…"
            : pickedShas.length > 1
              ? `用选中的模型预测这 ${pickedShas.length} 条提交`
              : "用选中的模型预测"
        }}
      </button>
      <p class="hint">
        本地模型要求仓库有全历史特征；不满足时会明确提示，不会硬算。做过特征选择、指标不足 12 项的模型（如 RF-002）只能用于评估，不能用于单条预测。
      </p>
    </fieldset>

    <RequestError :error="failure" />
    <RequestError :error="commits.error.value" />

    <div v-if="mode === 'single' && selectedCommit" class="predict-target">
      <h2>预测对象</h2>
      <p class="task-id">提交 {{ shortId(selectedCommit.sha) }}</p>
      <p>{{ selectedCommit.message || "（空提交消息）" }}</p>
      <p class="hint">
        {{ date(selectedCommit.committer_time) }} · {{ selectedCommit.file_count }} 个文件
      </p>
    </div>

    <div v-if="pickedShas.length" class="predict-llm">
      <h2>大模型判断</h2>
      <p class="hint">
        会把{{
          pickedShas.length > 1 ? "已选的每一条提交" : "这条提交"
        }}的说明、改动的文件路径和增删行数发给所选的模型；不发送源码内容。
      </p>
      <label
        >用哪个大模型<select v-model="provider">
          <option
            v-for="item in providerList"
            :key="item.id"
            :value="item.id"
            :disabled="!item.configured"
          >
            {{ item.label }} · {{ item.model
            }}{{ item.configured ? "" : "（未配置）" }}
          </option>
        </select></label
      >
      <p v-if="activeProvider && !activeProvider.configured" class="hint">
        这个入口还没配置：DeepSeek 需要在 .env 填 DG_LLM_API_KEY；本地
        Ollama 需要先在本机装好并下载对应模型；自定义服务需要填三项
        DG_LLM_CUSTOM_*。
      </p>
      <button :disabled="llmBusy || !pickedShas.length || !llmReady" @click="runLlm">
        {{
          llmBusy
            ? `正在逐条询问…（${llmDone} / ${llmTotal}）`
            : pickedShas.length > 1
              ? `让大模型逐条判断这 ${pickedShas.length} 条提交`
              : "让大模型判断一次"
        }}
      </button>
      <RequestError :error="llmError" />
      <p v-if="llmTotal > 0 && !llmBusy" class="hint">
        已判断 {{ llmDone }} / {{ llmTotal }} 条，结果已加到下面的对比里。
      </p>
    </div>

    <div v-if="displayGroups.length" class="predict-compare">
      <h2>预测对比</h2>
      <div
        v-for="group in displayGroups"
        :key="group.sha"
        class="compare-group"
      >
        <p v-if="displayGroups.length > 1 || mode === 'multi'" class="group-head">
          <strong>提交 {{ shortId(group.sha) }}</strong>
          <span>{{ group.message || "（空提交消息）" }}</span>
        </p>
        <div class="compare-grid">
          <article
            v-for="row in group.rows"
            :key="row.id"
            :class="['result-card', row.status === 'ok' ? row.level : 'muted']"
          >
            <header class="card-src">
              本地模型 · {{ row.plugin.toUpperCase() }} · {{ row.display || shortId(row.id) }}
            </header>
            <template v-if="row.status === 'ok'">
              <p class="big-number">{{ percent(row.probability) }}</p>
              <p class="verdict-line">
                <span class="verdict-chip">{{ levels[row.level] || row.level }}</span>
                <span v-if="row.approximate" class="approx">（近似）</span>
                <span class="tip" tabindex="0" :data-tip="thresholdTip(row.threshold)"
                  >?</span
                >
              </p>
              <ul class="factor-list">
                <li v-for="(line, index) in row.factors" :key="index">{{ line }}</li>
              </ul>
            </template>
            <p v-else class="hint">{{ row.message }}</p>
          </article>
          <article
            v-if="group.llm"
            :class="[
              'result-card',
              group.llm.error ? 'muted' : llmLevelFor(group.llm),
            ]"
          >
            <header class="card-src">
              大模型 · {{ group.llm.label || providerLabel }}
            </header>
            <template v-if="!group.llm.error">
              <p class="big-number">{{ percent(group.llm.risk) }}</p>
              <p class="verdict-line">
                <span class="verdict-chip">{{
                  verdicts[group.llm.verdict] || group.llm.verdict
                }}</span>
                <span
                  class="tip"
                  tabindex="0"
                  data-tip="大模型自己给的风险分（0–100%）：≥60% 判「可能引入缺陷」，≤40% 判「大概率没问题」，其余判「拿不准」。"
                  >?</span
                >
              </p>
              <p class="reason">{{ group.llm.reason || "—" }}</p>
            </template>
            <p v-else class="hint">{{ group.llm.error }}</p>
          </article>
        </div>
      </div>
      <p class="hint">
        本地模型的概率看 12 项统计特征，判定门槛以上算「可能引入缺陷」；大模型只看提交说明和改动概况，给的是风险分。两种判断都只用来安排审查顺序，不是结论。
      </p>
      <p v-if="imputedSummary" class="hint">
        标「近似」的结果里有特征算不出来，已用训练集平均值补齐：{{ imputedSummary }}。
      </p>
    </div>
  </section>
</template>
<style scoped>
.approx {
  color: var(--muted);
  font-size: 13px;
}
.predict-commits {
  max-height: 320px;
  overflow-y: auto;
  padding-left: 0;
  list-style: none;
}
.predict-commits li {
  padding: 6px 0;
  border-bottom: 1px solid var(--border);
}
.predict-commits label {
  display: flex;
  gap: 10px;
  align-items: baseline;
  cursor: pointer;
}
.predict-models {
  margin-top: 16px;
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 14px 18px;
}
.pick-mode {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  align-items: center;
  margin: 12px 0 4px;
}
.mode-radio {
  display: inline-flex;
  gap: 6px;
  align-items: center;
  margin: 0;
  font-weight: 500;
  cursor: pointer;
}
.compare-group + .compare-group {
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px dashed var(--border);
}
.group-head {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: baseline;
  margin: 8px 0 4px;
}
.group-head strong {
  font-family: var(--font-mono);
  font-size: 13px;
}
.group-head span {
  color: var(--text-soft);
  font-size: 13.5px;
}
.check-row {
  display: flex;
  gap: 8px;
  align-items: center;
  margin: 6px 0;
}
.predict-target,
.predict-llm {
  margin-top: 20px;
}
.compare-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 14px;
  margin: 10px 0 14px;
}
.result-card {
  padding: 16px 18px;
  border: 1px solid var(--border);
  border-left: 4px solid var(--border-strong);
  border-radius: 12px;
  background: var(--surface);
}
.result-card.high {
  border-left-color: var(--danger);
  background: var(--danger-soft);
}
.result-card.medium {
  border-left-color: var(--warning);
  background: var(--warning-soft);
}
.result-card.low {
  border-left-color: var(--success);
  background: var(--success-soft);
}
.card-src {
  color: var(--muted);
  font-size: 12.5px;
  font-family: ui-monospace, "SFMono-Regular", Consolas, monospace;
}
.big-number {
  margin: 6px 0 2px;
  font-size: 34px;
  font-weight: 700;
  letter-spacing: -0.5px;
  font-variant-numeric: tabular-nums;
  color: var(--text);
}
.verdict-line {
  display: flex;
  gap: 8px;
  align-items: center;
  margin: 4px 0 10px;
}
.verdict-chip {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 999px;
  background: rgb(255 255 255 / 75%);
  border: 1px solid var(--border);
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
}
.factor-list {
  margin: 0;
  padding-left: 18px;
  color: var(--text-soft);
  font-size: 13.5px;
  line-height: 1.8;
}
.reason {
  margin: 0;
  font-size: 13.5px;
  color: var(--text-soft);
}
.tip {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--surface-muted);
  border: 1px solid var(--border-strong);
  color: var(--muted);
  font-size: 12px;
  font-weight: 700;
  cursor: help;
}
.tip:hover::after,
.tip:focus::after {
  content: attr(data-tip);
  position: absolute;
  left: 50%;
  bottom: 130%;
  transform: translateX(-50%);
  width: 260px;
  padding: 8px 10px;
  border-radius: 8px;
  background: var(--text);
  color: #ffffff;
  font-size: 12px;
  font-weight: 400;
  line-height: 1.6;
  white-space: normal;
  z-index: 20;
  box-shadow: 0 8px 20px rgb(15 23 42 / 30%);
}
</style>
