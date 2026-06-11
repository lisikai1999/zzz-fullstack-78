import { useClusterStore } from '../stores/cluster'
import { useEventsStore } from '../stores/events'
import { useSchedulerStore } from '../stores/scheduler'

let ws: WebSocket | null = null

export function connectWS() {
  const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
  ws = new WebSocket(`${protocol}//${location.host}/api/v1/ws`)

  ws.onmessage = (event) => {
    const data = JSON.parse(event.data)
    const eventsStore = useEventsStore()
    eventsStore.addEvent(data)

    const clusterStore = useClusterStore()
    clusterStore.refresh()

    if (data.type === 'SchedulingDecision') {
      const schedulerStore = useSchedulerStore()
      schedulerStore.fetchLatest()
    }
  }

  ws.onclose = () => {
    setTimeout(connectWS, 3000)
  }
}
