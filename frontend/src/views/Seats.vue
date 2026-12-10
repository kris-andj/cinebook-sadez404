<script setup>
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, showToast } from '../api'

const route = useRoute()
const router = useRouter()
const screeningId = Number(route.params.id)

const screening = ref(null)
const hallName = ref('')
const seats = ref([])
const selected = ref([])
const reservation = ref(null)
const seatNames = ref('')
const error = ref('')

// polja za (namisljeno) kartico
const cardName = ref('')
const cardNumber = ref('')
const cardExpiry = ref('')
const cardCvc = ref('')

async function loadSeats() {
  const data = await api('/screenings/' + screeningId + '/seats')
  seats.value = data.seats
  hallName.value = data.hall.name
}

onMounted(async () => {
  screening.value = await api('/screenings/' + screeningId)
  loadSeats()
})

// vrste sedezev (A, B, C ...)
function rows() {
  return [...new Set(seats.value.map(s => s.row))]
}

function seatsInRow(row) {
  return seats.value.filter(s => s.row === row)
}

function clickSeat(seat) {
  if (seat.status !== 'free' || reservation.value) return
  if (selected.value.includes(seat.id)) {
    selected.value = selected.value.filter(id => id !== seat.id)
  } else {
    selected.value.push(seat.id)
  }
}

function seatClass(seat) {
  if (selected.value.includes(seat.id)) return 'seat selected'
  return 'seat ' + seat.status
}

// npr. "A5, A6"
function selectedNames() {
  return seats.value
    .filter(s => selected.value.includes(s.id))
    .map(s => s.row + s.number)
    .join(', ')
}

async function reserve() {
  if (!localStorage.getItem('token')) {
    router.push('/login')
    return
  }
  error.value = ''
  try {
    seatNames.value = selectedNames()
    reservation.value = await api('/reservations', 'POST', {
      screening_id: screeningId,
      seat_ids: selected.value,
    })
  } catch (e) {
    error.value = e.message
    selected.value = []
    loadSeats()
  }
}

// stevilka kartice: presledek po vsakih 4 stevkah (4242 4242 4242 4242)
function formatCardNumber() {
  const digits = cardNumber.value.replace(/\D/g, '').slice(0, 16)
  cardNumber.value = digits.replace(/(\d{4})(?=\d)/g, '$1 ')
}

// datum kartice: uporabnik vpise samo stevilke, "/" dodamo sami (npr. 1226 -> 12/26)
function formatExpiry() {
  const digits = cardExpiry.value.replace(/\D/g, '').slice(0, 4)
  if (digits.length > 2) {
    cardExpiry.value = digits.slice(0, 2) + '/' + digits.slice(2)
  } else {
    cardExpiry.value = digits
  }
}

// placilo je samo simulirano - kartice ne preverjamo zares
// Luhnov algoritem: preveri, ali je stevilka kartice lahko prava
function luhn(number) {
  let sum = 0
  for (let i = 0; i < number.length; i++) {
    let digit = Number(number[number.length - 1 - i])
    if (i % 2 === 1) {
      digit = digit * 2
      if (digit > 9) digit = digit - 9
    }
    sum += digit
  }
  return sum % 10 === 0
}

// vrne napako ali '' ce je vse v redu
function validateCard() {
  if (cardName.value.trim().split(/\s+/).length < 2) {
    return 'Vpiši ime in priimek, kot piše na kartici.'
  }

  const number = cardNumber.value.replace(/\s/g, '')
  if (number.length !== 16) return 'Številka kartice mora imeti 16 števk.'
  if (!luhn(number)) return 'Številka kartice ni veljavna.'

  if (cardExpiry.value.length !== 5) return 'Vpiši datum veljavnosti (MM/LL).'
  const month = Number(cardExpiry.value.slice(0, 2))
  const year = 2000 + Number(cardExpiry.value.slice(3))
  if (month < 1 || month > 12) return 'Mesec mora biti med 01 in 12.'
  // kartica velja do konca meseca
  const now = new Date()
  if (year < now.getFullYear() || (year === now.getFullYear() && month < now.getMonth() + 1)) {
    return 'Kartica je potekla.'
  }

  if (cardCvc.value.length !== 3) return 'CVC mora imeti 3 števke.'
  return ''
}

async function pay() {
  const cardError = validateCard()
  if (cardError) {
    showToast(cardError)
    return
  }
  try {
    reservation.value = await api('/reservations/' + reservation.value.id + '/pay', 'POST')
    showToast('Plačilo uspešno! 🍿', 'success')
    selected.value = []
    loadSeats() // placani sedezi so zdaj sivi (zasedeno)
  } catch (e) {
    error.value = e.message
  }
}

async function cancel() {
  await api('/reservations/' + reservation.value.id, 'DELETE')
  reservation.value = null
  selected.value = []
  loadSeats()
}
</script>

