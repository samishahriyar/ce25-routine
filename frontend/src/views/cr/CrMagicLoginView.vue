<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { AlertCircle, ArrowLeft, Loader2 } from 'lucide-vue-next'
import { apiFetch } from '@/api/client'
import type { UserInfo } from '@/types'
import { appState, loadAuthMe, showToast } from '@/stores/app'

const route = useRoute()
const router = useRouter()

const status = ref<'verifying' | 'error'>('verifying')
const errorMessage = ref('')

onMounted(async () => {
  const token = String(route.params.token || '').trim()
  if (!token) {
    status.value = 'error'
    errorMessage.value = 'This login link is missing its token.'
    return
  }

  try {
    // Ensure a fresh CSRF cookie before redeeming via POST (safe if already signed into another account)
    await loadAuthMe()
    const res = await apiFetch<{
      authenticated: boolean
      user: UserInfo
      allow_credential_reset: boolean
    }>('/auth/magic-login/', {
      method: 'POST',
      body: { token },
    })

    appState.user = res.data?.user || null
    appState.allowCredentialReset = Boolean(res.data?.allow_credential_reset)
    appState.authLoaded = true

    showToast(
      `Signed in as ${appState.user?.username || 'CR'}. You can update your username and password now.`,
      'success',
      6000
    )
    await router.replace('/cr/routine')
  } catch (err: any) {
    status.value = 'error'
    errorMessage.value = err?.message || 'Could not sign in with this temporary link.'
  }
})
</script>

<template>
  <section class="magic-shell">
    <div class="sheet-card magic-card">
      <span class="tb-kicker">TEMPORARY CR ACCESS</span>
      <template v-if="status === 'verifying'">
        <div class="row-wrap" style="margin-top: 8px; gap: 10px">
          <Loader2 :size="20" class="spin" />
          <h1 style="margin: 0; font-size: 18px">Signing you in...</h1>
        </div>
        <p class="muted" style="margin: 10px 0 0; font-size: 13.5px">
          Verifying your temporary access link.
        </p>
      </template>

      <template v-else>
        <div class="row-wrap" style="margin-top: 8px; gap: 8px; color: var(--cancelled)">
          <AlertCircle :size="20" />
          <h1 style="margin: 0; font-size: 18px">Link unavailable</h1>
        </div>
        <p style="margin: 10px 0 14px; font-size: 14px">{{ errorMessage }}</p>
        <div class="row-wrap">
          <RouterLink to="/cr" class="sheet-btn sheet-btn-primary">CR Panel Login</RouterLink>
          <RouterLink to="/" class="sheet-btn">
            <ArrowLeft :size="15" /> Student View
          </RouterLink>
        </div>
      </template>
    </div>
  </section>
</template>

<style scoped>
.magic-shell {
  padding: 28px 0;
}

.magic-card {
  max-width: 460px;
  margin: 0 auto;
}

.tb-kicker {
  display: block;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  color: var(--accent);
}

.spin {
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}
</style>
