import { createRouter, createWebHistory } from 'vue-router'
import WeekView from '@/views/WeekView.vue'
import RegularView from '@/views/RegularView.vue'
import CTsView from '@/views/CTsView.vue'
import NoticesView from '@/views/NoticesView.vue'
import SettingsView from '@/views/SettingsView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'week', component: WeekView, meta: { tab: 'routine', subTab: 'week' } },
    { path: '/regular', name: 'regular', component: RegularView, meta: { tab: 'routine', subTab: 'regular' } },
    { path: '/cts', name: 'cts', component: CTsView, meta: { tab: 'cts' } },
    { path: '/notices', name: 'notices', component: NoticesView, meta: { tab: 'notices' } },
    { path: '/notices/:id(\\d+)', name: 'notice-detail', component: NoticesView, meta: { tab: 'notices' } },
    { path: '/settings', name: 'settings', component: SettingsView, meta: { tab: 'settings' } },
    // Temporary 5-minute CR login link landing page (redeems via POST, never GET)
    {
      path: '/cr/access/:token',
      name: 'cr-magic-login',
      component: () => import('@/views/cr/CrMagicLoginView.vue'),
      meta: { isCr: true },
    },
    // Lazy-loaded CR Panel chunk — downloaded only when navigating to /cr
    {
      path: '/cr',
      component: () => import('@/views/cr/CrLayout.vue'),
      meta: { isCr: true },
      children: [
        { path: '', redirect: '/cr/routine' },
        { path: 'routine', name: 'cr-routine', component: () => import('@/views/cr/CrRoutineView.vue') },
        { path: 'changes', name: 'cr-changes', component: () => import('@/views/cr/CrChangesView.vue') },
        { path: 'cts', name: 'cr-cts', component: () => import('@/views/cr/CrCtsView.vue') },
        { path: 'notices', name: 'cr-notices', component: () => import('@/views/cr/CrNoticesView.vue') },
        { path: 'courses', name: 'cr-courses', component: () => import('@/views/cr/CrCoursesView.vue') },
        { path: 'free-slots', name: 'cr-free-slots', component: () => import('@/views/cr/CrFreeSlotsView.vue') },
        { path: 'activity', name: 'cr-activity', component: () => import('@/views/cr/CrActivityView.vue') },
        { path: 'admin', name: 'cr-admin', component: () => import('@/views/cr/CrAdminView.vue') },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior() {
    return { top: 0 }
  },
})

export default router
