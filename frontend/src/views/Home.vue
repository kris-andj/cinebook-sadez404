<script setup>
import { ref, onMounted } from 'vue'
import { api } from '../api'

const movies = ref([])
const screenings = ref([])

onMounted(async () => {
  movies.value = await api('/movies')
  screenings.value = await api('/screenings')
})

// termini za en film
function screeningsFor(movieId) {
  return screenings.value.filter(s => s.movie_id === movieId)
}

function day(date) {
  return new Date(date).toLocaleDateString('sl-SI', { weekday: 'short', day: 'numeric', month: 'numeric' })
}

function time(date) {
  return new Date(date).toLocaleTimeString('sl-SI', { hour: '2-digit', minute: '2-digit' })
}

// ker nimamo slik, vsak film dobi svojo barvo "plakata"
const colors = ['#8b1e2f', '#2c5f8a', '#2e7d4f', '#6b3fa0', '#a0522d']
function posterColor(id) {
  return colors[id % colors.length]
}
</script>

<template>
  <div class="hero">
    <h1>Na sporedu</h1>
    <p class="gray">Izberi film in termin, nato izberi svoje sedeže.</p>
  </div>

  <div class="movies">
    <div class="movie" v-for="movie in movies" :key="movie.id">
      <router-link
        :to="'/movie/' + movie.id"
        class="poster"
        :style="{ background: `linear-gradient(160deg, ${posterColor(movie.id)}, #111)` }"
      >
        <span class="genre">{{ movie.genre }}</span>
        <h2>{{ movie.title }}</h2>
      </router-link>

      <div class="info">
        <p class="gray">{{ movie.duration_min }} min</p>
        <p class="desc">{{ movie.description }}</p>
        <router-link :to="'/movie/' + movie.id" class="more">Več o filmu →</router-link>

        <p class="label">Termini</p>
        <div class="times">
          <router-link
            v-for="s in screeningsFor(movie.id)"
            :key="s.id"
            :to="'/screening/' + s.id"
            class="time"
          >
            <small>{{ day(s.starts_at) }}</small>
            <b>{{ time(s.starts_at) }}</b>
          </router-link>
          <span v-if="screeningsFor(movie.id).length === 0" class="gray">Ni terminov</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.hero { margin-bottom: 30px; }

.movies {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 24px;
}

.movie {
  background: var(--card);
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid var(--border);
  transition: transform 0.2s;
}
.movie:hover { transform: translateY(-4px); }

.poster {
  height: 300px;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  padding: 20px;
}
.poster h2 { margin: 8px 0 0; font-size: 26px; }
.genre {
  align-self: flex-start;
  background: rgba(0, 0, 0, 0.5);
  padding: 4px 10px;
  border-radius: 20px;
  font-size: 12px;
}

/* kartica je stolpec, da so termini pri vseh filmih na isti visini */
.movie { display: flex; flex-direction: column; }
.info { padding: 16px 20px 20px; display: flex; flex-direction: column; flex: 1; }
.info p { margin: 0 0 10px; }

/* opis ima vedno 2 vrstici, daljsi se odreze s "..." */
.desc {
  font-size: 14px;
  line-height: 1.4;
  height: 2.8em;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}
.more { color: var(--bordo); font-size: 14px; font-weight: 600; margin-bottom: 14px; }
.more:hover { text-decoration: underline; }
.label { margin-top: auto !important; }
.label { font-size: 12px; text-transform: uppercase; color: var(--gray); letter-spacing: 1px; }

.times { display: flex; flex-wrap: wrap; gap: 8px; }
.time {
  display: flex;
  flex-direction: column;
  align-items: center;
  border: 1px solid var(--bordo);
  border-radius: 8px;
  padding: 6px 12px;
}
.time small { color: var(--gray); font-size: 11px; }
.time:hover { background: var(--bordo); }
.time:hover small { color: white; }
</style>