<template>
  <div v-if="screening" class="header">
    <div>
      <h1>{{ screening.movie_title }}</h1>
      <p class="gray">
        {{ new Date(screening.starts_at).toLocaleString('sl-SI') }} · {{ hallName }} · {{ screening.price.toFixed(2) }} € / sedež
      </p>
    </div>
    <router-link to="/" class="btn-outline btn">← Nazaj</router-link>
  </div>

  <div class="box hall">
    <div class="screen">PLATNO</div>

    <div v-for="row in rows()" :key="row" class="row">
      <span class="row-name">{{ row }}</span>
      <button
        v-for="seat in seatsInRow(row)"
        :key="seat.id"
        :class="seatClass(seat)"
        @click="clickSeat(seat)"
      >
        {{ seat.number }}
      </button>
      <span class="row-name">{{ row }}</span>
    </div>

    <div class="legend">
      <span><i class="seat free"></i> prosto</span>
      <span><i class="seat selected"></i> izbrano</span>
      <span><i class="seat locked"></i> zaklenjeno</span>
      <span><i class="seat occupied"></i> zasedeno</span>
    </div>
  </div>


  <!-- spodnja vrstica s povzetkom -->
  <div v-if="!reservation" class="box summary">
    <div>
      <p class="gray">Izbrani sedeži</p>
      <b>{{ selected.length ? selectedNames() : '—' }}</b>
    </div>
    <div>
      <p class="gray">Skupaj</p>
      <b class="price">{{ screening ? (selected.length * screening.price).toFixed(2) : 0 }} €</b>
    </div>
    <button :disabled="selected.length === 0" @click="reserve">Rezerviraj</button>
  </div>

  <div v-else class="box">
    <div class="summary">
      <div>
        <p class="gray">Rezervacija #{{ reservation.id }}</p>
        <b>{{ seatNames }}</b>
      </div>
      <div>
        <p class="gray">Za plačilo</p>
        <b class="price">{{ Number(reservation.total_price).toFixed(2) }} €</b>
      </div>
      <b v-if="reservation.status === 'paid'" class="paid">✓ Plačano! Uživaj v filmu 🍿</b>
    </div>

    <!-- obrazec za placilo s kartico -->
    <form v-if="reservation.status === 'pending'" class="card-form" @submit.prevent="pay">
      <h3>Plačilo s kartico</h3>
      <p class="gray">Sedeži so zaklenjeni 5 minut. Plačilo je samo simulirano.</p>
      <input v-model="cardName" placeholder="Ime na kartici" required />
      <input v-model="cardNumber" @input="formatCardNumber" placeholder="Številka kartice" maxlength="19" inputmode="numeric" required />
      <div class="two">
        <input v-model="cardExpiry" @input="formatExpiry" placeholder="MM/LL" maxlength="5" inputmode="numeric" required />
        <input v-model="cardCvc" @input="cardCvc = cardCvc.replace(/\D/g, '')" placeholder="CVC" maxlength="3" inputmode="numeric" required />
      </div>
      <div class="two">
        <button type="button" class="btn-outline" @click="cancel">Prekliči</button>
        <button type="submit">Plačaj {{ Number(reservation.total_price).toFixed(2) }} €</button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.header h1 { margin-bottom: 6px; }
.header p { margin: 0; }

.hall { padding: 30px 20px; overflow-x: auto; }

.screen {
  margin: 0 auto 40px;
  width: 70%;
  text-align: center;
  color: var(--gray);
  font-size: 12px;
  letter-spacing: 6px;
  padding-top: 10px;
  border-top: 5px solid var(--bordo);
  border-radius: 50% 50% 0 0 / 30px 30px 0 0;
  box-shadow: 0 -10px 30px -10px var(--bordo);
}

.row { display: flex; justify-content: center; align-items: center; gap: 6px; margin-bottom: 6px; }
.row-name { width: 20px; text-align: center; color: var(--gray); font-size: 13px; }

.seat {
  width: 32px;
  height: 30px;
  padding: 0;
  font-size: 11px;
  border-radius: 8px 8px 4px 4px;
  display: inline-block;
}
.seat.free { background: var(--green); }
.seat.free:hover { background: #3cc47a; }
.seat.selected { background: var(--blue); }
.seat.locked { background: #c9971c; cursor: not-allowed; }
.seat.occupied { background: #44444f; cursor: not-allowed; }

.legend { display: flex; justify-content: center; gap: 24px; margin-top: 30px; font-size: 13px; color: var(--gray); }
.legend .seat { width: 16px; height: 14px; vertical-align: middle; margin-right: 4px; }

.summary { display: flex; justify-content: space-between; align-items: center; gap: 20px; }
.summary p { margin: 0 0 4px; font-size: 13px; }
.price { font-size: 22px; }
.paid { color: var(--green); font-size: 18px; }

.card-form { max-width: 400px; margin: 24px auto 0; padding-top: 20px; border-top: 1px solid var(--border); }
.card-form h3 { margin: 0 0 4px; }
.two { display: flex; gap: 10px; }
.two > * { flex: 1; }
</style>
