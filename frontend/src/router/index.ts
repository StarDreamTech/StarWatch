import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { taskListPath, TASK_TYPE_LABEL } from '@/lib/constants'
import type { ModuleId } from '@/lib/navigation'
import type { TaskType } from '@/types/api'

declare module 'vue-router' {
  interface RouteMeta {
    title: string
    description: string
    module: ModuleId
    crumbs: string[]
    taskType?: TaskType
    fullscreen?: boolean
    publicView?: boolean
  }
}

function detailRoute(taskType: TaskType, module: ModuleId): RouteRecordRaw {
  return {
    path: taskListPath(taskType) + '/:id',
    name: module + '-detail',
    component: () => import('@/views/TaskDetailView.vue'),
    meta: {
      title: '任务详情',
      description: '查看任务状态、数值趋势和采集记录。',
      module,
      crumbs: [TASK_TYPE_LABEL[taskType], '任务详情'],
      taskType,
    },
  }
}

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/public/:id?',
      name: 'public-monitor',
      component: () => import('@/views/PublicTasksView.vue'),
      meta: {
        title: '公开监控',
        description: '浏览已公开的任务与数据趋势',
        module: 'pages',
        crumbs: ['公开监控'],
        publicView: true,
      },
    },
    {
      path: '/welcome',
      name: 'welcome',
      component: () => import('@/views/LandingView.vue'),
      meta: {
        title: '原理与方案',
        description: '星哨轨道级定时监控、架构原理与定价方案。',
        module: 'welcome',
        crumbs: ['原理与方案'],
      },
    },
    {
      path: '/debug',
      name: 'debug',
      component: () => import('@/views/DebugView.vue'),
      meta: {
        title: '请求调试台',
        description: '多请求库试跑与代码导出',
        module: 'debug',
        crumbs: ['请求调试台'],
      },
    },
    {
      path: '/',
      name: 'overview',
      component: () => import('@/views/OverviewView.vue'),
      meta: {
        title: '总览',
        description: '今天的任务、运行和需要处理的异常。',
        module: 'overview',
        crumbs: ['总览'],
      },
    },
    {
      path: '/pages',
      name: 'pages',
      component: () => import('@/views/TaskListView.vue'),
      meta: {
        title: '内容监控',
        description: '监控网页、JSON 和文本的内容变化。',
        module: 'pages',
        crumbs: ['内容监控'],
        taskType: 'page_change',
      },
    },
    {
      path: '/pages/new',
      name: 'pages-new',
      component: () => import('@/views/TaskFormView.vue'),
      meta: {
        title: '新建内容监控',
        description: '配置请求、内容类型、提取转换和版本对比。',
        module: 'pages',
        crumbs: ['内容监控', '新建'],
        taskType: 'page_change',
      },
    },
    {
      path: '/pages/templates',
      name: 'pages-templates',
      component: () => import('@/views/TemplatesView.vue'),
      meta: {
        title: '监控模板',
        description: '选择模板，填入参数，试跑后即可设置采集计划。',
        module: 'pages',
        crumbs: ['内容监控', '监控模板'],
      },
    },
    detailRoute('page_change', 'pages'),
    {
      path: '/pages/:id/edit',
      name: 'pages-edit',
      component: () => import('@/views/TaskFormView.vue'),
      meta: {
        title: '编辑内容监控',
        description: '修改调度、请求和提取规则。',
        module: 'pages',
        crumbs: ['内容监控', '编辑'],
        taskType: 'page_change',
      },
    },
    {
      path: '/checks',
      name: 'checks',
      component: () => import('@/views/TaskListView.vue'),
      meta: {
        title: '接口探活',
        description: '检查状态码、耗时、正文和响应头。',
        module: 'checks',
        crumbs: ['接口探活'],
        taskType: 'api_check',
      },
    },
    {
      path: '/checks/new',
      name: 'checks-new',
      component: () => import('@/views/TaskFormView.vue'),
      meta: {
        title: '新建接口探活',
        description: '为接口写下期望的状态、耗时或正文。',
        module: 'checks',
        crumbs: ['接口探活', '新建'],
        taskType: 'api_check',
      },
    },
    detailRoute('api_check', 'checks'),
    {
      path: '/checks/:id/edit',
      name: 'checks-edit',
      component: () => import('@/views/TaskFormView.vue'),
      meta: {
        title: '编辑接口探活',
        description: '修改探活请求和断言。',
        module: 'checks',
        crumbs: ['接口探活', '编辑'],
        taskType: 'api_check',
      },
    },
    {
      path: '/load',
      name: 'load',
      component: () => import('@/views/TaskListView.vue'),
      meta: {
        title: '压力测试',
        description: '按并发和速率发送一批请求，并保留延迟汇总。',
        module: 'load',
        crumbs: ['压力测试'],
        taskType: 'load_test',
      },
    },
    {
      path: '/load/new',
      name: 'load-new',
      component: () => import('@/views/TaskFormView.vue'),
      meta: {
        title: '新建压力测试',
        description: '保存启用中的压测前会再次确认。',
        module: 'load',
        crumbs: ['压力测试', '新建'],
        taskType: 'load_test',
      },
    },
    detailRoute('load_test', 'load'),
    {
      path: '/load/:id/edit',
      name: 'load-edit',
      component: () => import('@/views/TaskFormView.vue'),
      meta: {
        title: '编辑压力测试',
        description: '调整并发、QPS 和停止条件。',
        module: 'load',
        crumbs: ['压力测试', '编辑'],
        taskType: 'load_test',
      },
    },
    {
      path: '/alerts',
      name: 'alerts',
      component: () => import('@/views/AlertsView.vue'),
      meta: {
        title: '告警通知',
        description: '变化、失败和拦截都会留在这里，外部通道另记投递结果。',
        module: 'alerts',
        crumbs: ['告警通知'],
      },
    },
    {
      path: '/plugins',
      name: 'plugins',
      component: () => import('@/views/PluginsView.vue'),
      meta: {
        title: '插件与代理',
        description: '请求器、代理、提取器和通知都从注册表读取。',
        module: 'plugins',
        crumbs: ['插件与代理'],
      },
    },
    {
      path: '/runs',
      name: 'runs',
      component: () => import('@/views/RunListView.vue'),
      meta: {
        title: '运行记录',
        description: '按任务、结果和日期筛选。可勾选日志并确认删除，数值曲线不受影响。',
        module: 'runs',
        crumbs: ['运行记录'],
      },
    },
    {
      path: '/runs/:id',
      name: 'run-detail',
      component: () => import('@/views/RunDetailView.vue'),
      meta: {
        title: '运行详情',
        description: '查看差异、响应和压测汇总。',
        module: 'runs',
        crumbs: ['运行记录', '详情'],
      },
    },
    {
      path: '/admin',
      name: 'admin',
      component: () => import('@/views/AdminView.vue'),
      meta: {
        title: '管理后台',
        description: '查看星梦用户列表、任务分布与运行记录。',
        module: 'admin',
        crumbs: ['管理后台'],
      },
    },
    {
      path: '/settings',
      name: 'settings',
      component: () => import('@/views/SettingsView.vue'),
      meta: {
        title: '设置',
        description: '外观保存在这台浏览器里，服务配置来自环境变量。',
        module: 'settings',
        crumbs: ['设置'],
      },
    },
  ],
})

router.afterEach((to) => {
  document.title = `${to.meta.title} · 星哨`
})

export default router
