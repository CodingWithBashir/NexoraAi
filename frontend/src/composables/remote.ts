import { ref, watch, type Ref } from 'vue'
import { api } from '@/api/client'
import { useBackend } from '@/stores/backend'

/**
 * Data that comes from the backend when it is reachable, and from the bundled demo data otherwise.
 * `live` tells the view which one it is showing (so demo content can be labelled as such).
 */
export function useRemote<T>(path: string | (() => string), fallback: T, map?: (raw: any) => T) {
  const backend = useBackend()
  const data = ref(structuredClone(fallback)) as Ref<T>
  const live = ref(false)
  const loading = ref(false)
  const error = ref('')

  async function reload() {
    if (!backend.online) return
    loading.value = true
    try {
      const raw = await api.get<any>(typeof path === 'function' ? path() : path)
      data.value = map ? map(raw) : raw
      live.value = true
      error.value = ''
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e)
    } finally {
      loading.value = false
    }
  }
  watch(() => backend.online, reload, { immediate: true })
  return { data, live, loading, error, reload }
}
