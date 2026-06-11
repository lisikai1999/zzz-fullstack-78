<template>
  <div class="resource-dashboard">
    <div v-for="node in cluster.nodes" :key="node.id" class="node-card">
      <div class="node-header">
        <span class="node-name">{{ node.name }}</span>
        <span class="node-status" :class="node.status">{{ node.status }}</span>
      </div>
      <div class="bar-group">
        <div class="bar-label">CPU {{ node.cpu_allocated }}m / {{ node.cpu_capacity }}m</div>
        <div class="bar">
          <div class="bar-fill cpu" :style="{ width: pct(node.cpu_allocated, node.cpu_capacity) }"></div>
        </div>
      </div>
      <div class="bar-group">
        <div class="bar-label">Mem {{ node.memory_allocated }}MB / {{ node.memory_capacity }}MB</div>
        <div class="bar">
          <div class="bar-fill mem" :style="{ width: pct(node.memory_allocated, node.memory_capacity) }"></div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useClusterStore } from '../stores/cluster'

const cluster = useClusterStore()

function pct(used: number, total: number) {
  if (total === 0) return '0%'
  return Math.min(100, (used / total) * 100).toFixed(1) + '%'
}
</script>

<style scoped>
.resource-dashboard { padding: 12px 16px; border-top: 1px solid #2d3748; display: flex; gap: 12px; overflow-x: auto; }
.node-card { background: #1a2332; border-radius: 8px; padding: 12px; min-width: 220px; }
.node-header { display: flex; justify-content: space-between; margin-bottom: 8px; }
.node-name { font-weight: 600; font-size: 13px; }
.node-status { font-size: 11px; padding: 2px 6px; border-radius: 3px; }
.node-status.Ready { background: #1b5e20; color: #a5d6a7; }
.node-status.NotReady { background: #b71c1c; color: #ef9a9a; }
.bar-group { margin-bottom: 6px; }
.bar-label { font-size: 11px; color: #78909c; margin-bottom: 2px; }
.bar { height: 8px; background: #263238; border-radius: 4px; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 4px; transition: width 0.3s; }
.bar-fill.cpu { background: linear-gradient(90deg, #4fc3f7, #0288d1); }
.bar-fill.mem { background: linear-gradient(90deg, #81c784, #388e3c); }
</style>
