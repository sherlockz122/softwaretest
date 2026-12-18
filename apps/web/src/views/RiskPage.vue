<script setup>
import { onUnmounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { client } from "../api";
import { useLatest } from "../latest";
import { active, labels, shortId } from "../task-tools";
import { datasetFeatureNames } from "../terms";
import RequestError from "../components/RequestError.vue";
import LoadingBlock from "../components/LoadingBlock.vue";
import TipHint from "../components/TipHint.vue";
const route = useRoute();
const taskId = ref(String(route.query.task || ""));
const page = ref(1);
const level = ref("");
const oversized = ref("");
const levelNames = { high: "高", medium: "中", low: "低" };
const queue = useLatest((key, signal) => {
  const params = new URLSearchParams({
    page: String(page.value),
    page_size: "20",
  });
  if (level.value) params.set("level", level.value);
  if (oversized.value !== "") params.set("oversized", oversized.value);
  return client.request(
    `/prediction-tasks/${encodeURIComponent(taskId.value)}/results?${params}`,
    { signal },
  );
});
watch(
  [taskId, page, level, oversized],
  () => {
    if (taskId.value) queue.load("queue");
    else queue.clear();
  },
  { immediate: true },
);
watch(
  () => route.query.task,
  (value) => {
    taskId.value = String(value || "");
    page.value = 1;
    level.value = "";
    oversized.value = "";
  },
);
const timer = setInterval(() => {
  if (
    !document.hidden &&
    !queue.loading.value &&
    !client.state.busy &&
    taskId.value &&
    (!queue.data.value || active.has(queue.data.value.status))
  )
    queue.load("queue");
}, 3000);
onUnmounted(() => clearInterval(timer));
const explanation = useLatest((id, signal) =>
  client.request(`/predictions/${encodeURIComponent(id)}/explanation`, {
    signal,
  }),
);
// 用任务流水号（T-0001）代替内部哈希：拿 task_id 查一次任务详情。
const taskInfo = useLatest((id, signal) =>
  id && id.length === 36
    ? client.request(`/tasks/${encodeURIComponent(id)}`, { signal })
    : Promise.resolve(null),
);
watch(
  () => queue.data.value?.task_id,
  (id) => {
    if (id) taskInfo.load(id);
    else taskInfo.clear();
  },
);
const number = (value) => (value == null ? "—" : Number(value).toFixed(4));
const density = (value) => (value == null ? "—" : Number(value).toFixed(6));
function featureLabel(name) {
  return datasetFeatureNames[name] || (name || "").toUpperCase();
}
function factorText(factor) {
  return featureLabel(factor.feature) + (factor.direction === "increase" ? "↑" : "↓");
}
function resetFilters() {
  page.value = 1;
  queue.load("queue");
}
</script>
<template>
  <section>
    <div class="section-heading">
      <div>
        <p class="eyebrow">模型与应用 · 风险队列</p>
        <h1>候选变更风险队列</h1>
      </div>
      <button
        :disabled="!taskId || queue.loading.value"
        @click="queue.load('queue')"
      >
        刷新队列
      </button>
    </div>
    <p>
      这个页面用来看合入前评审的结果：单条评审或批量预测发起之后，结果按概率降序、提交时间升序排在这里，用于安排审查顺序，不是自动合并或拒绝结论。批量预测最多覆盖 90 天、500 条候选。
    </p>
    <p>
      发起新的评审或批量预测请到
      <RouterLink to="/review">合入前评审</RouterLink>。这里的预测结果只看「已注册模型」；训练在
      <RouterLink to="/models">模型研究</RouterLink>
      完成，训练和预测是分开的两件事：训练走任务队列，预测直接读已注册模型的结果，训练排队或中断不会影响这里已有模型的预测。
    </p>
    <RequestError :error="queue.error.value || explanation.error.value" />
    <div v-if="!taskId" class="empty">
      <p>还没有打开某个预测任务的队列。</p>
      <p>
        单条评审和批量预测都在「<RouterLink to="/review">合入前评审</RouterLink>」页发起；发起后点「查看风险队列」，这里会按概率从高到低列出结果。
      </p>
    </div>
    <template v-if="queue.data.value">
      <p class="task-id" :title="queue.data.value.prediction_task_id">
        任务编号：{{
          taskInfo.data.value?.display_number ||
          shortId(queue.data.value.prediction_task_id)
        }}
        · 任务状态：{{ labels[queue.data.value.status] || queue.data.value.status }}
      </p>
      <p>
        Base {{ queue.data.value.base_ref }} · {{
          queue.data.value.candidate_kind === "batch"
            ? "批量窗口候选"
            : "单一候选"
        }}
        · 特征版本：{{ queue.data.value.feature_version || "—" }} · 判定阈值：{{
          number(queue.data.value.threshold)
        }}
      </p>
      <div class="actions">
        <RouterLink :to="`/tasks/${queue.data.value.task_id}`"
          >查看任务</RouterLink
        >
        <label
          >等级<select v-model="level" @change="resetFilters">
            <option value="">全部等级</option>
            <option value="high">高</option>
            <option value="medium">中</option>
            <option value="low">低</option>
          </select></label
        >
        <label
          >改动行数<select v-model="oversized" @change="resetFilters">
            <option value="">全部</option>
            <option value="true">仅超大（&gt;500 行）</option>
            <option value="false">仅非超大（≤500 行）</option>
          </select></label
        >
      </div>
      <LoadingBlock v-if="queue.loading.value" text="正在加载…" />
      <p v-if="queue.data.value.empty">
        任务已完成，队列中没有候选记录。
      </p>
      <div
        v-else-if="queue.data.value.items.length"
        class="table-scroll"
        role="region"
        aria-label="风险队列"
        tabindex="0"
      >
        <table>
          <thead>
            <tr>
              <th>提交</th>
              <th class="num">概率</th>
              <th>等级</th>
              <th class="num">
                改动行数<TipHint text="改动行数（原 Effort）= 新增行数 + 删除行数，也就是这次提交一共改了多少行。超过 500 行标为「超大」；它只用来辅助看改动规模，不直接代表风险高低。" />
              </th>
              <th class="num">
                风险密度<TipHint text="风险密度 = 概率 ÷ 改动行数（至少按 1 行算）。同样 30% 的概率，改 10 行的提交比改 1000 行的更值得先看，所以用『每一行承载的风险』作为排序和筛选的参考；它不是另一个概率。" />
              </th>
              <th>超大</th>
              <th>主要影响因素</th>
              <th>解释</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in queue.data.value.items" :key="item.prediction_id">
              <td :title="item.candidate_sha">{{
                shortId(item.candidate_sha)
              }}</td>
              <td class="num">{{ number(item.probability) }}</td>
              <td>
                <span :class="['badge', 'level-' + item.risk_level]">{{
                  levelNames[item.risk_level] || item.risk_level
                }}</span>
              </td>
              <td class="num">{{ item.effort }}</td>
              <td class="num">{{ density(item.risk_density) }}</td>
              <td>{{ item.oversized ? "超大" : "—" }}</td>
              <td>
                <span
                  v-for="factor in item.top_factors"
                  :key="factor.feature"
                  class="factor"
                  >{{ factorText(factor) }}</span
                >
              </td>
              <td>
                <button @click="explanation.load(item.prediction_id)">
                  解释
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="empty">队列还没有候选记录。</p>
      <div class="actions">
        <button :disabled="page <= 1 || queue.loading.value" @click="page--">
          上一页</button
        ><span>第 {{ queue.data.value.page }} 页 · 共
          {{ queue.data.value.total }} 条</span
        ><button
          :disabled="
            page * 20 >= queue.data.value.total || queue.loading.value
          "
          @click="page++"
        >
          下一页
        </button>
      </div>
    </template>
    <template v-if="explanation.data.value">
      <h2>解释</h2>
      <p>
        <span :title="explanation.data.value.candidate_sha"
          >提交 {{ shortId(explanation.data.value.candidate_sha) }}</span
        >
        · 概率
        {{ number(explanation.data.value.probability) }} · 方法：{{
          explanation.data.value.method
        }}
      </p>
      <div
        class="table-scroll"
        role="region"
        aria-label="因素解释"
        tabindex="0"
      >
        <table>
          <thead>
            <tr>
              <th>因素</th>
              <th>取值</th>
              <th>贡献</th>
              <th>方向</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="factor in explanation.data.value.factors"
              :key="factor.feature"
            >
              <td>{{ featureLabel(factor.feature) }}</td>
              <td>{{ factor.value }}</td>
              <td>{{ number(factor.contribution) }}</td>
              <td>
                {{ factor.direction === "increase" ? "推高风险" : "降低风险" }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="explanation.data.value.limitations.length">
        {{ explanation.data.value.limitations.join(" ") }}
      </p>
    </template>
  </section>
</template>
<style scoped>
label {
  display: block;
  min-width: 0;
  margin: 12px 0;
}
input,
select {
  width: 100%;
  max-width: 100%;
}
table {
  table-layout: fixed;
}
td,
th {
  overflow-wrap: anywhere;
}
.factor {
  display: inline-block;
  margin-right: 8px;
}
.actions {
  display: flex;
  gap: 12px;
  margin-top: 16px;
  align-items: center;
  flex-wrap: wrap;
}
.actions label {
  margin: 0;
}
</style>
