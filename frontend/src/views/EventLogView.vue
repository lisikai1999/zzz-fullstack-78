<template>
  <div class="event-log">
    <h2>Event Log</h2>
    <div class="filters">
      <select v-model="filterType">
        <option value="">All Types</option>
        <option value="SchedulingDecision">Scheduling</option>
        <option value="HealthCheck">Health Check</option>
        <option value="Scaling">Scaling</option>
        <option value="PodLifecycle">Pod Lifecycle</option>
      </select>
    </div>
    <table>
      <thead>
        <tr>
          <th>Time</th>
          <th>Type</th>
          <th>Reason</th>
          <th>Object</th>
          <th>Message</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="ev in filtered" :key="ev.id">
          <td class="time">{{ formatTime(ev.timestamp) }}</td>
          <td><span class="badge" :class="ev.type">{{ ev.type }}</span></td>
          <td>{{ ev.reason }}</td>
          <td>{{ ev.object_kind }} {{ ev.object_id?.slice(0, 8) }}</td>
          <td>{{ ev.message }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useEventsStore } from '../stores/events'

const eventsStore = useEventsStore()
const filterType = ref('')

onMounted(() => eventsStore.fetchEvents())

const filtered = computed(() => {
  if (!filterType.value) return eventsStore.events
  return eventsStore.events.filter((e: any) => e.type === filterType.value)
})

function formatTime(ts: string) {
  return new Date(ts).toLocaleTimeString()
}
</script>

<style scoped>
.event-log { padding: 24px; }
h2 { margin-bottom: 16px; color: #4fc3f7; }
.filters { margin-bottom: 12px; }
select { background: #1a2332; color: #e1e8ed; border: 1px solid #2d3748; padding: 6px 12px; border-radius: 4px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th { text-align: left; padding: 8px; border-bottom: 1px solid #2d3748; color: #90caf9; }
td { padding: 8px; border-bottom: 1px solid #1a2332; }
.time { color: #78909c; font-family: monospace; }
.badge { padding: 2px 8px; border-radius: 3px; font-size: 11px; }
.badge.SchedulingDecision { background: #1b5e20; color: #a5d6a7; }
.badge.HealthCheck { background: #e65100; color: #ffcc80; }
.badge.Scaling { background: #4a148c; color: #ce93d8; }
</style>
