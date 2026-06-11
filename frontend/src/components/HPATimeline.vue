<template>
  <div class="hpa-timeline">
    <h3>HPA Events</h3>
    <div v-if="scalingEvents.length === 0" class="empty">No scaling events yet</div>
    <div v-else class="timeline">
      <div v-for="ev in scalingEvents" :key="ev.id" class="event-item">
        <div class="event-dot" :class="ev.reason"></div>
        <div class="event-content">
          <div class="event-msg">{{ ev.message }}</div>
          <div class="event-time">{{ formatTime(ev.timestamp) }}</div>
          <div v-if="ev.details" class="event-detail">
            {{ ev.details.from_replicas }} → {{ ev.details.to_replicas }} replicas
            (CPU: {{ ev.details.current_utilization }}% / target: {{ ev.details.target_utilization }}%)
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useEventsStore } from '../stores/events'

const eventsStore = useEventsStore()

const scalingEvents = computed(() =>
  eventsStore.events.filter((e: any) => e.type === 'Scaling').slice(0, 20)
)

function formatTime(ts: string) {
  return new Date(ts).toLocaleTimeString()
}
</script>

<style scoped>
.hpa-timeline { background: #1a2332; border-radius: 8px; padding: 16px; }
h3 { color: #4fc3f7; font-size: 14px; margin-bottom: 12px; }
.empty { color: #546e7a; font-size: 13px; }
.timeline { display: flex; flex-direction: column; gap: 12px; }
.event-item { display: flex; gap: 10px; }
.event-dot { width: 10px; height: 10px; border-radius: 50%; margin-top: 4px; flex-shrink: 0; }
.event-dot.ScaledUp { background: #4caf50; }
.event-dot.ScaledDown { background: #ff9800; }
.event-content { flex: 1; }
.event-msg { font-size: 12px; color: #e1e8ed; }
.event-time { font-size: 10px; color: #546e7a; margin-top: 2px; }
.event-detail { font-size: 11px; color: #78909c; margin-top: 2px; }
</style>
