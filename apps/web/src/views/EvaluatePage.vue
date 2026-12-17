<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { client } from "../api";
import { useLatest } from "../latest";
import { shortId } from "../task-tools";
import RequestError from "../components/RequestError.vue";
const route = useRoute();
const router = useRouter();
const modelNames = { lr: "逻辑回归", rf: "随机森林" };
const models = useLatest((signal) =>
  client.request("/models?page=1&page_size=100", { signal }),
);
const leftId = ref(String(route.query.left || ""));
const rightId = ref(String(route.query.right || ""));
watch(
  () => route.query,
  () => {
    leftId.value = String(route.query.left || leftId.value);
    rightId.value = String(route.query.right || "");
  },
);
const registered = computed(() =>
  (models.data.value?.items || []).filter((row) => row.registered),
);
const left = useLatest((id, signal) =>
  client.request(`/model-runs/${id}/evaluation`, { signal }),
);
const right = useLatest((id, signal) =>
  client.request(`/model-runs/${id}/evaluation`, { signal }),
);
const consistency = useLatest((ids, signal) =>
  client.request(`/model-runs/${ids.left}/consistency?other=${ids.right}`, {
    signal,
  }),
);
function reload() {
  if (leftId.value) left.load(leftId.value);
  if (rightId.value) right.load(rightId.value);
  if (leftId.value && rightId.value && leftId.value !== rightId.value)
    consistency.load({ left: leftId.value, right: rightId.value });
}
models.load();
watch([leftId, rightId], reload, { immediate: true });
function labelOf(id) {
  const row = registered.value.find((item) => item.id === id);
  return row
    ? `${row.display_number || shortId(row.id)} · ${modelNames[row.plugin] || row.plugin}`
    : shortId(id);
}
function metricRow(key, shown) {
  return { key, shown };
}
const metricRows = [
  metricRow("pr_auc", "PR-AUC / AP"),
  metricRow("roc_auc", "ROC-AUC"),
  metricRow("mcc", "MCC"),
  metricRow("f1", "F1"),
  metricRow("precision", "精确率"),
  metricRow("recall", "召回率"),
  metricRow("brier", "Brier"),
  metricRow("pofb20", "PofB20"),
  metricRow("ifa", "IFA"),
  metricRow("popt", "Popt"),
];
function metricOf(report, key) {
  const metrics = report?.metrics?.test;
  if (!metrics) return null;
  if (key in metrics) return metrics[key];
  if (metrics.effort && key in metrics.effort) return metrics.effort[key];
  return null;
}
const fmt = (value) =>
  value === null || value === undefined || Number.isNaN(Number(value))
    ? "—"
    : Number(value).toFixed(4);
