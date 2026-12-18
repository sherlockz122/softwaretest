<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { client } from "../api";
import { useLatest } from "../latest";
import { shortId } from "../task-tools";
import RequestError from "../components/RequestError.vue";
import LoadingBlock from "../components/LoadingBlock.vue";
import TipHint from "../components/TipHint.vue";
import { datasetFeatureNames } from "../terms";
const route = useRoute();
const router = useRouter();
const modelNames = { lr: "逻辑回归", rf: "随机森林" };
const partitionNames = { train: "训练", validation: "验证", test: "测试" };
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
function featureName(name) {
  return datasetFeatureNames[name] || name;
}
function removedEntries(selection) {
  return Object.entries(selection?.removed || {});
}
function removedReason(reason) {
  if (!reason) return "";
  // 「排名在前 k 之外」是算法排序的自然结果，不算需要解释的原因，界面不展示。
  if (/^rank_beyond_top_\d+$/.test(reason)) return "";
  const collinear = reason.match(/^collinear_with_(.+)_above_(.+)$/);
  if (collinear) return `与「${featureName(collinear[1])}」过于共线（超过 ${collinear[2]}）`;
  if (reason.startsWith("rfe_rank_")) return `RFE 排名 ${reason.slice(9)}`;
  return reason;
}
function removedText(selection) {
  return removedEntries(selection)
    .map(([name, reason]) => {
      const why = removedReason(reason);
      return why ? `${featureName(name)}（${why}）` : featureName(name);
    })
    .join("、");
}
function levelDefinition(evaluation) {
  const threshold = evaluation?.threshold;
  const note = evaluation?.level_definition?.note;
  if (threshold == null) return "高中低定义：报告里没有登记";
  return `高中低定义：概率 ≥ ${threshold} 判高，≥ ${(threshold / 2).toFixed(2)} 判中，其余判低（阈值来自验证区时间后段 F1 最大化）${note ? "；" + note : ""}`;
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
const metricHints = {
  pr_auc: "PR-AUC / AP：精确率-召回率曲线下的面积，越接近 1 越好。缺陷提交只占少数时，它比 ROC-AUC 更能反映模型的实际表现。",
  roc_auc: "ROC-AUC：模型区分「有缺陷」和「正常」两类提交的整体能力；0.5 相当于随机猜，1 是完美区分。",
  mcc: "MCC：综合四类判断结果的平衡指标，0 相当于随机，1 完全正确，-1 完全相反。",
  f1: "F1：精确率和召回率的调和平均，既要找得到也要找得准。",
  precision: "精确率：模型判为「可能引入缺陷」的提交里，真的引入缺陷的比例。",
  recall: "召回率：真的引入缺陷的提交里，被模型找出来的比例。",
  brier: "Brier：预测概率与真实结果之间的误差，越小越好。",
  pofb20: "PofB@20：只检查改动量最大的前 20% 提交时，能找到多少比例的缺陷提交。",
  ifa: "IFA：把提交按风险从高到低排，第几个才能遇到第一个缺陷，越小越好。",
  popt: "Popt：风险排序相对随机排序领先的幅度，越接近 1 越好。",
};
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
      <div>
        <p class="eyebrow">模型与应用 · 模型评估</p>
        <h1>模型评估（独立于预测）</h1>
      </div>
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
                <th class="num">模型 A</th>
                <th v-if="right.data.value" class="num">模型 B</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="item in metricRows" :key="item.key">
                <td>
                  {{ item.shown
                  }}<TipHint v-if="metricHints[item.key]" :text="metricHints[item.key]" />
                </td>
                <td class="num">{{ fmt(metricOf(left.data.value, item.key)) }}</td>
                <td v-if="right.data.value" class="num">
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
          >。{{ levelDefinition(left.data.value) }}
        </p>
      </fieldset>

      <fieldset
        class="block"
        v-if="left.data.value.selection && left.data.value.selection.algorithm !== 'none'"
      >
        <legend>
          特征选择结果（模型 A）<TipHint text="训练时按算法自动挑了指标：相关性按与标签的相关性排序取前 k 个，并剔除彼此过于共线的；SelectKBest 按统计检验取前 k；RFE 递归消除保留 k 个。被剔除的特征不进入模型合同，分数和剔除原因都写在训练报告里。" />
        </legend>
        <p>
          算法：{{ left.data.value.selection.algorithm }}（保留前
          {{ left.data.value.selection.k }} 个）
        </p>
        <p>
          保留 {{ (left.data.value.selection.kept || []).length }} 个：{{
            (left.data.value.selection.kept || []).map(featureName).join("、")
          }}
        </p>
        <p v-if="removedEntries(left.data.value.selection).length">
          剔除 {{ removedEntries(left.data.value.selection).length }} 个：{{
            removedText(left.data.value.selection)
          }}
        </p>
      </fieldset>

      <fieldset class="block" v-if="left.data.value.cleaning && left.data.value.cleaning.spec">
        <legend>
          数据清洗结果（模型 A）<TipHint text="训练前先清洗：同一提交只保留一条；缺失特征的行丢弃；可选按百分位把离群值截断到界内（界只在训练区拟合）。这里列出清洗前后的行数和剔除数量。" />
        </legend>
        <p class="clean-options">
          <span
            >去重（{{
              left.data.value.cleaning.spec.deduplicate ? "开" : "关"
            }}）</span
          >
          <span
            >缺失行（{{
              left.data.value.cleaning.spec.missing_policy === "drop"
                ? "丢弃"
                : left.data.value.cleaning.spec.missing_policy
            }}）</span
          >
          <span
            >离群截断（{{
              left.data.value.cleaning.spec.outlier_percentile
                ? `百分位 ${left.data.value.cleaning.spec.outlier_percentile}`
                : "关"
            }}）</span
          >
        </p>
        <p>
          清洗前后行数：{{
            ["train", "validation", "test"]
              .filter((p) => left.data.value.cleaning.rows_before?.[p] != null)
              .map(
                (p) =>
                  `${partitionNames[p]} ${left.data.value.cleaning.rows_before[p]} → ${
                    left.data.value.cleaning.rows_after?.[p] ?? "—"
                  }（去重 ${left.data.value.cleaning.dropped?.[p]?.deduplicated ?? 0}，缺失 ${
                    left.data.value.cleaning.dropped?.[p]?.missing ?? 0
                  }）`,
              )
              .join("；")
          }}
        </p>
      </fieldset>

      <fieldset class="block" v-if="rocPoints(left.data.value)">
        <legend>
          ROC 与 PR 曲线（模型 A{{ right.data.value ? " 实线 / 模型 B 虚线" : "" }}）<TipHint text="两条曲线都是用测试区里每条提交的预测概率、把判定阈值从 0 滑到 1 画出来的：每换一个阈值得到一个点，连起来就是曲线。曲线由训练时产出的 probabilities.csv 原样重算，不是示意图。左图看整体区分能力（ROC），右图看报警准不准（PR）。" />
        </legend>
        <div class="curves">
          <figure>
            <svg
              :width="curveSize"
              :height="curveSize"
              viewBox="0 0 260 260"
              role="img"
              aria-label="ROC 曲线"
            >
              <g stroke="#e2e8f0" stroke-width="1">
                <line x1="75" y1="20" x2="75" y2="240" />
                <line x1="130" y1="20" x2="130" y2="240" />
                <line x1="185" y1="20" x2="185" y2="240" />
                <line x1="20" y1="75" x2="240" y2="75" />
                <line x1="20" y1="130" x2="240" y2="130" />
                <line x1="20" y1="185" x2="240" y2="185" />
              </g>
              <line
                x1="20"
                y1="240"
                x2="240"
                y2="20"
                stroke="#cbd5e1"
                stroke-dasharray="4"
              />
              <line x1="20" y1="240" x2="240" y2="240" stroke="#cbd5e1" />
              <line x1="20" y1="20" x2="20" y2="240" stroke="#cbd5e1" />
              <polyline
                :points="rocPoints(left.data.value)"
                fill="none"
                stroke="#2563eb"
                stroke-width="2"
              />
              <polyline
                v-if="rocPoints(right.data.value)"
                :points="rocPoints(right.data.value)"
                fill="none"
                stroke="#c2410c"
                stroke-width="2"
                stroke-dasharray="5 3"
              />
            </svg>
            <figcaption>
              ROC（对角虚线是随机猜测）<TipHint text="ROC 看模型区分「有缺陷」和「正常」两类提交的整体能力：横轴是误报率（正常提交被误判成有缺陷的比例），纵轴是召回率（真的缺陷提交被找出来的比例）。阈值从 0 滑到 1 得到整条曲线，对角虚线相当于随机猜。曲线越往左上角鼓越好；曲线下面积是 ROC-AUC，0.5 相当于随机猜，1 是完美区分。" />
            </figcaption>
          </figure>
          <figure v-if="prPoints(left.data.value)">
            <svg
              :width="curveSize"
              :height="curveSize"
              viewBox="0 0 260 260"
              role="img"
              aria-label="PR 曲线"
            >
              <g stroke="#e2e8f0" stroke-width="1">
                <line x1="75" y1="20" x2="75" y2="240" />
                <line x1="130" y1="20" x2="130" y2="240" />
                <line x1="185" y1="20" x2="185" y2="240" />
                <line x1="20" y1="75" x2="240" y2="75" />
                <line x1="20" y1="130" x2="240" y2="130" />
                <line x1="20" y1="185" x2="240" y2="185" />
              </g>
              <line x1="20" y1="240" x2="240" y2="240" stroke="#cbd5e1" />
              <line x1="20" y1="20" x2="20" y2="240" stroke="#cbd5e1" />
              <polyline
                :points="prPoints(left.data.value)"
                fill="none"
                stroke="#0f766e"
                stroke-width="2"
              />
              <polyline
                v-if="prPoints(right.data.value)"
                :points="prPoints(right.data.value)"
                fill="none"
                stroke="#c2410c"
                stroke-width="2"
                stroke-dasharray="5 3"
              />
            </svg>
            <figcaption>
              PR（横轴召回率，纵轴精确率）<TipHint text="PR 看报警准不准：横轴是召回率（真的缺陷提交被找出来的比例），纵轴是精确率（模型报警的提交里真是缺陷的占比）。同样滑动阈值得到整条曲线。缺陷提交只占少数时，PR 比 ROC 更贴近审查人员的实际体验；曲线下面积是 PR-AUC，随机水平约等于缺陷提交的占比（这份数据约两成），不是 0.5。" />
            </figcaption>
          </figure>
        </div>
        <p class="hint">
          左图 ROC（对角虚线是随机猜测），右图 PR。AUC =
          {{ fmt(aucOf(left.data.value, "auc_roc")) }}；PR-AUC =
          {{ fmt(aucOf(left.data.value, "auc_pr")) }}。
          <template v-if="right.data.value">
            模型 B 的曲线用橙色虚线叠在同一张图上；两条线完全重合说明两个模型给出的概率几乎一样（同参数、同种子、同数据时会这样）。
          </template>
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
        <legend>两模型结论一致性<TipHint text="一致率：两个模型把同一条提交分到同一风险档的比例。Cohen's κ 扣除了随机碰巧一致的可能：1 表示完全一致，0 相当于随机。默认的保守策略是「任一模型判高风险，就按高风险安排审查」，宁可多审也不漏。" /></legend>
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
    <LoadingBlock v-else-if="left.loading.value" text="正在读取…" />
  </section>
</template>
<style scoped>
.block {
  margin: 16px 0;
}
.hint {
  color: var(--muted);
  font-size: 12.5px;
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
  background: var(--surface-muted);
  border-radius: 3px;
  height: 12px;
}
.bar-fill {
  display: block;
  height: 12px;
  border-radius: 3px;
  background: var(--primary);
}
.bar-fill.negative {
  background: var(--warning);
}
.bar-value {
  width: 56px;
  font-size: 12px;
}
.tree {
  background: var(--surface-muted);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 10px 12px;
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.55;
  overflow: auto;
  max-height: 260px;
}
</style>
<style scoped>
.curves {
  display: flex;
  flex-wrap: wrap;
  gap: 20px;
}
.clean-options {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.clean-options span {
  display: inline-block;
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--surface-muted, #f1f5f9);
  border: 1px solid var(--border, #e2e8f0);
  color: var(--text-soft, #334155);
  font-size: 13px;
}
.curves figure {
  margin: 0;
  text-align: center;
}
.curves figcaption {
  color: var(--muted);
  font-size: 12.5px;
  margin-top: 6px;
}
</style>
