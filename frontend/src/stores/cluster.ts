import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '../api/client'

export const useClusterStore = defineStore('cluster', () => {
  const nodes = ref<any[]>([])
  const pods = ref<any[]>([])
  const services = ref<any[]>([])
  const replicaSets = ref<any[]>([])
  const hpas = ref<any[]>([])
  const clusterStatus = ref<any>({})

  async function refresh() {
    const [n, p, s, rs, h, st] = await Promise.all([
      api.get('/nodes'),
      api.get('/pods'),
      api.get('/services'),
      api.get('/replicasets'),
      api.get('/hpa'),
      api.get('/cluster/status'),
    ])
    nodes.value = n.data
    pods.value = p.data
    services.value = s.data
    replicaSets.value = rs.data
    hpas.value = h.data
    clusterStatus.value = st.data
  }

  return { nodes, pods, services, replicaSets, hpas, clusterStatus, refresh }
})
