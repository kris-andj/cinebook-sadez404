import { ref } from 'vue'
import router from './router'

// toast sporocilo (prikaze ga App.vue)
export const toast = ref(null)
let timer = null

export function showToast(text, type = 'error') {
  toast.value = { text, type }
  clearTimeout(timer)
  timer = setTimeout(() => (toast.value = null), 4000)
}

// pomozna funkcija za klice na API Gateway
export async function api(path, method = 'GET', body = null) {
  const headers = { 'Content-Type': 'application/json' }
  const token = localStorage.getItem('token')
  if (token) {
    headers.Authorization = 'Bearer ' + token
  }

  const res = await fetch('/api' + path, {
    method: method,
    headers: headers,
    body: body ? JSON.stringify(body) : null,
  })

  if (res.status === 204) return null
  const data = await res.json().catch(() => ({}))

  if (!res.ok) {
    const message = data.detail || data.error || 'Prišlo je do napake.'

    // 401 = zeton je potekel ali ni veljaven -> odjava in nazaj na prijavo
    if (res.status === 401 && path !== '/login') {
      localStorage.removeItem('token')
      showToast('Seja je potekla. Prosim, prijavi se ponovno.')
      router.push('/login')
    } else {
      showToast(message)
    }
    throw new Error(message)
  }
  return data
}
