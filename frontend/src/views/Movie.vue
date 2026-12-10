<script setup>
import { ref, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { api } from '../api'

const route = useRoute()
const movie = ref(null)
const screenings = ref([])

onMounted(async () => {
  movie.value = await api('/movies/' + route.params.id)
  screenings.value = await api('/movies/' + route.params.id + '/screenings')
})

function day(date) {
  return new Date(date).toLocaleDateString('sl-SI', { weekday: 'long', day: 'numeric', month: 'numeric' })
}

function time(date) {
  return new Date(date).toLocaleTimeString('sl-SI', { hour: '2-digit', minute: '2-digit' })
}

// enake barve kot na seznamu filmov
const colors = ['#8b1e2f', '#2c5f8a', '#2e7d4f', '#6b3fa0', '#a0522d']
function posterColor(id) {
  return colors[id % colors.length]
}
</script>

<template>
  <div v-if="movie">
    <router-link to="/" class="back gray">← Nazaj na spored</router-link>

    <div class="banner" :style="{ background: `linear-gradient(120deg, ${posterColor(movie.id)}, #111 75%)` }">
      <span class="genre">{{ movie.genre }}</span>
      <h1>{{ movie.title }}</h1>
      <p>{{ movie.duration_min }} min</p>
    </div>

    <div class="details">
      <div class="box">
        <h2>O filmu</h2>
        <p class="desc">{{ movie.description }}</p>
        <table>
          <tr><td class="gray">Žanr</td><td>{{ movie.genre }}</td></tr>
          <tr><td class="gray">Trajanje</td><td>{{ movie.duration_min }} min ({{ Math.floor(movie.duration_min / 60) }} h {{ movie.duration_min % 60 }} min)</td></tr>
        </table>
      </div>

      <div class="box">
        <h2>Termini</h2>
        <p v-if="screenings.length === 0" class="gray">Za ta film ni terminov.</p>
        <div class="screening" v-for="s in screenings" :key="s.id">
          <div>
            <b>{{ day(s.starts_at) }}</b><br />
            <span class="gray">{{ time(s.starts_at) }} · {{ s.price.toFixed(2) }} €</span>
          </div>
          <router-link :to="'/screening/' + s.id" class="btn">Izberi sedeže</router-link>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.back { display: inline-block; margin-bottom: 16px; }
.back:hover { color: var(--text); }

.banner {
  border-radius: 12px;
  padding: 80px 40px 30px;
  margin-bottom: 24px;
}
.banner h1 { font-size: 42px; margin: 12px 0 4px; }
.banner p { margin: 0; color: #ddd; }
.genre { background: rgba(0, 0, 0, 0.5); padding: 4px 12px; border-radius: 20px; font-size: 13px; }

.details { display: grid; grid-template-columns: 2fr 1fr; gap: 20px; }
.details h2 { margin-top: 0; }
.desc { line-height: 1.6; }
table td { padding: 4px 20px 4px 0; }

.screening {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 0;
  border-bottom: 1px solid var(--border);
}
.screening:last-child { border-bottom: none; }
.screening .btn { padding: 8px 14px; font-size: 14px; }

/* na telefonu en stolpec */
@media (max-width: 700px) {
  .details { grid-template-columns: 1fr; }
}
</style>
