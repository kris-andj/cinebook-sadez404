<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { toast } from './api'

const route = useRoute()
const router = useRouter()
const loggedIn = ref(false)

// ob vsaki menjavi strani preverimo, ali je uporabnik prijavljen
watch(() => route.path, () => {
  loggedIn.value = localStorage.getItem('token') !== null
}, { immediate: true })

function closeToast() {
  toast.value = null
}

function logout() {
  localStorage.removeItem('token')
  loggedIn.value = false
  router.push('/')
}
</script>

<template>
  <nav>
    <router-link to="/" class="logo">CINE<span>BOOK</span></router-link>
    <div class="links">
      <router-link to="/">Spored</router-link>
      <template v-if="loggedIn">
        <router-link to="/my">Moje vstopnice</router-link>
        <button class="btn-outline" @click="logout">Odjava</button>
      </template>
      <router-link v-else to="/login" class="btn">Prijava</router-link>
    </div>
  </nav>
  <div class="content">
    <router-view />
  </div>
  <footer>CineBook · skupina sedež404</footer>

  <!-- toast sporocilo (napake, obvestila) -->
  <div v-if="toast" :class="'toast ' + toast.type" @click="closeToast">
    {{ toast.text }}
  </div>
</template>

<style>
/* barve: bordo iz sheme arhitekture na temni podlagi */
:root {
  --bordo: #b3243a;
  --bordo-dark: #8b1e2f;
  --bg: #121216;
  --card: #1d1d24;
  --border: #2e2e38;
  --text: #f1f1f4;
  --gray: #9a9aa8;
  --green: #2e9d5f;
  --blue: #3a7bbf;
}

body {
  margin: 0;
  font-family: 'Segoe UI', Arial, sans-serif;
  background: var(--bg);
  color: var(--text);
}
a { color: inherit; text-decoration: none; }
h1 { font-size: 28px; margin: 0 0 20px; }

nav {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 40px;
  background: #0b0b0e;
  border-bottom: 3px solid var(--bordo);
  position: sticky;
  top: 0;
  z-index: 10;
}
.logo { font-size: 24px; font-weight: 800; letter-spacing: 2px; }
.logo span { color: var(--bordo); }
.links { display: flex; align-items: center; gap: 22px; }
.links a:hover { color: var(--bordo); }

.content { max-width: 1100px; margin: 30px auto; padding: 0 20px; min-height: 70vh; }
footer { text-align: center; color: var(--gray); padding: 30px; font-size: 13px; }

.box {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 20px;
  margin-bottom: 16px;
}

button, .btn {
  background: var(--bordo);
  color: white;
  border: none;
  border-radius: 8px;
  padding: 10px 20px;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
}
button:hover, .btn:hover { background: var(--bordo-dark); }
button:disabled { background: #444; cursor: default; }
.btn-outline { background: none; border: 1px solid var(--gray); color: var(--text); }
.btn-outline:hover { background: var(--border); }

input {
  display: block;
  width: 100%;
  box-sizing: border-box;
  padding: 12px;
  margin-bottom: 12px;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 8px;
  color: var(--text);
  font-size: 15px;
}
input:focus { outline: none; border-color: var(--bordo); }

.gray { color: var(--gray); }
.error { color: #ff6b6b; }

.toast {
  position: fixed;
  bottom: 24px;
  right: 24px;
  max-width: 340px;
  padding: 14px 18px;
  border-radius: 10px;
  color: white;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5);
  cursor: pointer;
  z-index: 100;
  animation: slide 0.3s;
}
.toast.error { background: var(--bordo); }
.toast.success { background: var(--green); }
@keyframes slide {
  from { transform: translateY(20px); opacity: 0; }
  to { transform: translateY(0); opacity: 1; }
}
</style>
