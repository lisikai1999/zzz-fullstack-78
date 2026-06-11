<template>
  <div class="topology-container">
    <div ref="cyRef" class="cy-graph"></div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { useClusterStore } from '../stores/cluster'
import cytoscape from 'cytoscape'
import fcose from 'cytoscape-fcose'

cytoscape.use(fcose)

const cluster = useClusterStore()
const cyRef = ref<HTMLElement>()
let cy: any = null

const phaseColors: Record<string, string> = {
  Running: '#4caf50',
  Pending: '#ff9800',
  Scheduled: '#2196f3',
  Failed: '#f44336',
  Terminating: '#9e9e9e',
}

function buildElements() {
  const elements: any[] = []

  for (const node of cluster.nodes) {
    elements.push({
      data: { id: `node-${node.id}`, label: node.name, type: 'node' },
      classes: 'cluster-node',
    })
  }

  for (const pod of cluster.pods) {
    if (pod.phase === 'Terminating') continue
    const parent = pod.node_id ? `node-${pod.node_id}` : undefined
    elements.push({
      data: {
        id: `pod-${pod.id}`,
        label: pod.name.length > 16 ? pod.name.slice(0, 14) + '..' : pod.name,
        parent,
        type: 'pod',
        phase: pod.phase,
      },
      classes: 'pod',
    })
  }

  for (const svc of cluster.services) {
    elements.push({
      data: { id: `svc-${svc.id}`, label: svc.name, type: 'service' },
      classes: 'service',
    })
    for (const ep of svc.endpoints) {
      elements.push({
        data: { source: `svc-${svc.id}`, target: `pod-${ep.pod_id}` },
        classes: 'svc-edge',
      })
    }
  }

  return elements
}

function initCy() {
  if (!cyRef.value) return
  cy = cytoscape({
    container: cyRef.value,
    elements: buildElements(),
    style: [
      {
        selector: '.cluster-node',
        style: {
          shape: 'round-rectangle',
          'background-color': '#1a2332',
          'border-color': '#4fc3f7',
          'border-width': 2,
          label: 'data(label)',
          color: '#4fc3f7',
          'font-size': '12px',
          'text-valign': 'top',
          'text-margin-y': -8,
          'padding': '24px',
        },
      },
      {
        selector: '.pod',
        style: {
          shape: 'ellipse',
          width: 30,
          height: 30,
          'background-color': (ele: any) => phaseColors[ele.data('phase')] || '#9e9e9e',
          label: 'data(label)',
          color: '#e1e8ed',
          'font-size': '9px',
          'text-valign': 'bottom',
          'text-margin-y': 4,
        },
      },
      {
        selector: '.service',
        style: {
          shape: 'diamond',
          width: 36,
          height: 36,
          'background-color': '#7c4dff',
          label: 'data(label)',
          color: '#ce93d8',
          'font-size': '11px',
          'text-valign': 'bottom',
          'text-margin-y': 4,
        },
      },
      {
        selector: '.svc-edge',
        style: {
          'line-color': '#7c4dff',
          'target-arrow-color': '#7c4dff',
          'target-arrow-shape': 'triangle',
          'curve-style': 'bezier',
          width: 1.5,
          opacity: 0.7,
        },
      },
    ],
    layout: { name: 'fcose', animate: false, randomize: true, nodeDimensionsIncludeLabels: true },
  })
}

function updateGraph() {
  if (!cy) return
  cy.elements().remove()
  cy.add(buildElements())
  cy.layout({ name: 'fcose', animate: true, animationDuration: 300, randomize: false, nodeDimensionsIncludeLabels: true }).run()
}

onMounted(() => {
  initCy()
})

watch(() => [cluster.nodes, cluster.pods, cluster.services], updateGraph, { deep: true })
</script>

<style scoped>
.topology-container { flex: 1; min-height: 400px; }
.cy-graph { width: 100%; height: 100%; background: #0f1419; }
</style>
