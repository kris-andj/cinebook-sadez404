<script setup>
import { ref, onMounted } from 'vue'
import { api } from '../api'

const reservations = ref([])
const screenings = ref([])
const error = ref('')

async function load() {
  try {
    reservations.value = await api('/reservations/me')
    screenings.value = await api('/screenings')
  } catch (e) {
    error.value = e.message
  }
}

onMounted(load)

// podatki o terminu (ime filma, cas) za rezervacijo
function screeningOf(r) {
  return screenings.value.find(s => s.id === r.screening_id)
}

async function pay(id) {
  try {
    await api('/reservations/' + id + '/pay', 'POST')
  } catch (e) {
    error.value = e.message
  }
  load()
}

async function cancel(id) {
  await api('/reservations/' + id, 'DELETE')
  load()
}
</script>

<template>
  <h1>Moje vstopnice</h1>
  <p v-if="reservations.length === 0" class="gray">
    Nimaš še nobene rezervacije. <router-link to="/" style="color: var(--bordo)">Poglej spored →</router-link>
  </p>

  <div class="ticket" v-for="r in reservations" :key="r.id">
    <div class="left">
      <span :class="r.status === 'paid' ? 'status paid' : 'status pending'">
        {{ r.status === 'paid' ? 'Plačano' : 'Čaka na plačilo' }}
      </span>
      <h2>{{ screeningOf(r)?.movie_title || 'Termin ' + r.screening_id }}</h2>
      <p class="gray" v-if="screeningOf(r)">
        {{ new Date(screeningOf(r).starts_at).toLocaleString('sl-SI') }}
      </p>
      <p>{{ r.seat_ids.length }} sedež(ev) · <b>{{ Number(r.total_price).toFixed(2) }} €</b></p>
    </div>
    <div class="right">
      <small class="gray">#{{ r.id }}</small>
      <button v-if="r.status === 'pending'" @click="pay(r.id)">Plačaj</button>
      <button class="btn-outline" @click="cancel(r.id)">Prekliči</button>
    </div>
  </div>
</template>

<style scoped>
/* rezervacija izgleda kot vstopnica */
.ticket {
  display: flex;
  background: var(--card);
  border: 1px solid var(--border);
  border-left: 6px solid var(--bordo);
  border-radius: 12px;
  margin-bottom: 16px;
}
.left { flex: 1; padding: 20px; }
.left h2 { margin: 10px 0 4px; }
.left p { margin: 4px 0; }
.right {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 8px;
  padding: 20px;
  border-left: 2px dashed var(--border);
  min-width: 120px;
}
.status { font-size: 12px; padding: 3px 10px; border-radius: 20px; }
.paid { background: var(--green); }
.pending { background: #c9971c; color: black; }
</style>