// ---- 曲线（SVG，无外部图表库） ----
const curveSize = 260;
function points(values, xOf, yOf) {
  if (!values?.length) return "";
  const xs = values.map((v) => xOf(v));
  const ys = values.map((v) => yOf(v));
  const minX = Math.min(...xs, 0);
  const maxX = Math.max(...xs, 1);
  const minY = Math.min(...ys, 0);
  const maxY = Math.max(...ys, 1);
  return xs
    .map((x, i) => {
      const px = 20 + ((x - minX) / (maxX - minX || 1)) * (curveSize - 40);
      const py = curveSize - 20 - ((ys[i] - minY) / (maxY - minY || 1)) * (curveSize - 40);
      return `${px.toFixed(1)},${py.toFixed(1)}`;
    })
    .join(" ");
}
function rocPoints(evaluation) {
  const curve = evaluation?.curves?.test || Object.values(evaluation?.curves || {})[0];
  if (!curve?.roc) return "";
  return points(
    curve.roc.fpr.map((v, i) => ({ x: v, y: curve.roc.tpr[i] })),
    (v) => v.x,
    (v) => v.y,
  );
}
function prPoints(evaluation) {
  const curve = evaluation?.curves?.test || Object.values(evaluation?.curves || {})[0];
  if (!curve?.pr) return "";
  return points(
    curve.pr.precision.map((v, i) => ({ x: curve.pr.recall[i], y: v })),
    (v) => v.x,
    (v) => v.y,
  );
}
function aucOf(evaluation, kind) {
  const curve = evaluation?.curves?.test || Object.values(evaluation?.curves || {})[0];
  return curve ? curve[kind] : null;
}
function importanceBars(evaluation) {
  const importance = evaluation?.importance;
  if (!importance?.ranked?.length) return [];
  const peak = Math.max(
    1e-9,
    ...importance.ranked.map((name) => Math.abs(importance.values[name] || 0)),
  );
  return importance.ranked.map((name) => ({
    name,
    value: importance.values[name] || 0,
    width: Math.max(2, (Math.abs(importance.values[name]) / peak) * 180),
  }));
}
function updateLeft() {
  router.replace({ query: { ...route.query, left: leftId.value } });
}
function updateRight() {
  router.replace({ query: { ...route.query, right: rightId.value || undefined } });
}
</script>
<template>
  <section>
    <div class="section-heading">
      <h1>模型评估（独立于预测）</h1>
      <button
        :disabled="models.loading.value"
        @click="models.load(); reload()"
      >
        刷新
      </button>
    </div>
    <p>
      评估页只做模型之间的比较与评判，不产生任何预测结论。曲线由训练时产出的
      probabilities.csv 原样重算；阈值与「高中低」定义来自训练报告。评估口径与
      研究训练口径一致，候选发布未接入，结果不构成自动合并或拒绝结论。
    </p>
    <RequestError
      :error="
        models.error.value ||
        left.error.value ||
        right.error.value ||
        consistency.error.value
      "
    />
    <label
      >模型 A<select v-model="leftId" @change="updateLeft">
        <option value="">请选择已注册模型</option>
        <option v-for="row in registered" :key="row.id" :value="row.id">
          {{ row.display_number || shortId(row.id) }} ·
          {{ modelNames[row.plugin] || row.plugin }} · 种子 {{ row.seed }}
        </option>
      </select></label
    >
    <label
      >模型 B（对比与一致性判定，可不选）<select
        v-model="rightId"
        @change="updateRight"
      >
        <option value="">不对比</option>
        <option
          v-for="row in registered.filter((r) => r.id !== leftId)"
          :key="row.id"
          :value="row.id"
        >
          {{ row.display_number || shortId(row.id) }} ·
          {{ modelNames[row.plugin] || row.plugin }} · 种子 {{ row.seed }}
        </option>
      </select></label
    >

    <template v-if="left.data.value">
      <h2>
        {{ labelOf(leftId) }}（A）
        <span v-if="right.data.value"> vs {{ labelOf(rightId) }}（B）</span>
      </h2>
      <fieldset class="block">
        <legend>指标对比（测试分区；评估环节，不是预测结论）</legend>
        <div class="table-scroll">
          <table>
            <thead>
              <tr>
                <th>指标</th>
                <th>模型 A</th>
                <th v-if="right.data.value">模型 B</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in metricRows" :key="item.key">
                <td>{{ item.shown }}</td>
                <td>{{ fmt(metricOf(left.data.value, item.key)) }}</td>
                <td v-if="right.data.value">
                  {{ fmt(metricOf(right.data.value, item.key)) }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <p class="hint">
          阈值：A = {{ fmt(left.data.value.threshold) }}<span
            v-if="right.data.value"
          >
            ，B = {{ fmt(right.data.value.threshold) }}</span
          >。定义（A）：
          {{ left.data.value.level_definition?.high }} /
          {{ left.data.value.level_definition?.medium }} /
          {{ left.data.value.level_definition?.low }}；
          {{ left.data.value.level_definition?.note }}
        </p>
      </fieldset>

      <fieldset class="block" v-if="rocPoints(left.data.value)">
        <legend>ROC 与 PR 曲线（模型 A）</legend>
        <svg
          :width="curveSize"
          :height="curveSize"
          viewBox="0 0 260 260"
          role="img"
          aria-label="ROC 曲线"
        >
          <line
            x1="20"
            y1="240"
            x2="240"
            y2="20"
            stroke="#ccc"
            stroke-dasharray="4"
          />
          <polyline
            :points="rocPoints(left.data.value)"
            fill="none"
            stroke="#1a56db"
            stroke-width="2"
          />
        </svg>
        <p class="hint">
          实线为 ROC（对角虚线是随机猜测），AUC =
          {{ fmt(aucOf(left.data.value, "auc_roc")) }}；PR-AUC =
          {{ fmt(aucOf(left.data.value, "auc_pr")) }}
        </p>
      </fieldset>

      <fieldset class="block" v-if="importanceBars(left.data.value).length">
        <legend>主要影响因素（{{ left.data.value.importance?.method }}）</legend>
        <p class="hint">
          计算口径：逻辑回归用标准化系数、随机森林用不纯度下降；按绝对值从大到小排序。
          {{ left.data.value.importance?.disclaimer }}
        </p>
        <div
          v-for="bar in importanceBars(left.data.value)"
          :key="bar.name"
          class="bar-row"
        >
          <span class="bar-name">{{ bar.name }}</span>
          <span class="bar-track">
            <span
              class="bar-fill"
              :class="{ negative: bar.value < 0 }"
              :style="{ width: bar.width + 'px' }"
            ></span>
          </span>
          <span class="bar-value">{{ bar.value.toFixed(3) }}</span>
        </div>
      </fieldset>

      <fieldset class="block" v-if="left.data.value.tree">
        <legend>随机森林首棵树的判定路径（深度 4，供树状图）</legend>
        <pre class="tree">{{ left.data.value.tree.text }}</pre>
      </fieldset>

      <fieldset class="block" v-if="consistency.data.value">
        <legend>两模型结论一致性</legend>
        <p>
          共同样本 {{ consistency.data.value.common_rows }} 条：双方一致
          {{ consistency.data.value.agree }} 条（一致率
          {{ (consistency.data.value.agreement_rate * 100).toFixed(1) }}%，Cohen's κ
          {{ consistency.data.value.cohen_kappa.toFixed(3) }}）；双方都判高风险
          {{ consistency.data.value.both_high }} 条，仅 A 判高
          {{ consistency.data.value.left_only_high }} 条，仅 B 判高
          {{ consistency.data.value.right_only_high }} 条。
        </p>
        <p class="hint">
          {{ consistency.data.value.strategy.explanation }}（可切换策略：
          {{ consistency.data.value.strategy.alternative }}）。本项目融合 LLM 通道
          （预测页 LLM 对比入口）；自训模型（逻辑回归/随机森林）之间的不一致
          按保守口径落地，LLM 结论与自训模型结论在预测页并列展示、不一致时
          同样按保守口径安排审查顺序。
        </p>
      </fieldset>
    </template>
    <p v-else-if="left.loading.value" role="status">正在读取…</p>
  </section>
</template>
<style scoped>
.block {
  margin: 16px 0;
}
.hint {
  color: #666;
  font-size: 12px;
}
.bar-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 4px 0;
}
.bar-name {
  width: 56px;
  font-size: 12px;
  text-align: right;
}
.bar-track {
  flex: 1;
  background: #eef0f4;
  border-radius: 2px;
  height: 12px;
}
.bar-fill {
  display: block;
  height: 12px;
  border-radius: 2px;
  background: #1a56db;
}
.bar-fill.negative {
  background: #c2410c;
}
.bar-value {
  width: 56px;
  font-size: 12px;
}
.tree {
  background: #f6f7f9;
  padding: 8px;
  font-size: 12px;
  overflow: auto;
  max-height: 260px;
}
</style>
