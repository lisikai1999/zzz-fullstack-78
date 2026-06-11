<template>
  <div class="scheduler-panel">
    <h3>Scheduling Decisions</h3>
    <div v-if="!scheduler.latest" class="empty">No scheduling decisions yet</div>
    <div v-else class="decision">
      <div class="decision-header">
        <span class="outcome" :class="scheduler.latest.outcome">{{ scheduler.latest.outcome }}</span>
        <span class="time">{{ formatTime(scheduler.latest.timestamp) }}</span>
      </div>
      <div class="pod-info">Pod: {{ scheduler.latest.pod_id.slice(0, 8) }}</div>

      <div class="section">
        <h4>Filters</h4>
        <div v-for="(fr, i) in groupedFilters" :key="i" class="filter-step">
          <div class="filter-name">{{ fr.filter }}</div>
          <div class="filter-results">
            <span v-for="r in fr.results" :key="r.node_id"
              class="node-chip" :class="{ passed: r.passed, failed: !r.passed }"
              :title="r.reason || 'Passed'">
              {{ r.node_name?.slice(0, 10) }}
            </span>
          </div>
        </div>
      </div>

      <div class="section" v-if="scheduler.latest.score_results.length">
        <h4>Scores</h4>
        <div v-for="sr in scheduler.latest.score_results" :key="sr.node_id" class="score-row">
          <span class="score-node">{{ sr.node_name }}</span>
          <div class="score-bar-wrap">
            <div class="score-bar" :style="{ width: scoreWidth(sr.total_score) }"></div>
          </div>
          <span class="score-val">{{ sr.total_score }}</span>
        </div>
      </div>

      <div v-if="scheduler.latest.selected_node_id" class="selected">
        Selected: {{ getNodeName(scheduler.latest.selected_node_id) }}
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useSchedulerStore } from '../stores/scheduler'
import { useClusterStore } from '../stores/cluster'

const scheduler = useSchedulerStore()
const cluster = useClusterStore()

const groupedFilters = computed(() => {
  if (!scheduler.latest) return []
  const groups: Record<string, { filter: string; results: any[] }> = {}
  for (const r of scheduler.latest.filter_results) {
    if (!groups[r.filter]) groups[r.filter] = { filter: r.filter, results: [] }
    groups[r.filter].results.push(r)
  }
  return Object.values(groups)
})

function scoreWidth(score: number) {
  const max = Math.max(...(scheduler.latest?.score_results?.map((s: any) => Math.abs(s.total_score)) || [1]))
  return Math.max(5, (Math.abs(score) / max) * 100) + '%'
}

function getNodeName(id: string) {
  return cluster.nodes.find((n: any) => n.id === id)?.name || id.slice(0, 8)
}

function formatTime(ts: string) {
  return new Date(ts).toLocaleTimeString()
}
</script>

<style scoped>
.scheduler-panel { background: #1a2332; border-radius: 8px; padding: 16px; }
h3 { color: #4fc3f7; font-size: 14px; margin-bottom: 12px; }
h4 { color: #90caf9; font-size: 12px; margin-bottom: 6px; }
.empty { color: #546e7a; font-size: 13px; }
.decision-header { display: flex; justify-content: space-between; margin-bottom: 8px; }
.outcome { font-size: 12px; font-weight: 600; padding: 2px 8px; border-radius: 3px; }
.outcome.Bound { background: #1b5e20; color: #a5d6a7; }
.outcome.FailedScheduling { background: #b71c1c; color: #ef9a9a; }
.time { font-size: 11px; color: #546e7a; }
.pod-info { font-size: 12px; color: #78909c; margin-bottom: 12px; }
.section { margin-bottom: 12px; }
.filter-step { margin-bottom: 6px; }
.filter-name { font-size: 11px; color: #b0bec5; margin-bottom: 2px; }
.filter-results { display: flex; gap: 4px; flex-wrap: wrap; }
.node-chip { font-size: 10px; padding: 2px 6px; border-radius: 3px; }
.node-chip.passed { background: #1b5e20; color: #a5d6a7; }
.node-chip.failed { background: #b71c1c; color: #ef9a9a; }
.score-row { display: flex; align-items: center; gap: 8px; margin-bottom: 4px; }
.score-node { font-size: 11px; min-width: 60px; }
.score-bar-wrap { flex: 1; height: 8px; background: #263238; border-radius: 4px; overflow: hidden; }
.score-bar { height: 100%; background: linear-gradient(90deg, #4fc3f7, #0288d1); border-radius: 4px; }
.score-val { font-size: 11px; color: #4fc3f7; min-width: 36px; text-align: right; }
.selected { margin-top: 8px; font-size: 12px; color: #a5d6a7; font-weight: 600; }
</style>
