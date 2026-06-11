import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '../api/client'

export const useSchedulerStore = defineStore('scheduler', () => {
  const decisions = ref<any[]>([])
  const latest = ref<any>(null)

  async function fetchLatest() {
    const res = await api.get('/scheduling-decisions', { params: { limit: 10 } })
    decisions.value = res.data
    if (res.data.length > 0) {
      latest.value = res.data[0]
    }
  }

  return { decisions, latest, fetchLatest }
})
