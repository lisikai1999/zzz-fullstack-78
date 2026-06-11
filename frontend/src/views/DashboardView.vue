<template>
  <div class="dashboard">
    <div class="main-area">
      <ClusterTopology />
      <ResourceDashboard />
    </div>
    <div class="side-panel">
      <SchedulerPanel />
      <HPATimeline />
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useClusterStore } from '../stores/cluster'
import { useSchedulerStore } from '../stores/scheduler'
import { useEventsStore } from '../stores/events'
import { connectWS } from '../api/ws'
import ClusterTopology from '../components/ClusterTopology.vue'
import ResourceDashboard from '../components/ResourceDashboard.vue'
import SchedulerPanel from '../components/SchedulerPanel.vue'
import HPATimeline from '../components/HPATimeline.vue'

const cluster = useClusterStore()
const scheduler = useSchedulerStore()
const events = useEventsStore()

onMounted(async () => {
  await cluster.refresh()
  await scheduler.fetchLatest()
  await events.fetchEvents()
  connectWS()
})
</script>

<style scoped>
.dashboard { display: grid; grid-template-columns: 1fr 380px; height: calc(100vh - 49px); }
.main-area { display: flex; flex-direction: column; overflow: hidden; }
.side-panel { border-left: 1px solid #2d3748; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 16px; }
</style>
