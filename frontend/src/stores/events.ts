import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '../api/client'

export const useEventsStore = defineStore('events', () => {
  const events = ref<any[]>([])

  function addEvent(event: any) {
    events.value.unshift(event)
    if (events.value.length > 200) {
      events.value.pop()
    }
  }

  async function fetchEvents() {
    const res = await api.get('/events', { params: { limit: 100 } })
    events.value = res.data
  }

  return { events, addEvent, fetchEvents }
})
