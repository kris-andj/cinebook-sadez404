<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { api } from '../api'

const router = useRouter()
const isRegister = ref(false)
const fullName = ref('')
const email = ref('')
const password = ref('')
const error = ref('')

async function submit() {
  error.value = ''
  try {
    if (isRegister.value) {
      await api('/register', 'POST', {
        full_name: fullName.value,
        email: email.value,
        password: password.value,
      })
    }
    const data = await api('/login', 'POST', {
      email: email.value,
      password: password.value,
    })
    localStorage.setItem('token', data.access_token)
    router.push('/')
  } catch (e) {
    error.value = e.message
  }
}
</script>

<template>
  <div class="box login">
    <h1>{{ isRegister ? 'Ustvari račun' : 'Dobrodošel nazaj' }}</h1>
    <p class="gray">{{ isRegister ? 'Registriraj se in rezerviraj vstopnice.' : 'Prijavi se za rezervacijo vstopnic.' }}</p>

    <form @submit.prevent="submit">
      <input v-if="isRegister" v-model="fullName" placeholder="Ime in priimek" required />
      <input v-model="email" type="email" placeholder="E-pošta" required />
      <input v-model="password" type="password" placeholder="Geslo" required />
      <button type="submit" class="full">{{ isRegister ? 'Registriraj se' : 'Prijava' }}</button>
    </form>

      <p class="gray switch">
      {{ isRegister ? 'Že imaš račun?' : 'Nimaš računa?' }}
      <a href="#" @click.prevent="isRegister = !isRegister">
        {{ isRegister ? 'Prijava' : 'Registracija' }}
      </a>
    </p>
  </div>
</template>

<style scoped>
.login { max-width: 380px; margin: 40px auto; padding: 36px; border-top: 4px solid var(--bordo); }
.login h1 { margin-bottom: 6px; }
.full { width: 100%; margin-top: 6px; }
.switch { text-align: center; }
.switch a { color: var(--bordo); font-weight: 600; }
</style>
