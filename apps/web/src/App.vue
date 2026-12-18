<script setup>
import { watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { client } from "./api";
const route = useRoute();
const router = useRouter();
// 侧栏图标用内联 SVG（不引图标库）；路径是 24×24 网格的描边线条。
const navGroups = [
  {
    title: "工作区",
    items: [
      {
        to: "/repositories",
        label: "仓库目录",
        icon: ["M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"],
      },
      {
        to: "/datasets",
        label: "数据集",
        icon: [
          "M4 5c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3z",
          "M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5",
          "M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
        ],
      },
      {
        to: "/models",
        label: "模型研究",
        icon: [
          "M8 6h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z",
          "M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4",
        ],
      },
    ],
  },
  {
    title: "模型与应用",
    items: [
      {
        to: "/predict",
        label: "模型预测",
        icon: ["M22 12h-4l-3 9L9 3l-3 9H2"],
      },
      {
        to: "/evaluate",
        label: "模型评估",
        icon: ["M3 3v18h18", "M7 16v-4", "M12 16V8", "M17 16V5"],
      },
      {
        to: "/review",
        label: "合入前评审",
        icon: [
          "M12 3l7 3v6c0 4-3 7-7 9-4-2-7-5-7-9V6z",
          "M9 12l2 2 4-4",
        ],
      },
      {
        to: "/risk",
        label: "风险队列",
        icon: ["M12 4l9 16H3z", "M12 10v4", "M12 17h.01"],
      },
    ],
  },
  {
    title: "运行",
    items: [
      {
        to: "/tasks",
        label: "任务中心",
        icon: ["M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z", "M12 7v5l3 2"],
      },
    ],
  },
];
watch(
  () => client.state.user,
  (user) => {
    if (!user && route.meta.auth)
      router.replace({ path: "/login", query: { next: route.fullPath } });
  },
);
async function logout() {
  try {
    await client.logout();
  } catch {
    /* Login page explains uncertain revocation. */
  }
}
</script>
<template>
  <div :class="['app-shell', { 'is-guest': !client.state.user }]">
    <aside v-if="client.state.user" class="sidebar">
      <RouterLink class="brand" to="/tasks">
        <span class="brand-mark">DG</span>
        <span class="brand-text">
          <strong>DefectGuard</strong>
          <small>即时软件缺陷预测</small>
        </span>
      </RouterLink>
      <nav aria-label="主要导航">
        <template v-for="group in navGroups" :key="group.title">
          <p class="nav-group">{{ group.title }}</p>
          <RouterLink v-for="item in group.items" :key="item.to" :to="item.to">
            <svg
              class="nav-icon"
              viewBox="0 0 24 24"
              aria-hidden="true"
              focusable="false"
            >
              <path v-for="(d, index) in item.icon" :key="index" :d="d" />
            </svg>
            {{ item.label }}
          </RouterLink>
        </template>
      </nav>
      <p class="sidebar-foot">开发环境</p>
    </aside>
    <div class="app-main">
      <header class="topbar">
        <RouterLink v-if="!client.state.user" class="brand" to="/tasks">
          <span class="brand-mark">DG</span>
          <span class="brand-text">
            <strong>DefectGuard</strong>
            <small>即时软件缺陷预测</small>
          </span>
        </RouterLink>
        <span v-else class="topbar-title">即时软件缺陷预测平台</span>
        <div v-if="client.state.user" class="account">
          <span class="user-chip"
            >{{ client.state.user.username }} · {{ client.state.user.role }}</span
          >
          <button :disabled="client.state.busy" @click="logout">退出登录</button>
        </div>
      </header>
      <main>
        <RouterView :key="client.state.user?.id || 'anonymous'" />
      </main>
      <footer>DefectGuard · 开发环境 · 任务时间按本地时区显示</footer>
    </div>
  </div>
</template>
